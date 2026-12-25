"""
Build Ep 16 v3 Audio Master & Exact Zero-Dead-Air Shot Schedule (@t4ctix x DedaClips).
- Continuous @t4ctix instrumental acid-house bed across 100% of frames (-12dB punches, -15.5dB under voice).
- Eliminates ALL silent dead-air stretches: continuous narrative & real 2006 F1 quotes.
- Adds real spoken Michael Schumacher quote ("finish it in style, and hopefully with the championship")
  right after Briatore's "Lucky guy." + binary engagement CTA in Shot 10.
- Masters two-pass EBU R128 to -13.9 LUFS, <= -1.0 dBTP, 48kHz stereo.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
V2_AUDIO = EP_DIR / "v2_audio"
V3_AUDIO = EP_DIR / "v3_audio"
FOOTAGE = EP_DIR / "footage"
V2_FOOTAGE = EP_DIR / "v2_footage"
BED_WAV = V2_AUDIO / "t4ctix_bed_loop.wav"
OUT_WAV = V3_AUDIO / "ep16_v3_master_audio.wav"
SCHEDULE_JSON = V3_AUDIO / "shot_schedule.json"
CAPTIONS_JSON = V3_AUDIO / "captions.json"

SR = 48000
FPS = 24
VOICE = "en-US-AndrewMultilingualNeural"


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def read_mono_pcm(path: Path, sr: int = SR, ss: float | None = None, to: float | None = None) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        if ss is not None:
            cmd += ["-ss", f"{ss:.3f}"]
        if to is not None:
            cmd += ["-to", f"{to:.3f}"]
        cmd += ["-i", str(path), "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(tmp)]
        subprocess.run(cmd, check=True)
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
    clipped = np.clip(data, -0.99, 0.99)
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
    out = np.fft.irfft(np.fft.rfft(arr, axis=0) * mask[:, None], n=n, axis=0)
    return out[:, 0] if is_1d else out


def fft_presence_boost(sig: np.ndarray, center_hz: float = 2800.0, gain_db: float = 3.0, q_hz: float = 1100.0) -> np.ndarray:
    is_1d = sig.ndim == 1
    arr = sig[:, None] if is_1d else sig
    n = arr.shape[0]
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    bell = 1.0 + (db_to_lin(gain_db) - 1.0) * np.exp(-0.5 * ((freqs - center_hz) / q_hz) ** 2)
    out = np.fft.irfft(np.fft.rfft(arr, axis=0) * bell[:, None], n=n, axis=0)
    return out[:, 0] if is_1d else out


def soft_compress_and_norm(mono: np.ndarray, target_rms_db: float = -16.0) -> np.ndarray:
    env_win = int(0.015 * SR)
    abs_s = np.abs(mono)
    env = np.convolve(abs_s, np.ones(env_win) / env_win, mode="same") + 1e-9
    thresh = db_to_lin(-18.0)
    ratio = 3.0
    gain = np.where(env > thresh, (thresh + (env - thresh) / ratio) / env, 1.0)
    comp = mono * gain
    rms = math.sqrt(float(np.mean(comp ** 2)) + 1e-12)
    comp = comp * (db_to_lin(target_rms_db) / rms)
    return np.tanh(comp * 1.1) / 1.1


def strip_and_cap_pauses(audio: np.ndarray, max_pause_sec: float = 0.08, thresh_db: float = -39.0, tail_pad_sec: float = 0.06) -> np.ndarray:
    win = int(SR * 0.012)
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
    max_silent = max(1, int(max_pause_sec / 0.012))
    chunks: list[np.ndarray] = []
    silent_run = 0
    for i in range(first_voiced, last_voiced + 1):
        if rms[i] < thresh:
            silent_run += 1
            if silent_run <= max_silent:
                chunks.append(audio[i * win : (i + 1) * win])
        else:
            silent_run = 0
            chunks.append(audio[i * win : (i + 1) * win])
    out = np.concatenate(chunks) if chunks else audio
    fade_n = min(int(0.008 * SR), len(out) // 8)
    if fade_n > 1:
        out[:fade_n] *= np.linspace(0.15, 1.0, fade_n)
        out[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    return np.concatenate([out, np.zeros(int(round(tail_pad_sec * SR)), dtype=np.float64)])


def synthesize_andrew(text: str, rate: str, pitch: str, out_mp3: Path, tail_pad_sec: float = 0.06) -> np.ndarray:
    clean_text = re.sub(r"—", ", ", text.strip())
    if out_mp3.exists() and out_mp3.stat().st_size > 3000:
        mono = read_mono_pcm(out_mp3, SR)
        mono = fft_filter(mono, low_hz=90.0, high_hz=12000.0)
        mono = fft_presence_boost(mono, center_hz=3000.0, gain_db=2.2)
        return soft_compress_and_norm(strip_and_cap_pauses(mono, tail_pad_sec=tail_pad_sec), target_rms_db=-16.0)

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
    mono = fft_filter(mono, low_hz=90.0, high_hz=12000.0)
    mono = fft_presence_boost(mono, center_hz=3000.0, gain_db=2.2)
    return soft_compress_and_norm(strip_and_cap_pauses(mono, tail_pad_sec=tail_pad_sec), target_rms_db=-16.0)


def prep_real_voice(path: Path, ss: float, to: float) -> np.ndarray:
    mono = read_mono_pcm(path, SR, ss=ss, to=to)
    mono = fft_filter(mono, low_hz=125.0, high_hz=7600.0)
    mono = fft_presence_boost(mono, center_hz=2600.0, gain_db=3.2, q_hz=1000.0)
    mono = soft_compress_and_norm(mono, target_rms_db=-16.0)
    fade_n = min(int(0.015 * SR), len(mono) // 10)
    if fade_n > 1:
        mono[:fade_n] *= np.linspace(0.0, 1.0, fade_n)
        mono[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    return mono


def align_frames(seconds: float) -> int:
    return max(int(math.ceil(seconds * FPS)), 1)


def main() -> None:
    V3_AUDIO.mkdir(parents=True, exist_ok=True)
    if not BED_WAV.exists():
        raise FileNotFoundError(f"Missing bed loop: {BED_WAV}")

    # 1. Synthesize tightened crisp zero-dead-air Andrew narrative + CTA (<= 46s total)
    vo1 = synthesize_andrew(
        "Renault hid nine kilos inside their nose, and broke Formula One.",
        rate="+12%", pitch="-2Hz", out_mp3=V3_AUDIO / "_v3_vo1.mp3", tail_pad_sec=0.06
    )
    vo2 = synthesize_andrew(
        "Rivals shaved grams. Renault won seven of nine, burying Ferrari by twenty-five points.",
        rate="+12%", pitch="-2Hz", out_mp3=V3_AUDIO / "_v3_vo2.mp3", tail_pad_sec=0.06
    )
    vo3 = synthesize_andrew(
        "A tungsten weight bounced opposite the kerbs, gluing the wing down with zero airflow.",
        rate="+10%", pitch="-2Hz", out_mp3=V3_AUDIO / "_v3_vo3.mp3", tail_pad_sec=0.08
    )
    vo4 = synthesize_andrew(
        "Stewards ruled it legal. So the FIA appealed itself, calling it movable aero.",
        rate="+10%", pitch="-2Hz", out_mp3=V3_AUDIO / "_v3_vo4.mp3", tail_pad_sec=0.10
    )
    vo5 = synthesize_andrew(
        "Renault's lead vanished. Ferrari surged back until Schumacher tied Alonso dead even.",
        rate="+12%", pitch="-2Hz", out_mp3=V3_AUDIO / "_v3_vo5.mp3", tail_pad_sec=0.06
    )
    vo6 = synthesize_andrew(
        "Stripped mid-season, Alonso beat him anyway.",
        rate="+12%", pitch="-2Hz", out_mp3=V3_AUDIO / "_v3_vo6.mp3", tail_pad_sec=0.05
    )
    vo7 = synthesize_andrew(
        "Fair ban, or rigged for Ferrari? Drop a like if Alonso proved them wrong, and comment your verdict.",
        rate="+10%", pitch="-2Hz", out_mp3=V3_AUDIO / "_v3_vo7_cta.mp3", tail_pad_sec=0.10
    )

    # 2. Extract real 2006 archival voices
    q_bria1 = prep_real_voice(FOOTAGE / "briatore_06.mp4", ss=23.35, to=25.60)
    q_bria2a = prep_real_voice(FOOTAGE / "briatore_06.mp4", ss=42.35, to=43.95)
    q_bria2b = prep_real_voice(FOOTAGE / "briatore_06.mp4", ss=49.72, to=50.62)
    q_schumi = prep_real_voice(V2_FOOTAGE / "schumacher_monza06.mp4", ss=232.02, to=234.68)
    q_alonso_monza = prep_real_voice(FOOTAGE / "alonso_monza06.mp4", ss=41.00, to=44.10)
    q_alonso_brazil = prep_real_voice(V2_FOOTAGE / "alonso_brazil06_radio.mp4", ss=1.35, to=3.85)

    gap_100 = np.zeros(int(0.10 * SR), dtype=np.float64)
    gap_080 = np.zeros(int(0.08 * SR), dtype=np.float64)
    q_bria2_part = np.concatenate([q_bria2a, gap_100, q_bria2b])
    s7_audio = np.concatenate([q_bria2_part, gap_100, q_schumi])
    s9_audio = np.concatenate([vo6, gap_080, q_alonso_brazil])

    shots_spec = [
        {
            "shot_id": 1, "name": "shot01_hook_r26", "type": "3d", "voice_type": "andrew",
            "audio": vo1, "pad_frames": 2,
            "text": "Renault hid nine kilos inside their nose—and broke Formula One.",
            "footnote": "Renault R26 · 2006 F1 Season",
        },
        {
            "shot_id": 2, "name": "shot02_dominance_battle", "type": "footage", "voice_type": "andrew",
            "audio": vo2, "pad_frames": 2,
            "text": "Rivals shaved grams. Renault won seven of nine—burying Ferrari by twenty-five points.",
            "footnote": "2006 First 9 Races · Alonso vs Schumacher",
        },
        {
            "shot_id": 3, "name": "shot03_wireframe_cutaway", "type": "3d", "voice_type": "andrew",
            "audio": vo3, "pad_frames": 2,
            "text": "A tungsten weight bounced opposite the kerbs—gluing the wing down with zero airflow.",
            "footnote": "Tuned Mass Damper · 9 kg Tungsten + Helical Springs",
        },
        {
            "shot_id": 4, "name": "shot04_proof_legal_vs_appeal", "type": "proof_cards", "voice_type": "andrew",
            "audio": vo4, "pad_frames": 10,
            "text": "Stewards ruled it legal. So the FIA appealed itself—calling it movable aero.",
            "footnote": "FIA Stewards (Jul 28) vs Court of Appeal (Aug 22, 2006)",
        },
        {
            "shot_id": 5, "name": "shot05_collapse_and_tie", "type": "3d_plus_footage", "voice_type": "andrew",
            "audio": vo5, "pad_frames": 2,
            "text": "Renault's lead vanished. Ferrari surged back—until Schumacher tied Alonso dead even.",
            "footnote": "2006 Championship Lead · Rd 9 to China Rd 16",
        },
        {
            "shot_id": 6, "name": "shot06_briatore_interfere", "type": "roto_speaker", "voice_type": "real_briatore",
            "audio": q_bria1, "pad_frames": 2,
            "text": "When he's interfering the sport...",
            "footnote": "Flavio Briatore · Renault Team Principal · 2006",
        },
        {
            "shot_id": 7, "name": "shot07_briatore_to_schumi_spoken", "type": "roto_split", "voice_type": "real_briatore_then_schumi",
            "audio": s7_audio, "pad_frames": 2,
            "text": "He may have a lot of help this year... Lucky guy. ...finish it in style, and hopefully with the championship.",
            "footnote": "Flavio Briatore & Michael Schumacher · 2006",
        },
        {
            "shot_id": 8, "name": "shot08_alonso_not_a_sport", "type": "roto_speaker", "voice_type": "real_alonso",
            "audio": q_alonso_monza, "pad_frames": 2,
            "text": "I don't consider anymore Formula One like a sport.",
            "footnote": "Fernando Alonso · Monza Press Conference · Sept 2006",
        },
        {
            "shot_id": 9, "name": "shot09_still_won_moving_brazil", "type": "footage", "voice_type": "andrew_then_alonso",
            "audio": s9_audio, "pad_frames": 2,
            "text": "Stripped mid-season—Alonso beat him anyway. Thank you! Fantastic job!",
            "footnote": "Interlagos · Oct 22, 2006 · Alonso 134 vs Schumacher 121",
        },
        {
            "shot_id": 10, "name": "shot10_spoken_cta_verdict", "type": "3d", "voice_type": "andrew",
            "audio": vo7, "pad_frames": 18,
            "text": "Fair ban, or rigged for Ferrari? Drop a like if Alonso proved them wrong, and comment your verdict.",
            "footnote": "Renault R26 vs Ferrari F2006 · FIA Art. 3.15",
        },
    ]

    cur_frame = 0
    schedule: list[dict] = []
    voice_events: list[tuple[int, int, np.ndarray, str, dict]] = []

    for s in shots_spec:
        audio_sec = len(s["audio"]) / SR
        dur_frames = align_frames(audio_sec) + s["pad_frames"]
        start_frame = cur_frame
        end_frame = cur_frame + dur_frames
        start_sec = start_frame / FPS
        end_sec = end_frame / FPS

        entry = {
            "shot_id": s["shot_id"],
            "name": s["name"],
            "type": s["type"],
            "voice_type": s["voice_type"],
            "start_frame": start_frame,
            "end_frame": end_frame,
            "duration_frames": dur_frames,
            "start_sec": round(start_sec, 4),
            "end_sec": round(end_sec, 4),
            "duration_sec": round(dur_frames / FPS, 4),
            "text": s["text"],
            "footnote": s["footnote"],
        }
        if s["shot_id"] == 7:
            bria_f = align_frames(len(q_bria2_part) / SR) + 2
            entry["briatore_end_frame"] = start_frame + bria_f
            entry["schumi_start_frame"] = start_frame + bria_f
        if s["shot_id"] == 9:
            vo6_f = align_frames(len(vo6) / SR) + 1
            entry["vo6_end_frame"] = start_frame + vo6_f
            entry["radio_start_frame"] = start_frame + vo6_f

        schedule.append(entry)
        s_sample = int(round(start_sec * SR))
        voice_events.append((s_sample, len(s["audio"]), s["audio"], s["name"], entry))
        cur_frame = end_frame

    total_frames = cur_frame
    total_sec = total_frames / FPS
    total_samples = int(round(total_sec * SR))
    print(f"Total Ep16 v3 duration: {total_sec:.3f}s ({total_frames} frames @ {FPS}fps)")

    bed_full = read_stereo_pcm(BED_WAV, SR)
    if len(bed_full) < total_samples:
        reps = (total_samples // len(bed_full)) + 2
        bed_full = np.tile(bed_full, (reps, 1))
    bed = bed_full[:total_samples].copy()

    voice_bus = np.zeros((total_samples, 2), dtype=np.float64)
    duck_mask = np.zeros(total_samples, dtype=np.float64)
    for s_sample, dur_s, pcm, _, _ in voice_events:
        end_s = min(total_samples, s_sample + dur_s)
        chunk = pcm[: end_s - s_sample]
        voice_bus[s_sample:end_s, 0] += chunk * 0.707
        voice_bus[s_sample:end_s, 1] += chunk * 0.707
        duck_mask[s_sample:end_s] = 1.0

    smooth_n = int(0.11 * SR)
    duck_smooth = np.convolve(duck_mask, np.ones(smooth_n) / smooth_n, mode="same")
    solo_gain = db_to_lin(-12.0)
    voice_gain = db_to_lin(-15.5)
    bed_gain = solo_gain + (voice_gain - solo_gain) * duck_smooth
    mix = bed * bed_gain[:, None] + voice_bus * db_to_lin(-1.0)

    fade_end = int(0.12 * SR)
    mix[-fade_end:] *= np.linspace(1.0, 0.0, fade_end)[:, None]

    raw_mix = V3_AUDIO / "_raw_mix.wav"
    save_wav_16bit(raw_mix, mix, SR)

    p1 = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-i", str(raw_mix), "-af", "loudnorm=I=-13.9:TP=-1.0:LRA=7:print_format=json", "-f", "null", "NUL"],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{[\s\S]*?\}", p1.stderr)
    stats = json.loads(m.group(0))
    ln_filter = (
        f"loudnorm=I=-13.9:TP=-1.0:LRA=7:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_mix), "-af", ln_filter, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(OUT_WAV)],
        check=True,
    )
    raw_mix.unlink(missing_ok=True)

    p2 = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-i", str(OUT_WAV), "-af", "ebur128=peak=true", "-f", "null", "NUL"],
        capture_output=True, text=True, check=True,
    )
    print("=== Master Loudness ===")
    for line in p2.stderr.splitlines()[-16:]:
        if "I:" in line or "Peak:" in line or "LRA" in line:
            print(" ", line)

    model = WhisperModel("base", device="cpu", compute_type="int8")
    captions = []
    for s_sample, dur_s, pcm, tag, entry in voice_events:
        tmp_seg = V3_AUDIO / f"_tmp_{tag}.wav"
        save_wav_16bit(tmp_seg, pcm, SR)
        segs, _ = model.transcribe(str(tmp_seg), word_timestamps=True)
        words = []
        base_t = s_sample / SR
        for seg in segs:
            if seg.words:
                for w in seg.words:
                    words.append({
                        "word": w.word.strip(),
                        "start": round(base_t + w.start, 3),
                        "end": round(base_t + w.end, 3),
                        "frame": int(round((base_t + w.start) * FPS)),
                    })
        tmp_seg.unlink(missing_ok=True)
        captions.append({
            "shot_id": entry["shot_id"],
            "name": tag,
            "start_frame": entry["start_frame"],
            "end_frame": entry["end_frame"],
            "text": entry["text"],
            "words": words,
        })

    SCHEDULE_JSON.write_text(
        json.dumps({"fps": FPS, "total_frames": total_frames, "total_sec": round(total_sec, 4), "shots": schedule}, indent=2),
        encoding="utf-8",
    )
    CAPTIONS_JSON.write_text(json.dumps(captions, indent=2), encoding="utf-8")
    print(f"Saved {SCHEDULE_JSON} & {CAPTIONS_JSON}")


if __name__ == "__main__":
    main()
