# -*- coding: utf-8 -*-
"""GrabShot：掌心朝向摄像头停住，再握拳抓一下，即可截图。

单文件工具，双击运行。首次运行会在本机安装独立运行环境。
摄像头画面只在本机内存中处理，不上传，不保存录像。
"""

import ctypes
import ctypes.wintypes
import json
import math
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import traceback

APP_NAME = "GrabShot"
# 内部标识沿用旧名，保住升级后的互斥体、开机自启和本地数据目录
APP_ID = "HandGrabScreenshot"
VERSION = "1.0.1"
IS_WIN = sys.platform.startswith("win")
FROZEN = bool(getattr(sys, "frozen", False))

LOCAL = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
if FROZEN:
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
    APP_DIR = os.path.join(BASE_DIR, "data")
    SCRIPT_PATH = os.path.abspath(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    APP_DIR = os.path.join(LOCAL, APP_ID)
    SCRIPT_PATH = os.path.abspath(__file__)
VENV_DIR = os.path.join(APP_DIR, "venv")
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
MARKER_PATH = os.path.join(APP_DIR, "deps.json")
LOG_PATH = os.path.join(APP_DIR, "app.log")
MODEL_PATH = os.path.join(APP_DIR, "hand_landmarker.task")

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/1/hand_landmarker.task")
MODEL_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
RUNTIME_PINS = ["mediapipe==1.2.3", "numpy==2.5.5",
                "opencv-contrib-python==5.1.0.95", "pillow==13.0.0",
                "pystray==0.19.5"]

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "HandGrabScreenshot"
MUTEX_NAME = "Local\\HandGrabScreenshot_SingleInstance"

# ---------------------------------------------------------------- 界面语言

_LANG = "zh"

STRINGS = {
    "zh": {
        "app_name": "GrabShot",

        "menu_pause": "暂停手势",
        "menu_enable": "启用手势",
        "menu_wake": "唤醒手势（Ctrl+Alt+G）",
        "menu_idle": "空闲省电（不用时自动关摄像头）",
        "menu_settings": "设置…",
        "menu_shot": "立即截屏（测试）",
        "menu_folder": "打开截图文件夹",
        "menu_change": "更改保存位置…",
        "menu_autostart": "开机自动启动",
        "menu_help": "使用说明",
        "menu_about": "关于",
        "menu_repair": "修复运行组件…",
        "menu_quit": "退出",
        "tray_running": " · 运行中",
        "tray_sleeping": " · 省电中",
        "tray_paused": " · 已暂停",
        "hotkey_unavailable": "全局热键不可用，可从托盘菜单点「唤醒手势」",

        "booting": "正在启动…",
        "st_idle": "把手掌放到摄像头前",
        "st_cool": "已截图，稍等片刻",
        "st_ready": "已就绪：现在握拳截图",
        "st_hold": "保持不动… %(p)d%%",
        "st_far": "手掌太远，请靠近到约一手臂内",
        "st_near": "手掌太近，请稍微离远一点",
        "st_hint_fist": "先张开手掌停一下，再握拳",
        "st_hint_open": "张开手掌，指尖朝上，正对摄像头",
        "st_hint_still": "把手掌停稳，指尖朝上",

        "w_starting": "正在启动摄像头…",
        "w_paused": "已暂停（托盘菜单可恢复）",
        "w_dl_model": "首次准备识别模型… %(p)d%%",
        "w_loading": "正在加载手势识别组件…",
        "w_tracker_fail": "手势识别组件加载失败。可在托盘菜单里选择「修复运行组件」。",
        "w_model_retry": "识别模型下载失败，20 秒后重试…",
        "w_cam_fail": "摄像头不可用，请检查：设置 > 隐私和安全性 > 摄像头",
        "w_cam_retry": "摄像头未就绪，正在重试…",
        "w_sleep": "省电中 · 按 Ctrl+Alt+G 唤醒",
        "err_cv": "图像组件加载失败。可在托盘菜单里选择「修复运行组件」。",
        "fatal_notify": "识别组件异常，请在托盘菜单选择“修复运行组件”",

        "ov_prepare": "正在准备…",
        "ov_hold": "保持掌心朝镜头…",
        "ov_ready": "已就绪 · 握拳截屏",
        "flash_saved": "已保存 · %(name)s",
        "flash_saved_clip": "已保存并复制到剪贴板 · %(name)s",
        "flash_fail": "截图失败，请查看保存位置权限",
        "flash_sleep": "已进入省电模式 · 按 Ctrl+Alt+G 唤醒",
        "flash_wake": "手势已唤醒",

        "line_sleep": "省电中 · 摄像头已关闭，按 Ctrl+Alt+G 唤醒",
        "line_paused": "已暂停 · 摄像头已关闭",
        "line_prepare": "正在加载识别组件…",
        "line_cam": "摄像头不可用，请检查系统隐私设置",
        "line_ready": "已就绪 · 握拳即可截图",
        "line_hold": "识别中 · 请把手掌停稳",
        "line_cool": "已截图，稍后可以再次使用",
        "line_sleep_state": "省电中",
        "line_idle": "运行中 · 等待手势",
        "line_preview_suffix": " · 预览打开中，关闭预览后开始省电计时",
        "line_countdown": " · 约 %(m)d 分钟后省电",

        "set_title_suffix": " · 设置",
        "ver_line": "版本 %(v)s · 版权归 niangao 所有",
        "open_preview": "打开摄像头预览",
        "preview_note": "预览画面仅在本机处理，不会上传。",
        "save_to": "截图保存到：",
        "change": "更改…",
        "fmt_label": "截图格式：",
        "quality_label": "JPEG 质量：",
        "fmt_png": "PNG（无损）",
        "fmt_jpeg": "JPEG（体积小）",
        "autostart_chk": "开机时自动在托盘运行",
        "idle_chk": "空闲省电：长时间不用时自动关摄像头",
        "idle_wait": "等待",
        "idle_suffix": "分钟后关闭摄像头（Ctrl+Alt+G 唤醒）",
        "sound_chk": "识别与截图时播放提示音",
        "overlay_chk": "在屏幕顶部显示手势状态",
        "copy_chk": "截图后自动复制到剪贴板",
        "lang_label": "界面语言：",
        "btn_help": "使用说明…",
        "btn_about": "关于…",
        "btn_close": "关闭",
        "copyright": "© 2026 niangao 版权所有",

        "about_title": "关于 %(app)s",
        "about_body": "%(app)s  版本 %(v)s\n\n"
                      "用手势完成截图，画面仅在本机处理，不录制、不上传。\n\n"
                      "版权归 niangao 所有。\n© 2026 niangao",

        "prev_title": " · 预览",
        "prev_hint": "把手掌伸到镜头前",
        "prev_footer": "画面仅在本机处理，不会上传。手势：掌心朝向镜头、指尖向上，"
                       "停住约 1 秒后握拳。",
        "prev_meta": "状态 %(state)s   |   掌心 %(palm)spx   |   伸展 %(ext)s"
                     "   |   冷却 %(cool)s 秒",

        "wiz_title_suffix": " · 开始使用",
        "wiz_sub": "隔空手势截图：张开手掌停稳，再握拳一抓",
        "wiz_body": "使用方法：\n"
                    "  1. 抬起手掌，掌心朝向屏幕摄像头，指尖向上，距离约 40–70 厘米；\n"
                    "  2. 停住约 1 秒，屏幕顶部会出现「已就绪」提示；\n"
                    "  3. 握拳一抓，听到提示音即完成截图。\n\n"
                    "一段时间不摆手势时摄像头会自动关闭省电（时长可在设置里调整），"
                    "届时按 Ctrl+Alt+G 立即唤醒。\n\n"
                    "摄像头画面只在本机内存中处理，不录制、不上传。",
        "wiz_save_to": "保存到：",
        "wiz_try": "打开预览试用",
        "wiz_done": "完成，最小化到托盘",
        "wiz_notify": "已在托盘运行。点击托盘图标可打开设置。",

        "help_body": "使用方法：\n"
                     "1. 手掌正对摄像头，指尖向上，距离约 40–70 厘米；\n"
                     "2. 停住约 1 秒，屏幕顶部出现「已就绪」；\n"
                     "3. 握拳抓一下，即可截图。\n\n"
                     "截图保存在：\n%(dir)s\n\n"
                     "提示：\n"
                     "· 暗光下识别会变慢，请保持手部光线充足；\n"
                     "· 暂停手势后摄像头会关闭，指示灯熄灭；\n"
                     "· 空闲 %(m)g 分钟没有检测到手会自动关摄像头省电，按 Ctrl+Alt+G 唤醒"
                     "（时长可在设置里调整；预览窗口打开期间不计时）；\n"
                     "· 截图格式可在设置里选 PNG（无损）或 JPEG（并调质量 1–100）；\n"
                     "· 截图保存后会自动复制到剪贴板，可直接粘贴到聊天或文档（可在设置里关闭）；\n"
                     "· 点击托盘图标可打开设置；\n"
                     "· 预览窗口可以查看识别状态。",

        "repair_portable": "绿色免安装版无需修复。\n若组件异常，重新复制整个程序文件夹覆盖即可，"
                           "截图和配置不受影响。",
        "repair_confirm": "将重新安装手势识别组件（需要联网，约几分钟）。\n"
                          "已保存的截图不受影响。继续吗？",
        "repair_no_base": "请先退出本程序，然后重新双击「GrabShot.pyw」即可自动修复。",

        "already_running": "程序已经在运行，请查看系统托盘。",
        "start_failed": "启动失败，请查看日志：\n",

        "boot_title": " · 首次运行",
        "boot_body": "首次运行需要在本机安装手势识别组件（下载约 150 MB，安装后约 400 MB；"
                     "仅此一次，需要联网）。\n"
                     "安装完成后无需再联网，摄像头画面只在本机处理，不会上传。\n\n"
                     "安装位置：\n%(dir)s",
        "boot_hint": "安装过程可能需要几分钟，请保持网络连接。",
        "boot_start": "开始安装并启动",
        "boot_installing": "正在安装手势识别组件…",
        "boot_preparing": "准备中…",
        "boot_retry": "重试安装",
        "boot_quit": "退出",
        "boot_creating": "创建独立运行环境…",
        "boot_env_ready": "运行环境已就绪：%(path)s",
        "boot_mirror_default": "默认源",
        "boot_mirror_tsinghua": "清华镜像",
        "boot_mirror_aliyun": "阿里镜像",
        "boot_installing_via": "使用%(name)s安装，可能需要几分钟…",
        "boot_pip_rc": "pip 返回码 %(rc)s",
        "boot_mirror_failed": "%(name)s安装失败，尝试下一个来源…",
        "boot_verifying": "校验组件…",
        "boot_verifying_failed": "组件校验失败：\n%(out)s",
        "boot_venv_failed": "创建运行环境失败：\n%(out)s",
        "boot_install_failed": "安装失败：%(err)s\n请检查网络或代理后重试。",
        "boot_marker_failed": "写入配置失败：%(err)s",
        "boot_begin": "开始安装…",
        "boot_failed_retry": "安装失败，可重试",
        "boot_done": "安装完成，正在启动…",
        "boot_confirm_quit": "安装尚未完成，确定退出吗？",
    },
    "en": {
        "app_name": "GrabShot",

        "menu_pause": "Pause gestures",
        "menu_enable": "Enable gestures",
        "menu_wake": "Wake gestures (Ctrl+Alt+G)",
        "menu_idle": "Idle power save (camera off when unused)",
        "menu_settings": "Settings…",
        "menu_shot": "Capture now (test)",
        "menu_folder": "Open screenshots folder",
        "menu_change": "Change save location…",
        "menu_autostart": "Start with Windows",
        "menu_help": "How to use",
        "menu_about": "About",
        "menu_repair": "Repair runtime…",
        "menu_quit": "Quit",
        "tray_running": " · Running",
        "tray_sleeping": " · Power saving",
        "tray_paused": " · Paused",
        "hotkey_unavailable": "Global hotkey unavailable — use “Wake gestures” in the tray menu",

        "booting": "Starting…",
        "st_idle": "Show your palm to the camera",
        "st_cool": "Captured — one moment",
        "st_ready": "Ready — make a fist to capture",
        "st_hold": "Hold still… %(p)d%%",
        "st_far": "Move closer — within about an arm's length",
        "st_near": "Move back a little",
        "st_hint_fist": "Open your palm first, pause, then make a fist",
        "st_hint_open": "Open your palm, fingers up, facing the camera",
        "st_hint_still": "Hold your palm steady, fingers up",

        "w_starting": "Starting camera…",
        "w_paused": "Paused (resume from the tray menu)",
        "w_dl_model": "Preparing recognition model… %(p)d%%",
        "w_loading": "Loading gesture recognition…",
        "w_tracker_fail": "Gesture recognition failed to load. Choose “Repair runtime…” in the tray menu.",
        "w_model_retry": "Model download failed — retrying in 20 seconds…",
        "w_cam_fail": "Camera unavailable. Check Settings > Privacy & security > Camera",
        "w_cam_retry": "Camera not ready — retrying…",
        "w_sleep": "Power saving · press Ctrl+Alt+G to wake",
        "err_cv": "Image components failed to load. Choose “Repair runtime…” in the tray menu.",
        "fatal_notify": "Recognition error — choose “Repair runtime” in the tray menu",

        "ov_prepare": "Preparing…",
        "ov_hold": "Keep your palm toward the camera…",
        "ov_ready": "Ready · make a fist to capture",
        "flash_saved": "Saved · %(name)s",
        "flash_saved_clip": "Saved & copied to clipboard · %(name)s",
        "flash_fail": "Capture failed — check write permission for the folder",
        "flash_sleep": "Power saving on · press Ctrl+Alt+G to wake",
        "flash_wake": "Gestures woken",

        "line_sleep": "Power saving · camera off, press Ctrl+Alt+G to wake",
        "line_paused": "Paused · camera off",
        "line_prepare": "Loading recognition…",
        "line_cam": "Camera unavailable — check privacy settings",
        "line_ready": "Ready · make a fist to capture",
        "line_hold": "Recognizing · hold your palm steady",
        "line_cool": "Captured — ready again shortly",
        "line_sleep_state": "Power saving",
        "line_idle": "Running · waiting for a gesture",
        "line_preview_suffix": " · preview open, idle timer paused",
        "line_countdown": " · power save in ~%(m)d min",

        "set_title_suffix": " · Settings",
        "ver_line": "Version %(v)s · Copyright niangao",
        "open_preview": "Open camera preview",
        "preview_note": "Preview stays on this device and is never uploaded.",
        "save_to": "Save screenshots to:",
        "change": "Change…",
        "fmt_label": "Format:",
        "quality_label": "JPEG quality:",
        "fmt_png": "PNG (lossless)",
        "fmt_jpeg": "JPEG (smaller)",
        "autostart_chk": "Start in the tray when Windows starts",
        "idle_chk": "Idle power save: turn the camera off when unused",
        "idle_wait": "Wait",
        "idle_suffix": "min before the camera turns off (Ctrl+Alt+G wakes)",
        "sound_chk": "Play sounds for recognition and capture",
        "overlay_chk": "Show gesture status at the top of the screen",
        "copy_chk": "Copy screenshot to clipboard after capture",
        "lang_label": "Language:",
        "btn_help": "How to use…",
        "btn_about": "About…",
        "btn_close": "Close",
        "copyright": "© 2026 niangao. All rights reserved.",

        "about_title": "About %(app)s",
        "about_body": "%(app)s  version %(v)s\n\n"
                      "Capture screenshots with a hand gesture. Everything is processed "
                      "on this device — no recording, no upload.\n\n"
                      "Copyright niangao. All rights reserved.\n© 2026 niangao",

        "prev_title": " · Preview",
        "prev_hint": "Show your palm to the camera",
        "prev_footer": "Processed on this device only — never uploaded. Gesture: palm to "
                       "the camera, fingers up, hold ~1 s, then make a fist.",
        "prev_meta": "State %(state)s   |   palm %(palm)spx   |   extended %(ext)s"
                     "   |   cooldown %(cool)ss",

        "wiz_title_suffix": " · Getting started",
        "wiz_sub": "Screenshot by gesture: hold an open palm, then make a fist",
        "wiz_body": "How to use:\n"
                    "  1. Raise your palm toward the camera, fingers up, about 40–70 cm away;\n"
                    "  2. Hold still for about 1 second — a “Ready” hint appears at the top;\n"
                    "  3. Make a fist to grab — the sound confirms the capture.\n\n"
                    "When no gesture is seen for a while, the camera turns off to save power "
                    "(adjustable in Settings). Press Ctrl+Alt+G to wake it.\n\n"
                    "Camera frames are processed in memory only — nothing is recorded or uploaded.",
        "wiz_save_to": "Save to:",
        "wiz_try": "Try the preview",
        "wiz_done": "Done — keep running in tray",
        "wiz_notify": "Running in the tray. Click the tray icon to open Settings.",

        "help_body": "How to use:\n"
                     "1. Face your palm to the camera, fingers up, about 40–70 cm away;\n"
                     "2. Hold still for about 1 second until “Ready” appears at the top;\n"
                     "3. Make a fist to capture.\n\n"
                     "Screenshots are saved to:\n%(dir)s\n\n"
                     "Tips:\n"
                     "· Low light slows recognition — keep your hand well lit;\n"
                     "· Pausing gestures closes the camera and turns off its indicator light;\n"
                     "· With no hand detected for %(m)g minutes the camera turns off to save "
                     "power; press Ctrl+Alt+G to wake (adjustable in Settings; the timer "
                     "pauses while the preview is open);\n"
                     "· Choose PNG (lossless) or JPEG (quality 1–100) in Settings;\n"
                     "· Each screenshot is also copied to the clipboard, ready to paste "
                     "into chats or documents (can be turned off in Settings);\n"
                     "· Click the tray icon to open Settings;\n"
                     "· The preview window shows recognition status.",

        "repair_portable": "The portable build needs no repair.\n"
                           "If something breaks, copy the whole program folder over again — "
                           "screenshots and settings are kept.",
        "repair_confirm": "This reinstalls the gesture components (needs internet, a few minutes).\n"
                          "Saved screenshots are not affected. Continue?",
        "repair_no_base": "Quit this app, then double-click “GrabShot.pyw” again to repair automatically.",

        "already_running": "Already running — look for the tray icon.",
        "start_failed": "Failed to start. See log:\n",

        "boot_title": " · First run",
        "boot_body": "GrabShot needs to install its hand-tracking runtime on this PC\n"
                     "(about 150 MB to download, about 400 MB installed; one time, network required).\n"
                     "After that it works offline. Camera frames are processed on this PC and never uploaded.\n\n"
                     "Install location:\n%(dir)s",
        "boot_hint": "This may take a few minutes; keep the network connected.",
        "boot_start": "Install and start",
        "boot_installing": "Installing hand-tracking components…",
        "boot_preparing": "Preparing…",
        "boot_retry": "Retry",
        "boot_quit": "Quit",
        "boot_creating": "Creating an isolated runtime…",
        "boot_env_ready": "Runtime ready: %(path)s",
        "boot_mirror_default": "the default index",
        "boot_mirror_tsinghua": "the Tsinghua mirror",
        "boot_mirror_aliyun": "the Aliyun mirror",
        "boot_installing_via": "Installing via %(name)s; this may take a few minutes…",
        "boot_pip_rc": "pip exit code %(rc)s",
        "boot_mirror_failed": "%(name)s failed; trying the next source…",
        "boot_verifying": "Verifying components…",
        "boot_verifying_failed": "Component check failed:\n%(out)s",
        "boot_venv_failed": "Could not create the runtime:\n%(out)s",
        "boot_install_failed": "Installation failed: %(err)s\nCheck the network or proxy and retry.",
        "boot_marker_failed": "Could not write settings: %(err)s",
        "boot_begin": "Starting installation…",
        "boot_failed_retry": "Installation failed — you can retry",
        "boot_done": "Installation complete — starting…",
        "boot_confirm_quit": "Installation is not finished. Quit anyway?",
    },
}


def set_language(lang):
    global _LANG
    _LANG = "en" if str(lang or "").lower().startswith("en") else "zh"


def system_language():
    try:
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "zh" if (langid & 0x3FF) == 0x04 else "en"
    except Exception:
        return "zh"


def t(key, **kw):
    table = STRINGS.get(_LANG) or STRINGS["zh"]
    s = table.get(key)
    if s is None:
        s = STRINGS["zh"].get(key, key)
    if kw:
        try:
            s = s % kw
        except Exception:
            pass
    return s


FINGERS = ((5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20))
HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
)

CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000

_mutex_handle = None


def ensure_dirs():
    os.makedirs(APP_DIR, exist_ok=True)


def log(msg):
    try:
        ensure_dirs()
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 512 * 1024:
            os.remove(LOG_PATH)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg) + "\n")
    except Exception:
        pass


def dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


# ---------------------------------------------------------------- 配置

def default_config():
    return {
        "save_dir": "",
        "camera_index": 0,
        "hold_seconds": 0.8,
        "cooldown_seconds": 2.0,
        "min_palm_px": 25,
        "max_palm_px": 340,
        "sound": True,
        "overlay": True,
        "copy_clipboard": True,
        "language": system_language(),
        "enabled": True,
        "autostart": False,
        "mirror_preview": True,
        "idle_sleep": True,
        "idle_sleep_minutes": 3,
        "image_format": "png",
        "jpeg_quality": 90,
        "first_run_done": False,
    }


def load_config():
    cfg = default_config()
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_config(cfg):
    try:
        ensure_dirs()
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        log("save_config failed\n" + traceback.format_exc())


def resolved_save_dir(cfg):
    d = (cfg.get("save_dir") or "").strip()
    if d:
        return d
    return os.path.join(os.path.expanduser("~"), "Pictures", "GrabShot")


def idle_seconds_left(cfg, last_hand, now):
    if not cfg.get("idle_sleep", True):
        return -1.0
    minutes = max(0.5, float(cfg.get("idle_sleep_minutes", 3) or 3))
    return max(0.0, minutes * 60.0 - (now - last_hand))


def image_ext_and_format(fmt):
    if str(fmt or "png").lower() in ("jpg", "jpeg"):
        return ".jpg", "JPEG"
    return ".png", "PNG"


# ---------------------------------------------------------------- 手势判定

