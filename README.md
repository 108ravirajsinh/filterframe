# FilterFrame

A local desktop app that scans video files for explicit content and removes flagged segments — producing a clean output file with no manual editing required.

Built for non-technical users who need a simple way to filter downloaded video files before watching with family.

---

## How It Works

1. Pick a video file from your computer
2. FilterFrame analyzes it using AI (NudeNet) at 1 frame per second
3. Flagged segments are shown in a review table with timestamps and detection type
4. Edit, add, or remove segments if needed
5. Click **Apply Filter** — a new filtered video is saved alongside the original
6. The original file is never modified

---

## What It Detects

FilterFrame flags the following content:

- Exposed female breast
- Exposed female genitalia
- Exposed male genitalia
- Exposed buttocks
- Exposed anus

Covered clothing, faces, and non-explicit content are ignored.

---

## System Requirements

- **OS:** Windows 10 or 11 (64-bit)
- **Python:** 3.13 — [download here](https://www.python.org/downloads/)
- **FFmpeg:** Must be installed and available in system PATH — [download here](https://ffmpeg.org/download.html)
- **Node.js:** v18 or higher — [download here](https://nodejs.org/)
- **Rust:** Latest stable — [download here](https://rustup.rs/)

---

## Installation & Running

> v0.1.0 runs from source only. A standalone installer is planned for v0.2.0.

```bash
# Clone the repo
git clone https://github.com/108ravirajsinh/filterframe.git
cd filterframe

# Install frontend dependencies
npm install

# Install Python dependencies
cd src-tauri
python -m venv venv
venv\Scripts\activate
pip install nudenet
cd ..

# Run the app
npm run tauri dev
```

First launch takes 3–5 minutes while Rust compiles. Subsequent launches are faster.

---

## Supported Video Formats

- MP4
- MKV
- AVI
- MOV

---

## Known Limitations (v0.1.0)

**Detection accuracy**
- Analyzes at 1 frame per second. Short explicit segments under 1 second may be missed.
- Detection accuracy depends on video quality — low resolution videos produce fewer detections.
- Estimated miss rate is 40–50% on real-world content. Always use the review step to check and extend segments manually.

**Performance**
- Runs on CPU only. Expect 20–50 seconds analysis time per 10 minutes of video on average hardware.
- 4K video analysis is slower than 1080p.

**Platform**
- Windows only in this release.
- No standalone installer — must run from source.

**Features not yet available**
- Blur/mosaic mode (cut-only in this version)
- Batch processing (one video at a time)
- Sensitivity slider (detection threshold is fixed)
- GPU acceleration
- Preview player

---

## Roadmap

**v0.2.0 (planned)**
- GPU acceleration via CUDA and DirectML
- 2fps sampling option for better accuracy
- Blur/mosaic mode as an alternative to cutting
- Standalone Windows installer with bundled FFmpeg
- Batch processing

---

## Important Notes

- FilterFrame never uploads your video files. All processing happens locally on your machine.
- The original video file is never modified. The filtered output is saved as `filename_filtered.ext` in the same folder.
- If you disagree with a detection, use the review table to remove or adjust segments before applying the filter, or re-watch the original.

---

## Tech Stack

- [Tauri v2](https://v2.tauri.app/) — desktop app framework
- [React](https://react.dev/) + TypeScript — frontend UI
- [NudeNet](https://github.com/notAI-tech/NudeNet) — AI content detection (body parts)
- [Falconsai nsfw_image_detection](https://huggingface.co/Falconsai/nsfw_image_detection) — AI content detection (whole picture)
- [FFmpeg](https://ffmpeg.org/) — video processing

---

## License

FilterFrame is free software under the [GNU Affero General Public License, version 3](LICENSE) (AGPL-3.0). You can use, share, change and sell it, but if you pass it on you must also offer its source code under the same licence. It comes with no warranty.

Versions before v0.2.0 were released under the MIT License.

The parts made by others, and their licences, are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
