import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import time
import threading
import os
import sys
import json
import logging

from network_check import check_network_connection, login_gateway

logger = logging.getLogger(__name__)

CONFIG_FILE = "config.json"
DEFAULT_CONFIG = {
    "interval": 10,
    "auto_reconnect": True,
    "max_failures": 1,
    "gateway": "",
    "username": "",
    "password": "",
}

if sys.platform.startswith("win"):
    if __name__ == "__main__":
        try:
            import ctypes
            console_handle = ctypes.windll.kernel32.GetConsoleWindow()
            if console_handle != 0:
                ctypes.windll.user32.ShowWindow(console_handle, 0)
        except Exception:
            pass


def _load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            # 补全缺失字段
            for k, v in DEFAULT_CONFIG.items():
                cfg.setdefault(k, v)
            return cfg
        except Exception:
            pass
    return dict(DEFAULT_CONFIG)


def _save_config(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning("保存配置失败: %s", e)


class NetworkMonitorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("网络监测与自动登录")
        self.root.geometry("600x500")
        self.root.resizable(True, True)

        try:
            self.root.iconbitmap("network_icon.ico")
        except Exception:
            pass

        self._setup_styles()
        self._build_ui()

        # 状态变量
        self.monitoring = False
        self.monitor_thread = None
        self.consecutive_failures = 0
        self.reconnect_count = 0
        self.reconnect_in_progress = False

        # 加载已保存的配置
        cfg = _load_config()
        self._apply_config(cfg)

        self.log("程序已启动，点击\"立即检测\"按钮进行网络检测")

    def _setup_styles(self):
        self.style = ttk.Style()
        self.style.configure("TButton", font=("微软雅黑", 10))
        self.style.configure("TLabel", font=("微软雅黑", 10))
        self.style.configure("TFrame", background="#f0f0f0")
        self.style.configure("Green.TLabel", foreground="green")
        self.style.configure("Red.TLabel", foreground="red")

    def _build_ui(self):
        main = ttk.Frame(self.root, padding="10")
        main.pack(fill=tk.BOTH, expand=True)

        # 标题
        ttk.Label(main, text="网络监测与自动登录系统",
                  font=("微软雅黑", 16, "bold")).pack(fill=tk.X, pady=5)

        # --- 设置区 ---
        settings = ttk.LabelFrame(main, text="设置", padding="5")
        settings.pack(fill=tk.X, pady=5)

        row1 = ttk.Frame(settings)
        row1.pack(fill=tk.X, pady=2)
        ttk.Label(row1, text="检测间隔(秒):", width=15).pack(side=tk.LEFT, padx=5)
        self.interval_var = tk.StringVar(value="10")
        ttk.Entry(row1, textvariable=self.interval_var, width=5).pack(side=tk.LEFT, padx=5)

        row2 = ttk.Frame(settings)
        row2.pack(fill=tk.X, pady=2)
        ttk.Label(row2, text="断网自动重连:", width=15).pack(side=tk.LEFT, padx=5)
        self.auto_reconnect_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(row2, variable=self.auto_reconnect_var).pack(side=tk.LEFT, padx=5)
        ttk.Label(row2, text="失败尝试次数:", width=15).pack(side=tk.LEFT, padx=5)
        self.max_failures_var = tk.StringVar(value="1")
        ttk.Entry(row2, textvariable=self.max_failures_var, width=3).pack(side=tk.LEFT, padx=5)

        row3 = ttk.Frame(settings)
        row3.pack(fill=tk.X, pady=2)
        ttk.Label(row3, text="网关地址:", width=15).pack(side=tk.LEFT, padx=5)
        self.gateway_var = tk.StringVar()
        ttk.Entry(row3, textvariable=self.gateway_var, width=50).pack(
            side=tk.LEFT, padx=5, fill=tk.X, expand=True)

        row4 = ttk.Frame(settings)
        row4.pack(fill=tk.X, pady=2)
        ttk.Label(row4, text="用户名:", width=15).pack(side=tk.LEFT, padx=5)
        self.username_var = tk.StringVar()
        ttk.Entry(row4, textvariable=self.username_var, width=20).pack(side=tk.LEFT, padx=5)
        ttk.Label(row4, text="密码:").pack(side=tk.LEFT, padx=5)
        self.password_var = tk.StringVar()
        ttk.Entry(row4, textvariable=self.password_var, width=20, show="*").pack(
            side=tk.LEFT, padx=5)

        # --- 状态区 ---
        status = ttk.LabelFrame(main, text="状态", padding="5")
        status.pack(fill=tk.X, pady=5)

        def _status_row(parent, label_text, var, width=15):
            f = ttk.Frame(parent)
            f.pack(fill=tk.X, pady=2)
            ttk.Label(f, text=label_text, width=width).pack(side=tk.LEFT, padx=5)
            lbl = ttk.Label(f, textvariable=var)
            lbl.pack(side=tk.LEFT, padx=5)
            return lbl

        self.net_status_var = tk.StringVar(value="未知")
        self.net_status_label = _status_row(status, "网络状态:", self.net_status_var)

        self.last_check_var = tk.StringVar(value="无")
        _status_row(status, "上次检测时间:", self.last_check_var)

        self.monitor_status_var = tk.StringVar(value="未启动")
        self.monitor_status_label = _status_row(status, "监测状态:", self.monitor_status_var)

        self.reconnect_count_var = tk.StringVar(value="0")
        _status_row(status, "重连次数:", self.reconnect_count_var)

        # --- 按钮区 ---
        btns = ttk.Frame(main)
        btns.pack(fill=tk.X, pady=5)

        self.start_button = ttk.Button(btns, text="开始监测", command=self.start_monitoring)
        self.start_button.pack(side=tk.LEFT, padx=5)
        self.stop_button = ttk.Button(btns, text="停止监测",
                                       command=self.stop_monitoring, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5)
        ttk.Button(btns, text="立即检测", command=self.check_now).pack(side=tk.LEFT, padx=5)
        ttk.Button(btns, text="立即登录", command=self.login_now).pack(side=tk.LEFT, padx=5)

        # --- 日志区 ---
        log_frame = ttk.LabelFrame(main, text="日志", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=10)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # 状态栏
        self.status_bar = ttk.Label(main, text="就绪", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM, pady=2)

    def _apply_config(self, cfg):
        self.interval_var.set(str(cfg.get("interval", 10)))
        self.auto_reconnect_var.set(cfg.get("auto_reconnect", True))
        self.max_failures_var.set(str(cfg.get("max_failures", 1)))
        self.gateway_var.set(cfg.get("gateway", ""))
        self.username_var.set(cfg.get("username", ""))
        self.password_var.set(cfg.get("password", ""))

    def _collect_config(self):
        try:
            interval = max(1, int(self.interval_var.get()))
        except ValueError:
            interval = 10
        try:
            max_failures = max(1, int(self.max_failures_var.get()))
        except ValueError:
            max_failures = 1

        return {
            "interval": interval,
            "auto_reconnect": self.auto_reconnect_var.get(),
            "max_failures": max_failures,
            "gateway": self.gateway_var.get(),
            "username": self.username_var.get(),
            "password": self.password_var.get(),
        }

    # ---------- 线程安全的 UI 更新 ----------

    def _ui_log(self, message):
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)

    def log(self, message):
        if threading.current_thread() is threading.main_thread():
            self._ui_log(message)
        else:
            self.root.after(0, self._ui_log, message)

    def _ui_update_network_status(self, is_connected):
        if is_connected:
            self.net_status_var.set("已连接")
            self.net_status_label.configure(style="Green.TLabel")
            self.consecutive_failures = 0
        else:
            self.net_status_var.set("已断开")
            self.net_status_label.configure(style="Red.TLabel")
            self.consecutive_failures += 1
        self.last_check_var.set(time.strftime("%Y-%m-%d %H:%M:%S"))

    def update_network_status(self, is_connected):
        if threading.current_thread() is threading.main_thread():
            self._ui_update_network_status(is_connected)
        else:
            self.root.after(0, self._ui_update_network_status, is_connected)

    def _ui_set_status_bar(self, text):
        self.status_bar.config(text=text)

    def set_status_bar(self, text):
        if threading.current_thread() is threading.main_thread():
            self._ui_set_status_bar(text)
        else:
            self.root.after(0, self._ui_set_status_bar, text)

    def _ui_set_reconnect_count(self, count):
        self.reconnect_count_var.set(str(count))

    def _ui_set_reconnect_in_progress(self, val):
        self.reconnect_in_progress = val

    # ---------- 监测逻辑 ----------

    def monitor_network(self):
        self.log("开始网络监测...")

        while self.monitoring:
            try:
                cfg = self._collect_config()
                interval = cfg["interval"]
                max_failures = cfg["max_failures"]

                self.set_status_bar("正在检测网络...")
                is_connected = check_network_connection()
                self.update_network_status(is_connected)

                if is_connected:
                    self.log("网络连接正常")
                    self.set_status_bar("网络连接正常")
                else:
                    self.log("网络连接断开")
                    self.set_status_bar("网络连接断开")

                    if (cfg["auto_reconnect"]
                            and self.consecutive_failures >= max_failures
                            and not self.reconnect_in_progress):
                        self.log(f"已连续 {self.consecutive_failures} 次检测到网络断开，开始自动重连...")
                        self.set_status_bar("正在自动重连...")
                        self.root.after(0, self._ui_set_reconnect_in_progress, True)

                        t = threading.Thread(
                            target=self._auto_reconnect_thread,
                            args=(cfg["gateway"], cfg["username"], cfg["password"]),
                            daemon=True,
                        )
                        t.start()

                for _ in range(interval):
                    if not self.monitoring:
                        break
                    time.sleep(1)

            except Exception as e:
                self.log(f"监测过程中发生错误: {e}")
                time.sleep(5)

        self.log("停止网络监测")

    def _auto_reconnect_thread(self, gateway, username, password):
        try:
            self.reconnect_count += 1
            count = self.reconnect_count
            self.root.after(0, self._ui_set_reconnect_count, count)

            self.log(f"尝试自动重连 (第 {count} 次)")
            self.log(f"正在登录网关: {gateway}")

            login_success = login_gateway(url=gateway, username=username, password=password)

            if login_success:
                self.log("网关登录成功! 网络应该很快恢复")
                self.set_status_bar("网关登录成功")
                time.sleep(5)

                is_connected = check_network_connection()
                self.update_network_status(is_connected)

                if is_connected:
                    self.log("网络已成功恢复连接")
                else:
                    self.log("登录成功但网络仍未恢复，可能需要等待更长时间")
            else:
                self.log("自动重连失败，稍后将再次尝试")
                self.set_status_bar("自动重连失败")
        except Exception as e:
            self.log(f"自动重连过程中发生错误: {e}")
        finally:
            self.root.after(0, self._ui_set_reconnect_in_progress, False)

    def _login_gateway_thread(self, gateway, username, password):
        try:
            self.log(f"尝试登录网关: {gateway}")
            login_success = login_gateway(url=gateway, username=username, password=password)

            if login_success:
                self.log("网关登录成功!")
                self.set_status_bar("网关登录成功")
                time.sleep(5)
                self.check_network_once()
            else:
                self.log("网关登录失败，请检查用户名和密码")
                self.set_status_bar("网关登录失败")
        except Exception as e:
            self.log(f"登录过程中发生错误: {e}")
            self.set_status_bar("登录过程中发生错误")

    def check_network_once(self):
        try:
            is_connected = check_network_connection()
            self.update_network_status(is_connected)

            if is_connected:
                self.log("网络连接正常")
                self.set_status_bar("网络连接正常")
            else:
                self.log("网络连接断开")
                self.set_status_bar("网络连接断开")

            return is_connected
        except Exception as e:
            self.log(f"网络检测出错: {e}")
            self.set_status_bar("网络检测出错")
            return False

    # ---------- 按钮回调 ----------

    def start_monitoring(self):
        if self.monitoring:
            return

        # 保存当前配置到文件
        _save_config(self._collect_config())

        self.monitoring = True
        self.monitor_status_var.set("监测中")
        self.monitor_status_label.configure(style="Green.TLabel")
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)

        self.monitor_thread = threading.Thread(target=self.monitor_network, daemon=True)
        self.monitor_thread.start()

        self.log("启动网络监测")
        self.set_status_bar("已启动网络监测")

    def stop_monitoring(self):
        if not self.monitoring:
            return

        self.monitoring = False
        self.monitor_status_var.set("已停止")
        self.monitor_status_label.configure(style="Red.TLabel")
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)

        # 保存配置
        _save_config(self._collect_config())

        self.log("停止网络监测")
        self.set_status_bar("已停止网络监测")

    def check_now(self):
        self.set_status_bar("正在检测网络...")
        self.log("手动执行网络检测...")
        self.check_network_once()

    def login_now(self):
        cfg = self._collect_config()
        if not cfg["gateway"] or not cfg["username"] or not cfg["password"]:
            messagebox.showwarning("提示", "请先填写网关地址、用户名和密码")
            return

        _save_config(cfg)
        self.set_status_bar("正在登录网关...")
        self.log("手动执行网关登录...")

        threading.Thread(
            target=self._login_gateway_thread,
            args=(cfg["gateway"], cfg["username"], cfg["password"]),
            daemon=True,
        ).start()

    def on_closing(self):
        if self.monitoring:
            if messagebox.askokcancel("退出", "监测正在进行中，确定要退出吗？"):
                self.stop_monitoring()
                self.root.destroy()
        else:
            _save_config(self._collect_config())
            self.root.destroy()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    root = tk.Tk()
    app = NetworkMonitorApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()
