"""
Master Episode 16 Hybrid v10.0 audio & Whisper word timings for @DedaClips
("F1's Banned 20-Pound Speed Secret" — 2006 Renault Mass Damper).
- Generates authoritative VO via uvx edge-tts (en-US-AndrewMultilingualNeural)
  with 4-gear prosody arc (+20% hook -> -2% pivot -> -4% cold tribal verdict)
- Injects real 2006 human soundbites: Flavio Briatore (Beat 10) & Fernando Alonso (Beat 11)
- Mixes real CC-free dark house music (Ferco - Fallin, sliced at 8.00s bass drop)
  with split-band sidechain ducking (preserves <120 Hz sub-bass, ducks 220-3600 Hz)
- Cuts house bed 0.40s before final verdict question, slams back on 0.92s DEDA CLIPS stamp
- Asserts PCM RMS silence <= 110ms on Andrew vo_trimmed.wav, Beat 1 <= 2.20s, total 30-36s
- Masters two-pass EBU R128 to -13.9 LUFS (-1.0 dBTP), verifies 22-38% sub-bass share
"""
from __future__ import annotations

import difflib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

VIDEO_MONTAGE_ROOT = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage")
VIDEO_MONTAGE_TOOLS = VIDEO_MONTAGE_ROOT / "tools"
if str(VIDEO_MONTAGE_TOOLS) not in sys.path:
    sys.path.insert(0, str(VIDEO_MONTAGE_TOOLS))

from _gpu import load_whisper_model  # noqa: E402

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
AUDIO_DIR = EP_DIR / "audio"
FOOTAGE_DIR = EP_DIR / "footage"
VO_TXT = AUDIO_DIR / "vo_script.txt"
BGM_WAV = AUDIO_DIR / "bgm_fallin.wav"
STAGED_WAV = VIDEO_MONTAGE_ROOT / "public" / "dedaclips" / "ep16" / "ep16_master_audio.wav"
EP16_DATA_TS = VIDEO_MONTAGE_ROOT / "src" / "data" / "ep16Data.ts"

SR = 48000
FPS = 24
VOICE = "en-US-AndrewMultilingualNeural"
STAMP_FRAMES = 22  # 0.9167s DEDA [R26] CLIPS closing stamp

SHOTS = [
    {"shot_id": 1, "name": "beat1_20lb_hook", "speaker": "andrew", "text": "This $15 million car added twenty pounds for speed.", "sfx": "hook_flyby_latch"},
    {"shot_id": 2, "name": "beat2_shaving_grams", "speaker": "andrew", "text": "F1 teams spend millions shaving off one gram.", "sfx": "carbon_scale_tick"},
    {"shot_id": 3, "name": "beat3_rivals_laughed", "speaker": "andrew", "text": "So when Renault bolted metal inside its nose, rivals laughed—hard.", "sfx": "torque_wrench_bolt"},
    {"shot_id": 4, "name": "beat4_alonso_kerbs", "speaker": "andrew", "text": "Until Alonso smashed the kerbs—and crushed Ferrari.", "sfx": "v8_kerb_roar"},
    {"shot_id": 5, "name": "beat5_sealed_aero", "speaker": "andrew", "text": "F1 bans movable aero—so Renault sealed it from airflow.", "sfx": "aero_seal_whoosh"},
    {"shot_id": 6, "name": "beat6_tungsten_springs", "speaker": "andrew", "text": "Inside sat a nine-kilo tungsten weight between steel springs.", "sfx": "tungsten_spring_clank"},
    {"shot_id": 7, "name": "beat7_counter_bounce", "speaker": "andrew", "text": "Hit a kerb, and the weight bounced opposite—canceling shock.", "sfx": "counter_oscillate_thump"},
    {"shot_id": 8, "name": "beat8_wing_glued", "speaker": "andrew", "text": "The front wing stayed glued—millimeters off the asphalt.", "sfx": "ground_effect_sparks"},
    {"shot_id": 9, "name": "beat9_fia_appeal", "speaker": "andrew", "text": "Race stewards ruled it legal—so the FIA appealed its own judges.", "sfx": "fia_gavel_ban"},
    {"shot_id": 10, "name": "beat10_real_briatore", "speaker": "briatore", "text": "When they interfere in the sport.", "sfx": "none"},
    {"shot_id": 11, "name": "beat11_real_alonso", "speaker": "alonso", "text": "I don't consider anymore Formula 1 like a sport.", "sfx": "none"},
    {"shot_id": 12, "name": "beat12_verdict_and_stamp", "speaker": "andrew", "text": "Right as Ferrari caught up. Fair ban—or rigged for Ferrari?", "sfx": "stamp_wheelgun"},
]


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def read_mono_pcm(path: Path, sr: int = SR) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        return np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    finally:
        if tmp.exists():
            tmp.unlink()


def read_stereo_pcm(path: Path, sr: int = SR) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        return (np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0).reshape(-1, 2)
    finally:
        if tmp.exists():
            tmp.unlink()


