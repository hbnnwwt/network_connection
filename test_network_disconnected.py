import sys
from network_check import login_gateway


def main():
    gateway = input("网关地址: ").strip()
    username = input("用户名: ").strip()
    password = input("密码: ").strip()

    if not gateway or not username or not password:
        print("网关地址、用户名和密码不能为空")
        sys.exit(1)

    print("尝试登录网关...")
    if login_gateway(url=gateway, username=username, password=password):
        print("网关登录成功，网络应该很快恢复连接。")
    else:
        print("网关登录失败，请检查用户名和密码或手动登录。")


if __name__ == "__main__":
    main()
