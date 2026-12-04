#!/usr/bin/env python3
"""Assemble the offline Windows runtime + skills payload used by VibeVideoSetup.exe.

Run this on Windows with CPython 3.11 x64. The installer itself is built separately
with PyInstaller by scripts/build_windows.ps1.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

RUNTIME_PACKAGES = (
    "httpx==0.28.1",
    "numpy==2.2.6",
    "opencv-python-headless==4.12.0.88",
)
FFMPEG_PACKAGE = "imageio-ffmpeg==0.8.2"
FFPROBE_SOURCE_URL = (
    "https://github.com/GyanD/codexffmpeg/releases/download/9.0.2/"
    "ffmpeg-9.0.2-essentials_build.zip"
)
FFPROBE_SOURCE_SHA256 = "60f467265b1e312373dbcd92200c2618a74850f98d3d078e94296bb3fa2047ba"
FFMPEG_EXE_SHA256 = "3256173f3f8bffd7df12227c68adf68025edb1832273a9530688a7bb1ed8edec"
SKIP_LIB_NAMES = {
    "__pycache__",
    "test",
    "tests",
    "idlelib",
    "turtledemo",
    "tkinter",
    "ensurepip",
    "site-packages",
}
BINARY_SUFFIXES = {".exe", ".dll", ".pyd", ".mp4", ".mp3", ".png", ".jpg", ".jpeg"}


def run(command: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    print("+", subprocess.list2cmdline(command), flush=True)
    return subprocess.run(
        command,
        check=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture,
    )


def copy_python_runtime(target: Path) -> tuple[int, int]:
    if os.name != "nt" or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise RuntimeError("The portable payload must be assembled on Windows x64.")
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError(f"Expected Python 3.11, got {sys.version.split()[0]}.")

    source = Path(sys.base_prefix).resolve()
    target.mkdir(parents=True, exist_ok=True)
    for name in ("python.exe", "pythonw.exe", "python3.dll", "python311.dll"):
        item = source / name
        if item.is_file():
            shutil.copy2(item, target / name)
    # The Windows Python installer places the VC runtime DLL beside python.exe.
    for item in source.glob("*.dll"):
        shutil.copy2(item, target / item.name)
    for item in source.glob("python311.zip"):
        shutil.copy2(item, target / item.name)
    for name in ("LICENSE.txt", "LICENSE"):
        item = source / name
        if item.is_file():
            shutil.copy2(item, target / "CPYTHON_LICENSE.txt")
            break

    dll_source = source / "DLLs"
    if not dll_source.is_dir():
        raise RuntimeError(f"Python DLL directory not found: {dll_source}")
    shutil.copytree(
        dll_source,
        target / "DLLs",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    lib_source = source / "Lib"
    if not lib_source.is_dir():
        raise RuntimeError(f"Python standard library not found: {lib_source}")
    shutil.copytree(
        lib_source,
        target / "Lib",
        ignore=shutil.ignore_patterns(*SKIP_LIB_NAMES, "*.pyc", "__pycache__"),
    )

    site_packages = target / "Lib" / "site-packages"
    site_packages.mkdir(parents=True, exist_ok=True)
    pth = target / "python311._pth"
    pth.write_text(
        "python311.zip\n.\nLib\nDLLs\nLib\\site-packages\nimport site\n",
        encoding="ascii",
    )
    python_exe = target / "python.exe"
    if not python_exe.is_file():
        raise RuntimeError("python.exe was not copied into the portable runtime.")
    return sys.version_info.major, sys.version_info.minor


def install_runtime_packages(site_packages: Path) -> None:
    run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-compile",
            "--only-binary=:all:",
            "--target",
            str(site_packages),
            *RUNTIME_PACKAGES,
        ]
    )


def install_ffmpeg_binary(work: Path, bin_dir: Path) -> str:
    ffmpeg_packages = work / "ffmpeg-package"
    run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-compile",
            "--only-binary=:all:",
            "--no-deps",
            "--target",
            str(ffmpeg_packages),
            FFMPEG_PACKAGE,
        ]
    )
    sys.path.insert(0, str(ffmpeg_packages))
    try:
        import imageio_ffmpeg  # type: ignore[import-not-found]

        ffmpeg_exe = Path(imageio_ffmpeg.get_ffmpeg_exe())
    finally:
        sys.path.remove(str(ffmpeg_packages))
    if not ffmpeg_exe.is_file():
        raise RuntimeError(f"imageio-ffmpeg did not provide a binary: {ffmpeg_exe}")
    bin_dir.mkdir(parents=True, exist_ok=True)
    target = bin_dir / "ffmpeg.exe"
    shutil.copy2(ffmpeg_exe, target)
    with target.open("rb") as binary:
        actual_hash = hashlib.file_digest(binary, "sha256").hexdigest()
    if actual_hash != FFMPEG_EXE_SHA256:
        raise RuntimeError(
            f"Bundled FFmpeg SHA-256 mismatch: expected {FFMPEG_EXE_SHA256}, got {actual_hash}"
        )
    try:
        version = run([str(target), "-version"], capture=True).stdout.splitlines()[0]
    except (IndexError, subprocess.CalledProcessError):
        version = "ffmpeg (bundled via imageio-ffmpeg)"
    license_result = subprocess.run(
        [str(target), "-L"],
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    license_text = (license_result.stdout or "") + (license_result.stderr or "")
    (bin_dir / "ffmpeg-license.txt").write_text(
        license_text.strip() + "\n",
        encoding="utf-8",
    )
    return version


def install_ffprobe_binary(work: Path, bin_dir: Path) -> str:
    """Fetch the matching FFprobe executable from a checksum-pinned upstream ZIP."""
    archive_path = work / "ffmpeg-9.0.2-essentials_build.zip"
    request = urllib.request.Request(
        FFPROBE_SOURCE_URL,
        headers={"User-Agent": "VibeVideoSetup build"},
    )
    digest = hashlib.sha256()
    print(f"Downloading checksum-pinned FFprobe source archive: {FFPROBE_SOURCE_URL}", flush=True)
    with urllib.request.urlopen(request, timeout=300) as response, archive_path.open("wb") as output:
        while True:
            chunk = response.read(4 * 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            output.write(chunk)
    actual_hash = digest.hexdigest()
    if actual_hash != FFPROBE_SOURCE_SHA256:
        raise RuntimeError(
            f"FFprobe archive SHA-256 mismatch: expected {FFPROBE_SOURCE_SHA256}, got {actual_hash}"
        )

    with zipfile.ZipFile(archive_path) as archive:
        candidates = [
            name
            for name in archive.namelist()
            if name.replace("\\", "/").lower().endswith("/bin/ffprobe.exe")
        ]
        if not candidates:
            raise RuntimeError("The pinned FFmpeg ZIP did not contain bin/ffprobe.exe.")
        bin_dir.mkdir(parents=True, exist_ok=True)
        target = bin_dir / "ffprobe.exe"
        with archive.open(candidates[0]) as source, target.open("wb") as output:
            shutil.copyfileobj(source, output)

    result = run([str(target), "-version"], capture=True)
    version = result.stdout.splitlines()[0] if result.stdout else "ffprobe (upstream 9.0.2 build)"
    license_result = subprocess.run(
        [str(target), "-L"],
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    license_text = (license_result.stdout or "") + (license_result.stderr or "")
    (bin_dir / "ffprobe-license.txt").write_text(
        license_text.strip() + "\n",
        encoding="utf-8",
    )
    return version


def copy_skills_and_docs(repo_root: Path, stage: Path) -> None:
    for name in ("skills", "docs"):
        src = repo_root / name
        if not src.is_dir():
            raise RuntimeError(f"Required project directory not found: {src}")
        shutil.copytree(
            src,
            stage / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )
    for name in ("README.md", "SETUP.md", "LICENSE", "NOTICE"):
        src = repo_root / name
        if src.is_file():
            shutil.copy2(src, stage / name)
    for name in ("THIRD_PARTY_NOTICES.md", "COPYING.GPLv3"):
        notice = repo_root / "desktop" / name
        if notice.is_file():
            shutil.copy2(notice, stage / name)


def smoke_test_runtime(python_exe: Path) -> None:
    code = (
        "import sys, httpx, numpy, cv2; "
        "print(sys.version.split()[0]); "
        "print('httpx', httpx.__version__); "
        "print('numpy', numpy.__version__); "
        "print('opencv', cv2.__version__)"
    )
    result = run([str(python_exe), "-c", code], capture=True)
    print(result.stdout, flush=True)


def archive_tree(root: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", allowZip64=True) as archive:
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            compression = (
                zipfile.ZIP_STORED
                if path.suffix.lower() in BINARY_SUFFIXES
                else zipfile.ZIP_DEFLATED
            )
            archive.write(path, rel, compress_type=compression, compresslevel=5)


def build(repo_root: Path, output: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="vibe-video-bundle-") as temp_name:
        work = Path(temp_name)
        stage = work / "payload"
        runtime = stage / "python"
        bin_dir = stage / "bin"
        major, minor = copy_python_runtime(runtime)
        if (major, minor) != (3, 11):
            raise RuntimeError("The portable runtime must use Python 3.11.")
        install_runtime_packages(runtime / "Lib" / "site-packages")
        ffmpeg_version = install_ffmpeg_binary(work, bin_dir)
        ffprobe_version = install_ffprobe_binary(work, bin_dir)
        smoke_test_runtime(runtime / "python.exe")
        shutil.copy2(runtime / "python.exe", runtime / "python3.exe")
        shutil.copy2(runtime / "python.exe", runtime / "python3.11.exe")
        copy_skills_and_docs(repo_root, stage)
        (stage / "bundle-version.txt").write_text("0.1.0-preview.2\n", encoding="utf-8")
        print(f"Bundled {ffmpeg_version}", flush=True)
        print(f"Bundled {ffprobe_version}", flush=True)
        archive_tree(stage, output)
    print(f"Created {output} ({output.stat().st_size / (1024 * 1024):.1f} MiB)", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.repo_root.resolve(), args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
