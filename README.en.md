# GrabShot

A gesture-driven screenshot tool for Windows: hold an open palm toward the camera for about one second, then make a fist, and GrabShot captures the entire screen. Camera frames are processed in memory only — no recording, no files, no uploads.

Windows 10 / 11 (64-bit) · portable · Chinese/English UI · Apache-2.0

[中文说明](README.md)

## Features

- Two-stage gesture (hold open palm, then fist) to avoid accidental captures; a direct fist or a wave does nothing
- Lives in the system tray; double-click the icon for Settings; the camera preview opens only from Settings
- Chinese and English UI, switchable live in Settings; the first launch follows the Windows display language
- Idle power save turns the camera off after a configurable period (1–60 min); Ctrl+Alt+G wakes it globally
- PNG (lossless) or JPEG (quality 1–100) output
- Each screenshot is also copied to the clipboard automatically, ready to paste into chats or documents (can be turned off in Settings)
- The portable build bundles the offline hand model — unzip and run, nothing written to system folders, no service installed

## Download

Get `GrabShot_1.0.1_windows_x64.zip` from GitHub Releases and double-click `GrabShot.exe` after unzipping. See `README.txt` (Chinese) and `README.en.txt` (English) inside the package for full instructions.

## Run from source

Requires Windows 10/11 64-bit and Python 3.13.

```bat
python GrabShot.pyw
```

On first launch it creates an isolated runtime in `%LOCALAPPDATA%\HandGrabScreenshot`, installs the pinned packages from `requirements.txt` and downloads the hand model (SHA-256 verified). This needs network access once; afterwards it works offline.

## Build the portable version

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Python .venv\Scripts\python.exe
```

The output goes to `GrabShot_绿色版\` (an existing `data\` settings folder is preserved). Options:

- `-Zip`: also create `release\GrabShot_1.0.1_windows_x64.zip`
- `-ModelPath <file>`: use a local model file (still SHA-256 verified)

The model is cached at `.cache\hand_landmarker.task`; the build script downloads and verifies it.

## Self-test

- `python GrabShot.pyw --selftest`: offline gesture-geometry and state-machine tests, no camera needed.
- `GrabShot.exe --selfcheck`: checks imports, model and landmarker; the windowed exe prints nothing but exits with code 0 on success.

## How it works

1. The camera captures 640×480 frames, mirrored for intuitive use.
2. MediaPipe HandLandmarker produces 21 hand landmarks on the local CPU.
3. Geometry rules estimate distance from palm size, check finger extension (ratio 1.18) and fingertip direction.
4. A two-stage state machine: an open palm held for ~0.8 s becomes "Ready"; two consecutive fist frames then trigger a capture, followed by a 2 s cooldown.
5. The top hint bar is hidden, the app waits 140 ms, then Pillow ImageGrab captures the whole desktop and saves PNG or JPEG; the image is also copied to the Windows clipboard by default (can be turned off in Settings).

Idle power save releases the camera after a long period without a hand; the tray shows "Power saving". The release README documents parameters and troubleshooting in more detail.

## Known issue

- The gesture detector occasionally misfires: with no palm in view, the top hint may still briefly show “Keep your palm toward the camera…” or “Ready”. The cause has not been identified and the issue is not fixed yet; it is under investigation for a future release. If the hints become frequent, pause gestures from the tray menu for now.

## Privacy and caveats

- Frames are processed in memory only; no video is recorded, stored or uploaded.
- Network is used only to install dependencies and download the model when running from source. The portable build includes the model and works fully offline.
- A capture covers the entire screen and may contain private content (chats, email); mind where screenshots are stored and shared.

## Repository layout

```
GrabShot.pyw              main program (single file)
packaging/                release READMEs, icon, Windows version resource
scripts/build.ps1         portable build script
licenses/                 full third-party license texts
LICENSE                   Apache License 2.0
NOTICE                    copyright and attribution
THIRD_PARTY_NOTICES.md    third-party component list
requirements.txt          pinned runtime dependencies
requirements-dev.txt      build dependencies
```

## License

Licensed under the [Apache License 2.0](LICENSE). Copyright 2026 niangao.

The portable build bundles MediaPipe, OpenCV, NumPy, Pillow, pystray, Tcl/Tk and the Python runtime. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [licenses/](licenses/) for details.

GrabShot is an independent project, not affiliated with Huawei or Google, and uses no trademark assets of theirs.
