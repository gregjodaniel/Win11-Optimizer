# -*- coding: utf-8 -*-
"""
Win11优化工具 v1.1.0
Copyright (c) 2026 glq. All rights reserved.

功能特点：
    - 一键优化：针对 Windows 11 的性能、隐私、界面、存储与垃圾清理提供最佳实践
    - 一键还原：支持将本工具修改过的设置恢复为系统默认/接近出厂状态
    - 安全纯净：仅修改微软标准策略与配置，不破坏系统核心组件
    - 现代界面：高分屏 DPI 自适应、原生打勾样式、自适应窗口尺寸、
      分色执行日志、多线程防假死、底部状态栏、关于弹窗
    - 丝滑启动：注入独立 AppUserModelID，采用「隐藏->加载->渲染->亮相」无撕裂启动架构
"""

import ctypes
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

APP_NAME = "Win11优化工具"
APP_VERSION = "v1.1.0"
APP_AUTHOR = "glq"
APP_COPYRIGHT = f"Copyright © 2026 {APP_AUTHOR}. All rights reserved."
APP_DESC = "轻量 · 纯净 · 专为工程设计与日常使用调优的 Windows 11 优化清理工具"

# 1. 注入独立 Windows AppUserModelID（任务栏独立图标与分组，防羽毛图标跳变）
try:
    APP_ID = f"glq.tools.win11optimizer.{APP_VERSION}"
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
except Exception:
    pass

# 2. DPI 感知适配（高分屏抗模糊）
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def get_app_icon(icon_name="app.ico"):
    """通用图标路径定位函数（兼容 PyInstaller 打包与源码运行）"""
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, icon_name)


def ensure_default_icon(ico_path):
    """如果没有 ICO 图标文件，自动就地绘制并生成标准 Windows 11 风格多分辨率图标"""
    if os.path.exists(ico_path):
        return
    try:
        from PIL import Image, ImageDraw, ImageFilter
        size = 256
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        
        # 渐变背景
        margin = 16
        r = 48
        gradient = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw_grad = ImageDraw.Draw(gradient)
        for y in range(size):
            ratio = y / size
            r_c = int(15 + (37 - 15) * ratio)
            g_c = int(23 + (99 - 23) * ratio)
            b_c = int(42 + (235 - 42) * ratio)
            draw_grad.line([(0, y), (size, y)], fill=(r_c, g_c, b_c, 255))
            
        mask = Image.new("L", (size, size), 0)
        draw_mask = ImageDraw.Draw(mask)
        draw_mask.rounded_rectangle([margin, margin, size - margin, size - margin], radius=r, fill=255)
        img.paste(gradient, (0, 0), mask)
        
        # 齿轮与闪电核心
        draw = ImageDraw.Draw(img)
        cx, cy = size // 2, size // 2
        draw.ellipse([cx - 40, cy - 40, cx + 40, cy + 40], fill=(37, 99, 235, 255))
        lightning_pts = [
            (cx + 4, cy - 25), (cx - 15, cy + 2), (cx - 1, cy + 2),
            (cx - 6, cy + 25), (cx + 15, cy - 2), (cx + 1, cy - 2),
        ]
        draw.polygon(lightning_pts, fill=(255, 255, 255, 255))
        
        sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
        img.save(ico_path, format="ICO", sizes=sizes)
    except Exception:
        pass


COLOR_BG = "#f1f5f9"
COLOR_SIDEBAR = "#0f172a"
COLOR_ACCENT = "#2563eb"
COLOR_ACCENT_HOVER = "#1d4ed8"
COLOR_TEXT = "#0f172a"
COLOR_MUTED = "#64748b"
COLOR_CARD = "#ffffff"
COLOR_WARN_TEXT = "#b91c1c"
COLOR_STATUSBAR = "#e2e8f0"


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False


def run_as_admin():
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, " ".join(sys.argv), None, 1
    )
    sys.exit(0)


def run_cmd(cmd_list, log, timeout=30):
    """执行命令。timeout=None 表示不限制等待时间"""
    try:
        subprocess.run(
            cmd_list, shell=isinstance(cmd_list, str),
            capture_output=True, text=True, timeout=timeout
        )
        return True
    except subprocess.TimeoutExpired:
        log(f"  [超时] 命令执行时间超过预期，可能仍在后台继续运行: {cmd_list[0]}", "warn")
        return False
    except Exception as e:
        log(f"  [错误] {e}", "error")
        return False


SERVICES_TO_DISABLE = [
    "DiagTrack", "dmwappushservice", "RetailDemo",
    "diagnosticshub.standardcollector.service", "WerSvc", "PcaSvc",
    "DPS", "WdiServiceHost", "WdiSystemHost",
    "XblAuthManager", "XblGameSave", "XboxNetApiSvc", "XboxGipSvc", "MapsBroker",
]

SERVICES_DEFAULT_START = {
    "DiagTrack": "auto", "dmwappushservice": "demand", "RetailDemo": "demand",
    "diagnosticshub.standardcollector.service": "demand", "WerSvc": "demand",
    "PcaSvc": "auto", "DPS": "auto", "WdiServiceHost": "demand",
    "WdiSystemHost": "demand", "XblAuthManager": "demand", "XblGameSave": "demand",
    "XboxNetApiSvc": "demand", "XboxGipSvc": "demand", "MapsBroker": "auto",
}

