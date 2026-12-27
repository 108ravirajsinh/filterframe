# build_sidecar.ps1  (P1.1.2)
# Builds the PyInstaller sidecar and stages everything Tauri needs into
# src-tauri\binaries\ so that `npm run tauri dev` / `npm run tauri build` work.
#
# Run from anywhere, with your venv ACTIVATED:
#   .\build_sidecar.ps1 -FfmpegDir C:\path\to\ffmpeg\bin
#
# -FfmpegDir : folder that holds ffmpeg.exe and ffprobe.exe
#              (use the bin folder of the BtbN build named in
#              THIRD-PARTY-NOTICES.md)
# -StageOnly : skip the PyInstaller build, only re-stage existing dist\sidecar

param(
    [string]$FfmpegDir = "",
    [string]$TargetTriple = "",
    [switch]$StageOnly
)

$ErrorActionPreference = "Stop"
$scriptDir = $PSScriptRoot
$sidecarSource = Join-Path $scriptDir "sidecar.py"
$distDir = Join-Path $scriptDir "dist"
$binDir = Join-Path $scriptDir "binaries"

function Test-PythonImport([string]$module) {
    # Native commands that write to stderr can trip "Stop" in Windows
    # PowerShell 5.1, so relax it just for this probe.
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & python -c "import $module" 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    }
    finally {
        $ErrorActionPreference = $old
    }
}

# 1. Target triple, e.g. x86_64-pc-windows-msvc
if (-not $TargetTriple) {
    $hostLine = (& rustc -vV) | Where-Object { $_ -like "host:*" }
    if (-not $hostLine) { throw "Could not read the target triple from 'rustc -vV'. Is Rust installed? Or pass -TargetTriple." }
    $TargetTriple = ($hostLine -replace "^host:\s*", "").Trim()
}
Write-Host "Target triple: $TargetTriple"

# 2. Build with PyInstaller
if (-not $StageOnly) {
    if (-not (Test-Path $sidecarSource)) {
        throw "sidecar.py not found at $sidecarSource. Keep this script in src-tauri\, next to sidecar.py."
    }
    if (-not (Test-PythonImport "nudenet")) {
        throw "nudenet is not importable by 'python' in this shell. Activate your venv and run: pip install -r requirements-sidecar.txt"
    }

    # PyInstaller does NOT bundle the NudeNet model by itself (it is a data
    # file, not code), so add it explicitly.
    $nudenetDir = (& python -c "import nudenet, os; print(os.path.dirname(nudenet.__file__))").Trim()
    $modelPath = Join-Path $nudenetDir "320n.onnx"
    if (-not (Test-Path $modelPath)) { throw "Could not find 320n.onnx at $modelPath" }
    Write-Host "Bundling model from: $modelPath"

    # The whole-frame classifier model, made by convert_classifier.py.
    $classifierModel = Join-Path $scriptDir "models\nsfw_classifier.onnx"
    if (-not (Test-Path $classifierModel)) { throw "Missing $classifierModel. Run convert_classifier.py first, or download it from the model-v1 release on GitHub." }

    $pyinstallerArgs = @(
        "--onedir",
        "--name", "sidecar",
        "--add-data", "$modelPath;nudenet",
        "--add-data", "$classifierModel;models",
        $sidecarSource,
        "--distpath", $distDir,
        "--workpath", (Join-Path $scriptDir "build"),
        "--specpath", (Join-Path $scriptDir "spec"),
        "-y"
    )
    & pyinstaller @pyinstallerArgs
    # External exe: "Stop" does not catch a failed exit code, check it.
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build FAILED (exit code $LASTEXITCODE). See the output above." }
}

$builtDir = Join-Path $distDir "sidecar"
$builtExe = Join-Path $builtDir "sidecar.exe"
$builtInternal = Join-Path $builtDir "_internal"
if (-not (Test-Path $builtExe)) { throw "Missing $builtExe. Run without -StageOnly first." }
if (-not (Test-Path $builtInternal)) { throw "Missing $builtInternal. Run without -StageOnly first." }

# OpenCV brings its own copy of FFmpeg for reading videos. FilterFrame only uses
# OpenCV for pictures, so leave that copy (about 30 MB) out of the installer.
Get-ChildItem (Join-Path $builtInternal "cv2") -Filter "opencv_videoio_ffmpeg*.dll" | Remove-Item -Force

# 3. FFmpeg inputs
if (-not $FfmpegDir) { throw "Pass -FfmpegDir with the folder that holds ffmpeg.exe and ffprobe.exe." }
$ffmpegExe = Join-Path $FfmpegDir "ffmpeg.exe"
$ffprobeExe = Join-Path $FfmpegDir "ffprobe.exe"
if (-not (Test-Path $ffmpegExe)) { throw "ffmpeg.exe not found in $FfmpegDir" }
if (-not (Test-Path $ffprobeExe)) { throw "ffprobe.exe not found in $FfmpegDir" }

# 4. Stage into src-tauri\binaries\ using Tauri's <name>-<triple>.exe naming.
#    The _internal folder is shipped as a resource (see tauri.conf.json).
if (Test-Path $binDir) { Remove-Item -Recurse -Force $binDir }
New-Item -ItemType Directory -Path $binDir | Out-Null
Copy-Item $builtExe (Join-Path $binDir "sidecar-$TargetTriple.exe")
Copy-Item $ffmpegExe (Join-Path $binDir "ffmpeg-$TargetTriple.exe")
Copy-Item $ffprobeExe (Join-Path $binDir "ffprobe-$TargetTriple.exe")
Copy-Item $builtInternal (Join-Path $binDir "_internal") -Recurse
# The licence texts of everything in the installer, also shipped as a resource.
& python (Join-Path $scriptDir "collect_licenses.py") (Join-Path $binDir "licenses")
if ($LASTEXITCODE -ne 0) { throw "Collecting the licences FAILED. Run npm install first, and check the output above." }

# 5. Remove stale copies Tauri may have left in target\ from an earlier build
#    (known issue: an old sidecar can survive and get bundled again).
foreach ($profile in @("debug", "release")) {
    $t = Join-Path $scriptDir "target\$profile"
    foreach ($name in @("sidecar.exe", "ffmpeg.exe", "ffprobe.exe")) {
        $p = Join-Path $t $name
        if (Test-Path $p) { Remove-Item -Force $p }
    }
    foreach ($name in @("_internal", "licenses")) {
        $i = Join-Path $t $name
        if (Test-Path $i) { Remove-Item -Recurse -Force $i }
    }
}

Write-Host ""
Write-Host "Staged in ${binDir}:"
Get-ChildItem $binDir | ForEach-Object { Write-Host ("  " + $_.Name) }
Write-Host "Next: npm run tauri dev   (or: npm run tauri build)"
