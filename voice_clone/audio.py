"""WAV reading/writing and the gentle cleanup pipeline (numpy, a core dep).

Cleanup is deliberately light so every clip sounds like the same person in
the same room: trim dead silence at the ends, remove low rumble, a very
light compressor, a gentle presence lift, then match levels across clips.
No autotune, no noise-gate chopping, no heavy processing. The raw master
is never touched by this module.
"""
from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

TARGET_RMS = 0.12     # shared level every cleaned clip is matched to
PEAK_CEILING = 0.89   # never boost a clip into clipping
HIGH_PASS_HZ = 70.0   # below a speaking voice; removes room rumble only


def read_wav(path):
    """Return (mono float32 in -1..1, sample_rate). Handles 8/16/32-bit PCM."""
    with wave.open(str(path), "rb") as w:
        channels, width, rate, frames = (w.getnchannels(), w.getsampwidth(),
                                          w.getframerate(), w.getnframes())
        raw = w.readframes(frames)
    if width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    elif width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128) / 128.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {width} bytes")
    if channels > 1 and len(data) >= channels:
        data = data[: len(data) // channels * channels].reshape(-1, channels).mean(axis=1)
    return np.asarray(data, dtype=np.float32), rate


def write_wav(path, samples, rate):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0)
    pcm = (clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(rate))
        w.writeframes(pcm.tobytes())
    return path


def _frame_rms(samples, rate, seconds=0.02):
    n = max(1, int(rate * seconds))
    usable = len(samples) // n * n
    if usable == 0:
        return np.array([float(np.sqrt(np.mean(samples ** 2))) if len(samples) else 0.0])
    frames = samples[:usable].reshape(-1, n)
    return np.sqrt(np.mean(frames ** 2, axis=1))


def analyze(samples, rate):
    """Plain measurements plus plain-word flags. Thresholds are concrete:
    clipping = samples at the digital ceiling; too quiet = peak under 8%
    of full scale (level-matching would mostly boost room noise); noisy =
    the quietest frames are still loud next to the voice."""
    samples = np.asarray(samples, dtype=np.float32)
    if len(samples) == 0:
        return {"peak": 0.0, "rms": 0.0, "noise_rms": 0.0, "duration": 0.0,
                "flags": ["empty"]}
    peak = float(np.max(np.abs(samples)))
    rms = float(np.sqrt(np.mean(samples ** 2)))
    frames = _frame_rms(samples, rate)
    noise = float(np.percentile(frames, 5))
    flags = []
    if float(np.mean(np.abs(samples) >= 0.999)) > 0.0005 or peak >= 0.9995:
        flags.append("clipping")
    if peak < 0.08:
        flags.append("too quiet")
    if noise > 0.015 and rms > 0 and noise / rms > 0.35:
        flags.append("background noise")
    return {"peak": round(peak, 4), "rms": round(rms, 4),
            "noise_rms": round(noise, 4),
            "duration": round(len(samples) / float(rate), 3), "flags": flags}


FLAG_WORDS = {
    "clipping": "Too loud - it clipped. Move a little further from the mic or lower the mic level, then redo it.",
    "too quiet": "Too quiet. Move closer to the mic or raise the mic level, then redo it.",
    "background noise": "A lot of background noise. Quiet the room (fan, TV, window) if you can, then redo it.",
    "empty": "Nothing was recorded.",
}


