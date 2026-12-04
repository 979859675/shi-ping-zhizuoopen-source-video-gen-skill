#!/usr/bin/env python3
"""Windows one-click setup and environment monitor for the Vibe Video skill pack."""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_VERSION = "0.1.0-preview.2"
APP_TITLE = "Vibe Video 本地助手"


def local_app_data() -> Path:
    root = os.environ.get("LOCALAPPDATA")
    if root:
        return Path(root) / "VibeVideo"
    return Path.home() / "AppData" / "Local" / "VibeVideo"


APP_HOME = local_app_data()
TOKEN_FILE = Path.home() / ".config" / "autodl.env"
BUNDLE_NAME = "bundle.zip"
SKILL_NAMES = (
    "autodl-app-instance",
    "beauty-video-gen",
    "character-three-view",
    "cursor-image-gen",
    "h3-prompt-writing",
    "minimax-h3",
    "minimax-music-gen",
    "qwen3-tts",
    "short-drama-production",
)
AGENT_DIRS = (
    ("ZCode", Path.home() / ".zcode" / "skills"),
    ("Cursor", Path.home() / ".cursor" / "skills"),
    ("Codex / 通用 Agents", Path.home() / ".agents" / "skills"),
    ("Claude Code", Path.home() / ".claude" / "skills"),
)


def resource_path(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / name


def get_token_from_file(path: Path = TOKEN_FILE) -> str:
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip().removeprefix("export ").strip() == "AUTODL_TOKEN":
                return value.strip().strip("'\"")
    except OSError:
        pass
    return ""


def current_saved_token() -> str:
    return os.environ.get("AUTODL_TOKEN", "").strip() or get_token_from_file()


def _safe_member_path(root: Path, member_name: str) -> Path:
    normalized = member_name.replace("\\", "/")
    relative = PurePosixPath(normalized)
    if relative.is_absolute() or any(part in ("..", "") for part in relative.parts):
        raise ValueError(f"不安全的安装包路径：{member_name}")
    if relative.parts and ":" in relative.parts[0]:
        raise ValueError(f"不安全的安装包路径：{member_name}")
    destination = (root.joinpath(*relative.parts)).resolve()
    resolved_root = root.resolve()
    if destination != resolved_root and resolved_root not in destination.parents:
        raise ValueError(f"安装包路径越界：{member_name}")
    return destination


def safe_extract_zip(archive_path: Path, destination: Path) -> None:
    """Extract only regular files/directories contained under destination."""
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path) as archive:
        for item in archive.infolist():
            target = _safe_member_path(destination, item.filename)
            mode = (item.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise ValueError(f"安装包不允许包含符号链接：{item.filename}")
            if item.is_dir() or item.filename.endswith(("/", "\\")):
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item, "r") as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)


def _portable_python() -> Path:
    return APP_HOME / "python" / "python.exe"


def _portable_ffmpeg() -> Path:
    return APP_HOME / "bin" / "ffmpeg.exe"


def _portable_ffprobe() -> Path:
    return APP_HOME / "bin" / "ffprobe.exe"


