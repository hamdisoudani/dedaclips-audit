import os
import subprocess
import numpy as np
import wave
from faster_whisper import WhisperModel

BASE_DIR = r"c:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper"
SRC_VID = r"C:\Users\siham\.gemini\antigravity\brain\5529d8c6-b8af-4dea-bd41-f220c0bd7fec\scratch\t4ctix\vid2_arms.mp4"
OUT_WAV = os.path.join(BASE_DIR, "v2_audio", "t4ctix_bed_loop.wav")
TMP_RAW = os.path.join(BASE_DIR, "v2_audio", "_raw_segment.wav")

os.makedirs(os.path.join(BASE_DIR, "v2_audio"), exist_ok=True)

# Extract pure instrumental 34.65s -> 39.55s (4.90s, ~2.36 bars) at 44100 Hz stereo
subprocess.run([
    "ffmpeg", "-y", "-v", "error",
    "-ss", "34.65", "-t", "4.90", "-i", SRC_VID,
    "-ac", "2", "-ar", "44100", "-acodec", "pcm_s16le", TMP_RAW
], check=True)

with wave.open(TMP_RAW, "rb") as w:
    sr = w.getframerate()
    n_ch = w.getnchannels()
    raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
raw = raw.reshape(-1, n_ch)
mono = raw.mean(axis=1)

# Find strong kick onsets near 17.50s+0.2..1.0s and find exact 2-bar (~4.14s) or 1-bar (~2.07s) periodicity
# Compute low-frequency (<160Hz) energy envelope using simple moving average / diff or 10ms RMS
# Actually full-band kick transient + sub envelope works best: look at 5ms windows
win = int(sr * 0.005)
n_wins = len(mono) // win
env = np.sqrt((mono[:n_wins * win].reshape(-1, win) ** 2).mean(axis=1))

# Find autocorrelation peak around 2.00s to 2.20s (1 bar) and 4.00s to 4.30s (2 bars)
env_zm = env - env.mean()
ac = np.correlate(env_zm, env_zm, mode="full")[len(env_zm) - 1:]
min_2bar = int(3.95 / 0.005)
max_2bar = int(4.30 / 0.005)
best_2bar_win = min_2bar + int(np.argmax(ac[min_2bar:max_2bar]))
bar2_samples = best_2bar_win * win

# Refine bar2_samples to sample-level using direct waveform correlation around a +/- 20ms window
search_radius = int(0.025 * sr)
start_sample = int(0.25 * sr)  # start ~0.25s in to leave pre-roll for crossfade if needed
# Pick start_sample right before a strong transient (lowest amplitude zero crossing just before peak)
peak_region = np.abs(mono[int(0.15 * sr):int(0.85 * sr)])
# Find local peak in 50ms chunks
chunk = int(0.05 * sr)
first_peak = int(0.15 * sr) + int(np.argmax(peak_region))
# Walk back ~15ms before first_peak and find zero crossing
pre_idx = max(int(0.05 * sr), first_peak - int(0.018 * sr))
zc_region = mono[pre_idx - 200:pre_idx + 200]
start_idx = pre_idx - 200 + int(np.argmin(np.abs(zc_region)))

# Now find best matching end point around start_idx + bar2_samples
approx_end = start_idx + bar2_samples
if approx_end + search_radius + int(0.05 * sr) >= len(mono):
    # Try 1 bar (~2.07s) if 2 bars doesn't fit nicely with tail
    bar1_samples = bar2_samples // 2
    approx_end = start_idx + bar1_samples

ref_slice = mono[start_idx:start_idx + int(0.08 * sr)]
best_corr = -1e18
best_end = approx_end
for cand in range(approx_end - search_radius, min(len(mono) - len(ref_slice) - 1, approx_end + search_radius)):
    c_slice = mono[cand:cand + len(ref_slice)]
    corr = float(np.dot(ref_slice, c_slice))
    if corr > best_corr:
        best_corr = corr
        best_end = cand

# Snap best_end to nearest zero crossing within +/- 100 samples
zc_end_reg = mono[best_end - 100:best_end + 100]
end_idx = best_end - 100 + int(np.argmin(np.abs(zc_end_reg)))

loop_len = end_idx - start_idx
print(f"Found seamless loop: start={start_idx/sr:.4f}s, end={end_idx/sr:.4f}s, loop_dur={loop_len/sr:.4f}s ({loop_len} samples)")

# Equal-power crossfade over 25ms using a short pre/post overlap if available
xfade = int(0.025 * sr)
core = raw[start_idx:end_idx].copy()
# Blend the last xfade samples with the samples just before start_idx (if available) or next after end_idx
if end_idx + xfade <= len(raw):
    # Wait: tail after end_idx aligns with start_idx! So fade-in core[:xfade] from pre-start? Even simpler:
    # Make tail core[-xfade:] blend smoothly into pre-start [start_idx - xfade : start_idx] or post-end into core[:xfade]
    # Actually at loop wrap, sample `end_idx` continues into `start_idx + ...`. Blending `raw[end_idx : end_idx+xfade]` into `core[:xfade]` works!
    t = np.linspace(0.0, np.pi / 2.0, xfade, dtype=np.float32)[:, None]
    fade_in = np.sin(t)
    fade_out = np.cos(t)
    core[:xfade] = core[:xfade] * fade_in + raw[end_idx:end_idx + xfade] * fade_out

# Tile to >= 45.0s
target_samples = int(46.0 * sr)
reps = (target_samples // len(core)) + 1
tiled = np.tile(core, (reps, 1))[:target_samples]

# Gentle fade-in (15ms) and fade-out at 46s
fade_s = int(0.015 * sr)
tiled[:fade_s] *= np.linspace(0.0, 1.0, fade_s, dtype=np.float32)[:, None]

pcm = np.clip(tiled * 32767.0, -32768, 32767).astype(np.int16)
with wave.open(OUT_WAV, "wb") as w:
    w.setnchannels(n_ch)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(pcm.tobytes())

if os.path.exists(TMP_RAW):
    os.remove(TMP_RAW)

print(f"Wrote {OUT_WAV} ({len(tiled)/sr:.2f}s)")

# Verify 0 words via faster_whisper (use VAD filter to avoid techno kick hallucination)
model = WhisperModel("base", device="cpu", compute_type="int8")
segs, _ = model.transcribe(OUT_WAV, vad_filter=True, no_speech_threshold=0.6)
words = [s.text.strip() for s in segs if s.text.strip()]
print("Whisper VAD words detected in bed loop:", words)
if words:
    raise RuntimeError(f"Unexpected words detected in bed loop: {words}")
print("VERIFIED: 0 words in t4ctix_bed_loop.wav")
