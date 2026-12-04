# Third-party notices for the Vibe Video Windows bundle

The Windows bundle contains CPython 3.11, HTTPX, NumPy, OpenCV (headless), and an FFmpeg executable. Each package's own license and metadata are kept alongside the bundled runtime where provided. The application is distributed under the repository's MIT license; see `LICENSE`.

- **CPython 3.11** — Python Software Foundation License. The runtime license is included as `python/CPYTHON_LICENSE.txt`.
- **HTTPX 0.28.1** — BSD-3-Clause; the package and license metadata are in `python/Lib/site-packages/`.
- **NumPy 2.2.6** — BSD-3-Clause; the package and license metadata are in `python/Lib/site-packages/`.
- **OpenCV-Python-Headless 4.12.0.88** — Apache-2.0 for the Python package; its distribution includes additional OpenCV notices and third-party component terms in `python/Lib/site-packages/cv2/` and the package metadata.
- **FFmpeg executable** — obtained from the Windows wheel of `imageio-ffmpeg 0.6.0`; the helper package is BSD-2-Clause. The executable's own `ffmpeg -L` output is included as `bin/ffmpeg-license.txt`. FFmpeg and its enabled codecs are separate upstream components; consult that output and the upstream FFmpeg licensing page before redistributing modified builds.
- **PyInstaller** — the build tool is used to create the standalone launcher; its license and bootloader exception are available from the installed PyInstaller distribution.

The bundled Python wheels' `*.dist-info` directories and license files are retained in the portable runtime. For exact versions, see `desktop/build_bundle.py` and `desktop/requirements-build.txt`.