TASKS_LIST = [
    r"\Microsoft\Windows\Application Experience\Microsoft Compatibility Appraiser",
    r"\Microsoft\Windows\Application Experience\ProgramDataUpdater",
    r"\Microsoft\Windows\Customer Experience Improvement Program\Consolidator",
    r"\Microsoft\Windows\Customer Experience Improvement Program\UsbCeip",
    r"\Microsoft\Windows\DiskDiagnostic\Microsoft-Windows-DiskDiagnosticDataCollector",
    r"\Microsoft\Windows\Windows Error Reporting\QueueReporting",
    r"\Microsoft\Windows\Feedback\Siuf\DmClient",
    r"\Microsoft\Windows\Feedback\Siuf\DmClientOnScenarioDownload",
]

CATEGORIES = {
    "性能与后台": [
        ("perf", "开启卓越性能电源模式（仅专业版/工作站版）", True),
        ("faststartup", "关闭快速启动（解决外设/工程USB锁识别不稳定）", True),
        ("visual", "视觉效果调至最佳性能（保留字体平滑与缩略图，含窗口动画关闭）", True),
        ("edgebg", "禁止 Edge 浏览器后台常驻与预读加速", True),
        ("noautoreboot", "禁止 Windows 更新后自动强制重启电脑", True),
        ("bgapps", "全局禁用后台 UWP 应用", True),
        ("startupapps", "打开开机启动项管理器（需手动逐一禁用第三方软件）", False),
    ],
    "隐私与遥测": [
        ("telemetry", "禁用遥测与诊断服务", True),
        ("tasks", "禁用遥测与诊断类计划任务", True),
        ("telemetrypolicy", "关闭诊断数据收集总开关", True),
        ("ads", "关闭搜索历史/锁屏推荐/广告ID", True),
        ("delivery", "关闭传递优化（禁止后台占用上传带宽）", True),
        ("location", "关闭定位服务", True),
        ("tailored", "关闭个性化数据收集（设备使用情况/量身定制体验）", True),
        ("feedbackfreq", "诊断反馈频率改为「从不」", True),
    ],
    "界面与体验": [
        ("classicmenu", "恢复 Win10 经典右键菜单（免点'显示更多选项'）", True),
        ("widgets", "关闭任务栏小组件与天气资讯流", True),
        ("launchthispc", "资源管理器默认打开「此电脑」（而非主页）", True),
        ("desktopcomputericon", "在桌面恢复显示「此电脑」图标", True),
        ("showext", "始终显示已知文件扩展名（防钓鱼/辨识格式）", True),
        ("compactview", "文件资源管理器启用紧凑视图", True),
        ("searchicon", "任务栏搜索框改为仅图标模式", True),
        ("searchhighlight", "关闭搜索栏热点新闻与广告要点", True),
        ("starttrackdocs", "关闭开始菜单最近打开记录推荐", True),
        ("taskbarleft", "任务栏图标靠左对齐", True),
        ("copilot", "关闭任务栏 Copilot 按钮", True),
        ("notifications", "禁用系统通知（谨慎：会关闭所有弹窗提醒）", False),
    ],
    "存储与磁盘": [
        ("diskoptimize", "确保磁盘自动优化任务已启用（每周，系统自动区分SSD/HDD）", True),
        ("storage", "启用系统存储感知功能", True),
        ("savelocation", "打开存储位置设置（需手动确认将新内容改存至D盘）", False),
        ("compactinstaller", "NTFS压缩 Windows Installer 目录（官方无损方案，释放30%-50%空间，耗时较长）", False),
    ],
    "清理与维护": [
        ("temp", "清理临时文件与系统运行缓存", True),
        ("recyclebin", "清空回收站", True),
    ],
}


