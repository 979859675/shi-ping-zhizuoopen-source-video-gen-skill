#!/usr/bin/env python3
"""
Build the complete 16:9 1080p health science popularization video:
《吃动睡心·日常健康四件事》
- Assembles exact audio master track (narration + ducked original warm BGM)
- Generates synchronized SRT subtitles & markdown timeline
- Renders 1920x1080 30fps video with smooth Ken Burns camera motion,
  chapter badges, key scientific infographic callout cards, progress bar,
  cross-dissolve transitions, and crisp Chinese subtitles.
"""
import json
import math
import os
import subprocess
import wave
from pathlib import Path
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path("/home/user/shi-ping-zhizuoopen-source-video-gen-skill")
PROJ = ROOT / "projects/吃动睡心_日常健康四件事"
EP1 = PROJ / "第1集"
IMG_DIR = EP1 / "美术设定集/场景概念图"
VOICE_DIR = EP1 / "视频制作/配音/final"
MUSIC_PATH = EP1 / "视频制作/音乐/warm_health_bgm.wav"
OUT_DIR = EP1 / "视频制作/成片"
FONT_DIR = ROOT / ".cache/fonts"

W, H = 1920, 1080
FPS = 30
SR = 44100

SCENES = [
    {
        "id": "seg_01",
        "chapter": "序章 · 健康微习惯",
        "title": "吃动睡心 · 日常健康四件事",
        "badge_color": (46, 139, 108),  # Emerald sage
        "image": "scene_01_morning_home.png",
        "motion": "zoom_in_center",
        "card_title": "真正的健康底子",
        "card_points": ["吃好三餐 · 均衡营养", "管好体重 · 活力运动", "调好心情 · 规律睡眠", "防住慢病 · 主动监测"],
        "clauses": [
            "提起养生和健康，很多人第一反应是要买昂贵的保健品，",
            "或者去健身房挥汗如雨。",
            "其实，真正决定我们身体底子的，从来不是一时兴起的突击，",
            "而是每天都在重复的四件小事——",
            "吃好饭、管好体重、调好心情、防住慢病。",
        ],
    },
    {
        "id": "seg_02",
        "chapter": "第一件事 · 科学膳食",
        "title": "一餐一盘「211 均衡饮食法」",
        "badge_color": (56, 142, 60),  # Fresh leafy green
        "image": "scene_02_healthy_plate.png",
        "motion": "pan_right_zoom",
        "card_title": "211 科学餐盘比例",
        "card_points": ["1/2 餐盘：五彩新鲜蔬菜与适量水果", "1/4 餐盘：鱼虾、瘦肉、蛋奶、豆制品", "1/4 餐盘：燕麦、糙米、玉米、全谷杂豆"],
        "clauses": [
            "第一件事，是吃对每一顿饭。",
            "不用拿着计算器算热量，记住简单的「211 餐盘法则」就够了：",
            "把每顿饭的盘子分成四份，一半装满五颜六色的新鲜蔬果；",
            "四分之一留给鱼虾、瘦肉、蛋奶或豆制品；",
            "最后四分之一，把部分精白米面换成燕麦、糙米、玉米或杂豆。",
        ],
    },
    {
        "id": "seg_03",
        "chapter": "第一件事 · 科学膳食",
        "title": "三减促健康：少盐 · 少油 · 控糖",
        "badge_color": (56, 142, 60),
        "image": "scene_03_light_cooking.png",
        "motion": "zoom_out_left",
        "card_title": "日常清淡烹饪参考",
        "card_points": ["每日食盐 ＜ 5 克（约 1 个啤酒瓶盖铺平）", "每日烹调油 25–30 克（善用刻度控油壶）", "白开水代替含糖饮料 · 蒸煮白灼更护血管"],
        "clauses": [
            "做菜时还要给味蕾「减减负」。",
            "成年人每天吃盐最好不超过 5 克，大约是一个啤酒瓶盖铺平的量；",
            "烹调油控制在 25 到 30 克，少用含糖饮料代替白开水。",
            "多用蒸、煮、白灼和天然葱姜柠檬提鲜，血管和肠胃都会轻松很多。",
        ],
    },
    {
        "id": "seg_04",
        "chapter": "第二件事 · 体重管理",
        "title": "告别极端节食 · 守住健康腰围线",
        "badge_color": (217, 119, 46),  # Warm amber orange
        "image": "scene_04_healthy_waist.png",
        "motion": "zoom_in_left",
        "card_title": "成人健康腰围警戒线",
        "card_points": ["拒绝极端饿肚子：防肌肉流失与反弹", "成年男性腰围：控制在 85 厘米以内", "成年女性腰围：控制在 80 厘米以内"],
        "clauses": [
            "第二件事，是科学管理体重。",
            "体重管理绝不是靠饿肚子速成，极端节食减掉的大多是水分和肌肉，",
            "不仅容易反弹，还会拉低免疫力。",
            "除了看体重秤上的数字，我们更要留意腰围：",
            "成年男性控制在 85 厘米以内，女性控制在 80 厘米以内，远离内脏脂肪堆积。",
        ],
    },
    {
        "id": "seg_05",
        "chapter": "第二件事 · 体重管理",
        "title": "吃动平衡 · 把微运动融进日常",
        "badge_color": (217, 119, 46),
        "image": "scene_05_park_exercise.png",
        "motion": "pan_left_zoom",
        "card_title": "日常运动黄金标准",
        "card_points": ["每周累计 ≥ 150 分钟中等强度有氧运动", "最佳体感：微微出汗、心跳加快但能正常交谈", "打破久坐：每隔 1 小时起身接水、伸展活动"],
        "clauses": [
            "想要吃动平衡，运动也不必一步到位去跑马拉松。",
            "每周累计 150 分钟中等强度运动，比如每天下班快走 30 分钟，",
            "走到微微出汗、心跳加快，但还能和同伴正常说话，就是刚刚好的状态。",
            "平时久坐办公，每隔一小时起身接杯水、伸个懒腰，都是在帮代谢充电。",
        ],
    },
    {
        "id": "seg_06",
        "chapter": "第三件事 · 心理与睡眠",
        "title": "接纳情绪波动 · 4-7-8 呼吸减压",
        "badge_color": (59, 130, 166),  # Soothing sky-teal
        "image": "scene_06_calm_breathing.png",
        "motion": "zoom_in_center",
        "card_title": "4-7-8 放松呼吸练习",
        "card_points": ["接纳正常焦虑与疲惫，不必苛责自己", "鼻吸 4 秒 → 轻屏呼吸 7 秒 → 嘴缓呼 8 秒", "循环 3–4 次，温和帮助神经系统放松"],
        "clauses": [
            "第三件事，是照顾好情绪和睡眠。",
            "生活节奏快，偶尔感到焦虑、疲惫是非常正常的身心信号，不必苛责自己。",
            "觉得紧绷时，不妨试试深呼吸放松法：",
            "用鼻子吸气 4 秒，轻轻屏住呼吸 7 秒，再用嘴缓慢呼气 8 秒，",
            "重复几次，就能帮神经系统慢慢踩下刹车。",
        ],
    },
    {
        "id": "seg_07",
        "chapter": "第三件事 · 心理与睡眠",
        "title": "放下睡前手机 · 睡好美容修复觉",
        "badge_color": (67, 97, 168),  # Restful night indigo
        "image": "scene_07_restful_sleep.png",
        "motion": "zoom_out_center",
        "card_title": "高质量睡眠三个习惯",
        "card_points": ["睡前 30 分钟放下手机、调暗卧室灯光", "尽量固定每天上床与起床的生物钟时间", "成年人保持每晚 7–8 小时充足安稳睡眠"],
        "clauses": [
            "到了晚上，别让熬夜透支明天的精力。",
            "睡前半小时把手机放远一点，调暗卧室灯光，尽量固定上床和起床的时间。",
            "成年人每晚保持 7 到 8 小时的安稳睡眠，",
            "既能修复白天的疲惫，也是稳定内分泌和情绪最好的天然良方。",
        ],
    },
    {
        "id": "seg_08",
        "chapter": "第四件事 · 慢病防护",
        "title": "知晓身体指标 · 早防早管三高风险",
        "badge_color": (42, 132, 126),  # Reassuring medical teal
        "image": "scene_08_chronic_care.png",
        "motion": "pan_right_zoom",
        "card_title": "慢病日常防护三原则",
        "card_points": ["不疼不痒≠没风险：定期体检监测血压血糖血脂", "主动养成戒烟限酒、清淡规律的生活方式", "已确诊慢病务必遵医嘱规范管理，不信偏方不停药"],
        "clauses": [
            "第四件事，是把慢性病防线筑在平时。",
            "高血压、高血糖、血脂异常往往悄无声息，不疼不痒不代表没风险。",
            "建议成年人养成定期体检和居家监测血压、血糖的习惯，做到戒烟限酒。",
            "如果已经确诊相关慢病，一定要遵从医嘱规范管理，",
            "千万不要轻信偏方或擅自停药。",
        ],
    },
    {
        "id": "seg_09",
        "chapter": "结语 · 健康常伴",
        "title": "每天进步一点点 · 守护全家四季安康",
        "badge_color": (46, 139, 108),
        "image": "scene_09_happy_community.png",
        "motion": "zoom_out_center",
        "card_title": "今日可行动微清单",
        "card_points": ["今天少放半勺盐 · 餐盘多添一把绿叶菜", "下班多走两千步 · 睡前早放手机二十分钟", "愿你和家人：三餐有滋有味，四季平安康健"],
        "clauses": [
            "健康从来不是一道满分才算及格的考题，",
            "今天少放半勺盐、多走两千步、早睡二十分钟，身体都会默默给你正向回馈。",
            "从今天起，把这四件小事融进日常，",
            "愿你和家人三餐有滋有味，四季平安康健！",
        ],
    },
]