def analyze_hand(lms, w, h, pmin, pmax):
    pts = [(p[0] * w, p[1] * h) for p in lms]
    wrist = pts[0]
    palm = max(1.0, math.hypot(pts[9][0] - wrist[0], pts[9][1] - wrist[1]))
    ext = 0
    for _mcp, pip, _dip, tip in FINGERS:
        d_tip = math.hypot(pts[tip][0] - wrist[0], pts[tip][1] - wrist[1])
        d_pip = max(1.0, math.hypot(pts[pip][0] - wrist[0], pts[pip][1] - wrist[1]))
        if d_tip > d_pip * 1.18:
            ext += 1
    upright = pts[12][1] < wrist[1] - 0.55 * palm
    return {
        "palm": palm,
        "ext": ext,
        "open": ext >= 3 and upright,
        "fist": ext == 0,
        "in_range": pmin <= palm <= pmax,
    }


class GestureEngine:
    def __init__(self, cfg):
        self.hold = float(cfg.get("hold_seconds", 0.8))
        self.cooldown = float(cfg.get("cooldown_seconds", 2.0))
        self.pmin = float(cfg.get("min_palm_px", 25))
        self.pmax = float(cfg.get("max_palm_px", 340))
        self.state = "idle"
        self.hold_start = 0.0
        self.last_good = 0.0
        self.cool_until = 0.0
        self.fist_run = 0
        self.open_run = 0

    def reset(self):
        self.state = "idle"
        self.hold_start = 0.0
        self.last_good = 0.0
        self.cool_until = 0.0
        self.fist_run = 0
        self.open_run = 0

    def update(self, lms, w, h, now):
        events = []
        info = analyze_hand(lms, w, h, self.pmin, self.pmax) if lms else None

        if info:
            self.fist_run = self.fist_run + 1 if info["fist"] else 0
            self.open_run = self.open_run + 1 if info["open"] else 0
        else:
            self.fist_run = 0
            self.open_run = 0

        open_ok = bool(info and info["open"] and info["in_range"])
        progress = 0.0

        if self.state == "cool" and now >= self.cool_until:
            self.state = "idle"

        if self.state == "idle":
            if open_ok:
                self.state = "hold"
                self.hold_start = now
                self.last_good = now
        elif self.state == "hold":
            if open_ok:
                self.last_good = now
                progress = min(1.0, (now - self.hold_start) / max(0.2, self.hold))
                if now - self.hold_start >= self.hold:
                    self.state = "ready"
                    progress = 1.0
                    events.append("ready")
            elif now - self.last_good > 0.25:
                self.state = "idle"
            else:
                progress = min(1.0, (now - self.hold_start) / max(0.2, self.hold))
        elif self.state == "ready":
            if info and info["fist"] and self.fist_run >= 2:
                events.append("fire")
                self.state = "cool"
                self.cool_until = now + self.cooldown
            elif open_ok or (info and info["fist"]):
                self.last_good = now
            elif now - self.last_good > 0.6:
                self.state = "idle"

        return self._status(info, progress), events

    def _status(self, info, progress):
        base = {
            "state": "idle",
            "text": t("st_idle"),
            "progress": 0.0,
            "palm": int(info["palm"]) if info else 0,
            "ext": info["ext"] if info else -1,
            "fist": bool(info and info["fist"]),
        }
        if self.state == "cool":
            base.update(state="cool", text=t("st_cool"))
            return base
        if self.state == "ready":
            base.update(state="ready", text=t("st_ready"))
            return base
        if self.state == "hold":
            base.update(state="hold", text=t("st_hold", p=int(progress * 100)),
                        progress=progress)
            return base
        if not info:
            return base
        if not info["in_range"]:
            if info["palm"] < self.pmin:
                base.update(state="far", text=t("st_far"))
            else:
                base.update(state="near", text=t("st_near"))
            return base
        if info["fist"]:
            base["text"] = t("st_hint_fist")
        elif not info["open"]:
            base["text"] = t("st_hint_open")
        else:
            base["text"] = t("st_hint_still")
        return base


# ---------------------------------------------------------------- 识别器

class HandTracker:
    def __init__(self):
        import mediapipe as mp
        self.mp = mp
        self.mode = "tasks"
        self._hands = None
        self._landmarker = None
        self._ts = 0
        if hasattr(mp, "solutions") and hasattr(mp.solutions, "hands"):
            self._hands = mp.solutions.hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                model_complexity=0,
                min_detection_confidence=0.55,
                min_tracking_confidence=0.5,
            )
            self.mode = "solutions"

    def needs_model(self):
        if self.mode != "tasks":
            return False
        return not (os.path.exists(MODEL_PATH) and os.path.getsize(MODEL_PATH) > 1000000)

    def ensure_model(self, progress_cb):
        if not self.needs_model():
            return True
        import urllib.request
        tmp = MODEL_PATH + ".part"
        try:
            req = urllib.request.Request(MODEL_URL, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                got = 0
                while True:
                    chunk = r.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        progress_cb(min(0.99, got / total))
            import hashlib
            h = hashlib.sha256()
            with open(tmp, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            if h.hexdigest() != MODEL_SHA256:
                raise ValueError("model SHA-256 mismatch: " + h.hexdigest())
            os.replace(tmp, MODEL_PATH)
            return True
        except Exception:
            log("model download failed\n" + traceback.format_exc())
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except Exception:
                pass
            return False

    def _create_landmarker(self):
        mp = self.mp
        # mediapipe 原生层打不开含中文的路径，用内存缓冲避开
        with open(MODEL_PATH, "rb") as f:
            model_data = f.read()
        opts = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_buffer=model_data),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = mp.tasks.vision.HandLandmarker.create_from_options(opts)

    def process(self, rgb, now_ms):
        if self.mode == "solutions":
            res = self._hands.process(rgb)
            if res.multi_hand_landmarks:
                return [(p.x, p.y, p.z) for p in res.multi_hand_landmarks[0].landmark]
            return None
        import numpy as np
        if self._landmarker is None:
            self._create_landmarker()
        self._ts = max(self._ts + 1, int(now_ms))
        img = self.mp.Image(image_format=self.mp.ImageFormat.SRGB,
                            data=np.ascontiguousarray(rgb))
        res = self._landmarker.detect_for_video(img, self._ts)
        if getattr(res, "hand_landmarks", None):
            return [(p.x, p.y, p.z) for p in res.hand_landmarks[0]]
        return None


# ---------------------------------------------------------------- 摄像头线程

class CameraWorker(threading.Thread):
    def __init__(self, cfg, engine, events, frames):
        super().__init__(daemon=True, name="camera-worker")
        self.cfg = cfg
        self.engine = engine
        self.events = events
        self.frames = frames
        self.stop_ev = threading.Event()
        self.run_ev = threading.Event()
        self.preview_ev = threading.Event()
        self.cap = None
        self.tracker = None
        self.sleeping = False
        self.last_hand = time.monotonic()
        self._last_key = None
        self._fatal = False
        if cfg.get("enabled", True):
            self.run_ev.set()

    def set_enabled(self, on):
        self.sleeping = False
        self.last_hand = time.monotonic()
        self.engine.reset()
        if on:
            self.run_ev.set()
            self._post_status({
                "state": "idle", "text": t("w_starting"), "progress": 0.0,
                "palm": 0, "ext": -1, "fist": False,
            })
        else:
            self.run_ev.clear()
            self._post_status({
                "state": "paused", "text": t("w_paused"), "progress": 0.0,
                "palm": 0, "ext": -1, "fist": False,
            })

    def wake(self):
        was_sleeping = self.sleeping
        self.sleeping = False
        self.last_hand = time.monotonic()
        self.engine.reset()
        if was_sleeping and self.run_ev.is_set():
            log("idle wake by user")
            self._post_status({
                "state": "idle", "text": t("w_starting"), "progress": 0.0,
                "palm": 0, "ext": -1, "fist": False,
            })

    def stop(self):
        self.stop_ev.set()
        self.run_ev.set()

    def _post_status(self, st):
        key = (st.get("state"), st.get("text"), int(st.get("progress", 0) * 10),
               st.get("palm"), st.get("ext"), st.get("fist"), st.get("idle_left"))
        if key != self._last_key:
            self._last_key = key
            try:
                self.events.put_nowait(("status", st))
            except queue.Full:
                pass

    def _post_event(self, name, payload=None):
        try:
            self.events.put_nowait((name, payload))
        except queue.Full:
            pass

    def _close_cam(self):
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

    def _open_cam(self):
        import cv2
        idx0 = int(self.cfg.get("camera_index", 0))
        for idx in [idx0, 0, 1]:
            cap = None
            try:
                cap = cv2.VideoCapture(idx, getattr(cv2, "CAP_DSHOW", 700))
                if not cap.isOpened():
                    cap.release()
                    cap = cv2.VideoCapture(idx)
                if cap.isOpened():
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                    cap.set(cv2.CAP_PROP_FPS, 30)
                    self.cap = cap
                    self.last_hand = time.monotonic()
                    self.engine.reset()
                    log("camera opened index=%d" % idx)
                    return True
            except Exception:
                pass
            if cap is not None:
                cap.release()
        return False

    def _download_model_blocking(self):
        def cb(pct):
            self._post_status({
                "state": "prepare",
                "text": t("w_dl_model", p=int(pct * 100)),
                "progress": pct, "palm": 0, "ext": -1, "fist": False,
            })

        return self.tracker.ensure_model(cb)

    def _ensure_ready(self):
        if self.tracker is None:
            self._post_status({
                "state": "prepare", "text": t("w_loading"), "progress": 0.0,
                "palm": 0, "ext": -1, "fist": False,
            })
            try:
                self.tracker = HandTracker()
            except Exception:
                log("tracker init failed\n" + traceback.format_exc())
                self._post_event("fatal", t("w_tracker_fail"))
                self._fatal = True
                return False
            if self.tracker.needs_model():
                while self.run_ev.is_set() and not self.stop_ev.is_set():
                    if self._download_model_blocking():
                        break
                    self._post_status({
                        "state": "prepare", "text": t("w_model_retry"),
                        "progress": 0.0, "palm": 0, "ext": -1, "fist": False,
                    })
                    for _ in range(200):
                        if self.stop_ev.is_set() or not self.run_ev.is_set():
                            return False
                        time.sleep(0.1)
                if self.stop_ev.is_set() or not self.run_ev.is_set():
                    return False
        if self.cap is None:
            if not self._open_cam():
                self._post_status({
                    "state": "cam",
                    "text": t("w_cam_fail"),
                    "progress": 0.0, "palm": 0, "ext": -1, "fist": False,
                })
                return False
        return True

    def run(self):
        try:
            import cv2  # noqa: F401
        except Exception:
            log("opencv import failed\n" + traceback.format_exc())
            self._post_event("fatal", t("err_cv"))
            return
        while not self.stop_ev.is_set():
            if not self.run_ev.is_set():
                self._close_cam()
                time.sleep(0.12)
                continue
            if self.sleeping:
                self._close_cam()
                time.sleep(0.15)
                continue
            if self._fatal:
                time.sleep(0.3)
                continue
            try:
                if not self._ensure_ready():
                    time.sleep(0.7)
                    continue
                ok, frame = self.cap.read()
                if not ok or frame is None:
                    self._close_cam()
                    self._post_status({
                        "state": "cam", "text": t("w_cam_retry"), "progress": 0.0,
                        "palm": 0, "ext": -1, "fist": False,
                    })
                    time.sleep(0.6)
                    continue
                if self.cfg.get("mirror_preview", True):
                    frame = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                lms = self.tracker.process(rgb, time.monotonic() * 1000.0)
                now = time.monotonic()
                if lms or self.preview_ev.is_set():
                    self.last_hand = now
                left = idle_seconds_left(self.cfg, self.last_hand, now)
                status, events = self.engine.update(lms, rgb.shape[1], rgb.shape[0], now)
                status["idle_left"] = int(left)
                if lms:
                    color = (0, 200, 0) if status.get("state") == "ready" else (
                        (0, 140, 255) if status.get("fist") else (220, 220, 220))
                    self._draw(frame, lms, color)
                for ev in events:
                    self._post_event(ev, None)
                self._post_status(status)
                if self.preview_ev.is_set():
                    try:
                        self.frames.put_nowait(frame)
                    except queue.Full:
                        try:
                            self.frames.get_nowait()
                        except queue.Empty:
                            pass
                        try:
                            self.frames.put_nowait(frame)
                        except queue.Full:
                            pass
                idle_min = max(0.5, float(self.cfg.get("idle_sleep_minutes", 3) or 3))
                if self.cap is not None and left <= 0.0:
                    self.sleeping = True
                    self.engine.reset()
                    self._close_cam()
                    self._post_status({
                        "state": "sleep", "text": t("w_sleep"),
                        "progress": 0.0, "palm": 0, "ext": -1, "fist": False,
                    })
                    self._post_event("sleep", None)
                    log("idle sleep after %.0f min without hand" % idle_min)
                    continue
            except Exception:
                log("worker loop error\n" + traceback.format_exc())
                self._close_cam()
                time.sleep(0.5)
        self._close_cam()

    @staticmethod
    def _draw(frame, lms, color):
        import cv2
        h, w = frame.shape[:2]
        pts = [(int(p[0] * w), int(p[1] * h)) for p in lms]
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, pts[a], pts[b], color, 2, cv2.LINE_AA)
        for p in pts:
            cv2.circle(frame, p, 3, color, -1, cv2.LINE_AA)