class OptimizerApp:
    def __init__(self, root):
        self.root = root
        
        # 核心 1：创建瞬间立刻隐藏（杜绝初始化未样式化时的白屏撕裂）
        self.root.withdraw()

        # 核心 2：绑定图标（带缺省自动生成保护）
        ico_file = get_app_icon("app.ico")
        if not os.path.exists(ico_file):
            ensure_default_icon(ico_file)

        if os.path.exists(ico_file):
            try:
                self.root.iconbitmap(default=ico_file)
            except Exception:
                pass

        # 核心 3：强制刷新底层 Windows 消息泵
        self.root.update_idletasks()

        # ---------------- 基础 UI 框架构建 ----------------
        self.vars = {}
        self.root.title(f"{APP_NAME} {APP_VERSION}")
        self.root.configure(bg=COLOR_BG)
        self.root.resizable(True, True)

        self._setup_style()
        self._build_header()
        self._build_body()
        self._build_footer()
        self._build_statusbar()

        self.root.update_idletasks()
        self._fit_window_to_content()

        # 核心 4：所有布局渲染完毕后平滑亮相！
        self.root.deiconify()

    def _fit_window_to_content(self):
        req_w = self.root.winfo_reqwidth() + 20
        req_h = self.root.winfo_reqheight() + 20
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()

        win_w = min(max(req_w, 840), int(screen_w * 0.9))
        win_h = min(max(req_h, 760), int(screen_h * 0.9))

        pos_x = (screen_w - win_w) // 2
        pos_y = (screen_h - win_h) // 2
        self.root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.root.minsize(min(840, win_w), min(720, win_h))

    def _setup_style(self):
        style = ttk.Style()
        for theme_name in ("vista", "xpnative", "clam"):
            try:
                style.theme_use(theme_name)
                break
            except Exception:
                continue

        style.configure("TFrame", background=COLOR_BG)
        style.configure("Card.TFrame", background=COLOR_CARD)
        style.configure("TNotebook", background=COLOR_BG, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(16, 8), font=("Microsoft YaHei UI", 10))
        style.map("TNotebook.Tab",
                  background=[("selected", COLOR_CARD), ("!selected", "#e2e8f0")],
                  foreground=[("selected", COLOR_ACCENT), ("!selected", COLOR_MUTED)])
        style.configure("TCheckbutton", background=COLOR_CARD,
                         font=("Microsoft YaHei UI", 10), foreground=COLOR_TEXT)
        style.configure("Horizontal.TProgressbar", troughcolor="#e2e8f0",
                         background=COLOR_ACCENT, thickness=8)

    def _build_header(self):
        header = tk.Frame(self.root, bg=COLOR_SIDEBAR, height=72)
        header.pack(fill="x", side="top")

        title_box = tk.Frame(header, bg=COLOR_SIDEBAR)
        title_box.pack(side="left", padx=24, pady=18)

        tk.Label(title_box, text=f"⚙ {APP_NAME}",
                 font=("Microsoft YaHei UI", 16, "bold"), bg=COLOR_SIDEBAR, fg="#ffffff").pack(anchor="w")

        right_box = tk.Frame(header, bg=COLOR_SIDEBAR)
        right_box.pack(side="right", padx=20)

        admin_text = "🛡 管理员模式" if is_admin() else "⚠ 未以管理员运行"
        admin_color = "#4ade80" if is_admin() else "#facc15"
        tk.Label(right_box, text=admin_text, font=("Microsoft YaHei UI", 9, "bold"),
                 bg=COLOR_SIDEBAR, fg=admin_color).pack(side="left", padx=(0, 14))

        about_btn = tk.Button(right_box, text="？", command=self.show_about,
                               bg=COLOR_SIDEBAR, fg="#94a3b8", activebackground="#1e293b",
                               activeforeground="#ffffff", font=("Microsoft YaHei UI", 11, "bold"),
                               relief="flat", bd=0, width=2, cursor="hand2",
                               highlightthickness=1, highlightbackground="#334155")
        about_btn.pack(side="left")

    def show_about(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("关于")
        dlg.configure(bg=COLOR_CARD)
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        pad = tk.Frame(dlg, bg=COLOR_CARD)
        pad.pack(padx=28, pady=24)

        tk.Label(pad, text=f"⚙ {APP_NAME}", font=("Microsoft YaHei UI", 15, "bold"),
                 bg=COLOR_CARD, fg=COLOR_TEXT).pack(anchor="w")
        tk.Label(pad, text=APP_VERSION, font=("Microsoft YaHei UI", 10),
                 bg=COLOR_CARD, fg=COLOR_ACCENT).pack(anchor="w", pady=(2, 10))

        tk.Label(pad, text=APP_DESC, font=("Microsoft YaHei UI", 9), wraplength=340,
                 justify="left", bg=COLOR_CARD, fg=COLOR_TEXT).pack(anchor="w", pady=(0, 10))

        tips = (
            "使用提示：\n"
            "• 建议首次使用前在系统中手动创建还原点\n"
            "• 本工具需要管理员权限才能修改系统设置\n"
            "• 「一键恢复系统默认」可撤销本工具做过的大部分改动\n"
            "• 清理/压缩类操作耗时较长时请勿强制关闭程序"
        )
        tk.Label(pad, text=tips, font=("Microsoft YaHei UI", 9), wraplength=340,
                 justify="left", bg=COLOR_CARD, fg=COLOR_MUTED).pack(anchor="w", pady=(0, 14))

        tk.Label(pad, text=APP_COPYRIGHT, font=("Microsoft YaHei UI", 8),
                 bg=COLOR_CARD, fg=COLOR_MUTED).pack(anchor="w")

        tk.Button(pad, text="关闭", command=dlg.destroy,
                   bg=COLOR_ACCENT, fg="#ffffff", activebackground=COLOR_ACCENT_HOVER,
                   activeforeground="#ffffff", font=("Microsoft YaHei UI", 9, "bold"),
                   relief="flat", bd=0, padx=20, pady=6, cursor="hand2").pack(anchor="e", pady=(16, 0))

        dlg.update_idletasks()
        w, h = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
        x = self.root.winfo_x() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - h) // 2
        dlg.geometry(f"{w}x{h}+{x}+{y}")

    def _make_btn(self, parent, text, command, bg, fg="#ffffff", bold=False):
        font_weight = "bold" if bold else "normal"
        btn = tk.Button(parent, text=text, command=command,
                         bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
                         font=("Microsoft YaHei UI", 10 if bold else 9, font_weight),
                         relief="flat", bd=0, padx=14, pady=7, cursor="hand2")
        return btn

    def _build_body(self):
        container = ttk.Frame(self.root)
        container.pack(fill="both", expand=True, padx=16, pady=10)

        notebook = ttk.Notebook(container)
        notebook.pack(fill="both", expand=True)

        for cat_name, items in CATEGORIES.items():
            page = tk.Frame(notebook, bg=COLOR_CARD)
            notebook.add(page, text=f"  {cat_name}  ")
            inner = tk.Frame(page, bg=COLOR_CARD)
            inner.pack(fill="both", expand=True, padx=24, pady=14)

            for key, label, default in items:
                var = tk.BooleanVar(value=default)
                self.vars[key] = var
                cb = ttk.Checkbutton(inner, text=label, variable=var)
                cb.pack(anchor="w", pady=6)

        btn_row = tk.Frame(container, bg=COLOR_BG)
        btn_row.pack(fill="x", pady=(10, 0))

        self._make_btn(btn_row, "✓ 全选", lambda: self.set_all(True), "#e2e8f0", fg=COLOR_TEXT).pack(side="left", padx=3)
        self._make_btn(btn_row, "✗ 全不选", lambda: self.set_all(False), "#e2e8f0", fg=COLOR_TEXT).pack(side="left", padx=3)
        self._make_btn(btn_row, "🔄 重启资源管理器", self.restart_explorer, "#e2e8f0", fg=COLOR_TEXT).pack(side="left", padx=3)
        self.restore_btn = self._make_btn(btn_row, "↩ 一键恢复系统默认", self.on_restore_default, "#fee2e2", fg=COLOR_WARN_TEXT)
        self.restore_btn.pack(side="left", padx=8)

        self.run_btn = self._make_btn(btn_row, "▶ 开始执行优化", self.on_run, COLOR_ACCENT, bold=True)
        self.run_btn.pack(side="right", padx=3)

        self.progress = ttk.Progressbar(container, style="Horizontal.TProgressbar", mode="determinate")
        self.progress.pack(fill="x", pady=(10, 0))

    def _build_footer(self):
        log_frame = ttk.Frame(self.root)
        log_frame.pack(fill="both", expand=False, padx=16, pady=(0, 6))

        tk.Label(log_frame, text="执行日志", font=("Microsoft YaHei UI", 9, "bold"),
                 bg=COLOR_BG, fg=COLOR_MUTED).pack(anchor="w")

        self.log_box = scrolledtext.ScrolledText(
            log_frame, height=8, font=("Consolas", 9),
            bg="#0f172a", fg="#f8fafc", insertbackground="#f8fafc",
            relief="flat", padx=8, pady=8
        )
        self.log_box.pack(fill="both", expand=True, pady=(4, 0))
        self.log_box.tag_config("success", foreground="#4ade80")
        self.log_box.tag_config("warn", foreground="#facc15")
        self.log_box.tag_config("error", foreground="#f87171")
        self.log_box.tag_config("info", foreground="#60a5fa")
        self.log(f">> 欢迎使用 {APP_NAME} {APP_VERSION}，选择优化项后点击「开始执行优化」...", "info")

    def _build_statusbar(self):
        statusbar = tk.Frame(self.root, bg=COLOR_STATUSBAR, height=24)
        statusbar.pack(fill="x", side="bottom")

        status_text = f"{APP_VERSION} · {APP_COPYRIGHT}"
        tk.Label(statusbar, text=status_text, font=("Microsoft YaHei UI", 8),
                 bg=COLOR_STATUSBAR, fg=COLOR_MUTED).pack(side="right", padx=12, pady=3)

    def set_all(self, value):
        for var in self.vars.values():
            var.set(value)

    def log(self, text, tag="info"):
        def _do():
            self.log_box.config(state="normal")
            self.log_box.insert("end", text + "\n", tag)
            self.log_box.see("end")
            self.log_box.config(state="disabled")
        self.root.after(0, _do)

    def set_progress(self, value):
        self.root.after(0, lambda: self.progress.configure(value=value))

    def set_buttons_state(self, state):
        self.root.after(0, lambda: (self.run_btn.config(state=state),
                                     self.restore_btn.config(state=state)))

    def ask_and_maybe_restart_explorer(self, title, message):
        def _do():
            if messagebox.askyesno(title, message):
                self.restart_explorer()
        self.root.after(0, _do)

    def restart_explorer(self):
        self.log(">> 正在重启资源管理器以刷新界面...", "info")
        subprocess.run("taskkill /f /im explorer.exe & start explorer.exe", shell=True)
        self.log("  资源管理器已成功重启。", "success")

    def on_run(self):
        if not is_admin():
            if messagebox.askyesno("需要管理员权限", "是否以管理员身份重新启动程序？"):
                run_as_admin()
            return
        self.set_buttons_state("disabled")
        threading.Thread(target=self._run_optimize_worker, daemon=True).start()

    def _run_optimize_worker(self):
        v = self.vars
        selected = [k for k, var in v.items() if var.get()]
        total = max(len(selected), 1)
        done = 0

        def step():
            nonlocal done
            done += 1
            self.set_progress(int(done / total * 100))

        if v.get("perf") and v["perf"].get():
            self.log("==== 开启卓越性能电源模式 ====", "info")
            run_cmd(["powercfg", "-duplicatescheme", "e9a42b02-d5df-448d-aa00-03f14749eb61"], self.log)
            out = subprocess.run(["powercfg", "/l"], capture_output=True, text=True).stdout
            guid = None
            for line in out.splitlines():
                if "Ultimate" in line or "卓越" in line:
                    for p in line.split():
                        if len(p) == 36 and p.count("-") == 4:
                            guid = p
                            break
            if guid:
                run_cmd(["powercfg", "-setactive", guid], self.log)
                self.log("  卓越性能模式已启用并激活。", "success")
            else:
                self.log("  [跳过] 当前系统版本不支持卓越电源模式。", "warn")
            step()

        if v.get("faststartup") and v["faststartup"].get():
            self.log("==== 关闭快速启动 ====", "info")
            run_cmd(["reg", "add", r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Power",
                     "/v", "HiberbootEnabled", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  快速启动已关闭（需重启生效）。", "success")
            step()

        if v.get("visual") and v["visual"].get():
            self.log("==== 视觉效果优化（含窗口动画关闭） ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
                     "/v", "VisualFXSetting", "/t", "REG_DWORD", "/d", "2", "/f"], self.log)
            run_cmd(["reg", "add", r"HKCU\Control Panel\Desktop", "/v", "FontSmoothing", "/t", "REG_SZ", "/d", "2", "/f"], self.log)
            run_cmd(["reg", "add", r"HKCU\Control Panel\Desktop", "/v", "FontSmoothingType", "/t", "REG_DWORD", "/d", "2", "/f"], self.log)
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "/v", "IconsOnly", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            run_cmd(["reg", "add", r"HKCU\Control Panel\Desktop\WindowMetrics", "/v", "MinAnimate", "/t", "REG_SZ", "/d", "0", "/f"], self.log)
            self.log("  视觉效果已调至最佳（保留字体平滑与缩略图，窗口动画已关闭）。", "success")
            step()

        if v.get("edgebg") and v["edgebg"].get():
            self.log("==== 禁止 Edge 浏览器后台常驻 ====", "info")
            run_cmd(["reg", "add", r"HKLM\SOFTWARE\Policies\Microsoft\Edge", "/v", "StartupBoostEnabled", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            run_cmd(["reg", "add", r"HKLM\SOFTWARE\Policies\Microsoft\Edge", "/v", "BackgroundModeEnabled", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  Edge 后台常驻与预读已关闭。", "success")
            step()

        if v.get("noautoreboot") and v["noautoreboot"].get():
            self.log("==== 禁止 Windows 更新后自动重启 ====", "info")
            run_cmd(["reg", "add", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU",
                     "/v", "NoAutoRebootWithLoggedOnUsers", "/t", "REG_DWORD", "/d", "1", "/f"], self.log)
            self.log("  已禁止系统更新自动强制重启电脑。", "success")
            step()

        if v.get("bgapps") and v["bgapps"].get():
            self.log("==== 禁用后台应用 ====", "info")
            run_cmd(["reg", "add", r"HKCU\SOFTWARE\Policies\Microsoft\Windows\AppPrivacy",
                     "/v", "LetAppsRunInBackground", "/t", "REG_DWORD", "/d", "2", "/f"], self.log)
            self.log("  后台 UWP 应用已全局禁用。", "success")
            step()

        if v.get("startupapps") and v["startupapps"].get():
            self.log("==== 打开开机启动项管理器 ====", "info")
            subprocess.run("start ms-settings:startupapps", shell=True)
            self.log("  已打开启动应用设置页面，请手动逐一禁用不需要的第三方软件。", "success")
            step()

        if v.get("telemetry") and v["telemetry"].get():
            self.log("==== 禁用遥测与非必要服务 ====", "info")
            for svc in SERVICES_TO_DISABLE:
                subprocess.run(["net", "stop", svc], capture_output=True)
                subprocess.run(["sc", "config", svc, "start=", "disabled"], capture_output=True)
            self.log(f"  已禁用 {len(SERVICES_TO_DISABLE)} 个遥测与诊断服务。", "success")
            step()

        if v.get("tasks") and v["tasks"].get():
            self.log("==== 禁用诊断计划任务 ====", "info")
            for task in TASKS_LIST:
                subprocess.run(["schtasks", "/Change", "/TN", task, "/Disable"], capture_output=True)
            self.log(f"  已禁用 {len(TASKS_LIST)} 个诊断计划任务。", "success")
            step()

        if v.get("ads") and v["ads"].get():
            self.log("==== 关闭搜索历史与广告ID ====", "info")
            reg_cmds = [
                (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\SearchSettings", "IsDeviceSearchHistoryEnabled", "0"),
                (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\SearchSettings", "IsAADCloudSearchEnabled", "0"),
                (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\SearchSettings", "IsMSACloudSearchEnabled", "0"),
                (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager", "RotatingLockScreenEnabled", "0"),
                (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager", "SubscribedContent-338387Enabled", "0"),
                (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled", "0"),
            ]
            for path, name, val in reg_cmds:
                run_cmd(["reg", "add", path, "/v", name, "/t", "REG_DWORD", "/d", val, "/f"], self.log)
            self.log("  已关闭广告ID与搜索同步（同时精简了锁屏推荐花絮）。", "success")
            step()

        if v.get("delivery") and v["delivery"].get():
            self.log("==== 关闭传递优化 ====", "info")
            run_cmd(["reg", "add", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization",
                     "/v", "DODownloadMode", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  传递优化已关闭（禁止后台占用上传带宽）。", "success")
            step()

        if v.get("location") and v["location"].get():
            self.log("==== 关闭定位服务 ====", "info")
            run_cmd(["reg", "add", r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
                     "/v", "Value", "/t", "REG_SZ", "/d", "Deny", "/f"], self.log)
            run_cmd(["reg", "add", r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
                     "/v", "Value", "/t", "REG_SZ", "/d", "Deny", "/f"], self.log)
            run_cmd(["reg", "add", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors",
                     "/v", "DisableLocation", "/t", "REG_DWORD", "/d", "1", "/f"], self.log)
            self.log("  定位服务已关闭。", "success")
            step()

        if v.get("tailored") and v["tailored"].get():
            self.log("==== 关闭个性化数据收集 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Privacy",
                     "/v", "TailoredExperiencesWithDiagnosticDataEnabled", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  设备使用情况/量身定制体验已关闭。", "success")
            step()

        if v.get("feedbackfreq") and v["feedbackfreq"].get():
            self.log("==== 诊断反馈频率改为「从不」 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Siuf\Rules",
                     "/v", "NumberOfSIUFInPeriod", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  反馈提示频率已设为从不。", "success")
            step()

        if v.get("classicmenu") and v["classicmenu"].get():
            self.log("==== 恢复 Win10 经典右键菜单 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32", "/f", "/ve"], self.log)
            self.log("  经典右键菜单已启用。", "success")
            step()

        if v.get("widgets") and v["widgets"].get():
            self.log("==== 关闭任务栏小组件 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                     "/v", "TaskbarDa", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  任务栏小组件与天气已隐藏。", "success")
            step()

        if v.get("launchthispc") and v["launchthispc"].get():
            self.log("==== 默认打开「此电脑」 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                     "/v", "LaunchTo", "/t", "REG_DWORD", "/d", "1", "/f"], self.log)
            self.log("  资源管理器默认路径已设为此电脑。", "success")
            step()

        if v.get("desktopcomputericon") and v["desktopcomputericon"].get():
            self.log("==== 恢复桌面「此电脑」图标 ====", "info")
            run_cmd(["reg", "add",
                     r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\NewStartPanel",
                     "/v", "{20D04FE0-3AEA-1069-A2D8-08002B30309D}", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  「此电脑」图标已在桌面显示。", "success")
            step()

        if v.get("showext") and v["showext"].get():
            self.log("==== 始终显示文件扩展名 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                     "/v", "HideFileExt", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  文件扩展名已设为始终显示。", "success")
            step()

        if v.get("compactview") and v["compactview"].get():
            self.log("==== 开启文件管理器紧凑视图 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                     "/v", "UseCompactMode", "/t", "REG_DWORD", "/d", "1", "/f"], self.log)
            self.log("  紧凑视图已启用。", "success")
            step()

        if v.get("searchicon") and v["searchicon"].get():
            self.log("==== 任务栏搜索框改为仅图标 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Search",
                     "/v", "SearchboxTaskbarMode", "/t", "REG_DWORD", "/d", "1", "/f"], self.log)
            self.log("  搜索栏已收起为图标。", "success")
            step()

        if v.get("searchhighlight") and v["searchhighlight"].get():
            self.log("==== 关闭搜索栏新闻要点 ====", "info")
            run_cmd(["reg", "add", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Search",
                     "/v", "EnableDynamicContentInWSB", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            run_cmd(["reg", "add", r"HKCU\Software\Policies\Microsoft\Windows\Explorer",
                     "/v", "DisableSearchBoxSuggestions", "/t", "REG_DWORD", "/d", "1", "/f"], self.log)
            self.log("  搜索栏热点新闻已关闭。", "success")
            step()

        if v.get("starttrackdocs") and v["starttrackdocs"].get():
            self.log("==== 关闭开始菜单最近项目 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                     "/v", "Start_TrackDocs", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  开始菜单最近项目推荐已关闭。", "success")
            step()

        if v.get("taskbarleft") and v["taskbarleft"].get():
            self.log("==== 任务栏图标靠左对齐 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                     "/v", "TaskbarAl", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  任务栏已设为靠左对齐。", "success")
            step()

        if v.get("copilot") and v["copilot"].get():
            self.log("==== 关闭任务栏 Copilot ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                     "/v", "ShowCopilotButton", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            run_cmd(["reg", "add", r"HKCU\Software\Policies\Microsoft\Windows\WindowsCopilot",
                     "/v", "TurnOffWindowsCopilot", "/t", "REG_DWORD", "/d", "1", "/f"], self.log)
            self.log("  Copilot 按钮已彻底关闭。", "success")
            step()

        if v.get("telemetrypolicy") and v["telemetrypolicy"].get():
            self.log("==== 禁用诊断数据收集策略 ====", "info")
            run_cmd(["reg", "add", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\DataCollection",
                     "/v", "AllowTelemetry", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  遥测数据收集已降至最低级别。", "success")
            step()

        if v.get("notifications") and v["notifications"].get():
            self.log("==== 禁用系统通知 ====", "info")
            run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\PushNotifications",
                     "/v", "ToastEnabled", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
            self.log("  系统通知已全部禁用。", "warn")
            step()

        if v.get("diskoptimize") and v["diskoptimize"].get():
            self.log("==== 确保磁盘自动优化任务已启用 ====", "info")
            run_cmd(["schtasks", "/Change", "/TN", r"\Microsoft\Windows\Defrag\ScheduledDefrag", "/Enable"], self.log)
            self.log("  磁盘自动优化计划任务已启用（Windows自动区分SSD做TRIM/HDD做碎片整理）。", "success")
            step()

        if v.get("savelocation") and v["savelocation"].get():
            self.log("==== 打开存储位置设置 ====", "info")
            subprocess.run("start ms-settings:savelocations", shell=True)
            self.log("  已打开存储位置设置页面，请手动确认将新内容改存至D盘。", "success")
            step()

        if v.get("compactinstaller") and v["compactinstaller"].get():
            self.log("==== NTFS压缩 Windows Installer 目录 ====", "info")
            self.log("  该操作耗时可能较长（机械盘可达1-2小时，SSD较快），请耐心等待，勿强制关闭程序...", "warn")
            ok = run_cmd(["compact", "/c", "/s:C:\\Windows\\Installer", "/a", "/i", "/q"], self.log, timeout=None)
            if ok:
                self.log("  Windows Installer 目录压缩完成，本操作无损且可通过「一键恢复系统默认」撤销。", "success")
            step()

        if v.get("temp") and v["temp"].get():
            self.log("==== 清理临时文件与缓存 ====", "info")
            paths = [tempfile.gettempdir(), r"C:\Windows\Temp", r"C:\Windows\Prefetch"]
            for p in paths:
                if os.path.isdir(p):
                    for name in os.listdir(p):
                        full = os.path.join(p, name)
                        try:
                            if os.path.isdir(full):
                                shutil.rmtree(full, ignore_errors=True)
                            else:
                                os.remove(full)
                        except Exception:
                            pass
            self.log("  临时文件清理完成。", "success")
            step()

        if v.get("recyclebin") and v["recyclebin"].get():
            self.log("==== 清空回收站 ====", "info")
            run_cmd(["powershell", "-Command", "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"],
                     self.log, timeout=300)
            self.log("  回收站已清空。", "success")
            step()

        self.set_progress(100)
        self.log(f"\n>> 全部选中优化项执行完成！感谢使用 {APP_NAME} {APP_VERSION}。", "success")
        self.log(">> 以下内容未自动化，如有需要请手动操作：", "warn")
        self.log("   - 磁盘分区/压缩卷/新建数据盘（磁盘管理，涉及分区表，误操作有数据风险）", "warn")
        self.log("   - Windows安全中心状态检查与U盘病毒查杀（一次性扫描动作）", "warn")
        self.log("   - 摄像头/麦克风逐应用权限审查（因场景各异，不建议一刀切）", "warn")
        self.log("   - 删除云端诊断数据（仅能通过系统设置UI触发）", "warn")
        self.set_buttons_state("normal")
        self.ask_and_maybe_restart_explorer("完成", "优化已完成！是否立即重启资源管理器以刷新桌面和任务栏？")

    def on_restore_default(self):
        if not is_admin():
            if messagebox.askyesno("需要管理员权限", "还原默认设置需要管理员权限，是否提权重启？"):
                run_as_admin()
            return
        if not messagebox.askyesno("确认还原", "确定要将所有相关设置恢复为 Windows 11 默认状态吗？\n（此操作安全，不会影响个人文件）"):
            return
        self.set_buttons_state("disabled")
        threading.Thread(target=self._run_restore_worker, daemon=True).start()

    def _run_restore_worker(self):
        self.set_progress(5)
        self.log("\n==================== 开始恢复系统默认设置 ====================", "warn")

        self.log(">> 正在恢复为平衡电源模式...", "info")
        run_cmd(["powercfg", "-setactive", "381b4222-f694-41f0-9685-ff5bb260df2e"], self.log)

        self.log(">> 正在恢复快速启动...", "info")
        run_cmd(["reg", "add", r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Power",
                 "/v", "HiberbootEnabled", "/t", "REG_DWORD", "/d", "1", "/f"], self.log)

        self.log(">> 正在恢复视觉效果与窗口动画为系统默认...", "info")
        run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
                 "/v", "VisualFXSetting", "/t", "REG_DWORD", "/d", "0", "/f"], self.log)
        run_cmd(["reg", "add", r"HKCU\Control Panel\Desktop\WindowMetrics", "/v", "MinAnimate", "/t", "REG_SZ", "/d", "1", "/f"], self.log)

        self.log(">> 正在恢复 Edge 浏览器策略...", "info")
        run_cmd(["reg", "delete", r"HKLM\SOFTWARE\Policies\Microsoft\Edge", "/v", "StartupBoostEnabled", "/f"], self.log)
        run_cmd(["reg", "delete", r"HKLM\SOFTWARE\Policies\Microsoft\Edge", "/v", "BackgroundModeEnabled", "/f"], self.log)

        run_cmd(["reg", "delete", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU", "/v", "NoAutoRebootWithLoggedOnUsers", "/f"], self.log)

        self.log(">> 正在恢复后台应用权限...", "info")
        run_cmd(["reg", "delete", r"HKCU\SOFTWARE\Policies\Microsoft\Windows\AppPrivacy", "/v", "LetAppsRunInBackground", "/f"], self.log)

        self.set_progress(20)

        self.log(">> 正在恢复系统服务状态...", "info")
        for svc, start_type in SERVICES_DEFAULT_START.items():
            subprocess.run(["sc", "config", svc, "start=", start_type], capture_output=True)
        self.log("  相关系统服务已恢复默认启动状态。", "success")

        self.log(">> 正在启用诊断计划任务...", "info")
        for task in TASKS_LIST:
            subprocess.run(["schtasks", "/Change", "/TN", task, "/Enable"], capture_output=True)

        self.set_progress(35)

        self.log(">> 正在恢复定位服务/个性化数据收集/反馈频率...", "info")
        run_cmd(["reg", "add", r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
                 "/v", "Value", "/t", "REG_SZ", "/d", "Allow", "/f"], self.log)
        run_cmd(["reg", "add", r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
                 "/v", "Value", "/t", "REG_SZ", "/d", "Allow", "/f"], self.log)
        run_cmd(["reg", "delete", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors", "/v", "DisableLocation", "/f"], self.log)
        run_cmd(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Privacy",
                 "/v", "TailoredExperiencesWithDiagnosticDataEnabled", "/t", "REG_DWORD", "/d", "1", "/f"], self.log)
        run_cmd(["reg", "delete", r"HKCU\Software\Microsoft\Siuf\Rules", "/v", "NumberOfSIUFInPeriod", "/f"], self.log)

        self.set_progress(50)

        self.log(">> 正在恢复 Win11 原版右键菜单...", "info")
        run_cmd(["reg", "delete", r"HKCU\Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}", "/f"], self.log)

        self.log(">> 正在恢复任务栏与资源管理器默认外观...", "info")
        restore_regs = [
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "TaskbarAl", "1"),
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "TaskbarDa", "1"),
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "LaunchTo", "2"),
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "HideFileExt", "1"),
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "UseCompactMode", "0"),
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "ShowCopilotButton", "1"),
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "Start_TrackDocs", "1"),
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Search", "SearchboxTaskbarMode", "2"),
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\PushNotifications", "ToastEnabled", "1"),
            (r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\NewStartPanel",
             "{20D04FE0-3AEA-1069-A2D8-08002B30309D}", "1"),
        ]
        for path, name, val in restore_regs:
            run_cmd(["reg", "add", path, "/v", name, "/t", "REG_DWORD", "/d", val, "/f"], self.log)

        self.set_progress(65)

        self.log(">> 正在恢复搜索历史/锁屏推荐/广告ID设置...", "info")
        ads_restore_regs = [
            (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\SearchSettings", "IsDeviceSearchHistoryEnabled", "1"),
            (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\SearchSettings", "IsAADCloudSearchEnabled", "1"),
            (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\SearchSettings", "IsMSACloudSearchEnabled", "1"),
            (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager", "RotatingLockScreenEnabled", "1"),
            (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager", "SubscribedContent-338387Enabled", "1"),
            (r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled", "1"),
        ]
        for path, name, val in ads_restore_regs:
            run_cmd(["reg", "add", path, "/v", name, "/t", "REG_DWORD", "/d", val, "/f"], self.log)
        self.log("  搜索历史/锁屏推荐/广告ID已恢复为默认开启状态。", "success")

        run_cmd(["reg", "delete", r"HKCU\Software\Policies\Microsoft\Windows\WindowsCopilot", "/v", "TurnOffWindowsCopilot", "/f"], self.log)
        run_cmd(["reg", "delete", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Search", "/v", "EnableDynamicContentInWSB", "/f"], self.log)
        run_cmd(["reg", "delete", r"HKCU\Software\Policies\Microsoft\Windows\Explorer", "/v", "DisableSearchBoxSuggestions", "/f"], self.log)
        run_cmd(["reg", "delete", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization", "/v", "DODownloadMode", "/f"], self.log)
        run_cmd(["reg", "delete", r"HKLM\SOFTWARE\Policies\Microsoft\Windows\DataCollection", "/v", "AllowTelemetry", "/f"], self.log)

        self.set_progress(80)

        self.log(">> 正在解压 Windows Installer 目录（如之前压缩过）...", "info")
        self.log("  该操作耗时可能较长，请耐心等待，勿强制关闭程序...", "warn")
        run_cmd(["compact", "/u", "/s:C:\\Windows\\Installer", "/a", "/i", "/q"], self.log, timeout=None)
        self.log("  Windows Installer 目录已解压（如之前未压缩过，此步骤无实际影响）。", "success")

        self.set_progress(100)
        self.log("\n>> 所有设置已成功恢复为 Windows 11 默认（或接近默认）状态！", "success")
        self.log(">> 提示：清理过的临时文件/回收站内容无法恢复，这属于正常现象。", "warn")
        self.set_buttons_state("normal")
        self.ask_and_maybe_restart_explorer("恢复完成", "系统默认设置已全部恢复！是否立即重启资源管理器以刷新桌面？")


if __name__ == "__main__":
    root = tk.Tk()
    app = OptimizerApp(root)
    root.mainloop()
