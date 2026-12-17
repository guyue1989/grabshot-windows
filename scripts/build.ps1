param(
    [string]$Python = "python",
    [string]$Version = "1.0.1",
    [string]$ModelPath = "",
    [switch]$Zip
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Build = Join-Path $Root "_build"
$Out = Join-Path $Root "GrabShot_绿色版"
$Cache = Join-Path $Root ".cache"
$Release = Join-Path $Root "release"

$ModelUrl = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
$ModelSha = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"

if (Test-Path $Build) { Remove-Item $Build -Recurse -Force }
New-Item -ItemType Directory -Path $Build | Out-Null
New-Item -ItemType Directory -Force -Path $Cache | Out-Null
Copy-Item (Join-Path $Root "GrabShot.pyw") (Join-Path $Build "main.py")

$Model = Join-Path $Build "hand_landmarker.task"
if ($ModelPath) {
    Copy-Item $ModelPath $Model
} else {
    $Cached = Join-Path $Cache "hand_landmarker.task"
    if (-not (Test-Path $Cached)) {
        Write-Host "Downloading hand landmark model ..."
        Invoke-WebRequest -Uri $ModelUrl -OutFile $Cached
    }
    Copy-Item $Cached $Model
}

$hash = (Get-FileHash -Algorithm SHA256 -Path $Model).Hash.ToLower()
if ($hash -ne $ModelSha) { throw "Model SHA-256 mismatch: $hash" }

Push-Location $Build
try {
    & $Python -m PyInstaller --noconfirm --clean --windowed --name GrabShot `
        --icon (Join-Path $Root "packaging\app.ico") `
        --version-file (Join-Path $Root "packaging\version_info.txt") `
        --add-data "hand_landmarker.task;." `
        --collect-all mediapipe `
        --distpath dist --workpath work --specpath . main.py
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}

$AppDist = Join-Path $Build "dist\GrabShot"
New-Item -ItemType Directory -Force -Path $Out | Out-Null

foreach ($name in @("GrabShot.exe", "_internal", "licenses", "LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md", "README.txt", "README.en.txt")) {
    $target = Join-Path $Out $name
    if (Test-Path $target) { Remove-Item $target -Recurse -Force }
}

Copy-Item -Path (Join-Path $AppDist "*") -Destination $Out -Recurse -Force
Copy-Item (Join-Path $Root "packaging\README.zh.txt") (Join-Path $Out "README.txt")
Copy-Item (Join-Path $Root "packaging\README.en.txt") (Join-Path $Out "README.en.txt")
Copy-Item (Join-Path $Root "LICENSE") $Out
Copy-Item (Join-Path $Root "NOTICE") $Out
Copy-Item (Join-Path $Root "THIRD_PARTY_NOTICES.md") $Out
Copy-Item (Join-Path $Root "licenses") $Out -Recurse -Force

Write-Host "Portable folder: $Out"

if ($Zip) {
    New-Item -ItemType Directory -Force -Path $Release | Out-Null
    $zipPath = Join-Path $Release ("GrabShot_" + $Version + "_windows_x64.zip")
    if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
    Compress-Archive -Path (Join-Path $Out "*") -DestinationPath $zipPath
    Write-Host "Release zip: $zipPath"
}
