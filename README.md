<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/hero-dark.webp">
    <img src="docs/images/hero-light.webp" alt="FilterFrame: film frames pass through a scanner. Flagged frames turn red and drop out, the rest move on." width="100%">
  </picture>
</p>

<h1 align="center">FilterFrame</h1>

<p align="center">
  <b>Check a video before you watch it with family.</b><br>
  A Windows app that finds explicit scenes, lets you review them, and saves a copy without them.
</p>

<p align="center">
  <a href="https://github.com/108ravirajsinh/filterframe/actions/workflows/windows-installer.yml"><img src="https://github.com/108ravirajsinh/filterframe/actions/workflows/windows-installer.yml/badge.svg?branch=main" alt="Build status"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-1a302e" alt="Windows 10 and 11">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-AGPL--3.0-1a302e" alt="Licence: AGPL-3.0"></a>
</p>

<p align="center">
  <a href="#download">Download</a> ·
  <a href="#how-to-use-it">How to use it</a> ·
  <a href="#known-limits">Known limits</a> ·
  <a href="#run-it-from-the-source-code">Source code</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/why-dark.webp">
    <img src="docs/images/why-light.webp" alt="Private: nothing is uploaded. You decide: nothing is cut unseen. Original kept: it is never changed. Free and open: no account, no adverts." width="100%">
  </picture>
</p>

> **Always check the result yourself.** FilterFrame can miss scenes. Watch the filtered copy, or at least skim it, before you show it to anyone.

---

## Download

**[Download the v0.2.0 beta](https://github.com/108ravirajsinh/filterframe/releases/tag/v0.2.0-beta)**

This is a test version, so it can have bugs. On that page, download the file that ends in `setup.exe`. The installer includes everything, so you do not need Python or FFmpeg.

You need Windows 10 or 11 (64-bit).

**Your browser or Windows may show a warning,** because the app is not signed yet:

- If your browser says the file is not commonly downloaded, choose **Keep**.
- If a blue box says "Windows protected your PC", choose **More info**, then **Run anyway**. Only do this if you downloaded the installer from the page above.
- Some newer Windows 11 PCs block unsigned apps completely. If there is no "Run anyway", FilterFrame will not work on that PC yet. Please do not turn off your PC's protection for it.

---

## How to use it

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/steps-dark.webp">
    <img src="docs/images/steps-light.webp" alt="Four steps: choose a video file, check one picture per second, review the list, save a copy without the scenes" width="100%">
  </picture>
</p>

1. Choose a video file (MP4, MKV, AVI or MOV).
2. Click **Start Analysis**. A progress bar shows how much is left, and you can cancel at any time.
3. Check the list of flagged scenes. You can change the times, remove a row or add your own. For scenes under "Please check", choose Keep or Cut.
4. Click **Apply Filter**.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/app-dark.webp">
    <img src="docs/images/app-light.webp" alt="The review screen: flagged scenes with start and end times and a Remove button, then a yellow Please check box with example grey pictures and Keep in video and Cut out buttons" width="100%">
  </picture><br>
  <sub>The review screen, with example data.</sub>
</p>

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
- **It sometimes flags clean scenes.** The scenes under "Please check" are the most likely to be wrong. Click "Show pictures" to look before you choose.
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
