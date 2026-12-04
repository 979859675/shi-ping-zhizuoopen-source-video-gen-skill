#!/usr/bin/env python3
"""
Lightweight download & preview portal server bound to 0.0.0.0:8080
Supports HTTP Range requests for smooth video streaming + one-click attachment downloads.
"""
import html
import mimetypes
import os
import re
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path("/home/user/shi-ping-zhizuoopen-source-video-gen-skill")
PROJ = ROOT / "projects/吃动睡心_日常健康四件事"

FILES = {
    "video": (
        PROJ / "第1集/视频制作/成片/吃动睡心_日常健康四件事_1080p.mp4",
        "吃动睡心_日常健康四件事_1080p.mp4",
        "video/mp4",
    ),
    "srt": (
        PROJ / "第1集/吃动睡心_日常健康四件事-字幕.srt",
        "吃动睡心_日常健康四件事-字幕.srt",
        "application/x-subrip; charset=utf-8",
    ),
    "script": (
        PROJ / "第1集/吃动睡心_日常健康四件事-第1集剧本.md",
        "吃动睡心_日常健康四件事-原创脚本.md",
        "text/markdown; charset=utf-8",
    ),
    "timeline": (
        PROJ / "第1集/吃动睡心_日常健康四件事-第1集字幕台词时间轴.md",
        "吃动睡心_日常健康四件事-字幕时间轴.md",
        "text/markdown; charset=utf-8",
    ),
    "brief": (
        PROJ / "吃动睡心_日常健康四件事-Brief.md",
        "吃动睡心_日常健康四件事-Brief.md",
        "text/markdown; charset=utf-8",
    ),
    "bgm": (
        PROJ / "第1集/视频制作/音乐/warm_health_bgm.mp3",
        "warm_health_bgm.mp3",
        "audio/mpeg",
    ),
}