def _python_probe(timeout: int = 45) -> tuple[bool, str]:
    python_exe = _portable_python()
    ffmpeg_exe = _portable_ffmpeg()
    ffprobe_exe = _portable_ffprobe()
    if not python_exe.is_file():
        return False, "内置 Python 尚未安装"
    if not ffmpeg_exe.is_file():
        return False, "内置 ffmpeg 尚未安装"
    if not ffprobe_exe.is_file():
        return False, "内置 ffprobe 尚未安装"
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join(
        [str(APP_HOME / "python"), str(APP_HOME / "bin"), env.get("PATH", "")]
    )
    code = (
        "import httpx, numpy, cv2; "
        "print('Python '+__import__('sys').version.split()[0]); "
        "print('httpx '+httpx.__version__); "
        "print('NumPy '+numpy.__version__); "
        "print('OpenCV '+cv2.__version__)"
    )
    try:
        result = subprocess.run(
            [str(python_exe), "-c", code],
            cwd=str(APP_HOME),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"Python 自检失败：{exc}"
    if result.returncode != 0:
        return False, (result.stderr or result.stdout or "依赖导入失败").strip()[-1200:]
    try:
        ffmpeg = subprocess.run(
            [str(ffmpeg_exe), "-version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"ffmpeg 自检失败：{exc}"
    if ffmpeg.returncode != 0:
        return False, "ffmpeg 启动失败"
    try:
        ffprobe = subprocess.run(
            [str(ffprobe_exe), "-version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"ffprobe 自检失败：{exc}"
    if ffprobe.returncode != 0:
        return False, "ffprobe 启动失败"
    return True, result.stdout.strip().replace("\n", "； ")


def _copy_tree_contents(source: Path, destination: Path) -> None:
    if source.is_dir():
        shutil.copytree(
            source,
            destination,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )


def install_embedded_payload() -> list[str]:
    """Repair the private runtime and unpacked skill copy without admin rights."""
    bundle = resource_path(BUNDLE_NAME)
    if not bundle.is_file():
        raise FileNotFoundError(
            "没有找到随 EXE 打包的 bundle.zip。请重新下载官方 Windows EXE；"
            "如果你是开发者，请先运行 scripts/build_windows.ps1。"
        )
    APP_HOME.mkdir(parents=True, exist_ok=True)
    messages: list[str] = []
    ready, detail = _python_probe()
    version_file = APP_HOME / "bundle-version.txt"
    version_matches = False
    try:
        version_matches = version_file.read_text(encoding="utf-8").strip() == APP_VERSION
    except OSError:
        pass
    skills_complete = all(
        (APP_HOME / "skills" / name / "SKILL.md").is_file() for name in SKILL_NAMES
    )

    if ready and version_matches and skills_complete:
        messages.append("内置运行环境已完整，无需重新解压。")
    else:
        messages.append("正在解包内置 Python / 依赖 / ffmpeg / 技能文件（不需要管理员权限）……")
        with tempfile.TemporaryDirectory(prefix=".vibevideo-stage-", dir=APP_HOME) as stage_name:
            stage = Path(stage_name)
            safe_extract_zip(bundle, stage)
            for directory in ("python", "bin", "skills", "docs"):
                _copy_tree_contents(stage / directory, APP_HOME / directory)
            for name in ("README.md", "SETUP.md", "LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md", "COPYING.GPLv3"):
                source = stage / name
                if source.is_file():
                    shutil.copy2(source, APP_HOME / name)
            version_source = stage / "bundle-version.txt"
            version_value = version_source.read_text(encoding="utf-8").strip() if version_source.exists() else APP_VERSION
            version_file.write_text(version_value + "\n", encoding="utf-8")
        ready, detail = _python_probe(timeout=90)
        if not ready:
            raise RuntimeError("内置运行环境自检失败：" + detail)
        messages.append("环境自检通过：" + detail)

    try:
        env_warnings = set_user_environment()
        messages.extend(env_warnings)
    except Exception as exc:
        messages.append(f"已安装，但写入当前用户 PATH 失败：{exc}")
    return messages


def set_user_environment() -> list[str]:
    """Add the embedded python and ffmpeg to this user's PATH (no admin required)."""
    if os.name != "nt":
        os.environ["PATH"] = os.pathsep.join(
            [str(APP_HOME / "python"), str(APP_HOME / "bin"), os.environ.get("PATH", "")]
        )
        os.environ["VIBEVIDEO_HOME"] = str(APP_HOME)
        return ["当前不是 Windows；仅为当前进程更新 PATH。"]

    import winreg  # Windows-only

    additions = [str(APP_HOME / "python"), str(APP_HOME / "bin")]
    key_path = r"Environment"
    access = winreg.KEY_READ | winreg.KEY_SET_VALUE
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, access) as key:
        try:
            old_path, path_type = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            old_path, path_type = "", winreg.REG_EXPAND_SZ
        entries = [part for part in str(old_path).split(";") if part]
        normalized = {os.path.normcase(os.path.normpath(part.strip('"'))) for part in entries}
        for addition in additions:
            if os.path.normcase(os.path.normpath(addition)) not in normalized:
                entries.append(addition)
                normalized.add(os.path.normcase(os.path.normpath(addition)))
        winreg.SetValueEx(key, "Path", 0, path_type, ";".join(entries))
        winreg.SetValueEx(key, "VIBEVIDEO_HOME", 0, winreg.REG_SZ, str(APP_HOME))
        winreg.SetValueEx(key, "AUTODL_ENV_FILE", 0, winreg.REG_SZ, str(TOKEN_FILE))

    os.environ["PATH"] = os.pathsep.join(additions + [os.environ.get("PATH", "")])
    os.environ["VIBEVIDEO_HOME"] = str(APP_HOME)
    os.environ["AUTODL_ENV_FILE"] = str(TOKEN_FILE)
    try:
        HWND_BROADCAST = 0xFFFF
        WM_SETTINGCHANGE = 0x001A
        result = ctypes.c_ulong()
        ctypes.windll.user32.SendMessageTimeoutW(
            HWND_BROADCAST,
            WM_SETTINGCHANGE,
            0,
            "Environment",
            2,
            5000,
            ctypes.byref(result),
        )
    except Exception:
        pass
    return [
        "已把内置 Python 与 ffmpeg 加入当前用户 PATH；请关闭并重新打开 AI Agent 使其生效。"
    ]


def install_skills(targets: list[tuple[str, Path]]) -> list[str]:
    source = APP_HOME / "skills"
    if not source.is_dir():
        raise FileNotFoundError("技能文件还未解包，请先点击“一键检测并补齐环境”。")
    results: list[str] = []
    for label, destination in targets:
        destination.mkdir(parents=True, exist_ok=True)
        for skill_name in SKILL_NAMES:
            src = source / skill_name
            if not src.is_dir():
                raise FileNotFoundError(f"技能包不完整：缺少 {skill_name}")
            _copy_tree_contents(src, destination / skill_name)
        results.append(f"{label}：安装/修复完成 → {destination}")
    return results


def secure_token_file(token: str) -> list[str]:
    token = token.strip()
    if token.lower().startswith("bearer "):
        token = token.split(" ", 1)[1].strip()
    if not token:
        raise ValueError("请先粘贴 AutoDL 开发者 Token。")
    if any(ord(char) < 32 or ord(char) == 127 for char in token):
        raise ValueError("Token 不能包含换行或控制字符。")
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(f"AUTODL_TOKEN={token}\n", encoding="utf-8")
    warnings: list[str] = []
    if os.name == "nt":
        user = os.environ.get("USERNAME", "")
        domain = os.environ.get("USERDOMAIN", "")
        account = f"{domain}\\{user}" if domain and user else user
        if account:
            try:
                result = subprocess.run(
                    ["icacls.exe", str(TOKEN_FILE), "/inheritance:r", "/grant:r", f"{account}:(F)"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=15,
                    check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if result.returncode != 0:
                    warnings.append("Token 已保存，但 Windows ACL 加固未成功；请检查该文件的访问权限。")
            except (OSError, subprocess.TimeoutExpired):
                warnings.append("Token 已保存；系统未能自动收紧该文件的访问权限。")
    return warnings


def validate_autodl_token(token: str) -> tuple[str, list[str]]:
    python_exe = _portable_python()
    app_script = APP_HOME / "skills" / "autodl-app-instance" / "scripts" / "autodl_app.py"
    if not python_exe.is_file() or not app_script.is_file():
        raise RuntimeError("内置环境缺失，请先点击“一键检测并补齐环境”。")
    env = os.environ.copy()
    env["AUTODL_TOKEN"] = token
    env["AUTODL_ENV_FILE"] = str(TOKEN_FILE)
    env["PYTHONUTF8"] = "1"
    env["PATH"] = os.pathsep.join(
        [str(APP_HOME / "python"), str(APP_HOME / "bin"), env.get("PATH", "")]
    )
    try:
        result = subprocess.run(
            [str(python_exe), str(app_script), "list"],
            cwd=str(APP_HOME),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=75,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("连接 AutoDL 超时（75 秒）。请检查网络后重试；此操作不会开机或产生 GPU 费用。")
    output = ((result.stdout or "") + "\n" + (result.stderr or "")).replace(token, "<已隐藏>").strip()
    if result.returncode != 0:
        raise RuntimeError("AutoDL 验证失败：\n" + (output[-1800:] or "请检查 Token 和网络。"))
    instances = []
    for line in (result.stdout or "").splitlines():
        fields = line.split("\t")
        if len(fields) >= 4:
            uuid, status, region, application = fields[:4]
            instances.append(f"{application or '未命名应用'} | {uuid} | {status} | {region}")
    if not instances:
        return "Token 有效，账号下暂未发现应用实例。", []
    return f"Token 验证成功，发现 {len(instances)} 台应用实例：", instances


def installed_skill_count(destination: Path) -> int:
    return sum(1 for name in SKILL_NAMES if (destination / name / "SKILL.md").is_file())


class SetupApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.busy = False
        self.action_widgets: list[tk.Widget] = []
        self.root.title(APP_TITLE)
        self.root.geometry("800x800")
        self.root.minsize(720, 700)
        self.root.configure(bg="#f4f7fb")
        self._build_style()
        self._build_ui()
        self.refresh_status()

    def _build_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("vista")
        except tk.TclError:
            try:
                style.theme_use("clam")
            except tk.TclError:
                pass
        style.configure("TFrame", background="#f4f7fb")
        style.configure("Card.TFrame", background="#ffffff")
        style.configure("TLabel", background="#f4f7fb", foreground="#243447", font=("Microsoft YaHei UI", 9))
        style.configure("Card.TLabel", background="#ffffff", foreground="#243447", font=("Microsoft YaHei UI", 9))
        style.configure("Title.TLabel", background="#f4f7fb", foreground="#17324d", font=("Microsoft YaHei UI", 19, "bold"))
        style.configure("Subtitle.TLabel", background="#f4f7fb", foreground="#526579", font=("Microsoft YaHei UI", 9))
        style.configure("Section.TLabel", background="#ffffff", foreground="#17324d", font=("Microsoft YaHei UI", 11, "bold"))
        style.configure("Accent.TButton", font=("Microsoft YaHei UI", 10, "bold"), padding=(12, 8))
        style.configure("TButton", padding=(8, 5))

    def _build_ui(self) -> None:
        viewport = ttk.Frame(self.root)
        viewport.pack(fill="both", expand=True)
        canvas = tk.Canvas(viewport, highlightthickness=0, background="#f4f7fb")
        scrollbar = ttk.Scrollbar(viewport, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        outer = ttk.Frame(canvas, padding=(18, 16, 18, 14))
        window_id = canvas.create_window((0, 0), window=outer, anchor="nw")
        outer.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window_id, width=event.width))
        canvas.bind_all("<MouseWheel>", lambda event: canvas.yview_scroll(-int(event.delta / 120), "units"))
        ttk.Label(outer, text="Vibe Video 本地助手", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="一键补齐本地环境、安装 9 个技能，并检查 AutoDL 连接。无需手动装 Python / OpenCV / ffmpeg。",
            style="Subtitle.TLabel",
            wraplength=720,
        ).pack(anchor="w", pady=(3, 12))

        status_card = ttk.Frame(outer, style="Card.TFrame", padding=12)
        status_card.pack(fill="x", pady=(0, 10))
        ttk.Label(status_card, text="环境监测", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        self.local_status = ttk.Label(status_card, text="本地运行环境：正在检测…", style="Card.TLabel")
        self.local_status.pack(anchor="w", pady=2)
        self.skills_status = ttk.Label(status_card, text="技能安装：正在检测…", style="Card.TLabel")
        self.skills_status.pack(anchor="w", pady=2)
        self.token_status = ttk.Label(status_card, text="AutoDL 凭证：正在检测…", style="Card.TLabel")
        self.token_status.pack(anchor="w", pady=2)

        agent_card = ttk.Frame(outer, style="Card.TFrame", padding=12)
        agent_card.pack(fill="x", pady=(0, 10))
        ttk.Label(agent_card, text="安装到你的 AI Agent", style="Section.TLabel").pack(anchor="w")
        ttk.Label(
            agent_card,
            text="勾选已安装的 Agent；会把技能复制到它的用户级 Skills 目录。更新时仅覆盖这 9 个同名技能。",
            style="Card.TLabel",
            wraplength=700,
        ).pack(anchor="w", pady=(3, 7))
        self.agent_vars: dict[str, tk.BooleanVar] = {}
        self.agent_paths: dict[str, tk.StringVar] = {}
        for label, default_path in AGENT_DIRS:
            key = label
            detected = default_path.parent.exists() or default_path.exists()
            selected = detected or label.startswith("ZCode")
            self.agent_vars[key] = tk.BooleanVar(value=selected)
            self.agent_paths[key] = tk.StringVar(value=str(default_path))
            row = ttk.Frame(agent_card, style="Card.TFrame")
            row.pack(fill="x", pady=2)
            ttk.Checkbutton(row, text=label, variable=self.agent_vars[key]).pack(side="left", padx=(0, 8))
            ttk.Entry(row, textvariable=self.agent_paths[key]).pack(side="left", fill="x", expand=True)
            browse = ttk.Button(row, text="浏览…", command=lambda k=key: self.browse_agent_path(k))
            browse.pack(side="left", padx=(6, 0))

        custom_card = ttk.Frame(outer, style="Card.TFrame", padding=12)
        custom_card.pack(fill="x", pady=(0, 10))
        self.custom_enabled = tk.BooleanVar(value=False)
        self.custom_path = tk.StringVar()
        custom_row = ttk.Frame(custom_card, style="Card.TFrame")
        custom_row.pack(fill="x")
        ttk.Checkbutton(custom_row, text="自定义 Skills 目录", variable=self.custom_enabled).pack(side="left", padx=(0, 8))
        ttk.Entry(custom_row, textvariable=self.custom_path).pack(side="left", fill="x", expand=True)
        ttk.Button(custom_row, text="浏览…", command=self.browse_custom_path).pack(side="left", padx=(6, 0))

        install_row = ttk.Frame(outer)
        install_row.pack(fill="x", pady=(0, 10))
        self.repair_button = ttk.Button(
            install_row,
            text="一键检测并补齐环境 / 安装技能",
            style="Accent.TButton",
            command=self.start_repair,
        )
        self.repair_button.pack(side="left")
        self.refresh_button = ttk.Button(install_row, text="重新检测", command=self.refresh_status)
        self.refresh_button.pack(side="left", padx=(8, 0))
        self.action_widgets.extend([self.repair_button, self.refresh_button])

        credential_card = ttk.Frame(outer, style="Card.TFrame", padding=12)
        credential_card.pack(fill="x", pady=(0, 10))
        ttk.Label(credential_card, text="AutoDL 账号凭证（需要你提供）", style="Section.TLabel").pack(anchor="w")
        ttk.Label(
            credential_card,
            text="先在 AutoDL 创建 MINIMAX-H3 应用实例并申请开发者 Token，再粘贴到这里。助手只做只读列表验证，不会替你开机、下单或产生 GPU 费用。",
            style="Card.TLabel",
            wraplength=700,
        ).pack(anchor="w", pady=(3, 7))
        token_row = ttk.Frame(credential_card, style="Card.TFrame")
        token_row.pack(fill="x")
        self.token_var = tk.StringVar(value=current_saved_token())
        self.token_entry = ttk.Entry(token_row, textvariable=self.token_var, show="●")
        self.token_entry.pack(side="left", fill="x", expand=True)
        self.show_token_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            token_row,
            text="显示",
            variable=self.show_token_var,
            command=self.toggle_token_visibility,
        ).pack(side="left", padx=(8, 0))
        credential_buttons = ttk.Frame(credential_card, style="Card.TFrame")
        credential_buttons.pack(fill="x", pady=(8, 0))
        self.validate_button = ttk.Button(
            credential_buttons,
            text="保存 Token 并验证 AutoDL",
            command=self.start_token_validation,
        )
        self.validate_button.pack(side="left")
        ttk.Button(
            credential_buttons,
            text="打开 AutoDL 官网",
            command=lambda: webbrowser.open("https://www.autodl.com/"),
        ).pack(side="left", padx=(8, 0))
        self.action_widgets.append(self.validate_button)

        info = ttk.Label(
            outer,
            text=(
                "说明：本 EXE 是安装/环境监测助手，不是独立 AI Agent。生成视频仍需要一个支持 Skills 的 AI Agent，"
                "以及 AutoDL 账号、实例和 Token。音乐/TTS 是可选功能，Windows 还需 SSH/expect 通道；不影响 H3 视频主流程。"
            ),
            style="Subtitle.TLabel",
            wraplength=720,
            justify="left",
        )
        info.pack(anchor="w", pady=(0, 8))

        log_card = ttk.Frame(outer, style="Card.TFrame", padding=8)
        log_card.pack(fill="both", expand=True)
        ttk.Label(log_card, text="操作记录（不会显示 Token）", style="Section.TLabel").pack(anchor="w", pady=(0, 4))
        self.log_box = tk.Text(
            log_card,
            height=7,
            wrap="word",
            font=("Consolas", 9),
            relief="solid",
            borderwidth=1,
            background="#fbfcfe",
            foreground="#334155",
            state="disabled",
        )
        self.log_box.pack(fill="both", expand=True)
        self.log("助手已启动。可先点“一键检测并补齐环境 / 安装技能”。")

    def log(self, message: str) -> None:
        timestamp = time.strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{timestamp}] {message}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def browse_agent_path(self, key: str) -> None:
        path = filedialog.askdirectory(
            title="选择该 Agent 的 Skills 目录",
            initialdir=self.agent_paths[key].get() or str(Path.home()),
        )
        if path:
            self.agent_paths[key].set(path)

    def browse_custom_path(self) -> None:
        path = filedialog.askdirectory(title="选择要安装 Skills 的目录", initialdir=str(Path.home()))
        if path:
            self.custom_path.set(path)
            self.custom_enabled.set(True)

    def toggle_token_visibility(self) -> None:
        self.token_entry.configure(show="" if self.show_token_var.get() else "●")

    def selected_targets(self) -> list[tuple[str, Path]]:
        targets = []
        for label, _default in AGENT_DIRS:
            if self.agent_vars[label].get():
                raw = self.agent_paths[label].get().strip()
                if raw:
                    targets.append((label, Path(raw).expanduser()))
        if self.custom_enabled.get() and self.custom_path.get().strip():
            targets.append(("自定义", Path(self.custom_path.get().strip()).expanduser()))
        # Avoid installing twice into the same directory.
        unique: dict[str, tuple[str, Path]] = {}
        for label, path in targets:
            unique.setdefault(os.path.normcase(os.path.abspath(path)), (label, path))
        return list(unique.values())

    def _set_busy(self, busy: bool, message: str) -> None:
        self.busy = busy
        for widget in self.action_widgets:
            try:
                widget.configure(state="disabled" if busy else "normal")
            except tk.TclError:
                pass
        self.root.configure(cursor="watch" if busy else "")
        self.root.update_idletasks()
        self.log(message)

    def start_task(
        self,
        label: str,
        work: Callable[[], object],
        on_success: Callable[[object], None] | None = None,
    ) -> None:
        if self.busy:
            return
        self._set_busy(True, label)

        def worker() -> None:
            try:
                result = work()
            except Exception as exc:
                self.root.after(0, lambda error=str(exc): self.finish_task(False, error, None))
            else:
                self.root.after(0, lambda value=result: self.finish_task(True, "", (value, on_success)))

        threading.Thread(target=worker, name="vibevideo-setup", daemon=True).start()

    def finish_task(self, ok: bool, error: str, payload: object) -> None:
        self.busy = False
        for widget in self.action_widgets:
            try:
                widget.configure(state="normal")
            except tk.TclError:
                pass
        self.root.configure(cursor="")
        if not ok:
            self.log("失败：" + error.replace(self.token_var.get(), "<已隐藏>") if self.token_var.get() else "失败：" + error)
            messagebox.showerror("操作未完成", error.replace(self.token_var.get(), "<已隐藏>") if self.token_var.get() else error)
            self.refresh_status()
            return
        result, callback = payload  # type: ignore[misc]
        if isinstance(result, list):
            for line in result:
                self.log(str(line))
        elif isinstance(result, tuple) and result and isinstance(result[0], list):
            for line in result[0]:
                self.log(str(line))
        else:
            self.log(str(result))
        if callback:
            callback(result)
        self.refresh_status()

    def start_repair(self) -> None:
        targets = self.selected_targets()
        if not targets:
            if not messagebox.askyesno(
                "尚未选择 Agent",
                "仍要补齐本地运行环境吗？（不会安装技能；你之后可以重新打开助手安装。）",
            ):
                return
        existing = [str(path) for _label, path in targets if path.exists()]
        if existing and not messagebox.askyesno(
            "更新技能确认",
            "将安装/更新项目自带的 9 个同名技能文件；目标目录中的其他文件不会删除。\n\n" + "\n".join(existing),
        ):
            return

        def work() -> list[str]:
            messages = install_embedded_payload()
            if targets:
                messages.extend(install_skills(targets))
            else:
                messages.append("本地运行环境已补齐；未选择 Agent，因此跳过技能复制。")
            return messages

        self.start_task("开始检测并补齐本地环境……", work)

    def start_token_validation(self) -> None:
        token = self.token_var.get().strip()
        if not token:
            messagebox.showwarning("缺少 Token", "请粘贴 AutoDL 开发者 Token。")
            return
        if not messagebox.askyesno(
            "保存并验证 Token",
            f"Token 将保存在当前 Windows 用户目录：\n{TOKEN_FILE}\n\n继续后会向 AutoDL 发起只读“列出实例”请求，不会开机或产生 GPU 费用。",
        ):
            return

        def work() -> tuple[list[str], list[str]]:
            messages = install_embedded_payload()
            token_warnings = secure_token_file(token)
            summary, instances = validate_autodl_token(token)
            messages.extend(token_warnings)
            return [*messages, summary], instances

        self.start_task(
            "正在安全保存凭证并只读验证 AutoDL……",
            work,
            on_success=self.show_validation_result,
        )

    def show_validation_result(self, result: object) -> None:
        _messages, instances = result  # type: ignore[misc]
        if instances:
            text = "\n".join(instances)
            self.log("AutoDL 实例列表：\n" + text)
            messagebox.showinfo("AutoDL 验证成功", "已连接并列出实例：\n\n" + text)
        else:
            messagebox.showinfo(
                "Token 有效，尚未发现实例",
                "Token 有效，但账号下没有应用实例。请在 AutoDL 控制台创建 MINIMAX-H3 实例；此助手不会自动创建或开机。",
            )

    def refresh_status(self) -> None:
        if self.busy:
            return
        self.local_status.configure(text="本地运行环境：正在检测…")
        self.skills_status.configure(text="技能安装：正在检测…")
        self.token_status.configure(text="AutoDL 凭证：正在检测…")
        targets = self.selected_targets()

        def worker() -> None:
            runtime_ok, detail = _python_probe(timeout=45)
            skill_counts = [(label, installed_skill_count(path)) for label, path in targets]
            token_ready = bool(current_saved_token())
            self.root.after(
                0,
                lambda: self.show_status(runtime_ok, detail, skill_counts, token_ready),
            )

        threading.Thread(target=worker, name="vibevideo-status", daemon=True).start()

    def show_status(
        self,
        runtime_ok: bool,
        detail: str,
        skill_counts: list[tuple[str, int]],
        token_ready: bool,
    ) -> None:
        if runtime_ok:
            self.local_status.configure(text="本地运行环境：✓ 已就绪（内置 Python / httpx / NumPy / OpenCV / ffmpeg / ffprobe）")
        else:
            self.local_status.configure(text="本地运行环境：! 尚未就绪，点击上方按钮自动补齐")
        if not skill_counts:
            skills_text = "技能安装：未选择安装目标"
        elif all(count == len(SKILL_NAMES) for _label, count in skill_counts):
            skills_text = "技能安装：✓ 已安装到所选 Agent（共 9 个技能）"
        else:
            missing = ", ".join(f"{label} {count}/9" for label, count in skill_counts)
            skills_text = "技能安装：! 尚未完整安装（" + missing + "）"
        self.skills_status.configure(text=skills_text)
        self.token_status.configure(
            text="AutoDL 凭证：✓ 本机已保存（不会在界面或日志中显示）" if token_ready else "AutoDL 凭证：! 尚未配置；需粘贴你自己的 Token"
        )
        if not runtime_ok:
            self.log("本地环境检测到缺项：" + detail[:240])


def main() -> int:
    if sys.platform != "win32" and getattr(sys, "frozen", False):
        root = tk.Tk()
        messagebox.showerror("系统不兼容", "此 EXE 只支持 Windows 10/11 x64。")
        root.destroy()
        return 2
    root = tk.Tk()
    SetupApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
