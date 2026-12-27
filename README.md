# FilterFrame

A Windows desktop app that finds explicit scenes in a video, lets you review them, and saves a copy with those scenes cut out.

It is made for people who want to check a downloaded video before watching it with family. Everything runs on your own computer. Your videos are never uploaded.

> **Always check the result yourself.** FilterFrame can miss scenes. Watch the filtered copy, or at least skim it, before you show it to anyone.

---

## Download

**v0.2.0 is being tested.** When it is released, the Windows installer will be on the [Releases page](https://github.com/108ravirajsinh/filterframe/releases). The installer includes everything, so you will not need Python or FFmpeg.

You need Windows 10 or 11 (64-bit).

**Windows may show a blue warning** that says "Windows protected your PC". This appears because the app is not signed yet. Choose **More info**, then **Run anyway**. Only do this if you downloaded the installer from the Releases page above.

---

## How to use it

1. Choose a video file (MP4, MKV, AVI or MOV).
2. Click **Start Analysis**. A progress bar shows how much is left.
3. Check the list of flagged scenes. You can change the times, remove a row or add your own.
4. Click **Apply Filter**.

The new video is saved in the same folder, with `_filtered` at the end of its name. Your original video is never changed.

---

## What it looks for

FilterFrame looks at one picture per second and uses two detectors:

- **Body parts:** exposed breasts, genitals, buttocks and anus.
- **Whole picture:** sexual scenes where no single body part is clear. The review list calls this "whole frame match".

It does not look for violence, bad language or drugs.

---

## Known limits

- **It misses some scenes.** In our main test video it caught about 93% of the explicit footage. The app was tuned on that same video, so expect less on yours.
- **It sometimes flags clean scenes.** Rows with only one reason under "Detected" are the most likely to be wrong. Check those first.
- **It can cut a few extra seconds** after a scene. The app tells you how many.
- **It takes time.** A 10-minute video takes about 5 minutes on a normal laptop, and 10 minutes or more on an old computer.
- **Damaged videos** may only be checked in part. The app warns you when this happens.
- It cuts scenes out. It cannot blur them.
- It handles one video at a time, on Windows only.

---

## Run it from the source code

This is for developers. You need [Python 3.13](https://www.python.org/downloads/), [Node.js 22](https://nodejs.org/) and [Rust](https://rustup.rs/).

1. Get the code and its packages, in PowerShell:

   ```powershell
   git clone https://github.com/108ravirajsinh/filterframe.git
   cd filterframe
   npm install
   python -m venv src-tauri\venv
   src-tauri\venv\Scripts\Activate.ps1
   pip install -r requirements-sidecar.txt
   ```

2. Download `nsfw_classifier.onnx` from the [Model-v1 release](https://github.com/108ravirajsinh/filterframe/releases/tag/Model-v1) and put it in `src-tauri\models\`.

3. Download the FFmpeg build named in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) and unzip it.

4. Build the detection program. Use the path of your own FFmpeg `bin` folder:

   ```powershell
   .\src-tauri\build_sidecar.ps1 -FfmpegDir "C:\path\to\ffmpeg\bin"
   ```

5. Start the app:

   ```powershell
   npm run tauri dev
   ```

Run step 4 again after you change any `.py` file. To make an installer, run `npm run tauri build`.

---

## Made with

- [Tauri](https://v2.tauri.app/), [React](https://react.dev/) and TypeScript: the app
- [NudeNet](https://github.com/notAI-tech/NudeNet): finds body parts
- [Falconsai nsfw_image_detection](https://huggingface.co/Falconsai/nsfw_image_detection): checks the whole picture
- [FFmpeg](https://ffmpeg.org/): reads and cuts the video

---

## Licence

FilterFrame is free software under the [GNU Affero General Public License, version 3](LICENSE) (AGPL-3.0). You can use, share, change and sell it, but if you pass it on you must also offer its source code under the same licence. It comes with no warranty.

Versions before v0.2.0 were released under the MIT License.

The parts made by others, and their licences, are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