# ---------------------------------------------------------------- 截图与系统

def capture_screen(save_dir, fmt="png", quality=90):
    from PIL import ImageGrab
    img = ImageGrab.grab(all_screens=True)
    os.makedirs(save_dir, exist_ok=True)
    ext, pil_fmt = image_ext_and_format(fmt)
    base = time.strftime("GrabShot_%Y%m%d_%H%M%S")
    path = os.path.join(save_dir, base + ext)
    n = 1
    while os.path.exists(path):
        path = os.path.join(save_dir, "%s_%d%s" % (base, n, ext))
        n += 1
    if pil_fmt == "JPEG":
        q = max(1, min(100, int(quality)))
        img.convert("RGB").save(path, "JPEG", quality=q)
    else:
        img.save(path, "PNG")
    return path, img


def image_to_dib(img):
    import struct
    rgb = img.convert("RGB")
    w, h = rgb.size
    row = w * 3
    pad = (-row) % 4
    data = rgb.tobytes("raw", "BGR")
    rows = []
    for y in range(h - 1, -1, -1):
        r = data[y * row:(y + 1) * row]
        rows.append(r + b"\0" * pad if pad else r)
    pixels = b"".join(rows)
    header = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(pixels), 0, 0, 0, 0)
    return header + pixels


def copy_image_to_clipboard(img):
    blob = image_to_dib(img)

    k32 = ctypes.windll.kernel32
    u32 = ctypes.windll.user32
    k32.GlobalAlloc.restype = ctypes.c_void_p
    k32.GlobalAlloc.argtypes = [ctypes.wintypes.UINT, ctypes.c_size_t]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    k32.GlobalFree.argtypes = [ctypes.c_void_p]
    u32.OpenClipboard.argtypes = [ctypes.c_void_p]
    u32.OpenClipboard.restype = ctypes.wintypes.BOOL
    u32.EmptyClipboard.restype = ctypes.wintypes.BOOL
    u32.SetClipboardData.argtypes = [ctypes.wintypes.UINT, ctypes.c_void_p]
    u32.SetClipboardData.restype = ctypes.c_void_p
    u32.CloseClipboard.restype = ctypes.wintypes.BOOL

    for _ in range(6):
        if u32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return False
    try:
        u32.EmptyClipboard()
        hmem = k32.GlobalAlloc(0x0002, len(blob))
        if not hmem:
            return False
        ptr = k32.GlobalLock(hmem)
        if not ptr:
            k32.GlobalFree(hmem)
            return False
        ctypes.memmove(ptr, blob, len(blob))
        k32.GlobalUnlock(hmem)
        if not u32.SetClipboardData(8, hmem):  # CF_DIB
            k32.GlobalFree(hmem)
            return False
        return True
    finally:
        u32.CloseClipboard()


def cue_ready():
    try:
        import winsound
        winsound.Beep(1046, 60)
    except Exception:
        pass


def cue_shot():
    try:
        import winsound
        winsound.PlaySound("SystemAsterisk", winsound.SND_ALIAS | winsound.SND_ASYNC)
    except Exception:
        pass


def set_autostart(enabled):
    import winreg
    exe = sys.executable
    if FROZEN:
        cmd = '"%s" --autostart' % exe
    else:
        if exe.lower().endswith("python.exe"):
            cand = os.path.join(os.path.dirname(exe), "pythonw.exe")
            if os.path.exists(cand):
                exe = cand
        cmd = '"%s" "%s" --autostart' % (exe, SCRIPT_PATH)
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE)
    try:
        if enabled:
            winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, RUN_NAME)
            except FileNotFoundError:
                pass
    finally:
        key.Close()


def create_singleton():
    global _mutex_handle
    try:
        _mutex_handle = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)
        if ctypes.windll.kernel32.GetLastError() == 183:
            return None
        return _mutex_handle
    except Exception:
        return True


class GlobalHotkey(threading.Thread):
    HOTKEY_ID = 0xB0A7
    WM_HOTKEY = 0x0312
    WM_QUIT = 0x0012

    def __init__(self, callback):
        super().__init__(daemon=True, name="global-hotkey")
        self.callback = callback
        self.ok = False
        self._tid = 0

    def run(self):
        user32 = ctypes.windll.user32
        self._tid = ctypes.windll.kernel32.GetCurrentThreadId()
        mods = 0x0001 | 0x0002 | 0x4000  # ALT | CONTROL | NOREPEAT
        try:
            if not user32.RegisterHotKey(None, self.HOTKEY_ID, mods, 0x47):  # G
                log("hotkey register failed (Ctrl+Alt+G)")
                return
            self.ok = True
            msg = ctypes.wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == self.WM_HOTKEY:
                    try:
                        self.callback()
                    except Exception:
                        log("hotkey callback failed\n" + traceback.format_exc())
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            try:
                user32.UnregisterHotKey(None, self.HOTKEY_ID)
            except Exception:
                pass

    def stop(self):
        if self._tid:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._tid, self.WM_QUIT, 0, 0)
            except Exception:
                pass


# ---------------------------------------------------------------- 主程序界面

