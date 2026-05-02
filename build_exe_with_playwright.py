import os
import shutil
import subprocess
import sys
import site
import glob
from pathlib import Path

def build_executable():
    """
    构建可执行文件，包含Playwright浏览器
    """
    print("开始打包包含Playwright浏览器的网络监测程序...")
    
    # 创建目标目录
    if not os.path.exists("dist"):
        os.makedirs("dist")
    
    # 创建版本信息文件
    with open("version.txt", "w", encoding="utf-8") as f:
        f.write("1.0.0")
    
    # 查找Playwright浏览器目录
    playwright_browsers_path = None
    playwright_driver_path = None
    
    # 尝试多种可能的路径
    possible_paths = []
    
    # 1. 标准site-packages路径
    try:
        site_packages = site.getsitepackages()[0]
        possible_paths.append(os.path.join(site_packages, "playwright", ".local-browsers"))
        print(f"检查路径: {os.path.join(site_packages, 'playwright', '.local-browsers')}")
    except Exception as e:
        print(f"获取site-packages路径出错: {e}")
    
    # 2. 用户安装路径
    try:
        user_site = site.getusersitepackages()
        possible_paths.append(os.path.join(user_site, "playwright", ".local-browsers"))
        print(f"检查路径: {os.path.join(user_site, 'playwright', '.local-browsers')}")
    except Exception as e:
        print(f"获取user-site路径出错: {e}")
    
    # 3. 用户主目录下的缓存目录
    home_dir = os.path.expanduser("~")
    ms_playwright_path = os.path.join(home_dir, ".cache", "ms-playwright")
    possible_paths.append(ms_playwright_path)
    print(f"检查路径: {ms_playwright_path}")
    
    # 4. 系统临时目录
    import tempfile
    temp_dir = tempfile._get_default_tempdir()
    # 检查临时目录中的_MEI文件夹
    for dir_name in os.listdir(temp_dir):
        if dir_name.startswith('_MEI'):
            mei_dir = os.path.join(temp_dir, dir_name)
            possible_paths.append(os.path.join(mei_dir, "playwright", ".local-browsers"))
    
    # 检查所有可能的路径
    for path in possible_paths:
        if os.path.exists(path) and os.path.isdir(path):
            playwright_browsers_path = path
            print(f"找到Playwright浏览器目录: {path}")
            # 如果找到浏览器目录，也尝试找到相应的驱动程序目录
            driver_path = os.path.join(os.path.dirname(path), "driver")
            if os.path.exists(driver_path):
                playwright_driver_path = driver_path
                print(f"找到Playwright驱动程序目录: {driver_path}")
            break
    
    # 如果没有找到浏览器目录，尝试安装
    if not playwright_browsers_path:
        print("未找到Playwright浏览器目录，尝试安装...")
        try:
            subprocess.run(["playwright", "install", "chromium"], check=True)
            print("浏览器安装完成，正在重新检查路径...")
            
            # 再次检查所有可能的路径
            for path in possible_paths:
                if os.path.exists(path) and os.path.isdir(path):
                    playwright_browsers_path = path
                    print(f"安装后找到Playwright浏览器目录: {path}")
                    # 如果找到浏览器目录，也尝试找到相应的驱动程序目录
                    driver_path = os.path.join(os.path.dirname(path), "driver")
                    if os.path.exists(driver_path):
                        playwright_driver_path = driver_path
                        print(f"找到Playwright驱动程序目录: {driver_path}")
                    break
        except subprocess.CalledProcessError as e:
            print(f"安装Playwright浏览器失败: {e}")
    
    # 如果仍然没有找到浏览器目录，尝试通过Python直接获取
    if not playwright_browsers_path:
        print("尝试通过运行Playwright直接获取浏览器路径...")
        try:
            # 创建临时脚本文件
            with open("find_browser_path.py", "w", encoding="utf-8") as f:
                f.write("""
import os
import sys
from playwright.sync_api import sync_playwright

try:
    p = sync_playwright().start()
    browser = p.chromium.launch()
    browser.close()
    p.stop()
    
    # 检查可能的浏览器路径
    home_dir = os.path.expanduser("~")
    paths_to_check = [
        os.path.join(home_dir, ".cache", "ms-playwright"),
        os.path.join(os.path.dirname(sys.executable), "..", "Lib", "site-packages", "playwright", ".local-browsers"),
    ]
    
    # 输出所有存在的路径
    for path in paths_to_check:
        if os.path.exists(path):
            print(f"FOUND_PATH:{path}")
except Exception as e:
    print(f"ERROR:{e}")
""")
            
            # 运行临时脚本
            result = subprocess.run(
                [sys.executable, "find_browser_path.py"],
                capture_output=True,
                text=True
            )
            
            # 删除临时脚本
            os.remove("find_browser_path.py")
            
            # 解析结果
            output = result.stdout.strip()
            print(f"脚本输出: {output}")
            
            # 从输出中查找路径
            for line in output.split("\n"):
                if line.startswith("FOUND_PATH:"):
                    path = line[len("FOUND_PATH:"):]
                    if os.path.exists(path):
                        playwright_browsers_path = path
                        print(f"通过直接运行找到浏览器路径: {path}")
                        
                        # 尝试找到驱动程序路径
                        if not playwright_driver_path:
                            base_dir = os.path.dirname(path)
                            driver_path = os.path.join(base_dir, "driver")
                            if os.path.exists(driver_path):
                                playwright_driver_path = driver_path
                                print(f"找到驱动程序路径: {driver_path}")
                        break
        except Exception as e:
            print(f"通过直接运行获取路径失败: {e}")
    
    # 如果仍然找不到浏览器目录，尝试从用户目录中搜索
    if not playwright_browsers_path:
        print("尝试在用户目录中搜索...")
        try:
            for root, dirs, files in os.walk(os.path.join(home_dir, ".cache")):
                if "playwright" in dirs:
                    playwright_path = os.path.join(root, "playwright")
                    if os.path.exists(playwright_path):
                        playwright_browsers_path = playwright_path
                        print(f"在用户缓存中找到浏览器目录: {playwright_path}")
                        break
        except Exception as e:
            print(f"搜索用户目录失败: {e}")
    
    # 作为最后的尝试，使用内置的npm来安装和获取playwright
    if not playwright_browsers_path:
        print("尝试使用npm安装playwright并获取浏览器路径...")
        try:
            # 创建临时目录
            temp_dir = os.path.join(os.getcwd(), "temp_playwright")
            if not os.path.exists(temp_dir):
                os.makedirs(temp_dir)
            
            # 创建package.json
            with open(os.path.join(temp_dir, "package.json"), "w", encoding="utf-8") as f:
                f.write("""
{
  "name": "temp-playwright",
  "version": "1.0.0",
  "description": "Temporary package to install playwright",
  "main": "index.js",
  "dependencies": {
    "playwright": "^1.30.0"
  }
}
""")
            
            # 安装playwright
            subprocess.run(
                ["npm", "install", "--prefix", temp_dir],
                check=True
            )
            
            # 查找安装的playwright浏览器目录
            node_modules_path = os.path.join(temp_dir, "node_modules", "playwright", ".local-browsers")
            if os.path.exists(node_modules_path):
                playwright_browsers_path = node_modules_path
                print(f"通过npm安装找到浏览器目录: {node_modules_path}")
                
                # 尝试找到驱动程序路径
                driver_path = os.path.join(os.path.dirname(node_modules_path), "driver")
                if os.path.exists(driver_path):
                    playwright_driver_path = driver_path
                    print(f"找到驱动程序路径: {driver_path}")
        except Exception as e:
            print(f"npm安装playwright失败: {e}")
    
    # 如果仍然找不到，使用最后的备用方案：直接提取chromium浏览器
    if not playwright_browsers_path:
        print("使用备用方案：直接提取chromium浏览器...")
        try:
            # 创建必要的目录结构
            backup_dir = os.path.join(os.getcwd(), "playwright_backup")
            if not os.path.exists(backup_dir):
                os.makedirs(backup_dir)
            
            browsers_dir = os.path.join(backup_dir, ".local-browsers")
            if not os.path.exists(browsers_dir):
                os.makedirs(browsers_dir)
            
            # 使用playwright下载chromium，但使用自定义目录
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = backup_dir
            
            # 安装chromium
            subprocess.run(["playwright", "install", "chromium"], check=True)
            
            # 检查是否下载成功
            if os.path.exists(backup_dir):
                # 直接使用backup_dir作为浏览器目录
                playwright_browsers_path = backup_dir
                print(f"已创建备用浏览器目录: {backup_dir}")
                
                # 检查是否有下载的chrome目录
                chromium_dir = os.path.join(backup_dir, "chromium-1169")
                if os.path.exists(chromium_dir):
                    print(f"找到Chromium目录: {chromium_dir}")
        except Exception as e:
            print(f"创建备用浏览器目录失败: {e}")
    
    # 如果尝试了所有方法后仍然找不到，给出错误信息
    if not playwright_browsers_path:
        print("错误: 无法找到Playwright浏览器目录。")
        print("尝试手动安装: playwright install chromium")
        print("如果您确定浏览器已安装，请手动编辑打包脚本并指定浏览器目录。")
        return False
    
    # 如果找不到驱动程序目录，尝试查找
    if not playwright_driver_path:
        print("尝试查找Playwright驱动程序目录...")
        try:
            # 尝试从浏览器目录推导出驱动程序目录
            base_dir = os.path.dirname(playwright_browsers_path)
            driver_path = os.path.join(base_dir, "driver")
            if os.path.exists(driver_path):
                playwright_driver_path = driver_path
                print(f"找到Playwright驱动程序目录: {driver_path}")
        except Exception as e:
            print(f"查找驱动程序目录失败: {e}")
    
    # 如果仍然找不到驱动程序目录，给出警告
    if not playwright_driver_path:
        print("警告: 无法找到Playwright驱动程序目录，将尝试继续打包...")
    
    # 准备PyInstaller的附加数据
    additional_data = []
    
    # 添加浏览器目录
    if playwright_browsers_path:
        additional_data.append((playwright_browsers_path, "playwright/.local-browsers"))
    
    # 添加驱动程序目录
    if playwright_driver_path:
        additional_data.append((playwright_driver_path, "playwright/driver"))
    
    # 添加版本文件
    additional_data.append(("version.txt", "."))
    
    # 构建--add-data参数列表
    add_data_args = []
    for src, dst in additional_data:
        if os.path.exists(src):
            # 在Windows上使用分号分隔
            add_data_args.append(f"--add-data={src};{dst}")
        else:
            print(f"警告: 路径不存在 {src}")
    
    # 打印要添加的数据
    print("添加以下数据到可执行文件:")
    for arg in add_data_args:
        print(f"  {arg}")
    
    # 使用PyInstaller打包
    command = [
        "pyinstaller",
        "--name=网络监测自动重连工具",
        "--noconsole",  # 不显示控制台窗口
        "--windowed",   # 使用GUI模式
        "--onefile",    # 打包成单个EXE文件
        "--clean",      # 清理临时文件
    ]
    
    # 添加数据文件
    command.extend(add_data_args)
    
    # 添加主程序文件
    command.append("network_monitor_gui.py")
    
    # 如果有图标文件，添加图标
    if os.path.exists("network_icon.ico"):
        command.insert(3, "--icon=network_icon.ico")
    
    # 执行打包命令
    print("开始执行PyInstaller打包...")
    try:
        subprocess.run(command, check=True)
        print(f"打包成功! 可执行文件位于: {os.path.join(os.getcwd(), 'dist', '网络监测自动重连工具.exe')}")
    except subprocess.CalledProcessError as e:
        print(f"打包过程中出错: {e}")
        return False
    
    # 创建使用说明文件
    create_readme()
    
    # 复制README文件到dist目录
    if os.path.exists("使用说明.md"):
        shutil.copy("使用说明.md", os.path.join("dist", "使用说明.md"))
    
    print("打包完成!")
    return True

