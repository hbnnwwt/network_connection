# 网络连接检测和自动登录工具

检测网络连接状态，断网时自动登录校园网网关。

## 功能

- socket / ping 双重网络检测
- Playwright 无头浏览器自动登录网关
- 自动识别并填写登录表单
- 登录成功双重验证（页面内容 + 网络连通性）
- 自动保存登录过程截图，便于排查
- tkinter GUI 图形界面
- 配置持久化（网关地址、用户名、密码自动保存）
- 线程安全的 UI 更新
- 可配置检测间隔和失败重试次数

## 快速开始

```bash
pip install -r requirements.txt
playwright install chromium
python network_monitor_gui.py
```

## 使用方法

1. 填写网关地址、用户名、密码
2. 设置检测间隔（默认 10 秒）和失败触发次数（默认 1 次）
3. 勾选"断网自动重连"
4. 点击"开始监测"

配置会在启动监测或关闭窗口时自动保存到 `config.json`。

## 项目结构

| 文件 | 说明 |
|------|------|
| `network_check.py` | 网络检测 + Playwright 登录核心逻辑 |
| `network_monitor_gui.py` | tkinter GUI 界面 |
| `build_exe_no_console.py` | PyInstaller 打包脚本（无控制台） |
| `build_exe_with_playwright.py` | 打包脚本（含 Playwright 浏览器） |
| `test_network_disconnected.py` | 手动测试登录 |
| `requirements.txt` | Python 依赖 |

## 依赖

- Python 3.8+
- playwright
- tkinter（Python 标准库）

## 截图

登录过程中自动生成以下截图：

- `login_page.png` — 初始登录页面
- `before_click.png` — 点击登录按钮前
- `after_click.png` — 点击登录按钮后
- `login_success.png` / `login_failed.png` — 结果
- `login_error.png` — 异常状态