class App:
    def __init__(self, cfg, autostart=False, preview=False):
        import tkinter as tk
        self.tk = tk
        self.cfg = cfg
        self.root = tk.Tk()
        self.root.withdraw()
        self.actions = queue.Queue()
        self.events = queue.Queue(maxsize=80)
        self.frames = queue.Queue(maxsize=1)
        self.engine = GestureEngine(cfg)
        self.worker = CameraWorker(cfg, self.engine, self.events, self.frames)
        self.status = {"state": "idle", "text": t("booting"), "progress": 0.0,
                       "palm": 0, "ext": -1, "fist": False}
        self._capturing = False
        self._overlay_key = None
        self._flash_until = 0.0
        self._fatal_shown = False
        self.preview_win = None
        self.settings_win = None
        self.preview_canvas = None
        self.preview_hint = None
        self.preview_meta = None
        self.preview_footer = None
        self.preview_img = None
        self._build_overlay()
        self._build_tray()
        self.hotkey = GlobalHotkey(lambda: self._ui(self.wake_gesture))
        self.hotkey.start()
        self.root.after(1500, self._check_hotkey)
        self.worker.start()
        self.root.after(40, self._poll)
        if preview:
            self.root.after(250, self.show_preview)
        if not cfg.get("first_run_done"):
            self.root.after(450, self.show_wizard)
        if cfg.get("autostart"):
            try:
                set_autostart(True)
            except Exception:
                log("autostart sync failed\n" + traceback.format_exc())

    # ---- 托盘

    def _build_tray(self):
        import pystray

        def toggle_text(item):
            return t("menu_pause") if self.cfg.get("enabled", True) else t("menu_enable")

        menu = pystray.Menu(
            pystray.MenuItem(toggle_text,
                             lambda icon, item: self._ui(self.toggle_enabled)),
            pystray.MenuItem(t("menu_wake"),
                             lambda icon, item: self._ui(self.wake_gesture)),
            pystray.MenuItem(t("menu_idle"),
                             lambda icon, item: self._ui(self.toggle_idle_sleep),
                             checked=lambda item: bool(self.cfg.get("idle_sleep", True))),
            pystray.MenuItem(t("menu_settings"),
                             lambda icon, item: self._ui(self.show_settings),
                             default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(t("menu_shot"),
                             lambda icon, item: self._ui(self.manual_capture)),
            pystray.MenuItem(t("menu_folder"),
                             lambda icon, item: self._ui(self.open_folder)),
            pystray.MenuItem(t("menu_change"),
                             lambda icon, item: self._ui(self.choose_folder)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(t("menu_autostart"),
                             lambda icon, item: self._ui(self.toggle_autostart),
                             checked=lambda item: bool(self.cfg.get("autostart"))),
            pystray.MenuItem(t("menu_help"),
                             lambda icon, item: self._ui(self.show_help)),
            pystray.MenuItem(t("menu_about"),
                             lambda icon, item: self._ui(self.show_about)),
            pystray.MenuItem(t("menu_repair"),
                             lambda icon, item: self._ui(self.repair)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(t("menu_quit"), lambda icon, item: self._ui(self.quit)),
        )
        self.icon = pystray.Icon(APP_ID, self._tray_icon(),
                                 t("app_name") + t("tray_running"), menu)
        self.icon.run_detached()

    def _refresh_tray(self):
        try:
            self.icon.icon = self._tray_icon()
            if self.worker.sleeping:
                suffix = t("tray_sleeping")
            elif self.cfg.get("enabled", True):
                suffix = t("tray_running")
            else:
                suffix = t("tray_paused")
            self.icon.title = t("app_name") + suffix
            self.icon.update_menu()
        except Exception:
            pass

    def apply_language(self):
        try:
            if getattr(self, "icon", None) is not None:
                self.icon.stop()
        except Exception:
            pass
        self._build_tray()
        self._refresh_tray()
        if self.preview_win is not None and self.preview_win.winfo_exists():
            try:
                self.preview_win.title(t("app_name") + t("prev_title"))
                self.preview_hint.configure(text=t("prev_hint"))
                self.preview_footer.configure(text=t("prev_footer"))
            except Exception:
                pass
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.destroy()
            self.settings_win = None
            self.show_settings()

    def _tray_icon(self):
        from PIL import Image, ImageDraw
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([3, 3, 61, 61], radius=14, fill=(30, 30, 33, 255))
        d.rounded_rectangle([17, 23, 47, 45], radius=6, fill=(238, 238, 240, 255))
        d.rounded_rectangle([24, 18, 40, 24], radius=2, fill=(238, 238, 240, 255))
        d.ellipse([25, 27, 39, 41], outline=(30, 30, 33, 255), width=3)
        d.ellipse([30, 32, 34, 36], fill=(30, 30, 33, 255))
        if not self.cfg.get("enabled", True):
            d.line([14, 50, 50, 14], fill=(235, 90, 80, 255), width=5)
        return img

    def _ui(self, fn):
        self.actions.put(fn)

    def _notify(self, msg):
        try:
            self.icon.notify(msg, t("app_name"))
        except Exception:
            pass

    def _check_hotkey(self):
        if not self.hotkey.ok:
            self._notify(t("hotkey_unavailable"))

    # ---- 顶部提示条

    def _build_overlay(self):
        tk = self.tk
        self.overlay = tk.Toplevel(self.root)
        self.overlay.withdraw()
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-topmost", True)
        self.overlay.attributes("-alpha", 0.9)
        self.overlay.configure(bg="#141416")
        self.overlay_label = tk.Label(
            self.overlay, text="", bg="#141416", fg="#eeeeee",
            font=("Microsoft YaHei UI", 11), padx=18, pady=9)
        self.overlay_label.pack()
        self.overlay.update_idletasks()
        self._make_click_through()

    def _make_click_through(self):
        try:
            hwnd = ctypes.windll.user32.GetAncestor(self.overlay.winfo_id(), 2)
            if not hwnd:
                hwnd = self.overlay.winfo_id()
            ex = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(
                hwnd, GWL_EXSTYLE,
                ex | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT)
        except Exception:
            pass

    def _show_overlay(self, text, color="#eeeeee"):
        key = (text, color)
        if key == self._overlay_key and self.overlay.winfo_viewable():
            return
        self._overlay_key = key
        self.overlay_label.configure(text=text, fg=color)
        self.overlay.update_idletasks()
        w = max(120, self.overlay.winfo_reqwidth())
        h = self.overlay.winfo_reqheight()
        sw = self.root.winfo_screenwidth()
        self.overlay.geometry("%dx%d+%d+%d" % (w, h, (sw - w) // 2, 34))
        if not self.overlay.winfo_viewable():
            self.overlay.deiconify()
        self.overlay.lift()

    def _hide_overlay(self):
        if self.overlay.winfo_viewable():
            self.overlay.withdraw()
        self._overlay_key = None

    def _flash(self, text, secs=1.4, color="#f2f2f2"):
        self._show_overlay(text, color)
        self._flash_until = time.monotonic() + secs
        self.root.after(int(secs * 1000) + 20, self._sync_overlay)

    def _sync_overlay(self):
        if not self.cfg.get("overlay", True) or not self.cfg.get("enabled", True):
            self._hide_overlay()
            return
        if time.monotonic() < self._flash_until:
            return
        st = self.status.get("state")
        if st == "prepare":
            self._show_overlay(self.status.get("text") or t("ov_prepare"), "#c9c9c9")
        elif st == "hold":
            self._show_overlay(t("ov_hold"), "#f0d264")
        elif st == "ready":
            self._show_overlay(t("ov_ready"), "#7ef0a1")
        else:
            self._hide_overlay()

    # ---- 事件轮询

    def _poll(self):
        try:
            while True:
                fn = self.actions.get_nowait()
                try:
                    fn()
                except Exception:
                    log("ui action failed\n" + traceback.format_exc())
        except queue.Empty:
            pass
        try:
            while True:
                kind, payload = self.events.get_nowait()
                try:
                    self._on_event(kind, payload)
                except Exception:
                    log("event handler failed\n" + traceback.format_exc())
        except queue.Empty:
            pass
        self._render_preview()
        self.root.after(40, self._poll)

    def _on_event(self, kind, payload):
        if kind == "status":
            prev = self.status.get("state")
            self.status = payload
            if payload.get("state") != prev:
                if payload.get("state") == "ready" and self.cfg.get("sound", True):
                    cue_ready()
            self._sync_overlay()
        elif kind == "fire":
            self._on_fire()
        elif kind == "sleep":
            self._refresh_tray()
            self._flash(t("flash_sleep"), 2.6, "#c9c9c9")
        elif kind == "fatal":
            if not self._fatal_shown:
                self._fatal_shown = True
                self._notify(t("fatal_notify"))
                log("fatal: " + str(payload))

    # ---- 截图动作

    def _on_fire(self):
        if self._capturing:
            return
        self._capturing = True
        self._hide_overlay()
        # 先让提示条从屏幕上消失，避免被截进图里
        self.root.after(140, self._do_capture)

    def _do_capture(self):
        try:
            path, img = capture_screen(resolved_save_dir(self.cfg),
                                       self.cfg.get("image_format", "png"),
                                       self.cfg.get("jpeg_quality", 90))
            log("saved " + path)
            copied = False
            if self.cfg.get("copy_clipboard", True):
                try:
                    copied = copy_image_to_clipboard(img)
                    if not copied:
                        log("clipboard copy failed")
                except Exception:
                    log("clipboard copy failed\n" + traceback.format_exc())
            if self.cfg.get("sound", True):
                cue_shot()
            self._flash(t("flash_saved_clip" if copied else "flash_saved",
                          name=os.path.basename(path)), 1.5)
        except Exception:
            log("capture failed\n" + traceback.format_exc())
            self._flash(t("flash_fail"), 2.2, "#ff9d9d")
        finally:
            self._capturing = False

    def manual_capture(self):
        self._on_fire()

    # ---- 设置与关于

    def _status_line(self):
        if self.worker.sleeping:
            return t("line_sleep")
        if not self.cfg.get("enabled", True):
            return t("line_paused")
        m = {"prepare": t("line_prepare"),
             "cam": t("line_cam"),
             "ready": t("line_ready"),
             "hold": t("line_hold"),
             "cool": t("line_cool"),
             "sleep": t("line_sleep_state")}
        base = m.get(self.status.get("state"), t("line_idle"))
        if self.worker.preview_ev.is_set():
            return base + t("line_preview_suffix")
        left = self.status.get("idle_left", -1)
        if left is not None and left > 0:
            base += t("line_countdown", m=int(math.ceil(left / 60.0)))
        return base

    def show_settings(self):
        tk = self.tk
        from tkinter import ttk
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.deiconify()
            self.settings_win.lift()
            self.settings_win.focus_force()
            return
        win = tk.Toplevel(self.root)
        win.title(t("app_name") + t("set_title_suffix"))
        win.resizable(False, False)
        win.configure(bg="#fafafa")
        w, h = 500, 700
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        win.geometry("%dx%d+%d+%d" % (w, h, (sw - w) // 2, (sh - h) // 2 - 40))
        self.settings_win = win

        head = tk.Frame(win, bg="#fafafa")
        head.pack(fill="x", padx=26, pady=(20, 0))
        tk.Label(head, text=t("app_name"), bg="#fafafa", fg="#1a1a1a",
                 font=("Microsoft YaHei UI", 17, "bold")).pack(side="left")
        lang_row = tk.Frame(head, bg="#fafafa")
        lang_row.pack(side="right")
        tk.Label(lang_row, text=t("lang_label"), bg="#fafafa", fg="#333333",
                 font=("Microsoft YaHei UI", 9)).pack(side="left")
        var_lang = tk.StringVar(value="English" if _LANG == "en" else "中文")
        lang_combo = ttk.Combobox(lang_row, textvariable=var_lang, state="readonly",
                                  values=("中文", "English"), width=9,
                                  font=("Microsoft YaHei UI", 9))
        lang_combo.pack(side="left", padx=(4, 0))

        def on_lang():
            lang = "en" if var_lang.get() == "English" else "zh"
            on_minutes()
            if self.cfg.get("image_format", "png") in ("jpg", "jpeg"):
                on_quality()
            if lang == _LANG:
                return
            self.cfg["language"] = lang
            save_config(self.cfg)
            set_language(lang)
            self.root.after(80, self.apply_language)

        lang_combo.bind("<<ComboboxSelected>>", lambda e: on_lang())

        tk.Label(win, text=t("ver_line", v=VERSION), bg="#fafafa",
                 fg="#8a8a8a", font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=26)

        status_label = tk.Label(win, text=self._status_line(), bg="#eef3ff",
                                fg="#1f4f9e", font=("Microsoft YaHei UI", 10),
                                anchor="w", padx=12, pady=8)
        status_label.pack(fill="x", padx=26, pady=(12, 0))

        tk.Button(win, text=t("open_preview"), command=self.show_preview,
                  font=("Microsoft YaHei UI", 10, "bold"), padx=14, pady=6,
                  bg="#1f6feb", fg="white", activebackground="#1858c4",
                  activeforeground="white", relief="flat").pack(anchor="w", padx=26,
                                                                pady=(10, 0))
        tk.Label(win, text=t("preview_note"), bg="#fafafa",
                 fg="#8a8a8a", font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=26,
                                                                    pady=(4, 0))

        folder_row = tk.Frame(win, bg="#fafafa")
        folder_row.pack(fill="x", padx=26, pady=(12, 0))
        tk.Label(folder_row, text=t("save_to"), bg="#fafafa", fg="#333333",
                 font=("Microsoft YaHei UI", 10)).pack(side="left")
        folder_label = tk.Label(folder_row, text=resolved_save_dir(self.cfg),
                                bg="#fafafa", fg="#0b57d0", font=("Microsoft YaHei UI", 10),
                                anchor="w")
        folder_label.pack(side="left", fill="x", expand=True)

        def change_folder():
            from tkinter import filedialog
            d = filedialog.askdirectory(parent=win, initialdir=resolved_save_dir(self.cfg))
            if d:
                self.cfg["save_dir"] = d
                save_config(self.cfg)
                folder_label.configure(text=d)

        tk.Button(folder_row, text=t("change"), command=change_folder,
                  font=("Microsoft YaHei UI", 9)).pack(side="right")

        fmt_row = tk.Frame(win, bg="#fafafa")
        fmt_row.pack(fill="x", padx=26, pady=(10, 0))
        tk.Label(fmt_row, text=t("fmt_label"), bg="#fafafa", fg="#333333",
                 font=("Microsoft YaHei UI", 10)).pack(side="left")
        var_fmt = tk.StringVar(
            value=t("fmt_jpeg") if str(self.cfg.get("image_format", "png")).lower()
            in ("jpg", "jpeg") else t("fmt_png"))
        var_q = tk.IntVar(value=max(1, min(100, int(
            self.cfg.get("jpeg_quality", 90) or 90))))

        def on_format():
            jpeg = var_fmt.get().startswith("JPEG")
            self.cfg["image_format"] = "jpeg" if jpeg else "png"
            save_config(self.cfg)
            qspin.configure(state="normal" if jpeg else "disabled")

        def on_quality():
            cur = max(1, min(100, int(self.cfg.get("jpeg_quality", 90) or 90)))
            try:
                v = int(var_q.get())
            except Exception:
                v = cur
            v = max(1, min(100, v))
            var_q.set(v)
            self.cfg["jpeg_quality"] = v
            save_config(self.cfg)

        combo = ttk.Combobox(fmt_row, textvariable=var_fmt, state="readonly",
                             values=(t("fmt_png"), t("fmt_jpeg")), width=15,
                             font=("Microsoft YaHei UI", 9))
        combo.pack(side="left", padx=(4, 0))
        combo.bind("<<ComboboxSelected>>", lambda e: on_format())
        tk.Label(fmt_row, text=t("quality_label"), bg="#fafafa", fg="#333333",
                 font=("Microsoft YaHei UI", 10)).pack(side="left", padx=(14, 0))
        qspin = tk.Spinbox(fmt_row, from_=1, to=100, width=4, textvariable=var_q,
                           command=on_quality, font=("Microsoft YaHei UI", 10),
                           justify="center")
        qspin.pack(side="left", padx=4)
        qspin.bind("<FocusOut>", lambda e: on_quality())
        qspin.bind("<Return>", lambda e: (on_quality(), win.focus_set()))
        qspin.configure(state="normal" if self.cfg.get("image_format", "png") in
                        ("jpg", "jpeg") else "disabled")

        checks = tk.Frame(win, bg="#fafafa")
        checks.pack(fill="x", padx=26, pady=(10, 0))
        var_auto = tk.BooleanVar(value=bool(self.cfg.get("autostart")))
        var_idle = tk.BooleanVar(value=bool(self.cfg.get("idle_sleep", True)))
        var_sound = tk.BooleanVar(value=bool(self.cfg.get("sound", True)))
        var_overlay = tk.BooleanVar(value=bool(self.cfg.get("overlay", True)))
        var_copy = tk.BooleanVar(value=bool(self.cfg.get("copy_clipboard", True)))
        var_minutes = tk.IntVar(value=max(1, min(60, int(
            self.cfg.get("idle_sleep_minutes", 3) or 3))))

        def on_auto():
            self.cfg["autostart"] = bool(var_auto.get())
            try:
                set_autostart(self.cfg["autostart"])
            except Exception:
                self.cfg["autostart"] = False
                var_auto.set(False)
                log("set autostart failed\n" + traceback.format_exc())
            save_config(self.cfg)
            self._refresh_tray()

        def on_minutes():
            cur = max(1, min(60, int(self.cfg.get("idle_sleep_minutes", 3) or 3)))
            try:
                v = int(var_minutes.get())
            except Exception:
                v = cur
            v = max(1, min(60, v))
            var_minutes.set(v)
            self.cfg["idle_sleep_minutes"] = v
            save_config(self.cfg)

        def on_idle():
            self.cfg["idle_sleep"] = bool(var_idle.get())
            save_config(self.cfg)
            if not self.cfg["idle_sleep"] and self.worker.sleeping:
                self.wake_gesture()
            self._refresh_tray()

        def on_sound():
            self.cfg["sound"] = bool(var_sound.get())
            save_config(self.cfg)

        def on_overlay():
            self.cfg["overlay"] = bool(var_overlay.get())
            save_config(self.cfg)
            if not self.cfg["overlay"]:
                self._hide_overlay()

        def on_copy():
            self.cfg["copy_clipboard"] = bool(var_copy.get())
            save_config(self.cfg)

        tk.Checkbutton(checks, text=t("autostart_chk"), variable=var_auto,
                       command=on_auto, bg="#fafafa",
                       font=("Microsoft YaHei UI", 10), anchor="w").pack(fill="x", pady=1)

        idle_row = tk.Frame(checks, bg="#fafafa")
        idle_row.pack(fill="x", pady=1)
        tk.Checkbutton(idle_row, text=t("idle_chk"),
                       variable=var_idle, command=on_idle, bg="#fafafa",
                       font=("Microsoft YaHei UI", 10), anchor="w").pack(side="left")
        minute_row = tk.Frame(checks, bg="#fafafa")
        minute_row.pack(fill="x", padx=(24, 0))
        tk.Label(minute_row, text=t("idle_wait"), bg="#fafafa", fg="#555555",
                 font=("Microsoft YaHei UI", 9)).pack(side="left")
        spin = tk.Spinbox(minute_row, from_=1, to=60, width=4,
                          textvariable=var_minutes, command=on_minutes,
                          font=("Microsoft YaHei UI", 10), justify="center")
        spin.pack(side="left", padx=4)
        spin.bind("<FocusOut>", lambda e: on_minutes())
        spin.bind("<Return>", lambda e: (on_minutes(), win.focus_set()))
        tk.Label(minute_row, text=t("idle_suffix"), bg="#fafafa",
                 fg="#555555", font=("Microsoft YaHei UI", 9)).pack(side="left")

        for text, var, cmd in (
                (t("sound_chk"), var_sound, on_sound),
                (t("copy_chk"), var_copy, on_copy),
                (t("overlay_chk"), var_overlay, on_overlay)):
            tk.Checkbutton(checks, text=text, variable=var, command=cmd,
                           bg="#fafafa", font=("Microsoft YaHei UI", 10),
                           anchor="w").pack(fill="x")

        tk.Frame(win, bg="#e6e6e6", height=1).pack(fill="x", padx=26, pady=(12, 0))
        btns = tk.Frame(win, bg="#fafafa")
        btns.pack(fill="x", padx=26, pady=12)
        tk.Button(btns, text=t("btn_help"), command=self.show_help,
                  font=("Microsoft YaHei UI", 9)).pack(side="left")
        tk.Button(btns, text=t("btn_about"), command=self.show_about,
                  font=("Microsoft YaHei UI", 9)).pack(side="left", padx=(8, 0))
        tk.Button(btns, text=t("btn_close"), command=lambda: close_settings(),
                  font=("Microsoft YaHei UI", 9), padx=10).pack(side="right")

        tk.Label(win, text=t("copyright"), bg="#fafafa", fg="#aaaaaa",
                 font=("Microsoft YaHei UI", 8)).pack(pady=(0, 10))

        def close_settings():
            on_minutes()
            if self.cfg.get("image_format", "png") in ("jpg", "jpeg"):
                on_quality()
            self.settings_win = None
            win.destroy()

        def tick():
            try:
                if not win.winfo_exists():
                    return
                status_label.configure(text=self._status_line())
                win.after(1000, tick)
            except Exception:
                return

        win.protocol("WM_DELETE_WINDOW", close_settings)
        tick()

    def show_about(self):
        from tkinter import messagebox
        parent = (self.settings_win if self.settings_win is not None
                  and self.settings_win.winfo_exists() else self.root)
        messagebox.showinfo(
            t("about_title", app=t("app_name")),
            t("about_body", app=t("app_name"), v=VERSION),
            parent=parent)

    # ---- 预览窗口

    def show_preview(self):
        tk = self.tk
        if self.worker.sleeping:
            self.wake_gesture()
        if self.preview_win is not None and self.preview_win.winfo_exists():
            self.preview_win.deiconify()
            self.preview_win.lift()
            self.worker.preview_ev.set()
            return
        win = tk.Toplevel(self.root)
        win.title(t("app_name") + t("prev_title"))
        win.geometry("800x600")
        win.configure(bg="#0f0f10")
        win.minsize(560, 420)
        self.preview_win = win

        self.preview_hint = tk.Label(
            win, text=t("prev_hint"), bg="#0f0f10", fg="#e6e6e6",
            font=("Microsoft YaHei UI", 12, "bold"), anchor="w", padx=14, pady=10)
        self.preview_hint.pack(fill="x")

        self.preview_canvas = tk.Canvas(win, bg="#000000", highlightthickness=0)
        self.preview_canvas.pack(fill="both", expand=True, padx=14)

        self.preview_meta = tk.Label(
            win, text="", bg="#0f0f10", fg="#9a9a9a",
            font=("Microsoft YaHei UI", 9), anchor="w", padx=14)
        self.preview_meta.pack(fill="x")

        self.preview_footer = tk.Label(
            win, text=t("prev_footer"),
            bg="#0f0f10", fg="#6f6f6f", font=("Microsoft YaHei UI", 9),
            anchor="w", padx=14, pady=8)
        self.preview_footer.pack(fill="x")

        def on_close():
            self.worker.preview_ev.clear()
            win.withdraw()

        win.protocol("WM_DELETE_WINDOW", on_close)
        self.worker.preview_ev.set()

    def _render_preview(self):
        if self.preview_win is None or not self.preview_win.winfo_exists():
            return
        if not self.preview_win.winfo_viewable():
            return
        if self.preview_canvas is None:
            return
        try:
            frame = self.frames.get_nowait()
        except queue.Empty:
            return
        try:
            import cv2
            from PIL import Image, ImageTk
            cw = max(200, self.preview_canvas.winfo_width())
            ch = max(150, self.preview_canvas.winfo_height())
            h, w = frame.shape[:2]
            scale = min(cw / w, ch / h)
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb).resize((nw, nh), Image.BILINEAR)
            self.preview_img = ImageTk.PhotoImage(img)
            self.preview_canvas.delete("all")
            self.preview_canvas.create_image(cw // 2, ch // 2,
                                             image=self.preview_img, anchor="center")
            st = self.status
            colors = {"ready": "#7ef0a1", "hold": "#f0d264", "far": "#f0d264",
                      "near": "#f0d264", "cam": "#ff9d9d", "prepare": "#c9c9c9",
                      "paused": "#8a8a8a", "cool": "#9ab8ff", "idle": "#d8d8d8",
                      "sleep": "#8a8a8a"}
            self.preview_hint.configure(text=st.get("text", ""),
                                        fg=colors.get(st.get("state"), "#e6e6e6"))
            ext = st.get("ext", -1)
            ext_txt = ("%d/4" % ext) if ext >= 0 else "-"
            self.preview_meta.configure(
                text=t("prev_meta", state=st.get("state", "-"), palm=st.get("palm", 0),
                       ext=ext_txt, cool=self.cfg.get("cooldown_seconds", 2.0)))
        except Exception:
            log("preview render failed\n" + traceback.format_exc())

    # ---- 首次向导

    def show_wizard(self):
        tk = self.tk
        win = tk.Toplevel(self.root)
        win.title(t("app_name") + t("wiz_title_suffix"))
        win.resizable(False, False)
        win.configure(bg="#fafafa")
        w, h = 580, 490
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        win.geometry("%dx%d+%d+%d" % (w, h, (sw - w) // 2, (sh - h) // 2 - 40))

        title = tk.Label(win, text=t("app_name"), bg="#fafafa", fg="#1a1a1a",
                         font=("Microsoft YaHei UI", 18, "bold"))
        title.pack(anchor="w", padx=26, pady=(22, 2))
        sub = tk.Label(win, text=t("wiz_sub"), bg="#fafafa",
                       fg="#666666", font=("Microsoft YaHei UI", 10))
        sub.pack(anchor="w", padx=26)

        body = tk.Label(
            win, justify="left", bg="#fafafa", fg="#333333",
            font=("Microsoft YaHei UI", 10),
            text=t("wiz_body"))
        body.pack(anchor="w", padx=26, pady=(16, 10))

        folder_row = tk.Frame(win, bg="#fafafa")
        folder_row.pack(fill="x", padx=26)
        tk.Label(folder_row, text=t("wiz_save_to"), bg="#fafafa", fg="#333333",
                 font=("Microsoft YaHei UI", 10)).pack(side="left")
        folder_label = tk.Label(folder_row, text=resolved_save_dir(self.cfg),
                                bg="#fafafa", fg="#0b57d0",
                                font=("Microsoft YaHei UI", 10), anchor="w")
        folder_label.pack(side="left", fill="x", expand=True)

        def change_folder():
            from tkinter import filedialog
            d = filedialog.askdirectory(parent=win, initialdir=resolved_save_dir(self.cfg))
            if d:
                self.cfg["save_dir"] = d
                save_config(self.cfg)
                folder_label.configure(text=d)

        tk.Button(folder_row, text=t("change"), command=change_folder,
                  font=("Microsoft YaHei UI", 9)).pack(side="right")

        var_auto = tk.BooleanVar(value=bool(self.cfg.get("autostart")))
        chk = tk.Checkbutton(win, text=t("autostart_chk"), variable=var_auto,
                             bg="#fafafa", font=("Microsoft YaHei UI", 10))
        chk.pack(anchor="w", padx=26, pady=(12, 0))

        btns = tk.Frame(win, bg="#fafafa")
        btns.pack(fill="x", padx=26, pady=(26, 10))

        def done():
            self.cfg["first_run_done"] = True
            self.cfg["autostart"] = bool(var_auto.get())
            save_config(self.cfg)
            try:
                set_autostart(self.cfg["autostart"])
            except Exception:
                log("set autostart failed\n" + traceback.format_exc())
            win.destroy()
            self._refresh_tray()
            self._notify(t("wiz_notify"))

        tk.Button(btns, text=t("wiz_try"), command=self.show_preview,
                  font=("Microsoft YaHei UI", 10), padx=12, pady=6).pack(side="left")
        tk.Button(btns, text=t("wiz_done"), command=done,
                  font=("Microsoft YaHei UI", 10, "bold"), padx=14, pady=6,
                  bg="#1f6feb", fg="white", activebackground="#1858c4",
                  activeforeground="white", relief="flat").pack(side="right")

        win.protocol("WM_DELETE_WINDOW", done)

    # ---- 菜单动作

    def toggle_enabled(self):
        self.cfg["enabled"] = not self.cfg.get("enabled", True)
        save_config(self.cfg)
        self.worker.set_enabled(self.cfg["enabled"])
        self._hide_overlay()
        self._refresh_tray()

    def wake_gesture(self):
        was_sleeping = self.worker.sleeping
        if not self.cfg.get("enabled", True):
            self.cfg["enabled"] = True
            save_config(self.cfg)
            self.worker.set_enabled(True)
            self._refresh_tray()
        self.worker.wake()
        self._refresh_tray()
        if was_sleeping:
            self._flash(t("flash_wake"), 1.2, "#7ef0a1")

    def toggle_idle_sleep(self):
        self.cfg["idle_sleep"] = not self.cfg.get("idle_sleep", True)
        save_config(self.cfg)
        if not self.cfg["idle_sleep"] and self.worker.sleeping:
            self.wake_gesture()
        self._refresh_tray()

    def toggle_autostart(self):
        self.cfg["autostart"] = not self.cfg.get("autostart", False)
        try:
            set_autostart(self.cfg["autostart"])
        except Exception:
            self.cfg["autostart"] = False
            log("set autostart failed\n" + traceback.format_exc())
        save_config(self.cfg)
        self._refresh_tray()

    def open_folder(self):
        d = resolved_save_dir(self.cfg)
        try:
            os.makedirs(d, exist_ok=True)
            os.startfile(d)
        except Exception:
            log("open folder failed\n" + traceback.format_exc())

    def choose_folder(self):
        from tkinter import filedialog
        d = filedialog.askdirectory(parent=self.root,
                                    initialdir=resolved_save_dir(self.cfg))
        if d:
            self.cfg["save_dir"] = d
            save_config(self.cfg)

    def show_help(self):
        from tkinter import messagebox
        messagebox.showinfo(
            t("app_name"),
            t("help_body", dir=resolved_save_dir(self.cfg),
              m=float(self.cfg.get("idle_sleep_minutes", 3) or 3)),
            parent=self.root)

    def repair(self):
        from tkinter import messagebox
        if FROZEN:
            messagebox.showinfo(
                t("app_name"),
                t("repair_portable"),
                parent=self.root)
            return
        if not messagebox.askyesno(t("app_name"),
                                   t("repair_confirm"),
                                   parent=self.root):
            return
        base = ""
        try:
            with open(MARKER_PATH, "r", encoding="utf-8") as f:
                base = (json.load(f) or {}).get("base") or ""
        except Exception:
            pass
        try:
            if os.path.exists(MARKER_PATH):
                os.remove(MARKER_PATH)
        except Exception:
            pass
        if not base or not os.path.exists(base):
            messagebox.showinfo(t("app_name"),
                                t("repair_no_base"),
                                parent=self.root)
            return
        try:
            subprocess.Popen([base, SCRIPT_PATH],
                             creationflags=CREATE_NO_WINDOW, close_fds=True,
                             cwd=os.path.dirname(SCRIPT_PATH))
        except Exception:
            log("repair relaunch failed\n" + traceback.format_exc())
        self.quit()

    def quit(self):
        try:
            self.worker.stop()
        except Exception:
            pass
        try:
            self.hotkey.stop()
        except Exception:
            pass
        self.root.destroy()

    def run(self):
        try:
            self.root.mainloop()
        finally:
            self.worker.stop()
            try:
                self.icon.stop()
            except Exception:
                pass


# ---------------------------------------------------------------- 环境自举

def is_venv_runtime():
    try:
        return (os.path.normcase(os.path.realpath(sys.prefix)) ==
                os.path.normcase(os.path.realpath(VENV_DIR)))
    except Exception:
        return False


def venv_python(console=True):
    return os.path.join(VENV_DIR, "Scripts", "python.exe" if console else "pythonw.exe")


def venv_ready():
    return os.path.exists(venv_python(False)) and os.path.exists(MARKER_PATH)


def relaunch_in_venv(args=()):
    exe = venv_python(False)
    if not os.path.exists(exe):
        exe = venv_python(True)
    subprocess.Popen([exe, SCRIPT_PATH] + list(args),
                     creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
                     close_fds=True, cwd=os.path.dirname(SCRIPT_PATH))


def find_base_python():
    exe = sys.executable
    d = os.path.dirname(exe)
    console = os.path.join(d, "python.exe")
    return console if os.path.exists(console) else exe


def run_hidden(cmd, env=None, timeout=None):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env=env, timeout=timeout, creationflags=CREATE_NO_WINDOW)
        return p.returncode, (p.stdout or b"").decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)


def bootstrap(args):
    import tkinter as tk
    from tkinter import messagebox

    ensure_dirs()
    try:
        lang = None
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, encoding="utf-8") as f:
                lang = (json.load(f) or {}).get("language")
        set_language(lang or system_language())
    except Exception:
        set_language(system_language())
    if venv_ready():
        relaunch_in_venv(args)
        return

    try:
        shutil.rmtree(VENV_DIR, ignore_errors=True)
    except Exception:
        pass

    base_py = find_base_python()
    q = queue.Queue()
    state = {"installing": False, "failed": False}

    root = tk.Tk()
    root.title(APP_NAME + t("boot_title"))
    root.resizable(False, False)
    root.configure(bg="#fafafa")
    W, H = 620, 440
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry("%dx%d+%d+%d" % (W, H, (sw - W) // 2, (sh - H) // 2 - 40))

    welcome = tk.Frame(root, bg="#fafafa")
    progress = tk.Frame(root, bg="#fafafa")

    def show(frame):
        for f in (welcome, progress):
            f.pack_forget()
        frame.pack(fill="both", expand=True)

    # 欢迎页
    tk.Label(welcome, text=APP_NAME, bg="#fafafa", fg="#1a1a1a",
             font=("Microsoft YaHei UI", 18, "bold")).pack(anchor="w", padx=26, pady=(24, 2))
    tk.Label(welcome, bg="#fafafa", fg="#333333", justify="left", wraplength=560,
             font=("Microsoft YaHei UI", 10),
             text=t("boot_body", dir=APP_DIR)).pack(anchor="w", padx=26, pady=12)
    tk.Label(welcome, bg="#fafafa", fg="#888888", font=("Microsoft YaHei UI", 9),
             text=t("boot_hint")).pack(anchor="w", padx=26)

    start_btn = tk.Button(welcome, text=t("boot_start"),
                          font=("Microsoft YaHei UI", 10, "bold"),
                          padx=16, pady=8, bg="#1f6feb", fg="white",
                          activebackground="#1858c4", activeforeground="white",
                          relief="flat")
    start_btn.pack(anchor="e", padx=26, pady=22)

    # 进度页
    tk.Label(progress, text=t("boot_installing"), bg="#fafafa", fg="#1a1a1a",
             font=("Microsoft YaHei UI", 12, "bold")).pack(anchor="w", padx=24, pady=(20, 6))
    logbox = tk.Text(progress, height=15, width=80, bg="#111112", fg="#cfcfcf",
                     font=("Consolas", 9), relief="flat", state="disabled")
    logbox.pack(fill="both", expand=True, padx=24)
    bar = tk.Frame(progress, bg="#dddddd", height=6)
    bar.pack(fill="x", padx=24, pady=(8, 0))
    tail = tk.Frame(bar, bg="#1f6feb", height=6, width=10)
    tail.place(x=0, y=0, relheight=1.0)
    status_lbl = tk.Label(progress, text=t("boot_preparing"), bg="#fafafa", fg="#666666",
                          font=("Microsoft YaHei UI", 9), anchor="w")
    status_lbl.pack(fill="x", padx=24, pady=4)

    btns = tk.Frame(progress, bg="#fafafa")
    btns.pack(fill="x", padx=24, pady=(2, 12))
    retry_btn = tk.Button(btns, text=t("boot_retry"), font=("Microsoft YaHei UI", 9),
                          padx=10, pady=4, state="disabled")
    retry_btn.pack(side="right")
    exit_btn = tk.Button(btns, text=t("boot_quit"), font=("Microsoft YaHei UI", 9),
                         padx=10, pady=4, command=lambda: root.destroy())
    exit_btn.pack(side="right", padx=(0, 8))

    def append_log(s):
        logbox.configure(state="normal")
        logbox.insert("end", s + "\n")
        if int(logbox.index("end-1c").split(".")[0]) > 600:
            logbox.delete("1.0", "200.0")
        logbox.see("end")
        logbox.configure(state="disabled")

    def set_progress(pct):
        tail.place_configure(relwidth=max(0.02, min(1.0, pct)))

    def install_worker():
        state["installing"] = True
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        env["PIP_PROGRESS_BAR"] = "off"
        env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"

        q.put(("line", t("boot_creating")))
        rc, out = run_hidden([base_py, "-m", "venv", VENV_DIR], env=env)
        if rc != 0:
            q.put(("fail", t("boot_venv_failed", out=out[-800:])))
            return
        py = venv_python(True)
        q.put(("line", t("boot_env_ready", path=VENV_DIR)))
        q.put(("progress", 0.05))

        mirrors = [
            (t("boot_mirror_default"), []),
            (t("boot_mirror_tsinghua"), ["-i", "https://pypi.tuna.tsinghua.edu.cn/simple"]),
            (t("boot_mirror_aliyun"), ["-i", "https://mirrors.aliyun.com/pypi/simple/"]),
        ]
        last_err = ""
        ok = False
        for name, extra in mirrors:
            if not state.get("installing"):
                return
            q.put(("line", t("boot_installing_via", name=name)))
            cmd = [py, "-m", "pip", "install", "--no-input",
                   "--disable-pip-version-check", "--no-warn-script-location",
                   "--retries", "3", "--timeout", "60"] + extra + RUNTIME_PINS
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, env=env,
                                     creationflags=CREATE_NO_WINDOW)
                for raw in p.stdout:
                    if not state.get("installing"):
                        p.kill()
                        return
                    line = raw.decode("utf-8", "replace").replace("\r", "").strip()
                    if line:
                        q.put(("line", line))
                        if line.lower().startswith(("requirement already", "successfully installed")):
                            q.put(("progress", 0.75))
                rc = p.wait()
            except Exception as e:
                rc = -1
                last_err = str(e)
            if rc == 0:
                ok = True
                break
            last_err = t("boot_pip_rc", rc=rc)
            q.put(("line", t("boot_mirror_failed", name=name)))

        if not ok:
            q.put(("fail", t("boot_install_failed", err=last_err)))
            return

        q.put(("progress", 0.85))
        q.put(("line", t("boot_verifying")))
        rc, out = run_hidden([py, "-c", "import mediapipe, cv2, PIL, pystray; print('ok')"],
                             env=env, timeout=300)
        if rc != 0 or "ok" not in out:
            q.put(("fail", t("boot_verifying_failed", out=out[-800:])))
            return
        try:
            with open(MARKER_PATH, "w", encoding="utf-8") as f:
                json.dump({"base": base_py, "version": VERSION, "created": time.time()},
                          f, ensure_ascii=False)
        except Exception as e:
            q.put(("fail", t("boot_marker_failed", err=e)))
            return
        q.put(("progress", 1.0))
        q.put(("done", None))

    def start_install():
        if state["installing"]:
            return
        state["failed"] = False
        state["installing"] = True
        show(progress)
        start_btn.configure(state="disabled")
        append_log(t("boot_begin"))
        threading.Thread(target=install_worker, daemon=True).start()

    start_btn.configure(command=start_install)

    def retry():
        state["installing"] = False
        start_install()

    retry_btn.configure(command=retry)

    def on_close():
        if state["installing"] and not state["failed"]:
            if not messagebox.askyesno(APP_NAME, t("boot_confirm_quit"), parent=root):
                return
            state["installing"] = False
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    def poll():
        try:
            while True:
                kind, payload = q.get_nowait()
                if kind == "line":
                    append_log(payload)
                    status_lbl.configure(text=payload[:60])
                elif kind == "progress":
                    set_progress(payload)
                elif kind == "fail":
                    state["installing"] = False
                    state["failed"] = True
                    append_log("")
                    append_log(">>> " + payload)
                    status_lbl.configure(text=t("boot_failed_retry"))
                    retry_btn.configure(state="normal")
                    messagebox.showerror(APP_NAME, payload, parent=root)
                elif kind == "done":
                    state["installing"] = False
                    status_lbl.configure(text=t("boot_done"))
                    append_log(t("boot_done"))
                    root.after(600, lambda: (relaunch_in_venv(args), root.destroy()))
        except queue.Empty:
            pass
        root.after(80, poll)

    show(welcome)
    root.after(80, poll)
    root.mainloop()


# ---------------------------------------------------------------- 入口

def run_app(args):
    ensure_dirs()
    cfg = load_config()
    set_language(cfg.get("language") or system_language())
    if create_singleton() is None:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo(t("app_name"), t("already_running"), parent=r)
        r.destroy()
        return
    try:
        app = App(cfg,
                  autostart="--autostart" in args,
                  preview="--preview" in args)
    except Exception:
        log("app init failed\n" + traceback.format_exc())
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror(t("app_name"), t("start_failed") + LOG_PATH, parent=r)
        r.destroy()
        return
    app.run()


# ---------------------------------------------------------------- 离线自检

def _selftest_hand(open_hand, scale=1.0):
    wrist_y = 0.80
    spots = {"i": (0.44, 0.635), "m": (0.50, 0.615),
             "r": (0.56, 0.635), "p": (0.61, 0.66)}
    layout = (("i", 5), ("m", 9), ("r", 13), ("p", 17))
    pts = [[0.0, 0.0, 0.0] for _ in range(21)]
    pts[0] = [0.50, wrist_y, 0.0]
    pts[1], pts[2], pts[3], pts[4] = [0.45, 0.74, 0], [0.41, 0.70, 0], [0.38, 0.66, 0], [0.35, 0.62, 0]
    for name, base in layout:
        x, y = spots[name]
        pts[base] = [x, y, 0.0]
        offs = ([(0, -0.045), (0, -0.095), (0, -0.155)] if open_hand
                else [(0, -0.02), (0, 0.02), (0, 0.05)])
        for k, (dx, dy) in enumerate(offs):
            pts[base + 1 + k] = [x + dx, y + dy, 0.0]
    for p in pts:
        p[0] = 0.5 + (p[0] - 0.5) * scale
        p[1] = wrist_y + (p[1] - wrist_y) * scale
    return pts


def run_selftest():
    W, H, DT = 640, 480, 1.0 / 30.0
    ok = True

    def check(name, cond):
        nonlocal ok
        print(("PASS  " if cond else "FAIL  ") + name)
        if not cond:
            ok = False

    # 1. 掌心停住 -> 就绪 -> 握拳截图
    eng = GestureEngine(default_config())
    t = 0.0
    events = []
    for _ in range(45):
        st, ev = eng.update(_selftest_hand(True), W, H, t)
        events += ev
        t += DT
    check("张开手掌停住后进入就绪", "ready" in events)
    fires = []
    for _ in range(4):
        st, ev = eng.update(_selftest_hand(False), W, H, t)
        fires += ev
        t += DT
    check("握拳触发一次截图", fires.count("fire") == 1)

    # 2. 直接握拳不应触发
    eng2 = GestureEngine(default_config())
    t2 = 0.0
    evs = []
    for _ in range(10):
        st, ev = eng2.update(_selftest_hand(False), W, H, t2)
        evs += ev
        t2 += DT
    check("直接握拳不会截图（两段式确认）", "fire" not in evs and "ready" not in evs)

    # 3. 太远/太近不进入就绪
    eng3 = GestureEngine(default_config())
    t3 = 0.0
    evs = []
    for _ in range(45):
        st, ev = eng3.update(_selftest_hand(True, scale=0.2), W, H, t3)
        evs += ev
        t3 += DT
    check("手掌太远时不进入就绪", "ready" not in evs)
    eng4 = GestureEngine(default_config())
    t4 = 0.0
    evs = []
    for _ in range(45):
        st, ev = eng4.update(_selftest_hand(True, scale=4.5), W, H, t4)
        evs += ev
        t4 += DT
    check("手掌太近时不进入就绪", "ready" not in evs)

    # 4. 冷却期内不重复触发，冷却后可再次触发
    eng5 = GestureEngine(default_config())
    t5 = 0.0
    evs = []
    for _ in range(45):
        st, ev = eng5.update(_selftest_hand(True), W, H, t5)
        evs += ev
        t5 += DT
    for _ in range(4):
        st, ev = eng5.update(_selftest_hand(False), W, H, t5)
        evs += ev
        t5 += DT
    first_fire_at = t5
    during = []
    for _ in range(30):
        st, ev = eng5.update(_selftest_hand(True), W, H, t5)
        during += ev
        t5 += DT
    check("冷却期内不重复截图", "fire" not in during)
    after = []
    for _ in range(90):
        st, ev = eng5.update(_selftest_hand(True), W, H, t5)
        after += ev
        t5 += DT
    check("冷却结束后张开手掌可再次就绪", "ready" in after)
    fires2 = []
    for _ in range(4):
        st, ev = eng5.update(_selftest_hand(False), W, H, t5)
        fires2 += ev
        t5 += DT
    check("冷却后可再次截图", fires2.count("fire") == 1)

    # 5. 手离开后回到空闲
    eng6 = GestureEngine(default_config())
    t6 = 0.0
    for _ in range(45):
        eng6.update(_selftest_hand(True), W, H, t6)
        t6 += DT
    for _ in range(24):
        eng6.update(None, W, H, t6)
        t6 += DT
    check("手离开后回到空闲", eng6.state == "idle")

    # 6. 空闲省电与图片格式
    cfgi = default_config()
    check("空闲计时剩余 1 秒", idle_seconds_left(cfgi, 0.0, 179.0) == 1.0)
    check("空闲到点可触发", idle_seconds_left(cfgi, 0.0, 181.0) == 0.0)
    cfgi["idle_sleep"] = False
    check("关闭空闲省电后不计时", idle_seconds_left(cfgi, 0.0, 9999.0) == -1.0)
    check("JPEG 扩展名与格式", image_ext_and_format("jpeg") == (".jpg", "JPEG"))
    check("PNG 扩展名与格式", image_ext_and_format("png") == (".png", "PNG"))

    print("")
    print("SELFTEST " + ("OK" if ok else "FAILED"))
    return 0 if ok else 1


def ensure_streams():
    # pythonw 下 stdout/stderr 为 None，部分组件写日志会报错，这里兜底
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            try:
                setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
            except Exception:
                pass


def bundled_model_candidates():
    if not FROZEN:
        return []
    cands = [os.path.join(BASE_DIR, "hand_landmarker.task"),
             os.path.join(BASE_DIR, "_internal", "hand_landmarker.task")]
    meipass = getattr(sys, "_MEIPASS", "")
    if meipass:
        cands.append(os.path.join(meipass, "hand_landmarker.task"))
    return cands


def prepare_bundled_model():
    if os.path.exists(MODEL_PATH):
        return
    for p in bundled_model_candidates():
        if os.path.exists(p) and os.path.getsize(p) > 1000000:
            try:
                ensure_dirs()
                shutil.copy2(p, MODEL_PATH)
                return
            except Exception:
                log("copy bundled model failed\n" + traceback.format_exc())


def run_selfcheck():
    ok = True
    checks = []
    try:
        import cv2  # noqa: F401
        import pystray  # noqa: F401
        from PIL import Image  # noqa: F401
        checks.append(("modules", True))
    except Exception:
        log("selfcheck import failed\n" + traceback.format_exc())
        checks.append(("modules", False))
    model_ok = os.path.exists(MODEL_PATH) and os.path.getsize(MODEL_PATH) > 1000000
    checks.append(("model", model_ok))
    if model_ok:
        try:
            ht = HandTracker()
            if ht.needs_model():
                checks.append(("landmarker", False))
            else:
                ht._create_landmarker()
                checks.append(("landmarker", True))
        except Exception:
            log("selfcheck landmarker failed\n" + traceback.format_exc())
            checks.append(("landmarker", False))
    for name, cond in checks:
        print(("PASS  " if cond else "FAIL  ") + name)
        ok = ok and cond
    log("selfcheck " + repr(checks))
    return 0 if ok else 1


def main():
    ensure_streams()
    if "--selftest" in sys.argv:
        sys.exit(run_selftest())
    if not IS_WIN:
        sys.stderr.write("仅支持 Windows。\n")
        sys.exit(1)
    args = [a for a in sys.argv[1:] if a not in ("--selftest", "--selfcheck")]
    dpi_aware()
    log("start args=%s python=%s frozen=%s" % (args, sys.executable, FROZEN))
    if FROZEN:
        prepare_bundled_model()
        if "--selfcheck" in sys.argv:
            sys.exit(run_selfcheck())
        run_app(args)
    elif is_venv_runtime():
        run_app(args)
    else:
        bootstrap(args)


if __name__ == "__main__":
    main()