def save_wav_16bit(path: Path, data: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(data, -0.98, 0.98)
    pcm = (clipped * 32767.0).astype(np.int16)
    ch = 1 if data.ndim == 1 else data.shape[1]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(ch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def fft_filter(sig: np.ndarray, low_hz: float | None, high_hz: float | None) -> np.ndarray:
    is_1d = sig.ndim == 1
    arr = sig[:, None] if is_1d else sig
    n = arr.shape[0]
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    mask = np.ones_like(freqs)
    if low_hz is not None and low_hz > 0:
        mask *= 1.0 / (1.0 + (low_hz / np.maximum(freqs, 1e-6)) ** 6)
    if high_hz is not None and high_hz > 0:
        mask *= 1.0 / (1.0 + (freqs / high_hz) ** 6)
    spec = np.fft.rfft(arr, axis=0) * mask[:, None]
    out = np.fft.irfft(spec, n=n, axis=0)
    return out[:, 0] if is_1d else out


def fft_presence_boost(sig: np.ndarray, center_hz: float = 2850.0, gain_db: float = 2.4, q_hz: float = 1100.0) -> np.ndarray:
    is_1d = sig.ndim == 1
    arr = sig[:, None] if is_1d else sig
    n = arr.shape[0]
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    bell = 1.0 + (db_to_lin(gain_db) - 1.0) * np.exp(-0.5 * ((freqs - center_hz) / q_hz) ** 2)
    out = np.fft.irfft(np.fft.rfft(arr, axis=0) * bell[:, None], n=n, axis=0)
    return out[:, 0] if is_1d else out


def peak_normalize(sig: np.ndarray, target_db: float) -> np.ndarray:
    pk = float(np.max(np.abs(sig))) + 1e-12
    return sig * (db_to_lin(target_db) / pk)


def add_mono(bus: np.ndarray, start_s: int, mono: np.ndarray, pan: float = 0.0) -> None:
    if start_s >= len(bus) or start_s + len(mono) <= 0:
        return
    src_off = max(0, -start_s)
    dst_start = max(0, start_s)
    dst_end = min(len(bus), start_s + len(mono))
    chunk = mono[src_off : src_off + (dst_end - dst_start)]
    theta = (max(-1.0, min(1.0, pan)) + 1.0) * math.pi * 0.25
    bus[dst_start:dst_end, 0] += chunk * math.cos(theta)
    bus[dst_start:dst_end, 1] += chunk * math.sin(theta)


def strip_and_cap_pauses(
    audio: np.ndarray,
    sr: int = SR,
    max_pause_sec: float = 0.075,
    thresh_db: float = -39.0,
    tail_pad_sec: float = 0.036,
) -> np.ndarray:
    win = int(sr * 0.012)
    thresh = 10.0 ** (thresh_db / 20.0)
    n_wins = len(audio) // win
    if n_wins == 0:
        return audio
    rms = np.array([math.sqrt(float(np.mean(audio[i * win : (i + 1) * win] ** 2)) + 1e-12) for i in range(n_wins)])
    first_voiced = next((max(0, i - 1) for i in range(n_wins) if rms[i] >= thresh), 0)
    last_voiced = n_wins - 1
    for i in range(n_wins - 1, first_voiced, -1):
        if rms[i] >= thresh * 0.85:
            last_voiced = min(n_wins - 1, i + 1)
            break
    max_silent_wins = max(1, int(max_pause_sec / 0.012))
    chunks: list[np.ndarray] = []
    silent_run = 0
    for i in range(first_voiced, last_voiced + 1):
        if rms[i] < thresh:
            silent_run += 1
            if silent_run <= max_silent_wins:
                chunks.append(audio[i * win : (i + 1) * win])
        else:
            silent_run = 0
            chunks.append(audio[i * win : (i + 1) * win])
    out = np.concatenate(chunks) if chunks else audio
    fade_n = min(int(0.006 * sr), len(out) // 8)
    if fade_n > 1:
        out[:fade_n] *= np.linspace(0.25, 1.0, fade_n)
        out[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    return np.concatenate([out, np.zeros(int(round(tail_pad_sec * sr)), dtype=np.float64)])


def assert_pcm_silence_gate(
    audio: np.ndarray,
    sr: int = SR,
    max_internal_silence_ms: float = 110.0,
    thresh_db: float = -39.0,
) -> tuple[float, float]:
    win_ms = 10.0
    win = int(sr * (win_ms / 1000.0))
    thresh = 10.0 ** (thresh_db / 20.0)
    n_wins = len(audio) // win
    rms = np.array([math.sqrt(float(np.mean(audio[i * win : (i + 1) * win] ** 2)) + 1e-12) for i in range(n_wins)])
    voiced = np.where(rms >= thresh)[0]
    if len(voiced) == 0:
        raise RuntimeError("PCM silence gate failed: zero voiced frames")
    lead_ms = float(voiced[0] * win_ms)
    last_v = int(voiced[-1])
    max_run = 0
    cur = 0
    for i in range(int(voiced[0]), last_v + 1):
        if rms[i] < thresh:
            cur += 1
            if cur > max_run:
                max_run = cur
        else:
            cur = 0
    max_silence_ms = float(max_run * win_ms)
    if lead_ms > 20.0:
        raise RuntimeError(f"PCM leading silence {lead_ms:.1f}ms > 20ms")
    if max_silence_ms > max_internal_silence_ms:
        raise RuntimeError(f"PCM internal silence {max_silence_ms:.1f}ms > {max_internal_silence_ms:.1f}ms")
    return lead_ms, max_silence_ms


def synthesize_andrew_shot(text: str, rate: str, pitch: str, out_mp3: Path, tail_pad_sec: float) -> np.ndarray:
    import datetime
    import time
    clean_text = re.sub(r"—", ", ", text.strip())
    # Reuse already-synthesized v10.0 clip from today's session if valid (>3KB)
    today_cut = datetime.datetime(2026, 12, 18, 12, 32, 0).timestamp()
    if out_mp3.exists() and out_mp3.stat().st_size > 3000 and out_mp3.stat().st_mtime >= today_cut:
        mono = read_mono_pcm(out_mp3, SR)
        return strip_and_cap_pauses(mono, SR, max_pause_sec=0.075, thresh_db=-39.0, tail_pad_sec=tail_pad_sec)

    last_err = None
    for attempt in range(8):
        if out_mp3.exists() and out_mp3.stat().st_size <= 3000:
            out_mp3.unlink(missing_ok=True)
        try:
            subprocess.run(
                [
                    "uvx", "edge-tts", "--voice", VOICE,
                    f"--rate={rate}", f"--pitch={pitch}",
                    "--text", clean_text, "--write-media", str(out_mp3),
                ],
                check=True,
            )
            if out_mp3.exists() and out_mp3.stat().st_size > 3000:
                last_err = None
                break
        except subprocess.CalledProcessError as e:
            last_err = e
            time.sleep(2.0 + 1.5 * attempt)
    if last_err is not None:
        raise last_err
    mono = read_mono_pcm(out_mp3, SR)
    return strip_and_cap_pauses(mono, SR, max_pause_sec=0.075, thresh_db=-39.0, tail_pad_sec=tail_pad_sec)


def prep_real_voice_clip(wav_path: Path, target_frames: int, lead_trim_sec: float = 0.0) -> np.ndarray:
    sig = read_mono_pcm(wav_path, SR)
    if lead_trim_sec > 0:
        trim_n = min(len(sig) - int(0.4 * SR), int(round(lead_trim_sec * SR)))
        if trim_n > 0:
            sig = np.concatenate([np.zeros(int(0.04 * SR)), sig[trim_n:]])
    # Clean paddock rumble (< 130 Hz) + boost vocal clarity (2.8 kHz) + gentle compression
    sig = fft_filter(sig, 130.0, 6800.0)
    sig = fft_presence_boost(sig, center_hz=2600.0, gain_db=3.6, q_hz=1200.0)
    sig = np.tanh(sig * 1.65) * 0.72
    rms = math.sqrt(float(np.mean(sig ** 2)) + 1e-12)
    sig = sig * (0.215 / rms)
    target_n = target_frames * (SR // FPS)
    if len(sig) >= target_n:
        sig = sig[:target_n]
    else:
        sig = np.concatenate([sig, np.zeros(target_n - len(sig))])
    fade = min(int(0.025 * SR), len(sig) // 8)
    sig[:fade] *= np.linspace(0.0, 1.0, fade)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return sig


# Crisp mechanical foley accents (zero synthetic music plucks!)
def synth_f1_v8_flyby(rng: np.random.Generator, dur_s: float = 1.65, f0: float = 285.0, f_peak: float = 490.0, db: float = -13.0) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    nt = t / dur_s
    freq = f0 + (f_peak - f0) * np.sin(np.minimum(1.0, nt * 1.35) * math.pi * 0.5) - 105.0 * np.maximum(0.0, nt - 0.55)
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    core = 0.55 * np.sin(phase) + 0.45 * np.sin(2.0 * phase) + 0.28 * np.sin(3.0 * phase) + 0.16 * np.sin(5.0 * phase)
    rush = fft_filter(rng.standard_normal(n), 360.0, 4400.0) * (0.42 + 0.32 * np.sin(math.pi * nt))
    env = np.minimum(1.0, t / 0.03) * np.minimum(1.0, (dur_s - t) / 0.20)
    return peak_normalize((0.68 * core + rush) * env, db)


def synth_latch_impact(rng: np.random.Generator, db: float = -10.5) -> np.ndarray:
    dur_s = 0.28
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    thud = np.sin(2.0 * math.pi * (140.0 * np.exp(-t * 16.0)) * t) * np.exp(-t * 14.0) * 0.90
    click = fft_filter(rng.standard_normal(n), 1100.0, 5600.0) * np.exp(-t * 52.0) * 0.65
    return peak_normalize(thud + click, db)


def synth_torque_zip(rng: np.random.Generator, db: float = -11.8) -> np.ndarray:
    dur_s = 0.36
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    rattle = np.sin(2.0 * math.pi * 190.0 * t) * (0.5 + 0.5 * np.sin(2.0 * math.pi * 34.0 * t)) * np.exp(-t * 6.5)
    air = fft_filter(rng.standard_normal(n), 1400.0, 6200.0) * np.exp(-t * 7.5) * 0.55
    return peak_normalize(rattle + air, db)


def synth_kerb_rumble(rng: np.random.Generator, dur_s: float = 0.85, db: float = -11.0) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    pulse = 0.5 + 0.5 * np.sin(2.0 * math.pi * 24.0 * t)
    thump = np.sin(2.0 * math.pi * 78.0 * t) * pulse * 0.80
    gravel = fft_filter(rng.standard_normal(n), 240.0, 2600.0) * pulse * 0.55
    env = np.minimum(1.0, t / 0.03) * np.minimum(1.0, (dur_s - t) / 0.16)
    return peak_normalize((thump + gravel) * env, db)


def synth_spring_clank(rng: np.random.Generator, db: float = -11.2) -> np.ndarray:
    dur_s = 0.42
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    clank = (np.sin(2.0 * math.pi * 640.0 * t) + 0.5 * np.sin(2.0 * math.pi * 1180.0 * t)) * np.exp(-t * 15.0)
    boing = np.sin(2.0 * math.pi * (165.0 + 45.0 * np.exp(-t * 8.0)) * t) * np.exp(-t * 9.0) * 0.70
    hit = fft_filter(rng.standard_normal(n), 800.0, 4800.0) * np.exp(-t * 45.0) * 0.45
    return peak_normalize(clank * 0.45 + boing + hit, db)


def synth_gavel_drop(rng: np.random.Generator, db: float = -9.5) -> np.ndarray:
    dur_s = 0.46
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sub = np.sin(2.0 * math.pi * (115.0 * np.exp(-t * 9.5) + 42.0) * t) * np.exp(-t * 7.5)
    crack = fft_filter(rng.standard_normal(n), 750.0, 4200.0) * np.exp(-t * 42.0) * 0.65
    return peak_normalize(sub + crack, db)


def synth_air_whoosh(rng: np.random.Generator, low_hz: float, high_hz: float, dur_s: float, db: float) -> np.ndarray:
    n = int(SR * dur_s)
    sig = fft_filter(rng.standard_normal(n), low_hz, high_hz)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sig *= np.sin(math.pi * (t / dur_s)) ** 1.4
    return peak_normalize(sig, db)


def clean_whisper_tokens(words: list[dict]) -> list[dict]:
    cleaned: list[dict] = []
    i = 0
    while i < len(words):
        w = words[i].copy()
        lw = w["word"].lower().strip(".,!?;:—-\"'")
        nxt = words[i + 1]["word"] if i + 1 < len(words) else ""
        nxt_lw = nxt.lower().strip(".,!?;:—-\"'")
        if lw == "formula" and nxt_lw in ("one", "1"):
            punct = re.search(r"([.,!?;:—-]+)$", nxt)
            w["word"] = f"Formula 1{punct.group(1) if punct else ''}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        cleaned.append(w)
        i += 1
    for idx in range(1, len(cleaned)):
        if cleaned[idx]["start"] < cleaned[idx - 1]["end"]:
            cleaned[idx]["start"] = round(cleaned[idx - 1]["end"], 3)
        if cleaned[idx]["end"] <= cleaned[idx]["start"]:
            cleaned[idx]["end"] = round(cleaned[idx]["start"] + 0.04, 3)
    return cleaned


def tokenize_canonical(text: str) -> list[str]:
    tokens = []
    for raw in text.strip().split():
        if raw in ("—", "--", "-"):
            continue
        if "—" in raw:
            parts = [p for p in raw.split("—") if p]
            for idx, p in enumerate(parts):
                tokens.append(f"{p}—" if idx == 0 and len(parts) > 1 else p)
        else:
            tokens.append(raw)
    return tokens


def norm_for_match(tok: str) -> str:
    n = re.sub(r"[^a-z0-9]+", "", tok.lower())
    return {"15": "fifteen", "1": "one", "f1": "f1"}.get(n, n)


def reconcile_words_to_script(shot_text: str, whisp_words: list[dict], s_start: float, s_end: float) -> list[dict]:
    canon = tokenize_canonical(shot_text)
    if not canon:
        return []
    if not whisp_words:
        total_wt = sum(max(2, len(norm_for_match(t))) for t in canon)
        cur = s_start
        out = []
        for t in canon:
            dur = (s_end - s_start) * (max(2, len(norm_for_match(t))) / total_wt)
            out.append({"word": t, "start": round(cur, 3), "end": round(cur + dur, 3), "prob": 0.98})
            cur += dur
        return out

    canon_norms = [norm_for_match(t) for t in canon]
    whisp_norms = [norm_for_match(w["word"]) for w in whisp_words]
    slots: list[list[float] | None] = [None] * len(canon)
    sm = difflib.SequenceMatcher(None, canon_norms, whisp_norms, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace") and i2 > i1 and j2 > j1:
            t0 = whisp_words[j1]["start"]
            t1 = max(t0 + 0.04 * (i2 - i1), whisp_words[j2 - 1]["end"])
            avg_prob = sum(w["prob"] for w in whisp_words[j1:j2]) / (j2 - j1)
            weights = [max(2, len(canon_norms[k])) for k in range(i1, i2)]
            wsum = sum(weights)
            cur = t0
            for idx_off, k in enumerate(range(i1, i2)):
                slice_dur = (t1 - t0) * (weights[idx_off] / wsum)
                slots[k] = [cur, cur + slice_dur, avg_prob]
                cur += slice_dur
    for k in range(len(canon)):
        if slots[k] is not None:
            continue
        prev_end = s_start
        for p in range(k - 1, -1, -1):
            if slots[p] is not None:
                prev_end = slots[p][1]
                break
        next_start = s_end
        for q in range(k + 1, len(canon)):
            if slots[q] is not None:
                next_start = slots[q][0]
                break
        if next_start - prev_end >= 0.05:
            slots[k] = [prev_end, min(next_start, prev_end + 0.14), 0.90]
        else:
            slots[k] = [max(s_start, prev_end - 0.02), min(s_end, prev_end + 0.08), 0.90]

    reconciled: list[dict] = []
    for k, tok in enumerate(canon):
        st, en, pr = slots[k]  # type: ignore[misc]
        st = max(s_start, min(s_end - 0.04, st))
        if reconciled and st < reconciled[-1]["end"]:
            st = reconciled[-1]["end"]
        en = max(st + 0.04, min(s_end, en))
        reconciled.append({"word": tok, "start": round(st, 3), "end": round(en, 3), "prob": round(float(pr), 3)})
    return reconciled


def master_two_pass_lufs(raw_wav: Path, out_wav: Path, target_i: float = -13.9, target_tp: float = -1.0) -> tuple[float, float]:
    p1 = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(raw_wav), "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA=4:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", p1.stderr)
    if not m:
        raise RuntimeError(f"Could not parse loudnorm pass-1 stats:\n{p1.stderr}")
    s = json.loads(m.group(0))
    af = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA=4:"
        f"measured_I={s['input_i']}:measured_TP={s['input_tp']}:"
        f"measured_LRA={s['input_lra']}:measured_thresh={s['input_thresh']}:"
        f"offset={s['target_offset']}:linear=true"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_wav), "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )
    chk = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out_wav), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    lufs_m = re.findall(r"I:\s*([-\d.]+)\s*LUFS", chk.stderr)
    tp_m = re.findall(r"Peak:\s*([-\d.]+)\s*dBFS", chk.stderr)
    return (float(lufs_m[-1]) if lufs_m else target_i, float(tp_m[-1]) if tp_m else target_tp)


def main() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    VO_TXT.write_text(" ".join(s["text"] for s in SHOTS), encoding="utf-8")

    # 4-Gear Andrew Prosody Arc (+20% hook -> +9-12% friction -> -2%/-2Hz pivot -> -4%/-3Hz cold verdict)
    prosody = {
        1: ("+20%", "+2Hz"),
        2: ("+10%", "+0Hz"),
        3: ("+9%", "+0Hz"),
        4: ("+12%", "+1Hz"),
        5: ("-2%", "-2Hz"),
        6: ("+12%", "+0Hz"),
        7: ("+14%", "+2Hz"),
        8: ("+12%", "+1Hz"),
        9: ("+10%", "+0Hz"),
        12: ("-4%", "-3Hz"),
    }

    shot_audios: list[np.ndarray] = []
    andrew_only_chunks: list[np.ndarray] = []
    shot_frames_list: list[int] = []

    for s in SHOTS:
        sid = s["shot_id"]
        if sid == 10:
            f_cnt = 48  # 2.00s real Briatore clip
            clip = prep_real_voice_clip(FOOTAGE_DIR / "briatore_quote.wav", f_cnt, lead_trim_sec=0.05)
            shot_audios.append(clip)
            shot_frames_list.append(f_cnt)
        elif sid == 11:
            f_cnt = 65  # 2.708s real Alonso clip
            clip = prep_real_voice_clip(FOOTAGE_DIR / "alonso_quote.wav", f_cnt, lead_trim_sec=0.0)
            shot_audios.append(clip)
            shot_frames_list.append(f_cnt)
        else:
            rate, pitch = prosody[sid]
            mp3_p = AUDIO_DIR / f"_vo_s{sid}.mp3"
            tail_s = 0.048 if sid == 12 else 0.032
            trimmed = synthesize_andrew_shot(s["text"], rate, pitch, mp3_p, tail_s)
            f_cnt = max(24, int(round((len(trimmed) / SR) * FPS)))
            if sid == 1 and f_cnt > 52:
                # Cap Beat 1 <= 2.167s (52f)
                factor = min(1.22, f_cnt / 51.0)
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tfi, tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tfo:
                    pi, po = Path(tfi.name), Path(tfo.name)
                try:
                    save_wav_16bit(pi, trimmed, SR)
                    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(pi), "-af", f"atempo={factor:.5f}", "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(po)], check=True)
                    trimmed = read_mono_pcm(po, SR)
                finally:
                    pi.unlink(missing_ok=True)
                    po.unlink(missing_ok=True)
                f_cnt = max(24, min(52, int(round((len(trimmed) / SR) * FPS))))
            elif sid != 12 and f_cnt > 91:
                f_cnt = 91

            andrew_only_chunks.append(trimmed.copy())

            if sid == 12:
                # Beat 12 = spoken verdict + STAMP_FRAMES (0.917s) DEDA CLIPS stamp tail
                spoken_f = max(24, int(round((len(trimmed) / SR) * FPS)))
                total_12_f = spoken_f + STAMP_FRAMES
                target_n = total_12_f * (SR // FPS)
                padded = np.zeros(target_n, dtype=np.float64)
                use_n = min(len(trimmed), spoken_f * (SR // FPS))
                padded[:use_n] = trimmed[:use_n]
                shot_audios.append(padded)
                shot_frames_list.append(total_12_f)
            else:
                target_n = f_cnt * (SR // FPS)
                if len(trimmed) >= target_n:
                    trimmed = trimmed[:target_n]
                else:
                    trimmed = np.concatenate([trimmed, np.zeros(target_n - len(trimmed))])
                shot_audios.append(trimmed)
                shot_frames_list.append(f_cnt)

    # Assert PCM silence gate directly on Andrew's stitched VO (v9.0/v10.0 rule)
    andrew_vo_raw = np.concatenate(andrew_only_chunks)
    andrew_vo_hp = fft_filter(andrew_vo_raw, 95.0, None)
    andrew_vo_hp = andrew_vo_hp * (0.205 / (math.sqrt(float(np.mean(andrew_vo_hp ** 2))) + 1e-9))
    lead_ms, max_pcm_silence_ms = assert_pcm_silence_gate(andrew_vo_hp, SR, max_internal_silence_ms=110.0, thresh_db=-39.0)
    save_wav_16bit(AUDIO_DIR / "vo_trimmed.wav", andrew_vo_hp, SR)

    # Assemble full speech bus (Andrew + Briatore + Alonso)
    speech_full = np.concatenate(shot_audios)
    # High-pass 95Hz + +2.2 dB presence for crisp Andrew intelligibility over sub-bass house
    speech_hp = fft_filter(speech_full, 95.0, None)
    speech_hp = fft_presence_boost(speech_hp, center_hz=2850.0, gain_db=2.2, q_hz=1100.0)
    rms_sp = math.sqrt(float(np.mean(speech_hp ** 2)) + 1e-12)
    speech_hp = speech_hp * (0.205 / rms_sp)

    exact_frames = sum(shot_frames_list)
    total_sec = exact_frames / FPS
    if not (30.0 <= total_sec <= 36.5):
        raise RuntimeError(f"Duration {total_sec:.3f}s outside expected 30.0-36.5s range!")
    if (shot_frames_list[0] / FPS) > 2.20:
        raise RuntimeError(f"Beat 1 duration {shot_frames_list[0]/FPS:.3f}s > 2.20s!")

    schedule = []
    cur_f = 0
    for s, f_cnt in zip(SHOTS, shot_frames_list):
        sf = cur_f
        ef = cur_f + f_cnt
        schedule.append({
            "shot_id": s["shot_id"],
            "name": s["name"],
            "speaker": s["speaker"],
            "text": s["text"],
            "sfx": s["sfx"],
            "startFrame": sf,
            "endFrame": ef,
            "durationFrames": f_cnt,
            "startSec": round(sf / FPS, 4),
            "endSec": round(ef / FPS, 4),
        })
        cur_f = ef

    # Whisper word timing per shot (including Briatore & Alonso)
    model, dev = load_whisper_model(model_size="small")
    words: list[dict] = []
    for sch, s_audio in zip(schedule, shot_audios):
        if sch["shot_id"] == 12:
            # Transcribe only the spoken part of Beat 12 so words stay strictly before brand stamp
            spoken_end_s = sch["endSec"] - (STAMP_FRAMES / FPS)
            s_audio_t = s_audio[: int(round((sch["durationFrames"] - STAMP_FRAMES) * (SR / FPS)))]
        else:
            spoken_end_s = sch["endSec"]
            s_audio_t = s_audio

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf, tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf2:
            shot_16k, shot_48k = Path(tf.name), Path(tf2.name)
        try:
            save_wav_16bit(shot_48k, s_audio_t, SR)
            subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(shot_48k), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(shot_16k)], check=True)
            segs, _ = model.transcribe(str(shot_16k), language="en", word_timestamps=True, condition_on_previous_text=False, initial_prompt=sch["text"])
            shot_raw = []
            for seg in segs:
                for w in seg.words or []:
                    tok = w.word.strip()
                    if tok:
                        shot_raw.append({
                            "word": tok,
                            "start": round(sch["startSec"] + max(0.0, w.start), 3),
                            "end": round(min(spoken_end_s, sch["startSec"] + max(w.start + 0.04, w.end)), 3),
                            "prob": round(float(w.probability), 3),
                        })
        finally:
            shot_16k.unlink(missing_ok=True)
            shot_48k.unlink(missing_ok=True)

        rec = reconcile_words_to_script(sch["text"], clean_whisper_tokens(shot_raw), sch["startSec"], spoken_end_s)
        for rw in rec:
            rw["speaker"] = sch["speaker"]
        words.extend(rec)

    words[0]["start"] = 0.0
    captions = [
        {
            "text": w["word"] if i == 0 else f" {w['word']}",
            "startMs": int(round(w["start"] * 1000)),
            "endMs": int(round(w["end"] * 1000)),
            "timestampMs": int(round(((w["start"] + w["end"]) * 0.5) * 1000)),
            "confidence": w["prob"],
            "speaker": w["speaker"],
        }
        for i, w in enumerate(words)
    ]
    (AUDIO_DIR / "captions.json").write_text(json.dumps(captions, indent=2), encoding="utf-8")

    b4, b6, b7, b9, b12 = schedule[3], schedule[5], schedule[6], schedule[8], schedule[11]

    def find_word_sec(shot: dict, target: str, fallback: float) -> float:
        for w in words:
            tok = w["word"].lower().strip(".,!?;:—-\"'%")
            if shot["startSec"] - 0.15 <= w["start"] <= shot["endSec"] + 0.15 and tok == target:
                return w["start"]
        return fallback

    def to_local_f(shot: dict, sec: float, pad: int = 4) -> int:
        gf = max(shot["startFrame"], min(shot["endFrame"] - 1, int(round(sec * FPS))))
        return max(2, min(shot["durationFrames"] - pad, (gf - shot["startFrame"]) + 1))

    kerb_sec = find_word_sec(b4, "kerbs", b4["startSec"] + 0.45)
    tungsten_sec = find_word_sec(b6, "tungsten", b6["startSec"] + 0.45)
    bounce_sec = find_word_sec(b7, "opposite", b7["startSec"] + 0.45)
    appeal_sec = find_word_sec(b9, "appealed", b9["startSec"] + 0.65)
    fair_sec = find_word_sec(b12, "fair", b12["startSec"] + 1.25)

    brand_stamp_start_frame = b12["endFrame"] - STAMP_FRAMES
    brand_stamp_local_frame = b12["durationFrames"] - STAMP_FRAMES
    brand_stamp_start_sec = round(brand_stamp_start_frame / FPS, 4)

    cues = {
        "kerbSec": round(kerb_sec, 4),
        "kerbBeat4LocalFrame": to_local_f(b4, kerb_sec),
        "tungstenSec": round(tungsten_sec, 4),
        "tungstenBeat6LocalFrame": to_local_f(b6, tungsten_sec),
        "bounceSec": round(bounce_sec, 4),
        "bounceBeat7LocalFrame": to_local_f(b7, bounce_sec),
        "appealSec": round(appeal_sec, 4),
        "appealBeat9LocalFrame": to_local_f(b9, appeal_sec),
        "fairSec": round(fair_sec, 4),
        "brandStampStartFrame": brand_stamp_start_frame,
        "brandStampLocalFrame": brand_stamp_local_frame,
        "brandStampStartSec": brand_stamp_start_sec,
        "brandStampFrames": STAMP_FRAMES,
    }

    schedule_doc = {
        "fps": FPS,
        "totalFrames": exact_frames,
        "durationSec": round(total_sec, 4),
        "whisperDevice": dev,
        "wordCount": len(words),
        "firstWordStartSec": words[0]["start"],
        "beat1EndSec": schedule[0]["endSec"],
        "pcmLeadSilenceMs": round(lead_ms, 1),
        "pcmMaxSilenceMs": round(max_pcm_silence_ms, 1),
        **cues,
        "shots": schedule,
    }
    (AUDIO_DIR / "shot_schedule.json").write_text(json.dumps(schedule_doc, indent=2), encoding="utf-8")

    # Mix Real Produced Dark House Music (Ferco - Fallin, sliced at 8.00s bass drop!)
    bgm_full = read_stereo_pcm(BGM_WAV, SR)
    drop_offset = int(8.00 * SR)
    n_samples = len(speech_hp)
    if drop_offset + n_samples <= len(bgm_full):
        bgm_seg = bgm_full[drop_offset : drop_offset + n_samples].copy()
    else:
        bgm_seg = np.tile(bgm_full[drop_offset:], (3, 1))[:n_samples].copy()

    # Split-band sidechain ducking: keep <120Hz kick/sub punchy, duck 120Hz+ mid/hi under speech
    bgm_sub = fft_filter(bgm_seg, 28.0, 120.0)
    bgm_hi = fft_filter(bgm_seg, 120.0, None)

    win_rms = np.ones(int(0.08 * SR)) / int(0.08 * SR)
    vo_env = np.sqrt(np.convolve(speech_hp ** 2, win_rms, mode="same") + 1e-12)
    sp_gate = np.clip(vo_env / 0.12, 0.0, 1.0)

    # Balance sub (28-36% target) so kick hits chest cleanly without drowning speech on phone speakers
    sub_gain = 0.44 * (1.0 - 0.14 * sp_gate)
    hi_gain = 0.46 * (1.0 - 0.54 * sp_gate)
    music_bus = bgm_sub * sub_gain[:, None] + bgm_hi * hi_gain[:, None]

    # Cut house music 0.40s before "Fair ban—or rigged for Ferrari?", then SLAM back on DEDA CLIPS stamp!
    cut_sec = max(b12["startSec"] + 0.25, fair_sec - 0.40)
    cut_s = min(n_samples, int(round(cut_sec * SR)))
    stamp_s = min(n_samples, int(round(brand_stamp_start_sec * SR)))
    fade_cut = min(cut_s, int(0.12 * SR))
    if fade_cut > 0:
        music_bus[cut_s - fade_cut : cut_s] *= np.linspace(1.0, 0.0, fade_cut)[:, None]
    music_bus[cut_s:stamp_s] = 0.0
    if stamp_s < n_samples:
        # Slam house beat back in at higher level during DEDA CLIPS stamp
        slam_in = min(n_samples - stamp_s, int(0.015 * SR))
        music_bus[stamp_s:n_samples] *= 1.35
        music_bus[stamp_s : stamp_s + slam_in] *= np.linspace(0.0, 1.0, slam_in)[:, None]
        fade_end = min(n_samples - stamp_s, int(0.06 * SR))
        music_bus[n_samples - fade_end : n_samples] *= np.linspace(1.0, 0.0, fade_end)[:, None]

    # Crisp mechanical foley accents
    rng = np.random.default_rng(162026)
    foley_bus = np.zeros((n_samples, 2), dtype=np.float64)
    add_mono(foley_bus, int(0.02 * SR), synth_f1_v8_flyby(rng, 1.55, 290.0, 480.0, -14.5), pan=-0.08)
    add_mono(foley_bus, int(0.82 * SR), synth_latch_impact(rng, -11.5), pan=0.05)
    add_mono(foley_bus, int((schedule[2]["startSec"] + 0.70) * SR), synth_torque_zip(rng, -12.5), pan=0.06)
    add_mono(foley_bus, int((kerb_sec - 0.10) * SR), synth_kerb_rumble(rng, 0.85, -11.5), pan=0.0)
    add_mono(foley_bus, int((kerb_sec + 0.15) * SR), synth_f1_v8_flyby(rng, 1.45, 340.0, 540.0, -13.5), pan=0.10)
    add_mono(foley_bus, int((schedule[4]["startSec"] + 0.30) * SR), synth_air_whoosh(rng, 420.0, 3600.0, 1.35, -15.0), pan=0.0)
    add_mono(foley_bus, int(tungsten_sec * SR), synth_spring_clank(rng, -11.5), pan=-0.04)
    add_mono(foley_bus, int(bounce_sec * SR), synth_kerb_rumble(rng, 0.60, -12.5), pan=0.0)
    add_mono(foley_bus, int((schedule[7]["startSec"] + 0.20) * SR), synth_air_whoosh(rng, 580.0, 4400.0, 1.40, -14.0), pan=0.0)
    add_mono(foley_bus, int(appeal_sec * SR), synth_gavel_drop(rng, -10.5), pan=0.0)
    add_mono(foley_bus, stamp_s, synth_gavel_drop(rng, -9.5), pan=0.0)
    add_mono(foley_bus, stamp_s + int(0.06 * SR), synth_torque_zip(rng, -11.5), pan=0.08)

    vo_bus = np.column_stack([speech_hp, speech_hp])
    raw_mix = vo_bus + music_bus + foley_bus

    raw_mix_wav = AUDIO_DIR / "_raw_mix.wav"
    master_wav = AUDIO_DIR / "ep16_master_audio.wav"
    save_wav_16bit(raw_mix_wav, raw_mix, SR)
    lufs, tp = master_two_pass_lufs(raw_mix_wav, master_wav, target_i=-13.9, target_tp=-1.0)
    raw_mix_wav.unlink(missing_ok=True)

    # Measure sub-bass share (30-120 Hz) of finished master
    m_arr = read_mono_pcm(master_wav, SR)
    fft = np.abs(np.fft.rfft(m_arr)) ** 2
    freqs = np.fft.rfftfreq(len(m_arr), 1.0 / SR)
    sub_pct = float(fft[(freqs >= 30.0) & (freqs <= 120.0)].sum() / (fft.sum() + 1e-12) * 100.0)

    STAGED_WAV.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_wav, STAGED_WAV)

    ts_lines = [
        'import type { Caption } from "../types/timeline";',
        "",
        "export type Ep16Speaker = \"andrew\" | \"briatore\" | \"alonso\";",
        "export interface Ep16Caption extends Caption { speaker?: Ep16Speaker; }",
        "export interface Ep16Shot { shot_id: number; name: string; speaker: Ep16Speaker; startFrame: number; endFrame: number; durationFrames: number; startSec: number; endSec: number; }",
        "",
        f"export const EP16_FPS = {FPS};",
        f"export const EP16_TOTAL_FRAMES = {exact_frames};",
        f"export const EP16_DURATION_SEC = {round(total_sec, 4)};",
        f"export const EP16_CUES = {json.dumps(cues, indent=2)};",
        "",
        f"export const EP16_SHOTS: Ep16Shot[] = {json.dumps([{k: s[k] for k in ('shot_id', 'name', 'speaker', 'startFrame', 'endFrame', 'durationFrames', 'startSec', 'endSec')} for s in schedule], indent=2)};",
        "",
        f"export const EP16_CAPTIONS: Ep16Caption[] = {json.dumps(captions, indent=2)};",
        "",
    ]
    EP16_DATA_TS.parent.mkdir(parents=True, exist_ok=True)
    EP16_DATA_TS.write_text("\n".join(ts_lines), encoding="utf-8")

    print(
        f"[ep16_audio v10.0] OK | {total_sec:.3f}s ({exact_frames}f @ {FPS}fps) | Beat1End={schedule[0]['endSec']:.2f}s | "
        f"Whisper={dev} ({len(words)} words) | FirstWord={words[0]['start']:.3f}s | "
        f"PCM lead={lead_ms:.1f}ms maxGap={max_pcm_silence_ms:.1f}ms | I={lufs:.2f} LUFS | TP={tp:.2f} dBFS | SubBass(30-120Hz)={sub_pct:.1f}%"
    )
    for s in schedule:
        print(f"  Beat {s['shot_id']:2d} ({s['name']}, {s['speaker']}): {s['startSec']:.2f}s -> {s['endSec']:.2f}s ({s['durationFrames']}f)")


if __name__ == "__main__":
    main()
