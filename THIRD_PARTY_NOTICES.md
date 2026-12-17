# Third-Party Notices

GrabShot 1.0.1 bundles the following third-party components in the
portable build. Full license texts are in `licenses/` and are copied
into the release zip.

| Component | Version | License | Notes |
| --- | --- | --- | --- |
| MediaPipe (Tasks / HandLandmarker) | 1.2.3 | Apache-2.0 | `licenses/mediapipe-LICENSE.txt` |
| MediaPipe hand landmark model (`hand_landmarker.task`) | float16/1 | Apache-2.0 | Downloaded from `https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task`; SHA-256 `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1` |
| OpenCV (`opencv-contrib-python`) | 5.1.0.95 | Apache-2.0 | `licenses/opencv-LICENSE.txt`, `licenses/opencv-3rd-party-LICENSE.txt` |
| NumPy | 2.5.5 | BSD-3-Clause | `licenses/numpy-LICENSE.txt` |
| Pillow | 13.0.0 | HPND (PIL Software License) | `licenses/pillow-LICENSE.txt` |
| pystray | 0.19.5 | LGPL-3.0 | `licenses/pystray-LGPL-3.0.txt`; see LGPL note below |
| Tcl/Tk | 8.6 (Python bundle) | Tcl/Tk license | `licenses/tcl-tk-license.terms` |
| Python runtime | 3.13.3 | PSF License 2.0 | `licenses/python-LICENSE.txt` |
| PyInstaller bootloader | 6.22.3 | GPL-2.0 with special exception | The exception permits distribution of bundled applications under any license |

## LGPL note (pystray)

pystray is used unmodified as a Python package bundled by PyInstaller.
Its source code is available at https://github.com/moses-palmer/pystray
(version 0.19.5). The unmodified package can also be installed with
`pip install pystray==0.19.5`. To rebuild GrabShot against a modified
pystray, replace the installed package and run `scripts/build.ps1`.

## Trademarks

HarmonyOS is a trademark of Huawei Technologies Co., Ltd. GrabShot is an
independent project and is not affiliated with or endorsed by Huawei or
Google. In this repository the gesture interaction is described only as
"hold an open palm, then make a fist".
