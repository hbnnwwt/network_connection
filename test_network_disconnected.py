import sys
from network_check import login_gateway

def main():
    print("模拟网络断开情况，直接尝试登录网关...")
    # 设置debug=False减少调试信息输出
    login_success = login_gateway(debug=False)
    
    if login_success:
        print("网关登录成功，网络应该很快恢复连接。")
    else:
        print("网关登录失败，请检查用户名和密码或手动登录。")
        
if __name__ == "__main__":
    main() 