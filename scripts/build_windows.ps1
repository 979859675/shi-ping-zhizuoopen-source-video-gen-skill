$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DesktopDir = Join-Path $RepoRoot "desktop"
$DistDir = Join-Path $DesktopDir "dist"
$WorkDir = Join-Path $DesktopDir ".build"
$BundlePath = Join-Path $DistDir "bundle.zip"
$ExePath = Join-Path $DistDir "VibeVideoSetup.exe"

if ($env:OS -ne "Windows_NT") {
    throw "This builder must run on Windows. Use the windows-exe GitHub Actions workflow."
}
if ([Environment]::Is64BitOperatingSystem -eq $false) {
    throw "A 64-bit Windows runner is required."
}
if ((python -c "import sys; print(sys.version_info[:2])") -notmatch "3, 11") {
    throw "Python 3.11 is required to build the portable runtime."
}

if (Test-Path $DistDir) { Remove-Item $DistDir -Recurse -Force }
if (Test-Path $WorkDir) { Remove-Item $WorkDir -Recurse -Force }
New-Item -ItemType Directory -Path $DistDir, $WorkDir | Out-Null

python -m pip install --disable-pip-version-check --no-compile -r (Join-Path $DesktopDir "requirements-build.txt")
if ($LASTEXITCODE -ne 0) { throw "Could not install PyInstaller (exit $LASTEXITCODE)." }
python (Join-Path $DesktopDir "build_bundle.py") --repo-root $RepoRoot --output $BundlePath
if ($LASTEXITCODE -ne 0) { throw "Portable runtime assembly failed (exit $LASTEXITCODE)." }

$PyInstallerArgs = @(
    "--noconfirm",
    "--clean",
    "--onefile",
    "--windowed",
    "--name", "VibeVideoSetup",
    "--add-data", "$BundlePath;.",
    "--distpath", $DistDir,
    "--workpath", (Join-Path $WorkDir "pyinstaller"),
    "--specpath", $WorkDir,
    (Join-Path $DesktopDir "windows_setup.py")
)
python -m PyInstaller @PyInstallerArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed (exit $LASTEXITCODE)." }
if (!(Test-Path $ExePath)) { throw "Expected output was not created: $ExePath" }

$Hash = (Get-FileHash -Algorithm SHA256 $ExePath).Hash.ToLowerInvariant()
"$Hash  VibeVideoSetup.exe" | Set-Content -Encoding ascii (Join-Path $DistDir "SHA256SUMS.txt")
Write-Host "Built $ExePath"
Write-Host "SHA256 $Hash"
