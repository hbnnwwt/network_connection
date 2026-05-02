import os
import shutil
import subprocess
import sys


def build_executable():
    print("开始打包无控制台窗口的网络监测程序...")

    os.makedirs("dist", exist_ok=True)

    with open("version.txt", "w", encoding="utf-8") as f:
        f.write("1.0.0")

    command = [
        "pyinstaller",
        "--name=网络监测自动重连工具",
        "--noconsole",
        "--windowed",
        "--onefile",
        "--hidden-import=network_check",
        "--add-data=version.txt;.",
        "--clean",
        "network_monitor_gui.py",
    ]

    if os.path.exists("network_icon.ico"):
        command.insert(3, "--icon=network_icon.ico")

    try:
        subprocess.run(command, check=True)
        print(f"打包成功! 可执行文件位于: {os.path.join(os.getcwd(), 'dist', '网络监测自动重连工具.exe')}")
    except subprocess.CalledProcessError as e:
        print(f"打包过程中出错: {e}")
        return False

    create_readme()

    if os.path.exists("使用说明.md"):
        shutil.copy("使用说明.md", os.path.join("dist", "使用说明.md"))

    print("打包完成!")
    return True


def create_readme():
    readme_content = """\
# 网络监测自动重连工具

自动检测网络连接状态，断网时自动登录校园网网关。

## 使用说明

1. 双击运行 `网络监测自动重连工具.exe`
2. 填写网关地址、用户名、密码
3. 点击"开始监测"

## 故障排查

1. 确认网关地址、用户名和密码正确
2. 检查是否能手动访问校园网网关
3. 尝试调整失败尝试次数为更大的值(如3次)
4. 查看日志区域的详细信息

版本: 1.0.0
"""

    with open("使用说明.md", "w", encoding="utf-8") as f:
        f.write(readme_content)


if __name__ == "__main__":
    build_executable()
