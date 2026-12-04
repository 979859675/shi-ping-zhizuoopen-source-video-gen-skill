#!/usr/bin/env python3
"""
Compose a warm, soothing, acoustic-style original background music track
for the health science popularization video (C major / A minor pentatonic-diatonic, 92 BPM).
Uses plucked acoustic guitar/harp-like Karplus-Strong/harmonic synthesis + warm electric piano pads.
"""
import os
import wave
import numpy as np

SR = 44100

NOTE_FREQS = {
    "C3": 130.81, "D3": 146.83, "E3": 164.81, "F3": 174.61, "G3": 196.00, "A3": 220.00, "B3": 246.94,
    "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "G4": 392.00, "A4": 440.00, "B4": 493.88,
    "C5": 523.25, "D5": 587.33, "E5": 659.25, "F5": 698.46, "G5": 783.99, "A5": 880.00,
}


def warm_piano_note(freq: float, dur: float, amp: float = 0.18) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # Soft Rhodes / acoustic piano harmonic blend
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.35 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-2.8 * t)
        + 0.12 * np.sin(2 * np.pi * freq * 3 * t) * np.exp(-4.5 * t)
        + 0.05 * np.sin(2 * np.pi * freq * 4 * t) * np.exp(-6.5 * t)
    )
    # Smooth attack (18ms) and natural decay
    attack = np.minimum(1.0, t / 0.018)
    decay = np.exp(-1.55 * t)
    release = np.clip((dur - t) / 0.08, 0.0, 1.0)
    return sig * attack * decay * release * amp


def soft_pad_chord(freqs: list[float], dur: float, amp: float = 0.055) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    sig = np.zeros(n, dtype=np.float64)
    for f in freqs:
        # Slight detune for warm chorus feel
        sig += np.sin(2 * np.pi * f * 0.9985 * t) + np.sin(2 * np.pi * f * 1.0015 * t)
        sig += 0.25 * np.sin(2 * np.pi * (f * 2) * t)
    env = np.minimum(1.0, t / 0.35) * np.minimum(1.0, (dur - t) / 0.45)
    return sig * (amp / max(len(freqs), 1)) * env


def generate_bgm(duration_sec: float, out_path: str) -> None:
    total_samples = int(SR * duration_sec)
    left = np.zeros(total_samples, dtype=np.float64)
    right = np.zeros(total_samples, dtype=np.float64)

    bpm = 88.0
    beat = 60.0 / bpm          # ~0.6818s
    bar = beat * 4             # ~2.727s

    # Gentle uplifting chord progression (8-bar cycle):
    # Cmaj7 - G/B - Am7 - Fmaj7 - C/E - Dm7 - Fmaj7 - G6
    progression = [
        (["C3", "G3", "B3", "E4"], ["E4", "G4", "C5", "B4", "G4", "E4", "G4", "C5"]),
        (["B3", "D3", "G3", "D4"], ["D4", "G4", "B4", "D5", "B4", "G4", "D4", "G4"]),
        (["A3", "E3", "C4", "E4"], ["C4", "E4", "A4", "C5", "B4", "A4", "E4", "G4"]),
        (["F3", "C4", "F4", "A4"], ["F4", "A4", "C5", "E5", "C5", "A4", "F4", "A4"]),
        (["E3", "G3", "C4", "G4"], ["E4", "G4", "C5", "E5", "D5", "C5", "G4", "E4"]),
        (["D3", "A3", "D4", "F4"], ["D4", "F4", "A4", "C5", "A4", "F4", "D4", "F4"]),
        (["F3", "C4", "F4", "A4"], ["F4", "A4", "C5", "D5", "C5", "A4", "G4", "F4"]),
        (["G3", "D4", "G4", "B4"], ["D4", "G4", "B4", "D5", "C5", "B4", "A4", "G4"]),
    ]

    t_cursor = 0.2
    bar_idx = 0
    rng = np.random.default_rng(42)

    while t_cursor < duration_sec - 0.5:
        pad_notes, arp_notes = progression[bar_idx % len(progression)]
        bar_dur = min(bar, duration_sec - t_cursor)

        # Add warm stereo pad
        pad_freqs = [NOTE_FREQS[n] for n in pad_notes]
        pad_wave = soft_pad_chord(pad_freqs, bar_dur + 0.25, amp=0.048)
        s0 = int(t_cursor * SR)
        s1 = min(total_samples, s0 + len(pad_wave))
        left[s0:s1] += pad_wave[: s1 - s0] * 0.95
        right[s0:s1] += pad_wave[: s1 - s0] * 1.05

        # Add gentle bass root on beat 1 and beat 3
        root_freq = NOTE_FREQS[pad_notes[0]]
        for b_off in (0.0, 2.0 * beat):
            if t_cursor + b_off >= duration_sec - 0.3:
                break
            bw = warm_piano_note(root_freq, beat * 2.1, amp=0.11)
            bs0 = int((t_cursor + b_off) * SR)
            bs1 = min(total_samples, bs0 + len(bw))
            left[bs0:bs1] += bw[: bs1 - bs0]
            right[bs0:bs1] += bw[: bs1 - bs0]

        # Add delicate eighth-note arpeggio melody with slight stereo pan
        eighth = beat / 2.0
        for step, n_name in enumerate(arp_notes):
            note_start = t_cursor + step * eighth
            if note_start >= duration_sec - 0.25:
                break
            # Occasional gentle rest for breathing space
            if step in (5, 6) and (bar_idx % 3 == 1):
                continue
            vel = 0.13 if step in (0, 3, 4) else 0.085
            vel *= float(rng.uniform(0.92, 1.08))
            nw = warm_piano_note(NOTE_FREQS[n_name], eighth * 2.3, amp=vel)
            ns0 = int(note_start * SR)
            ns1 = min(total_samples, ns0 + len(nw))
            pan = 0.5 + 0.22 * np.sin(step * 0.9 + bar_idx)
            left[ns0:ns1] += nw[: ns1 - ns0] * np.sqrt(1.0 - pan) * 1.35
            right[ns0:ns1] += nw[: ns1 - ns0] * np.sqrt(pan) * 1.35

        t_cursor += bar
        bar_idx += 1

    # Simple warm stereo delay / reverb tail (190ms & 310ms taps)
    for delay_s, fb in [(0.19, 0.22), (0.33, 0.14)]:
        d = int(delay_s * SR)
        if d < total_samples:
            left[d:] += right[:-d] * fb
            right[d:] += left[:-d] * fb

    # Smooth fade-in (1.2s) and fade-out (2.8s)
    fade_in = int(1.2 * SR)
    fade_out = int(2.8 * SR)
    left[:fade_in] *= np.linspace(0, 1, fade_in)
    right[:fade_in] *= np.linspace(0, 1, fade_in)
    left[-fade_out:] *= np.linspace(1, 0, fade_out)
    right[-fade_out:] *= np.linspace(1, 0, fade_out)

    # Peak normalize to -6 dBFS so it sits gently before ducking
    peak = max(np.max(np.abs(left)), np.max(np.abs(right)), 1e-6)
    gain = 0.48 / peak
    stereo = np.stack([left * gain, right * gain], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Generated BGM: {out_path} ({duration_sec:.2f}s)")


if __name__ == "__main__":
    generate_bgm(175.0, "projects/吃动睡心_日常健康四件事/第1集/视频制作/音乐/warm_health_bgm.wav")