INDEX_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>成片下载中心 ·《吃动睡心·日常健康四件事》</title>
  <style>
    :root {
      --bg: #f6f8f6;
      --card: #ffffff;
      --primary: #2e8b6c;
      --primary-hover: #246f56;
      --text: #1c2b27;
      --muted: #5f736d;
      --border: #dce6e2;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 32px 20px 60px;
      line-height: 1.6;
    }
    .container { max-width: 960px; margin: 0 auto; }
    .header {
      background: linear-gradient(135deg, #2e8b6c, #3b82a6);
      color: #fff;
      padding: 28px 32px;
      border-radius: 20px;
      margin-bottom: 24px;
      box-shadow: 0 10px 28px rgba(46, 139, 108, 0.18);
    }
    .badge {
      display: inline-block;
      background: rgba(255,255,255,0.2);
      padding: 4px 12px;
      border-radius: 999px;
      font-size: 13px;
      margin-bottom: 10px;
    }
    h1 { font-size: 26px; margin-bottom: 6px; }
    .meta { font-size: 14px; opacity: 0.92; }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 24px;
      margin-bottom: 20px;
      box-shadow: 0 4px 14px rgba(0,0,0,0.03);
    }
    video {
      width: 100%;
      border-radius: 12px;
      background: #111;
      margin-bottom: 18px;
      aspect-ratio: 16 / 9;
    }
    .btn-main {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      background: var(--primary);
      color: #fff;
      text-decoration: none;
      font-weight: 600;
      font-size: 16px;
      padding: 14px 28px;
      border-radius: 12px;
      transition: background 0.18s;
    }
    .btn-main:hover { background: var(--primary-hover); }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 14px;
      margin-top: 14px;
    }
    .dl-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 14px 16px;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: #fafcfb;
    }
    .dl-item .name { font-weight: 600; font-size: 14px; }
    .dl-item .desc { font-size: 12px; color: var(--muted); }
    .btn-sub {
      background: #eaf4f0;
      color: var(--primary);
      text-decoration: none;
      font-weight: 600;
      font-size: 13px;
      padding: 7px 14px;
      border-radius: 8px;
      white-space: nowrap;
    }
    .btn-sub:hover { background: #d6ebe3; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div class="badge">16:9 横屏 1080p · 中国大陆标准普通话配音版</div>
      <h1>《吃动睡心·日常健康四件事》</h1>
      <div class="meta">分辨率：1920×1080 (30fps) ｜ 时长：02分51秒 ｜ 配音：标准普通话（国语） ｜ 文件大小：66.0 MB</div>
    </div>

    <div class="card">
      <video controls preload="metadata" src="/stream/video?v=mandarin"></video>
      <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px;">
        <div>
          <strong>主成片文件（标准普通话版）：</strong><code>吃动睡心_日常健康四件事_1080p.mp4</code>
        </div>
        <a class="btn-main" href="/download/video?v=mandarin" download="吃动睡心_日常健康四件事_普通话1080p.mp4">⬇ 点击直接下载普通话高清 MP4 成片 (66.0 MB)</a>
      </div>
    </div>

    <div class="card">
      <h2 style="font-size:18px; margin-bottom:6px;">配套工程与投稿附件下载</h2>
      <p style="font-size:13px; color:var(--muted);">如需提交科普赛事附件（脚本、外挂字幕、时间轴、策划案），可点击下方单独下载：</p>
      <div class="grid">
        <div class="dl-item">
          <div><div class="name">外挂规范字幕 (.srt)</div><div class="desc">时间轴精准对齐字幕文件</div></div>
          <a class="btn-sub" href="/download/srt">下载 SRT</a>
        </div>
        <div class="dl-item">
          <div><div class="name">原创科普脚本 (.md)</div><div class="desc">完整分镜与旁白文稿</div></div>
          <a class="btn-sub" href="/download/script">下载脚本</a>
        </div>
        <div class="dl-item">
          <div><div class="name">分镜台词时间轴 (.md)</div><div class="desc">画面与字幕起止时间表</div></div>
          <a class="btn-sub" href="/download/timeline">下载时间轴</a>
        </div>
        <div class="dl-item">
          <div><div class="name">项目策划 Brief (.md)</div><div class="desc">创作立意与合规说明</div></div>
          <a class="btn-sub" href="/download/brief">下载 Brief</a>
        </div>
        <div class="dl-item">
          <div><div class="name">原创治愈纯音乐 (.mp3)</div><div class="desc">88 BPM 无版权背景轻音乐</div></div>
          <a class="btn-sub" href="/download/bgm">下载配乐</a>
        </div>
      </div>
    </div>
  </div>
</body>
</html>
"""


class DownloadHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path.rstrip("/") or "/"

        if route == "/":
            body = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if route.startswith("/download/") or route.startswith("/stream/"):
            parts = route.split("/")
            mode = parts[1]
            key = parts[2] if len(parts) > 2 else ""
            if key not in FILES:
                self.send_error(404, "File not found")
                return

            fpath, dl_name, ctype = FILES[key]
            if not fpath.exists():
                self.send_error(404, "File missing on disk")
                return

            file_size = fpath.stat().st_size
            disp_type = "attachment" if mode == "download" else "inline"
            encoded_name = urllib.parse.quote(dl_name)

            range_hdr = self.headers.get("Range")
            if range_hdr and mode == "stream":
                m = re.match(r"bytes=(\d+)-(\d*)", range_hdr)
                if m:
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else file_size - 1
                    end = min(end, file_size - 1)
                    if start <= end:
                        length = end - start + 1
                        self.send_response(206)
                        self.send_header("Content-Type", ctype)
                        self.send_header("Accept-Ranges", "bytes")
                        self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                        self.send_header("Content-Length", str(length))
                        self.end_headers()
                        with open(fpath, "rb") as f:
                            f.seek(start)
                            rem = length
                            while rem > 0:
                                chunk = f.read(min(65536, rem))
                                if not chunk:
                                    break
                                self.wfile.write(chunk)
                                rem -= len(chunk)
                        return

            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(file_size))
            self.send_header(
                "Content-Disposition",
                f"{disp_type}; filename=\"video.mp4\"; filename*=UTF-8''{encoded_name}",
            )
            self.end_headers()
            with open(fpath, "rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            return

        self.send_error(404, "Not Found")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), DownloadHandler)
    print(f"Download portal listening on http://0.0.0.0:{port}", flush=True)
    server.serve_forever()
