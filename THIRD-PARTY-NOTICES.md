# Licences

FilterFrame is Copyright (C) 2026 Ravirajsinh Rathod.

It is free software: you can redistribute it and/or modify it under the terms
of the GNU Affero General Public License, version 3. It comes with no warranty.
The full text is in the [LICENSE](LICENSE) file, and the source code is at
https://github.com/108ravirajsinh/filterframe

Versions before v0.2.0 were released under the MIT License.

## Main parts made by others

### NudeNet 3.4.2 and its 320n model
- Licence: AGPL-3.0
- By Praneeth Bedapudi (notAI-tech). The model was trained with Ultralytics YOLOv8.
- Used unchanged.
- Source: https://github.com/notAI-tech/NudeNet and https://github.com/ultralytics/ultralytics

### Falconsai nsfw_image_detection model
- Licence: Apache-2.0, see [licenses/Apache-2.0.txt](licenses/Apache-2.0.txt)
- By Falconsai: https://huggingface.co/Falconsai/nsfw_image_detection
- **Changed:** converted to the ONNX format with 16-bit weights, using
  `src-tauri/convert_classifier.py`. It was not trained further.

### FFmpeg 8.1
- Licence: LGPL-3.0, see [licenses/LGPL-3.0.txt](licenses/LGPL-3.0.txt) and
  [licenses/GPL-3.0.txt](licenses/GPL-3.0.txt), which it refers to
- By the FFmpeg developers: https://ffmpeg.org. FilterFrame does not own FFmpeg.
- Used unchanged, as the separate programs `ffmpeg.exe` and `ffprobe.exe`. You
  can replace both files with your own build.
- Build: `ffmpeg-n8.1.3-1018-g945159fc5b-win64-lgpl-8.1.zip`
  from https://github.com/BtbN/FFmpeg-Builds/releases/tag/autobuild-2026-11-30-12-45
- Source of FFmpeg: https://github.com/FFmpeg/FFmpeg/archive/945159fc5ba05803b630b64bfe62ace6d50b85ad.tar.gz
- Build scripts, which name the source of every library inside it:
  https://github.com/BtbN/FFmpeg-Builds/archive/refs/tags/autobuild-2026-11-30-12-45.tar.gz
- Both source archives are also attached to each FilterFrame release, next to
  the installer.

## Everything else

FilterFrame also contains Python, ONNX Runtime, OpenCV, NumPy, PyInstaller's
loader, React, Tauri and smaller libraries. Their names, versions and licence
texts are in `THIRD-PARTY-LICENSES.txt`, in the `licenses` folder of the
installed app. The build creates that file with `src-tauri/collect_licenses.py`.