def high_pass(samples, rate, cutoff=HIGH_PASS_HZ):
    """2nd-order Butterworth high-pass (biquad).

    The filter math is one-sample-at-a-time, and the old per-sample
    Python loop took seconds per clip and froze the window on Keep.
    Same filter, faster road: the feedforward part is vector math, and
    the feedback part is a convolution with the filter's own impulse
    response, done by FFT. The impulse response dies out long before
    the truncation length (its poles sit well inside the unit circle),
    so the result matches the plain loop to float rounding."""
    w0 = 2 * math.pi * cutoff / rate
    alpha = math.sin(w0) / (2 * 0.7071)
    cos = math.cos(w0)
    b0, b1, b2 = (1 + cos) / 2, -(1 + cos), (1 + cos) / 2
    a0, a1, a2 = 1 + alpha, -2 * cos, 1 - alpha
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    x = np.asarray(samples, dtype=np.float64)
    if len(x) == 0:
        return x.astype(np.float32)
    drive = b0 * x.copy()
    drive[1:] += b1 * x[:-1]
    drive[2:] += b2 * x[:-2]
    # Impulse response of 1 / (1 + a1 z^-1 + a2 z^-2), truncated where
    # it has fully died out (8192 samples is far past that here).
    hn = min(len(x), 8192)
    h = np.empty(hn)
    h1 = h2 = 0.0
    for k in range(hn):
        cur = (1.0 if k == 0 else 0.0) - a1 * h1 - a2 * h2
        h[k] = cur; h2, h1 = h1, cur
    if len(x) <= 8192:
        y = np.convolve(drive, h)[:len(x)]
    else:
        size = 1 << int(np.ceil(np.log2(len(x) + hn)))
        y = np.fft.irfft(np.fft.rfft(drive, size) * np.fft.rfft(h, size),
                         size)[:len(x)]
    return y.astype(np.float32)


def trim_silence(samples, rate, pad_seconds=0.12):
    samples = np.asarray(samples, dtype=np.float32)
    if len(samples) == 0:
        return samples
    peak = float(np.max(np.abs(samples)))
    if peak == 0:
        return samples
    frames = _frame_rms(samples, rate)
    n = max(1, int(rate * 0.02))
    loud = np.flatnonzero(frames > max(0.004, peak * 0.03))
    if len(loud) == 0:
        return samples
    pad = int(rate * pad_seconds)
    start = max(0, loud[0] * n - pad)
    end = min(len(samples), (loud[-1] + 1) * n + pad)
    return samples[start:end]


def _convolve_same(x, kernel):
    """np.convolve(mode='same') for a centered kernel, by FFT when the
    direct way would crawl (long clip, hundreds of kernel taps)."""
    if len(x) * len(kernel) <= 4_000_000:
        return np.convolve(x, kernel, mode="same")
    size = 1 << int(np.ceil(np.log2(len(x) + len(kernel))))
    full = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(kernel, size), size)
    start = (len(kernel) - 1) // 2
    return full[start:start + len(x)]


def light_compress(samples, rate, threshold=0.45, ratio=2.0):
    """Very light, slow compression: only the loudest peaks come down a
    little, so level matching does not have to choose between quiet words
    and one loud moment. Envelope-based, so it does not distort."""
    x = np.asarray(samples, dtype=np.float32)
    if len(x) == 0:
        return x
    # ~10 ms smoothing window for the envelope
    win = max(1, int(rate * 0.01))
    kernel = np.ones(win, dtype=np.float32) / win
    env = _convolve_same(np.abs(x), kernel)
    gain = np.ones_like(x)
    over = env > threshold
    if np.any(over):
        target = threshold + (env[over] - threshold) / ratio
        gain[over] = target / np.maximum(env[over], 1e-9)
    gain = _convolve_same(gain, kernel)  # smooth gain changes
    return (x * np.clip(gain, 0.2, 1.0)).astype(np.float32)


def gentle_eq(samples, rate):
    """A small presence lift only: add back a fraction of the high part.
    Corrective, not a 'radio voice' effect."""
    x = np.asarray(samples, dtype=np.float32)
    if len(x) == 0:
        return x
    return (x + 0.18 * high_pass(x, rate, cutoff=3500.0)).astype(np.float32)


def match_level(samples, target_rms=TARGET_RMS):
    x = np.asarray(samples, dtype=np.float32)
    if len(x) == 0:
        return x
    rms = float(np.sqrt(np.mean(x ** 2)))
    peak = float(np.max(np.abs(x)))
    if rms <= 0 or peak <= 0:
        return x
    gain = min(target_rms / rms, PEAK_CEILING / peak)
    return (x * gain).astype(np.float32)


def clean(samples, rate):
    x = trim_silence(samples, rate)
    x = high_pass(x, rate)
    x = light_compress(x, rate)
    x = gentle_eq(x, rate)
    return match_level(x)
