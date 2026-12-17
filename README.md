# GrabShot

隔空手势截图工具：对着摄像头张开手掌停稳约 1 秒，再握拳一抓，自动截取整个屏幕。摄像头画面只在本机内存中逐帧处理，不录像、不写盘、不上传。

Windows 10 / 11（64 位）· 绿色免安装 · 中英文界面 · Apache-2.0

[English README](README.en.md)

## 功能

- 两段式手势（张开停稳 → 握拳），避免误触；直接握拳、挥手不会触发
- 常驻系统托盘，双击图标进设置；摄像头预览只能从设置页显式打开
- 中英文界面，设置页即时切换；首次启动按 Windows 显示语言自动选择
- 空闲省电：一段时间无手自动关闭摄像头（1–60 分钟可调），Ctrl+Alt+G 全局唤醒
- 截图格式 PNG（无损）或 JPEG（质量 1–100 可调）
- 截图保存后自动复制到剪贴板，可直接粘贴到聊天或文档（可在设置页关闭）
- 绿色版内置离线手部模型，解压即用，不写系统目录、不装服务

## 下载

在 GitHub Releases 下载 `GrabShot_1.0.1_windows_x64.zip`，解压后双击 `GrabShot.exe` 即可。详细使用说明见包内 `README.txt`（中文）和 `README.en.txt`（英文）。

## 从源码运行

需要 Windows 10/11 64 位和 Python 3.13。

```bat
python GrabShot.pyw
```

首次运行会在 `%LOCALAPPDATA%\HandGrabScreenshot` 建立独立运行环境，自动安装 `requirements.txt` 中锁定版本的依赖，并下载手部模型（校验 SHA-256）。此过程需要联网一次；之后离线可用。

## 构建绿色版

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Python .venv\Scripts\python.exe
```

产物写入 `GrabShot_绿色版\`（保留已有的 `data\` 设置目录）。附加参数：

- `-Zip`：同时生成 `release\GrabShot_1.0.1_windows_x64.zip`
- `-ModelPath <文件>`：使用本地模型文件（仍会校验 SHA-256）

模型缓存在 `.cache\hand_landmarker.task`，构建脚本会自动下载并校验。

## 自检

- `python GrabShot.pyw --selftest`：离线运行手势几何与状态机测试，不需要摄像头。
- `GrabShot.exe --selfcheck`：检查依赖、模型和识别器；窗口程序无输出，成功时退出码为 0。

## 工作原理

1. 摄像头以 640×480 取帧并做镜像；
2. MediaPipe HandLandmarker 在本机 CPU 上输出 21 个手部关键点；
3. 几何规则判断手掌大小（估算距离）、手指伸展比例（1.18）和指尖方向；
4. 两段式状态机：张开手掌停稳约 0.8 秒进入“已就绪”，随后连续 2 帧握拳才触发，冷却 2 秒；
5. 隐藏顶部提示条并等待 140 毫秒，再用 Pillow ImageGrab 截取整个桌面，按设置保存为 PNG 或 JPEG，并默认把图片复制到 Windows 剪贴板（可在设置里关闭）。

空闲省电会在长时间无手时释放摄像头，托盘显示“省电中”。更详细的说明（含参数与故障排查）在发布包的 README 中。

## 已知问题

- 手势检测存在偶发误判：画面中并没有手掌时，顶部也偶尔会短暂显示“保持掌心朝镜头…”或“已就绪”提示。该问题原因尚未查明，暂时未解决，后续版本继续排查。如果提示频繁，可先用托盘菜单暂停手势。

## 隐私与注意事项

- 视频帧只在内存中处理，不录像、不保存、不上传。
- 只有两处联网：源码首次运行时安装依赖、下载模型。绿色版已含模型，可完全离线。
- 截图保存的是整个屏幕，可能包含聊天记录、邮件等敏感内容，请注意保存目录和分享范围。

## 目录结构

```
GrabShot.pyw              主程序（单文件）
packaging/                发布包 README、图标、Windows 版本资源
scripts/build.ps1         构建绿色版
licenses/                 第三方许可证全文
LICENSE                   Apache License 2.0
NOTICE                    版权与归属声明
THIRD_PARTY_NOTICES.md    第三方组件清单
requirements.txt          运行时依赖（锁定版本）
requirements-dev.txt      构建依赖
```

## 许可证

以 [Apache License 2.0](LICENSE) 授权，版权 2026 niangao。

绿色版包含 MediaPipe、OpenCV、NumPy、Pillow、pystray、Tcl/Tk、Python 运行时等第三方组件，清单见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)，许可证全文见 [licenses/](licenses/)。

GrabShot 是独立项目，与华为、Google 无关联，也未使用其商标素材。
