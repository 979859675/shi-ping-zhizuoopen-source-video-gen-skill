# Windows portable installer

`VibeVideoSetup.exe` is a per-user environment installer/monitor for this repository's Skills pack, not a standalone video-generation model or AI agent.

## What the EXE contains

- CPython 3.11 x64 with `httpx`, NumPy, and OpenCV-Python-Headless.
- FFmpeg and FFprobe used by the local video filter and media checks, with their `-L` license reports and the GPLv3 license text.
- The nine `skills/` folders and Chinese setup documents.
- A Tkinter GUI to extract/repair that payload, copy the skills to common Agent folders, update the current user's PATH, and save/test an AutoDL token.

The payload is assembled offline into the EXE; first-run local setup does not need Python or pip on the user's machine and does not require administrator rights. Credentials and user outputs are never part of the build. The AutoDL check is a read-only instance list; it never powers on or provisions paid compute.

## Build

Recommended: push this workflow to the current branch and download its `VibeVideoSetup-Windows-x64` artifact:

```text
.github/workflows/windows-exe.yml
```

Manual build on Windows x64 with CPython 3.11 and internet access to PyPI:

```powershell
./scripts/build_windows.ps1
```

The EXE and its SHA-256 file are written to `desktop/dist/` (ignored by Git). The builder validates the copied Python runtime and imports `httpx`, NumPy, and OpenCV before packaging. The target user needs a compatible Skills-aware Agent and their own AutoDL account, MINIMAX-H3 instance, and token. Cursor Agent image generation and Music/TTS SSH/expect are optional external integrations and are not bundled.
