#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
项目规范 WAV 快速自检（仅标准库）。

用法:
  python scripts/check_wav.py --input 某条声轨.wav --role voice
  python scripts/check_wav.py --input 某条声轨.wav --role doubao

输出 JSON：格式（采样率/位深/声道）、时长、RMS/峰值/削波、30ms 帧的人声/底噪/静音占比、
人声与底噪的 dB 差、最长静音段。只做体检，不改文件。
"""
import argparse
import array
import json
import math
import sys
import wave


def analyze(path):
    with wave.open(path, "rb") as w:
        ch = w.getnchannels()
        sw = w.getsampwidth()
        sr = w.getframerate()
        n = w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        raise SystemExit("ERROR: 只支持 16bit PCM WAV，当前位深字节数=%d" % sw)
    a = array.array("h")
    a.frombytes(raw)
    if sys.byteorder == "big":
        a.byteswap()
    total = sum(v * v for v in a)
    rms = math.sqrt(total / max(len(a), 1))
    peak = max((abs(v) for v in a), default=0)
    clip = sum(1 for v in a if abs(v) >= 32760)
    zero_pct = 100.0 * sum(1 for v in a if v == 0) / max(len(a), 1)

    fl = max(int(0.03 * sr), 1)
    nf = n // fl
    ch0 = a[0::ch] if ch > 1 else a
    fr = []
    for i in range(nf):
        s = 0
        base = i * fl
        end = min(base + fl, len(ch0))
        for j in range(base, end):
            s += ch0[j] * ch0[j]
        fr.append(math.sqrt(s / max(end - base, 1)))
    voice = [v for v in fr if v >= 300]
    noise = [v for v in fr if 20 <= v < 300]
    silent = [v for v in fr if v < 20]
    res = {
        "sample_rate": sr, "bits": sw * 8, "channels": ch,
        "frames": n, "duration_s": round(n / sr, 3),
        "duration_text": "%d:%05.2f" % (int(n / sr // 60), (n / sr) % 60),
        "rms": round(rms, 1), "rms_dbfs": round(20 * math.log10(rms / 32768), 1) if rms > 0 else None,
        "peak": peak, "clip_samples": clip, "zero_sample_pct": round(zero_pct, 2),
        "frame_stats_pct": {
            "voice_ge_300": round(100.0 * len(voice) / max(nf, 1), 1),
            "noise_20_300": round(100.0 * len(noise) / max(nf, 1), 1),
            "silent_lt_20": round(100.0 * len(silent) / max(nf, 1), 1),
        },
    }
    if voice and noise:
        res["snr_mean_dB"] = round(20 * math.log10((sum(voice) / len(voice)) / (sum(noise) / len(noise))), 1)
        res["snr_rms_dB"] = round(20 * math.log10(
            math.sqrt(sum(v * v for v in voice) / len(voice)) /
            math.sqrt(sum(v * v for v in noise) / len(noise))), 1)
    best_len = 0; best_start = None; cur = 0; cur_start = 0
    for i, v in enumerate(fr):
        if v < 20:
            if cur == 0:
                cur_start = i
            cur += 1
            if cur > best_len:
                best_len = cur; best_start = cur_start
        else:
            cur = 0
    res["longest_silent_s"] = round(best_len * fl / sr, 2)
    res["longest_silent_start_s"] = round(best_start * fl / sr, 2) if best_start is not None else None
    return res


def main():
    ap = argparse.ArgumentParser(description="项目规范 WAV 快速自检")
    ap.add_argument("--input", required=True)
    ap.add_argument("--role", choices=["voice", "doubao", "any"], default="any")
    args = ap.parse_args()
    r = analyze(args.input)
    checks = {}
    checks["sample_rate_48000"] = r["sample_rate"] == 48000
    checks["bits_16"] = r["bits"] == 16
    if args.role == "voice":
        checks["channels_mono"] = r["channels"] == 1
    elif args.role == "doubao":
        checks["channels_stereo"] = r["channels"] == 2
    r["checks"] = checks
    r["ok"] = all(checks.values())
    print(json.dumps(r, ensure_ascii=False, indent=2))
    if not r["ok"]:
        sys.exit(4)


if __name__ == "__main__":
    main()