def create_readme():
    """创建使用说明文件"""
    readme_content = """# 网络监测自动重连工具

这是一个用于自动检测网络连接状态并在断网时自动登录校园网网关的工具。

## 使用说明

1. 双击运行`网络监测自动重连工具.exe`
2. 在设置区域配置:
   - 检测间隔(秒): 两次网络检测的时间间隔(默认10秒)
   - 断网自动重连: 勾选此项启用自动重连功能
   - 失败尝试次数: 几次连续检测到网络断开后触发自动重连(默认1次)
   - 网关地址: 校园网网关地址
   - 用户名: 登录用户名
   - 密码: 登录密码
3. 点击"开始监测"按钮启动自动监测
4. 程序会在后台持续监测网络状态，一旦检测到网络断开，会自动尝试登录网关恢复连接

## 特别说明

- 本程序已经配置为不显示命令行黑窗口，启动时只会显示图形界面
- 程序会在后台使用浏览器进行网关登录，过程中可能会短暂出现浏览器窗口，这是正常现象
- 如果您的电脑安装了防火墙软件，可能需要允许此程序访问网络
- 本版本已内置Playwright浏览器，无需额外安装

## 故障排查

如果遇到问题:

1. 确认网关地址、用户名和密码正确
2. 检查是否能手动访问校园网网关
3. 尝试调整失败尝试次数为更大的值(如3次)
4. 查看日志区域的详细信息，了解错误原因

## 关于

版本: 1.0.0
"""
    
    with open("使用说明.md", "w", encoding="utf-8") as f:
        f.write(readme_content)

if __name__ == "__main__":
    build_executable() 