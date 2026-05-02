import socket
import subprocess
import platform
import logging
import asyncio
import os
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)

# 登录表单相关的选择器常量
FORM_SELECTORS = [
    "form#login-form",
    "form.login-form",
    "form[name='login']",
    "div.login-panel",
    "#username",
    "input[name='username']",
]

USERNAME_SELECTORS = [
    "#username",
    "input[name='username']",
    "input[placeholder*='用户名']",
    "input[placeholder*='Username']",
]

PASSWORD_SELECTORS = [
    "#password",
    "input[name='password']",
    "input[type='password']",
    "input[placeholder*='密码']",
    "input[placeholder*='Password']",
]

LOGIN_BUTTON_SELECTORS = [
    "#login",
    "input[type='submit']",
    "button[type='submit']",
    "button:text('登录')",
    "button:text('Login')",
    "input[value='登录']",
    "input[value='Login']",
]

SUCCESS_INDICATORS = [
    "登录成功", "login success", "successfully logged in",
    "已登录", "logged in", "欢迎", "welcome",
    "portal_success", "srun_portal_success",
    "退出", "logout", "注销",
]


def check_internet_with_socket(host="8.8.8.8", port=53, timeout=3):
    try:
        socket.setdefaulttimeout(timeout)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
        return True
    except socket.error:
        return False


def check_internet_with_ping(host="8.8.8.8", count=2):
    param = "-n" if platform.system().lower() == "windows" else "-c"
    command = ["ping", param, str(count), host]

    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        return result.returncode == 0
    except Exception:
        return False


def check_network_connection(methods=None):
    if methods is None:
        methods = ["socket", "ping"]

    results = []

    if "socket" in methods:
        socket_result = check_internet_with_socket()
        results.append(("Socket方法", socket_result))

    if "ping" in methods:
        ping_result = check_internet_with_ping()
        results.append(("Ping方法", ping_result))

    for method, result in results:
        status = "成功" if result else "失败"
        logger.info("%s检测网络连接: %s", method, status)

    return any(result for _, result in results)


def _screenshot(page, name):
    try:
        path = os.path.join(os.getcwd(), name)
        asyncio.get_event_loop().run_until_complete(page.screenshot(path=path))
        logger.info("截图已保存: %s", path)
    except Exception as e:
        logger.warning("截图失败: %s", e)


async def _find_login_form(page):
    """在当前页面查找登录表单，找到返回 True。"""
    for selector in FORM_SELECTORS:
        if await page.query_selector(selector):
            logger.info("找到登录表单元素: %s", selector)
            return True
    return False


async def _try_find_login_button_and_click(page):
    """查找登录按钮（非表单内的）并点击，成功返回 True。"""
    login_buttons = [
        "a:text('登录')", "button:text('登录')", "input[value='登录']",
        "a:text('Login')", "button:text('Login')",
    ]
    for button in login_buttons:
        el = await page.query_selector(button)
        if el:
            logger.info("找到登录按钮: %s", button)
            await el.click()
            await page.wait_for_load_state("networkidle")
            return True
    return False


async def _try_alternative_login_pages(page, base_url, ac_id):
    """尝试访问备选登录页面，找到表单返回 True。"""
    login_pages = [
        f"{base_url}/srun_portal_pc",
        f"{base_url}/srun_portal_pc.php",
        f"{base_url}/srun_portal",
        f"{base_url}/srun_portal.php",
    ]
    for lp in login_pages:
        logger.info("尝试访问: %s", lp)
        try:
            await page.goto(f"{lp}?ac_id={ac_id}", timeout=30000)
            await page.wait_for_load_state("networkidle")
            if await _find_login_form(page):
                return True
        except Exception as e:
            logger.debug("访问 %s 失败: %s", lp, e)
    return False


async def _resolve_login_form(page, base_url, ac_id):
    """定位登录表单：当前页 → 点按钮 → 备选页面。返回是否找到。"""
    if await _find_login_form(page):
        return True

    # 检查是否已经登录
    page_content = await page.content()
    if "已登录" in page_content or "login success" in page_content.lower():
        logger.info("已经处于登录状态")
        return True

    # 尝试点登录按钮
    if await _try_find_login_button_and_click(page):
        if await _find_login_form(page):
            return True

    # 尝试备选页面
    return await _try_alternative_login_pages(page, base_url, ac_id)


