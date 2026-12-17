GrabShot 1.0.1
Copyright niangao. All rights reserved.

Capture screenshots with a hand gesture: hold your open palm toward the camera
for about 1 second, then make a fist to grab — the whole screen is captured.
Camera frames are processed in memory on this device only.
Nothing is recorded or uploaded.

Chinese README: README.txt
(The app UI is bilingual — switch between Chinese and English in Settings.)


1. Requirements
------------------------------------------------------------
Windows 10 / 11, 64-bit.
Portable: no Python or other software to install. The whole folder can be
moved anywhere.


2. How it works
------------------------------------------------------------
1) Camera capture
   The app opens the webcam and reads frames at 640x480, about 30 fps,
   mirrored left-to-right so the preview feels like looking in a mirror.

2) Hand landmark detection
   A bundled MediaPipe hand model (hand_landmarker) finds 21 landmarks of the
   palm, wrist and five fingers in every frame. The model runs entirely on the
   local CPU (about 9 ms per frame). No network is needed and no frame is saved.

3) Gesture logic: geometry rules + two-stage state machine
   Recognition is rule-based, not trained:
   - Palm size (pixel distance from wrist to middle-finger base) estimates
     distance; it must be roughly 25-340 px (about 40-70 cm from the camera).
     Too far or too close is ignored.
   - A finger counts as extended when the fingertip-to-wrist distance is more
     than 1.18x the knuckle-to-wrist distance.
   - The middle fingertip clearly above the wrist means "fingers pointing up".
   - At least 3 of 4 fingers extended with fingers up means "open palm".
   To avoid accidental triggers, two steps are required:
   - Step 1: open palm held steady for about 0.8 s -> "Ready" (shown on screen);
   - Step 2: while ready, make a fist for 2 consecutive frames -> capture.
   After a capture there is a 2-second cooldown so one gesture cannot fire
   multiple shots. Moving the hand away for about half a second returns to
   idle, so a direct fist or a wave never captures.

4) Capturing
   On trigger the top status bar is hidden first; after 140 ms (confirmed gone
   from the screen) Windows screen capture runs (Pillow ImageGrab, full desktop
   across multiple monitors) and saves as PNG (lossless) or JPEG (adjustable
   quality), with a timestamped file name. The image is also copied to the
   Windows clipboard by default, ready to paste into chats or documents
   (can be turned off in Settings).

5) When the camera is on
   The camera is only open while gestures are enabled. Pausing gestures or
   entering idle power save (default: 3 minutes with no hand, adjustable in
   Settings) releases the camera and its indicator light turns off.
   Wake with the global hotkey Ctrl+Alt+G, the tray menu, or by opening the
   camera preview.

6) What it is made of
   Python + MediaPipe + OpenCV + Pillow + pystray + Tkinter, living in the
   system tray; windows appear only when needed. Frames are processed in
   memory frame by frame — no recording, no disk writes, no upload. The
   portable build bundles the Python runtime, dependencies and the hand model
   inside the program folder; the data folder holds settings, logs and a model
   copy.


3. Getting started
------------------------------------------------------------
1. Double-click "GrabShot.exe".
2. On first launch a short guide appears; click "Try the preview" to see
   recognition status.
