# Third-party notices for the Vibe Video Windows bundle

The Windows bundle contains CPython 3.11, HTTPX, NumPy, OpenCV (headless), FFmpeg, and FFprobe. Each Python package's own license and metadata are kept alongside the bundled runtime where provided. The application is distributed under the repository's MIT license; see `LICENSE`. The complete GNU GPL version 3 license text for the GPL-enabled FFmpeg executables is included as `COPYING.GPLv3`.

- **CPython 3.11** — Python Software Foundation License. The runtime license is included as `python/CPYTHON_LICENSE.txt`.
- **HTTPX 0.28.1** — BSD-3-Clause; the package and license metadata are in `python/Lib/site-packages/`.
- **NumPy 2.2.6** — BSD-3-Clause; the package and license metadata are in `python/Lib/site-packages/`.
- **OpenCV-Python-Headless 4.12.0.88** — Apache-2.0 for the Python package; its distribution includes additional OpenCV notices and third-party component terms in `python/Lib/site-packages/cv2/` and the package metadata.
- **FFmpeg and FFprobe 9.0.2** — GPL-enabled upstream Windows build. FFmpeg is obtained from the `imageio-ffmpeg 0.8.2` Windows wheel; FFprobe is extracted from GyanD's `ffmpeg-9.0.2-essentials_build.zip`. The build script pins and verifies SHA-256 values for both upstream artifacts. The executables' `-L` license reports and configuration are included as `bin/ffmpeg-license.txt` and `bin/ffprobe-license.txt`. Upstream build/source references: [imageio-ffmpeg 0.8.2's pinned source manifest](https://github.com/imageio/imageio-ffmpeg/blob/06bfcb1c45363066dea2c02ab0dda2999642d5a3/tools/ffmpeg-sources.json), [GyanD/codexffmpeg](https://github.com/GyanD/codexffmpeg), and [FFmpeg source](https://github.com/FFmpeg/FFmpeg/tree/n9.0.2). The full GPLv3 text is included as `COPYING.GPLv3`. This preview has not received a formal legal review of FFmpeg's complete corresponding-source distribution requirements; do not treat it as a statement of legal clearance.
- **imageio-ffmpeg 0.8.2** — BSD-2-Clause wrapper; it is used only at build time to locate its bundled FFmpeg executable. The wrapper package itself is not copied into the runtime.
- **PyInstaller** — the build tool is used to create the standalone launcher; its license and bootloader exception are available from the installed PyInstaller distribution.

The bundled Python wheels' `*.dist-info` directories and license files are retained in the portable runtime. For exact Python package versions and pinned FFmpeg hashes, see `desktop/build_bundle.py` and `desktop/requirements-build.txt`.