async def _fill_field(page, selectors, value, field_name):
    """用选择器列表填写输入框，成功返回 True。"""
    for selector in selectors:
        try:
            el = await page.query_selector(selector)
            if el:
                logger.info("找到%s输入框: %s", field_name, selector)
                await el.fill("")
                await el.type(value, delay=100)
                return True
        except Exception as e:
            logger.debug("尝试%s选择器 %s 失败: %s", field_name, selector, e)
    return False


async def _click_login(page):
    """查找并点击登录按钮，成功返回 True。"""
    for selector in LOGIN_BUTTON_SELECTORS:
        try:
            el = await page.query_selector(selector)
            if el:
                logger.info("找到登录按钮: %s", selector)
                await page.screenshot(path=os.path.join(os.getcwd(), "before_click.png"))
                await el.click()
                await page.wait_for_load_state("networkidle", timeout=30000)
                await page.screenshot(path=os.path.join(os.getcwd(), "after_click.png"))
                return True
        except Exception as e:
            logger.debug("尝试登录按钮 %s 失败: %s", selector, e)
    return False


async def _check_login_success(page):
    """通过页面内容和网络连通性综合判断登录是否成功。"""
    await asyncio.sleep(3)

    # 策略1：页面内容匹配
    page_content = await page.content()
    content_match = any(
        indicator.lower() in page_content.lower()
        for indicator in SUCCESS_INDICATORS
    )
    url_match = any(
        kw in page.url.lower()
        for kw in ["success", "portal_success"]
    )

    if content_match or url_match:
        logger.info("页面指示登录成功")
        return True

    # 策略2：直接检测网络连通性（最可靠）
    if check_internet_with_socket():
        logger.info("网络连通性验证成功")
        return True

    logger.info("登录成功检测未通过")
    return False


async def _do_login(page, username, password):
    """填写凭证、点击登录、验证结果。"""
    has_user = await _fill_field(page, USERNAME_SELECTORS, username, "用户名")
    has_pass = await _fill_field(page, PASSWORD_SELECTORS, password, "密码")

    if not has_user or not has_pass:
        logger.error("未找到用户名或密码输入框")
        return False

    if not await _click_login(page):
        logger.error("未找到可点击的登录按钮")
        return False

    return await _check_login_success(page)


async def login_gateway_with_playwright(url, username, password):
    """使用 Playwright 登录网关。"""
    logger.info("使用Playwright登录网关: %s", url)

    parsed_url = urlparse(url)
    base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
    ac_id = parse_qs(parsed_url.query).get('ac_id', ['1'])[0]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        try:
            await page.goto(url, timeout=30000)
            await page.wait_for_load_state("networkidle")
            logger.info("页面加载完成: %s", page.url)

            await page.screenshot(path=os.path.join(os.getcwd(), "login_page.png"))

            if not await _resolve_login_form(page, base_url, ac_id):
                logger.error("无法找到登录表单，请检查网关URL")
                return False

            success = await _do_login(page, username, password)

            if success:
                await page.screenshot(path=os.path.join(os.getcwd(), "login_success.png"))
                logger.info("网关登录成功")
            else:
                await page.screenshot(path=os.path.join(os.getcwd(), "login_failed.png"))
                # 尝试提取页面错误信息
                for sel in [".error", "#error", ".alert", "#alert", "div.message"]:
                    err_el = await page.query_selector(sel)
                    if err_el:
                        err_text = await err_el.text_content()
                        logger.error("页面错误信息: %s", err_text)
                logger.error("网关登录失败")

            return success

        except Exception as e:
            logger.error("登录过程中发生错误: %s", e)
            try:
                await page.screenshot(path=os.path.join(os.getcwd(), "login_error.png"))
            except Exception:
                pass
            return False
        finally:
            await browser.close()


def login_gateway(url, username, password):
    """登录网关的同步包装函数。"""
    return asyncio.run(login_gateway_with_playwright(url, username, password))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger.info("正在检测网络连接...")

    is_connected = check_network_connection()

    if is_connected:
        logger.info("网络连接正常")
    else:
        logger.warning("网络连接异常，请通过 GUI 配置网关信息后重试")