3. The app then stays in the system tray (bottom-right corner; click ^ if you
   don't see it).
4. Double-click the tray icon to open Settings at any time.


4. Using the gesture
------------------------------------------------------------
1. Raise your palm toward the camera above the screen, fingers up, about
   40-70 cm away.
2. Hold still for about 1 second until "Ready" appears at the top.
3. Make a fist to grab — the sound confirms the capture; the screenshot is
   saved and copied to the clipboard, so Ctrl+V pastes it right away.
Tip: recognition slows down in low light. A direct fist never triggers;
you must complete the "ready" step first.


5. Where screenshots go
------------------------------------------------------------
Default: C:\Users\<your name>\Pictures\GrabShot
File name: GrabShot_YYYYMMDD_HHMMSS.png (or .jpg)
Change it under "Save screenshots to" in Settings, or via "Change save
location" in the tray menu.

Choose the format in Settings:
- PNG (lossless): default, sharp, larger files;
- JPEG (smaller): set quality 1-100 (default 90); lower quality means
  smaller files.

(The file-name prefix and the default folder both use GrabShot, so both
UI languages share the same screenshot collection.)


6. Settings
------------------------------------------------------------
Open by double-clicking the tray icon. It contains:
- Current status (Running / Paused / Power saving)
- Open camera preview (the camera image only appears if you click this)
- Screenshot save location
- Format (PNG lossless / JPEG smaller) and JPEG quality (1-100)
- Start in the tray when Windows starts
- Idle power save: wait N minutes, then turn the camera off (1-60, editable)
- Play sounds for recognition and capture
- Copy screenshot to clipboard after capture (on by default)
- Show gesture status at the top of the screen
- Language: 中文 / English — applies immediately and is remembered; the first
  launch follows the Windows display language
- How to use, About, Close

The tray menu also offers: pause/enable gestures, wake gestures, capture now
(test), open screenshots folder, About, repair runtime, quit.


7. Power saving and waking
------------------------------------------------------------
- Idle power save is on by default: after a while with no hand detected the
  camera turns off to save power and its indicator light goes out.
- The wait time is adjustable in Settings (default 3 minutes, range 1-60).
- The Settings status line shows a "power save in ~X min" countdown; once
  asleep the tray title shows "Power saving".
- Note: the timer is paused while the camera preview window is open (the
  image must keep flowing); it restarts after the preview is closed.
- Press Ctrl+Alt+G to wake from any window; opening the preview also wakes it.
- Don't want it: uncheck "Idle power save" in Settings or the tray menu.
- Pausing gestures also turns the camera off.


8. Privacy
------------------------------------------------------------
- Frames are recognized in memory on this device; no video is saved or
  uploaded.
- While the camera is active its indicator light is on — a hardware privacy
  mechanism of Windows that software cannot turn off.
- Screenshots are saved only to the folder you choose.
- Each screenshot is also placed on the system clipboard (replacing the
  previous one) for quick pasting; uncheck "Copy screenshot to clipboard
  after capture" in Settings to turn this off.


9. Portable use and moving
------------------------------------------------------------
- First run creates a data folder next to the program holding settings, logs
  and a model copy; nothing is written to system folders and no service is
  installed.
- The whole folder can be copied to a USB drive or another PC (Win10/11
  64-bit).
- Start-with-Windows records the program's current path; after moving the
  folder, re-check the option once.
- Delete the data folder to reset all settings.


10. Troubleshooting
------------------------------------------------------------
Camera unavailable?
  Open Windows Settings -> Privacy & security -> Camera and allow desktop
  apps.

Recognition feels sluggish?
  Keep your hand well lit, palm facing the camera, fingers up, 40-70 cm away;
  watch the status hints in the preview window.

Double-click does nothing / says it is already running?
  The app is already in the tray; double-click the tray icon to open Settings.

Start with Windows stopped working?
  After moving the folder, uncheck and re-check "Start with Windows" in
  Settings.

Power saving never kicks in?
  1. Make sure the camera preview window is closed (the timer pauses while it
     is open);
  2. Open Settings and watch the status line — it should show "power save in
     ~X min";
  3. If there is no countdown, confirm you are running the latest version.

Hints appear with no hand in view?
  This is a known false-positive issue: the detector occasionally reports a
  hand when there is none, briefly showing "Keep your palm toward the camera…"
  or "Ready" at the top. The cause has not been identified and the issue is
  not fixed yet; it is under investigation for a future release. If it happens
  often, pause gestures from the tray menu for now.

How to quit?
  Tray menu -> Quit.

How to switch language?
  In Settings choose 中文 or English under "Language". It applies immediately,
  is saved to the config and restored on the next launch.

How to uninstall?
  Turn off start-with-Windows, quit the app, then delete the whole folder.
  No system components are left behind.


11. Version
------------------------------------------------------------
Version 1.0.1
Copyright 2026 niangao. Licensed under the Apache License, Version 2.0.


12. Open source and licenses
------------------------------------------------------------
This project is open source under the Apache License 2.0. The GitHub
repository is named grabshot-windows and contains the source code, build
script and license texts; the Releases page provides the same portable
build as this folder.
The portable build bundles third-party components (MediaPipe, OpenCV,
NumPy, Pillow, pystray, Tcl/Tk, the Python runtime and others). Their
licenses are in the licenses folder; see THIRD_PARTY_NOTICES.md for the
full list.
GrabShot is an independent project, not affiliated with Huawei or Google,
and uses no trademark assets of theirs.