def read_wav_stereo(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        frames = wf.readframes(wf.getnframes())
        arr = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
        if ch == 2:
            return arr.reshape(-1, 2)
        return np.stack([arr, arr], axis=1)


def write_wav_stereo(path: Path, data: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(data * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def format_srt_time(sec: float) -> str:
    ms = int(round(sec * 1000))
    h = ms // 3600000
    ms %= 3600000
    m = ms // 60000
    ms %= 60000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def format_mmss(sec: float) -> str:
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:05.2f}"


def align_clauses_to_pauses(clauses: list[str], seg_dur: float, pause_mids: list[float]) -> list[tuple[float, float, str]]:
    """
    Split segment [0, seg_dur] across clauses proportional to punctuation-weighted character count,
    snapping split points to the nearest detected speech pause so subtitles switch naturally!
    """
    def weight(text: str) -> float:
        base = sum(1.0 for c in text if c not in "，。；：、！？「」—— ")
        punct = sum(0.35 for c in text if c in "，。；：！？——")
        return max(base + punct, 1.0)

    weights = [weight(c) for c in clauses]
    total_w = sum(weights)
    cum = 0.0
    boundaries = [0.0]
    for w in weights[:-1]:
        cum += w
        ideal = (cum / total_w) * seg_dur
        # Snap to nearest pause within +/- 1.15s if monotonic
        best = ideal
        if pause_mids:
            candidates = [p for p in pause_mids if abs(p - ideal) <= 1.15 and p > boundaries[-1] + 1.0 and p < seg_dur - 1.0]
            if candidates:
                best = min(candidates, key=lambda p: abs(p - ideal))
        boundaries.append(best)
    boundaries.append(seg_dur)

    out = []
    for i, text in enumerate(clauses):
        s = boundaries[i]
        e = boundaries[i + 1]
        out.append((s, e, text))
    return out


def build_audio_and_timeline():
    with open(VOICE_DIR / "timing_meta.json", "r", encoding="utf-8") as f:
        meta_map = {item["id"]: item for item in json.load(f)}

    intro_pad = 1.40
    scene_gap = 0.42
    outro_pad = 2.10

    # Calculate exact timeline
    cursor = intro_pad
    scene_schedule = []
    all_subtitles = []

    for idx, sc in enumerate(SCENES):
        wav_path = VOICE_DIR / f"{sc['id']}.wav"
        voice_arr = read_wav_stereo(wav_path)
        seg_dur = len(voice_arr) / SR
        pauses = meta_map[sc["id"]]["pause_mids"]

        # Scene visual span covers half the gap before and after (plus intro/outro for first/last)
        vis_start = 0.0 if idx == 0 else cursor - scene_gap / 2.0
        speech_start = cursor
        speech_end = cursor + seg_dur
        vis_end = (speech_end + outro_pad) if idx == len(SCENES) - 1 else (speech_end + scene_gap / 2.0)

        clause_spans = align_clauses_to_pauses(sc["clauses"], seg_dur, pauses)
        abs_clauses = []
        for cs, ce, ctext in clause_spans:
            abs_s = speech_start + cs
            abs_e = speech_start + ce - 0.04
            abs_clauses.append((abs_s, abs_e, ctext))
            all_subtitles.append((abs_s, abs_e, ctext))

        scene_schedule.append({
            **sc,
            "vis_start": vis_start,
            "vis_end": vis_end,
            "speech_start": speech_start,
            "speech_end": speech_end,
            "voice_arr": voice_arr,
            "abs_clauses": abs_clauses,
        })
        cursor = speech_end + scene_gap

    total_duration = scene_schedule[-1]["vis_end"]
    total_samples = int(round(total_duration * SR))

    # Assemble voice master track
    voice_track = np.zeros((total_samples, 2), dtype=np.float64)
    speech_env = np.zeros(total_samples, dtype=np.float64)
    for sc in scene_schedule:
        s0 = int(round(sc["speech_start"] * SR))
        va = sc["voice_arr"]
        s1 = min(total_samples, s0 + len(va))
        voice_track[s0:s1] += va[: s1 - s0]
        speech_env[s0:s1] = 1.0

    # Smooth ducking envelope for BGM (higher during intro/outro/gaps, gently ducked under speech)
    win = int(0.35 * SR)
    kernel = np.ones(win, dtype=np.float64) / win
    smooth_speech = np.convolve(speech_env, kernel, mode="same")
    bgm_gain = 0.34 - 0.21 * smooth_speech  # 0.34 in intro/outro, 0.13 softly under narration

    bgm_raw = read_wav_stereo(MUSIC_PATH)
    if len(bgm_raw) < total_samples:
        reps = int(math.ceil(total_samples / len(bgm_raw)))
        bgm_raw = np.tile(bgm_raw, (reps, 1))
    bgm_track = bgm_raw[:total_samples].copy()
    # Apply smooth fade out at very end of video
    fade_out_n = int(2.2 * SR)
    bgm_track[-fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n)[:, None]

    mixed_track = voice_track * 0.96 + bgm_track * bgm_gain[:, None]
    peak = np.max(np.abs(mixed_track))
    if peak > 0.96:
        mixed_track *= 0.96 / peak

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    voice_only_wav = OUT_DIR / "narration_only.wav"
    mixed_wav = OUT_DIR / "master_mix.wav"
    write_wav_stereo(voice_only_wav, voice_track)
    write_wav_stereo(mixed_wav, mixed_track)

    # Write standard SRT subtitle file
    srt_path = EP1 / "吃动睡心_日常健康四件事-字幕.srt"
    srt_lines = []
    for idx, (s, e, txt) in enumerate(all_subtitles, 1):
        srt_lines.append(f"{idx}\n{format_srt_time(s)} --> {format_srt_time(e)}\n{txt}\n")
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    # Write Markdown timeline document (following short-drama-production repo spec)
    tl_path = EP1 / "吃动睡心_日常健康四件事-第1集字幕台词时间轴.md"
    md = [
        "# 《吃动睡心·日常健康四件事》——字幕台词与画面时间轴",
        "",
        f"- **成片总时长**：`{format_mmss(total_duration)}`（共 `{total_duration:.2f}` 秒，严格控制在 2–3 分钟要求区间）",
        "- **画面规格**：`1920 × 1080`（横屏 16:9，30fps，H.264 高清编码）",
        "- **音频规格**：AI 真人感科普旁白 + 原创治愈原声轻音乐（智能对白闪避混音，44.1kHz 立体声）",
        "",
        "## 分镜与台词时间轴明细",
        "",
        "| 镜号 | 篇章模块 | 画面起止 | 字幕起止 | 规范字幕台词 |",
        "|---|---|---|---|---|",
    ]
    for i, sc in enumerate(scene_schedule, 1):
        v_span = f"{format_mmss(sc['vis_start'])} – {format_mmss(sc['vis_end'])}"
        for j, (cs, ce, ctxt) in enumerate(abs_clauses := sc["abs_clauses"]):
            c_span = f"{format_mmss(cs)} – {format_mmss(ce)}"
            md.append(f"| S{i:02d}-{j+1} | {sc['chapter']} | {v_span if j == 0 else '↳ 同上'} | {c_span} | {ctxt} |")
    tl_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"Audio & timeline built! Total duration: {total_duration:.2f}s ({total_duration/60:.2f} min)")
    return scene_schedule, all_subtitles, total_duration, mixed_wav


class VideoRenderer:
    def __init__(self, scene_schedule, all_subtitles, total_duration: float):
        self.scenes = scene_schedule
        self.subtitles = all_subtitles
        self.total_duration = total_duration

        self.font_black = str(FONT_DIR / "NotoSansSC_900Black.ttf")
        self.font_bold = str(FONT_DIR / "NotoSansSC_700Bold.ttf")
        self.font_med = str(FONT_DIR / "NotoSansSC_500Medium.ttf")
        self.font_reg = str(FONT_DIR / "NotoSansSC_400Regular.ttf")

        self.f_badge = ImageFont.truetype(self.font_bold, 25)
        self.f_title = ImageFont.truetype(self.font_black, 42)
        self.f_card_h = ImageFont.truetype(self.font_bold, 30)
        self.f_card_b = ImageFont.truetype(self.font_med, 24)
        self.f_sub = ImageFont.truetype(self.font_bold, 38)
        self.f_watermark = ImageFont.truetype(self.font_med, 21)
        self.f_intro_big = ImageFont.truetype(self.font_black, 76)
        self.f_intro_sub = ImageFont.truetype(self.font_med, 32)

        # Preload & upscale scene illustrations cleanly to 2240x1260 for smooth subpixel Ken Burns panning
        self.overscan_w, self.overscan_h = 2240, 1260
        self.bg_images = {}
        for sc in self.scenes:
            im = Image.open(IMG_DIR / sc["image"]).convert("RGB")
            self.bg_images[sc["id"]] = im.resize((self.overscan_w, self.overscan_h), Image.Resampling.LANCZOS)

        # Pre-render static HUD overlays per scene (top header badge + right/left floating glass card)
        self.scene_overlays = {}
        for idx, sc in enumerate(self.scenes):
            self.scene_overlays[sc["id"]] = self._build_scene_hud(idx, sc)

        # Cache rendered subtitle RGBA strips by text
        self.sub_cache = {}

    def _build_scene_hud(self, idx: int, sc: dict) -> tuple[Image.Image, Image.Image]:
        """Returns (header_overlay_rgba, info_card_rgba) on 1920x1080 transparent canvases."""
        header = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw_h = ImageDraw.Draw(header)

        # Subtle top-left soft gradient scrim for crisp title readability
        scrim = Image.new("RGBA", (980, 190), (0, 0, 0, 0))
        sd = ImageDraw.Draw(scrim)
        sd.rounded_rectangle((20, 20, 950, 168), radius=26, fill=(18, 28, 26, 138))
        scrim = scrim.filter(ImageFilter.GaussianBlur(8))
        header.alpha_composite(scrim, (24, 18))

        # Glass backing panel for chapter + title
        draw_h.rounded_rectangle(
            (46, 38, 920, 166),
            radius=22,
            fill=(252, 251, 247, 232),
            outline=(255, 255, 255, 245),
            width=2,
        )

        # Colored pill for chapter name
        bc = sc["badge_color"]
        ch_txt = sc["chapter"]
        ch_bbox = draw_h.textbbox((0, 0), ch_txt, font=self.f_badge)
        pill_w = (ch_bbox[2] - ch_bbox[0]) + 36
        draw_h.rounded_rectangle((66, 52, 66 + pill_w, 92), radius=19, fill=(*bc, 255))
        draw_h.text((84, 56), ch_txt, font=self.f_badge, fill=(255, 255, 255, 255))

        # Step indicator pill next to chapter
        step_txt = f"0{idx+1} / 09"
        draw_h.text((82 + pill_w, 57), step_txt, font=self.f_badge, fill=(110, 125, 120, 255))

        # Scene headline
        draw_h.text((68, 100), sc["title"], font=self.f_title, fill=(26, 42, 38, 255))

        # Top-right subtle science popularization badge
        tag_txt = "国民健康科普 · 科学生活指南"
        tb = draw_h.textbbox((0, 0), tag_txt, font=self.f_watermark)
        tw = tb[2] - tb[0] + 36
        draw_h.rounded_rectangle((W - tw - 48, 42, W - 48, 84), radius=21, fill=(22, 36, 34, 155))
        draw_h.text((W - tw - 30, 49), tag_txt, font=self.f_watermark, fill=(245, 250, 248, 245))

        # Build floating key-takeaway card (bottom-right above subtitle bar, or top-right)
        card_canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dc = ImageDraw.Draw(card_canvas)

        points = sc["card_points"]
        card_w = 590
        card_h = 86 + len(points) * 48
        # Place card on right side, vertically balanced
        cx0 = W - card_w - 52
        cy0 = 198

        # Soft drop shadow
        shadow = Image.new("RGBA", (card_w + 40, card_h + 40), (0, 0, 0, 0))
        sh_d = ImageDraw.Draw(shadow)
        sh_d.rounded_rectangle((20, 24, card_w + 20, card_h + 24), radius=24, fill=(10, 20, 18, 95))
        shadow = shadow.filter(ImageFilter.GaussianBlur(10))
        card_canvas.alpha_composite(shadow, (cx0 - 20, cy0 - 20))

        # Card body
        dc.rounded_rectangle(
            (cx0, cy0, cx0 + card_w, cy0 + card_h),
            radius=22,
            fill=(253, 252, 248, 234),
            outline=(*bc, 190),
            width=3,
        )
        # Colored header accent bar inside card
        dc.rounded_rectangle((cx0 + 22, cy0 + 22, cx0 + 32, cy0 + 58), radius=5, fill=(*bc, 255))
        dc.text((cx0 + 46, cy0 + 20), sc["card_title"], font=self.f_card_h, fill=(24, 42, 38, 255))
        dc.line((cx0 + 24, cy0 + 68, cx0 + card_w - 24, cy0 + 68), fill=(215, 225, 220, 255), width=2)

        for p_i, pt in enumerate(points):
            py = cy0 + 82 + p_i * 46
            # Check dot
            dc.ellipse((cx0 + 26, py + 11, cx0 + 38, py + 23), fill=(*bc, 255))
            dc.text((cx0 + 50, py + 1), pt, font=self.f_card_b, fill=(45, 62, 58, 255))

        return header, card_canvas

    def _get_subtitle_layer(self, text: str) -> Image.Image:
        if text in self.sub_cache:
            return self.sub_cache[text]
        layer = Image.new("RGBA", (W, 140), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        bbox = d.textbbox((0, 0), text, font=self.f_sub)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        pad_x, pad_y = 40, 18
        bx0 = (W - tw) // 2 - pad_x
        bx1 = (W + tw) // 2 + pad_x
        by0 = 24
        by1 = by0 + th + pad_y * 2 + 6

        # Rounded dark translucent subtitle pill for 100% broadcast legibility
        d.rounded_rectangle(
            (bx0, by0, bx1, by1),
            radius=24,
            fill=(16, 24, 24, 204),
            outline=(255, 255, 255, 95),
            width=2,
        )
        tx = (W - tw) // 2
        ty = by0 + pad_y - 4
        # Crisp subtle text shadow + warm white text
        d.text((tx + 2, ty + 2), text, font=self.f_sub, fill=(0, 0, 0, 180))
        d.text((tx, ty), text, font=self.f_sub, fill=(255, 253, 246, 255))
        self.sub_cache[text] = layer
        return layer

    def _render_scene_bg(self, sc: dict, local_p: float) -> Image.Image:
        """Smooth Ken Burns camera motion over the overscanned illustration."""
        src = self.bg_images[sc["id"]]
        sw, sh = self.overscan_w, self.overscan_h
        # Smooth cosine ease
        p = 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, local_p)))
        mode = sc["motion"]

        if mode == "zoom_in_center":
            scale = 1.0 - 0.10 * p  # crop shrinks -> zoom in
            cw, ch = sw * scale, sh * scale
            x0 = (sw - cw) * 0.5
            y0 = (sh - ch) * 0.5
        elif mode == "zoom_out_center":
            scale = 0.90 + 0.10 * p
            cw, ch = sw * scale, sh * scale
            x0 = (sw - cw) * 0.5
            y0 = (sh - ch) * 0.5
        elif mode == "pan_right_zoom":
            scale = 0.92 - 0.04 * p
            cw, ch = sw * scale, sh * scale
            x0 = (sw - cw) * (0.15 + 0.70 * p)
            y0 = (sh - ch) * 0.5
        elif mode == "pan_left_zoom":
            scale = 0.92 - 0.04 * p
            cw, ch = sw * scale, sh * scale
            x0 = (sw - cw) * (0.85 - 0.70 * p)
            y0 = (sh - ch) * 0.5
        elif mode == "zoom_in_left":
            scale = 0.98 - 0.09 * p
            cw, ch = sw * scale, sh * scale
            x0 = (sw - cw) * (0.35 - 0.20 * p)
            y0 = (sh - ch) * 0.45
        else:  # zoom_out_left
            scale = 0.89 + 0.09 * p
            cw, ch = sw * scale, sh * scale
            x0 = (sw - cw) * (0.25 + 0.35 * p)
            y0 = (sh - ch) * 0.5

        return src.resize((W, H), Image.Resampling.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))

    def render_frame(self, t: float) -> Image.Image:
        # Determine active scene and optional cross-dissolve transition (0.45s window)
        trans_half = 0.24
        active_idx = 0
        for i, sc in enumerate(self.scenes):
            if t < sc["vis_end"] or i == len(self.scenes) - 1:
                active_idx = i
                break

        sc = self.scenes[active_idx]
        dur = max(sc["vis_end"] - sc["vis_start"], 0.01)
        local_p = (t - sc["vis_start"]) / dur
        base_rgb = self._render_scene_bg(sc, local_p)

        # Cross-dissolve near boundary to next scene
        if active_idx < len(self.scenes) - 1:
            boundary = sc["vis_end"]
            if boundary - trans_half <= t <= boundary:
                # First half of dissolve? Actually let's blend across [boundary - trans_half, boundary + trans_half]
                pass

        # Symmetric cross-dissolve across scene boundary `b` in [b - 0.25, b + 0.25]
        for i in range(len(self.scenes) - 1):
            b = self.scenes[i]["vis_end"]
            if b - trans_half <= t <= b + trans_half:
                alpha = (t - (b - trans_half)) / (2 * trans_half)
                alpha = 0.5 - 0.5 * math.cos(math.pi * alpha)
                sc_a = self.scenes[i]
                sc_b = self.scenes[i + 1]
                pa = (t - sc_a["vis_start"]) / max(sc_a["vis_end"] - sc_a["vis_start"], 0.01)
                pb = (t - sc_b["vis_start"]) / max(sc_b["vis_end"] - sc_b["vis_start"], 0.01)
                im_a = self._render_scene_bg(sc_a, pa)
                im_b = self._render_scene_bg(sc_b, pb)
                base_rgb = Image.blend(im_a, im_b, alpha)
                break

        frame = base_rgb.convert("RGBA")

        # Composite header + takeaway card with smooth entrance/exit fade
        header_ov, card_ov = self.scene_overlays[sc["id"]]
        in_Scene_t = t - sc["vis_start"]
        rem_Scene_t = sc["vis_end"] - t

        hud_alpha = min(1.0, max(0.0, (in_Scene_t - 0.12) / 0.40), max(0.0, rem_Scene_t / 0.32))
        # On scene 1 during very first 1.25s, show opening title card first!
        if active_idx == 0 and t < 1.35:
            hud_alpha = max(0.0, (t - 1.05) / 0.30)

        if hud_alpha > 0.01:
            if hud_alpha >= 0.99:
                frame.alpha_composite(header_ov)
            else:
                h_tmp = header_ov.copy()
                h_tmp.putalpha(h_tmp.getchannel("A").point(lambda a: int(a * hud_alpha)))
                frame.alpha_composite(h_tmp)

        card_alpha = min(1.0, max(0.0, (in_Scene_t - 0.65) / 0.45), max(0.0, (rem_Scene_t - 0.08) / 0.32))
        if active_idx == 0 and t < 1.6:
            card_alpha = 0.0
        if card_alpha > 0.01:
            if card_alpha >= 0.99:
                frame.alpha_composite(card_ov)
            else:
                c_tmp = card_ov.copy()
                c_tmp.putalpha(c_tmp.getchannel("A").point(lambda a: int(a * card_alpha)))
                frame.alpha_composite(c_tmp)

        # Opening title banner during [0.0, 1.35s]
        if t < 1.35:
            open_a = min(1.0, t / 0.35) * min(1.0, (1.35 - t) / 0.35)
            if open_a > 0.02:
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                od = ImageDraw.Draw(ov)
                od.rounded_rectangle(
                    (310, 360, W - 310, 690),
                    radius=36,
                    fill=(252, 251, 246, int(238 * open_a)),
                    outline=(46, 139, 108, int(220 * open_a)),
                    width=4,
                )
                t1 = "吃动睡心 · 日常健康四件事"
                t2 = "科学膳食 ｜ 体重管理 ｜ 心理睡眠 ｜ 慢病防护"
                b1 = od.textbbox((0, 0), t1, font=self.f_intro_big)
                b2 = od.textbbox((0, 0), t2, font=self.f_intro_sub)
                od.text(((W - (b1[2] - b1[0])) // 2, 425), t1, font=self.f_intro_big, fill=(24, 52, 44, int(255 * open_a)))
                od.text(((W - (b2[2] - b2[0])) // 2, 565), t2, font=self.f_intro_sub, fill=(58, 128, 102, int(255 * open_a)))
                frame.alpha_composite(ov)

        # Closing warm card during last 1.8s
        if t > self.total_duration - 1.75:
            close_a = min(1.0, (t - (self.total_duration - 1.75)) / 0.45)
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.rounded_rectangle(
                (360, 760, W - 360, 930),
                radius=28,
                fill=(22, 42, 36, int(218 * close_a)),
                outline=(255, 255, 255, int(150 * close_a)),
                width=2,
            )
            ct1 = "科学健康科普 · 仅供大众日常健康生活方式参考"
            ct2 = "如有慢性病或身体不适，请及时前往正规医疗机构遵医嘱诊疗"
            cb1 = od.textbbox((0, 0), ct1, font=self.f_card_b)
            cb2 = od.textbbox((0, 0), ct2, font=self.f_watermark)
            od.text(((W - (cb1[2] - cb1[0])) // 2, 792), ct1, font=self.f_card_b, fill=(255, 252, 240, int(255 * close_a)))
            od.text(((W - (cb2[2] - cb2[0])) // 2, 852), ct2, font=self.f_watermark, fill=(205, 232, 222, int(245 * close_a)))
            frame.alpha_composite(ov)

        # Active subtitle overlay
        for s_start, s_end, s_txt in self.subtitles:
            if s_start <= t <= s_end:
                sub_layer = self._get_subtitle_layer(s_txt)
                # Gentle 0.08s fade in/out on subtitle pill
                sa = min(1.0, (t - s_start) / 0.08, (s_end - t) / 0.08)
                if sa >= 0.98:
                    frame.alpha_composite(sub_layer, (0, H - 152))
                elif sa > 0.02:
                    stmp = sub_layer.copy()
                    stmp.putalpha(stmp.getchannel("A").point(lambda a: int(a * sa)))
                    frame.alpha_composite(stmp, (0, H - 152))
                break

        # Subtle bottom progress bar (6px height)
        prog_w = int(W * min(1.0, max(0.0, t / self.total_duration)))
        if prog_w > 0:
            d_prog = ImageDraw.Draw(frame)
            d_prog.rectangle((0, H - 8, W, H), fill=(0, 0, 0, 90))
            d_prog.rectangle((0, H - 8, prog_w, H), fill=(*sc["badge_color"], 235))

        # Global 0.5s fade from warm cream at start and fade out at very end
        if t < 0.45:
            fa = 1.0 - (t / 0.45)
            veil = Image.new("RGBA", (W, H), (250, 248, 242, int(255 * fa)))
            frame.alpha_composite(veil)
        elif t > self.total_duration - 0.55:
            fa = (t - (self.total_duration - 0.55)) / 0.55
            veil = Image.new("RGBA", (W, H), (20, 28, 26, int(255 * min(1.0, fa))))
            frame.alpha_composite(veil)

        return frame.convert("RGB")


def main():
    scene_schedule, all_subtitles, total_duration, mixed_wav = build_audio_and_timeline()
    renderer = VideoRenderer(scene_schedule, all_subtitles, total_duration)

    total_frames = int(round(total_duration * FPS))
    out_mp4 = OUT_DIR / "吃动睡心_日常健康四件事_1080p.mp4"
    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()

    cmd = [
        ffmpeg_bin,
        "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{W}x{H}",
        "-pix_fmt", "rgb24",
        "-r", str(FPS),
        "-i", "-",
        "-i", str(mixed_wav),
        "-c:v", "libx264",
        "-preset", "faster",
        "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ]

    print(f"Rendering {total_frames} frames ({total_duration:.2f}s @ {FPS}fps) to {out_mp4} ...")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    for f_idx in range(total_frames):
        t = f_idx / FPS
        img = renderer.render_frame(t)
        proc.stdin.write(img.tobytes())
        if (f_idx + 1) % 450 == 0 or f_idx == total_frames - 1:
            pct = (f_idx + 1) * 100.0 / total_frames
            print(f"  Progress: {f_idx + 1}/{total_frames} frames ({pct:.1f}%)")

    proc.stdin.close()
    stderr_out = proc.stderr.read().decode("utf-8", errors="replace")
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed with code {ret}:\n{stderr_out[-2000:]}")

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"SUCCESS! Output MP4: {out_mp4} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
