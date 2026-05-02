import os
import shutil
import subprocess
import sys

def build_executable():
    """
    构建可执行文件，不显示控制台窗口
    """
    print("开始打包无控制台窗口的网络监测程序...")
    
    # 创建目标目录
    if not os.path.exists("dist"):
        os.makedirs("dist")
    
    # 创建版本信息文件
    with open("version.txt", "w", encoding="utf-8") as f:
        f.write("1.0.0")
    
    # 使用PyInstaller打包
    command = [
        "pyinstaller",
        "--name=网络监测自动重连工具",
        "--noconsole",  # 关键参数：不显示控制台窗口
        "--windowed",   # 使用GUI模式
        "--onefile",    # 打包成单个EXE文件
        "--add-data=version.txt;.",  # 添加版本文件
        "--clean",      # 清理临时文件
        "network_monitor_gui.py"    # 主程序文件
    ]
    
    # 如果有图标文件，添加图标
    if os.path.exists("network_icon.ico"):
        command.insert(3, "--icon=network_icon.ico")
    
    # 执行打包命令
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