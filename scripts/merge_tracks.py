#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把两条已符合项目规范的单轨合成为一条双声道 WAV：
  左声道 = 人声（用户侧，取该 WAV 的 ch0）
  右声道 = 豆包（助手侧，取该 WAV 的 ch0）
输出 48 kHz / 16 bit PCM 双声道 WAV。

用法:
  python scripts/merge_tracks.py --voice 人声.wav --doubao 豆包.wav --output 合成.wav

说明:
  - 两个输入必须都是 48 kHz / 16 bit WAV；声道数可以是 1 或 2。
  - 若两条时长不同，默认以较长者为准、较短者尾部补静音对齐（会打印 WARNING）。
    加 --strict 则时长不一致直接报错退出，等待人工剪辑对齐后再合成。
  - 依赖 ffmpeg / ffprobe + Python 标准库。
"""
import argparse
import array
import json
import math
import os
import shutil
import subprocess
import sys
import wave


def die(msg, code=2):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def wav_header(p):
    if not os.path.isfile(p):
        die("文件不存在: " + p)
    with wave.open(p, "rb") as w:
        return {"sr": w.getframerate(), "ch": w.getnchannels(), "sw": w.getsampwidth(), "n": w.getnframes()}


def read_mono(p):
    with wave.open(p, "rb") as w:
        ch = w.getnchannels(); n = w.getnframes(); sr = w.getframerate(); sw = w.getsampwidth()
        raw = w.readframes(n)
    if sw != 2:
        die("要求 16bit WAV: " + p)
    a = array.array("h"); a.frombytes(raw)
    if sys.byteorder == "big":
        a.byteswap()
    if ch > 1:
        a = a[0::ch]
    return sr, n, a


def stats_mono(a):
    n = len(a)
    total = sum(v * v for v in a)
    return round(math.sqrt(total / max(n, 1)), 1), max((abs(v) for v in a), default=0), sum(1 for v in a if abs(v) >= 32760)


def main():
    ap = argparse.ArgumentParser(description="人声(左) + 豆包(右) 合成双声道 48k/16bit WAV")
    ap.add_argument("--voice", required=True, help="人声轨 WAV（取 ch0 放左声道）")
    ap.add_argument("--doubao", required=True, help="豆包轨 WAV（取 ch0 放右声道）")
    ap.add_argument("--output", required=True, help="输出双声道 WAV 路径")
    ap.add_argument("--strict", action="store_true", help="两条时长不一致时直接报错，不自动补静音")
    args = ap.parse_args()
    if shutil.which("ffmpeg") is None:
        die("找不到 ffmpeg，请先安装并加入 PATH", 3)

    vp, dp, op = os.path.abspath(args.voice), os.path.abspath(args.doubao), os.path.abspath(args.output)
    hv, hd = wav_header(vp), wav_header(dp)
    for tag, h in (("voice", hv), ("doubao", hd)):
        if h["sr"] != 48000 or h["sw"] != 2:
            die(f"{tag} 不是 48kHz/16bit WAV，请先用 convert_to_wav.py 标准化: {h}")
    if hv["n"] != hd["n"]:
        msg = "两条时长不一致: voice %.3fs (%d 帧), doubao %.3fs (%d 帧), 差 %.3fs" % (
            hv["n"] / 48000, hv["n"], hd["n"] / 48000, hd["n"], abs(hv["n"] - hd["n"]) / 48000)
        if args.strict:
            die(msg + "（--strict 模式，未合成）", 5)
        print("WARNING: " + msg + " -> 以较长者为准，较短者尾部补静音", file=sys.stderr)
    total_s = max(hv["n"], hd["n"]) / 48000.0
    os.makedirs(os.path.dirname(op), exist_ok=True)
    fc = ("[0:a]pan=mono|c0=c0,apad=whole_dur={t}[a];"
          "[1:a]pan=mono|c0=c0,apad=whole_dur={t}[b];[a][b]amerge=inputs=2[out]").format(t=total_s)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", vp, "-i", dp,
           "-filter_complex", fc, "-map", "[out]", "-ac", "2", "-ar", "48000",
           "-acodec", "pcm_s16le", "-t", str(total_s), op]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        die("ffmpeg 合成失败: " + (r.stderr or "").strip())

    sr, n, L = read_mono(op)  # 合成后的 ch0
    with wave.open(op, "rb") as w:
        ch = w.getnchannels(); sw = w.getsampwidth(); n2 = w.getnframes()
        raw = w.readframes(n2)
    a = array.array("h"); a.frombytes(raw)
    if sys.byteorder == "big":
        a.byteswap()
    R = a[1::ch]
    lr, lp, lc = stats_mono(L)
    rr, rp, rc = stats_mono(R)
    sv = read_mono(vp)[2]; sd = read_mono(dp)[2]
    L2 = list(L); R2 = list(R)
    same_l = (L2[:len(sv)] == list(sv))
    same_r = (R2[:len(sd)] == list(sd))
    rep = {
        "ok": ch == 2 and sw == 2 and sr == 48000,
        "output": op, "sample_rate": sr, "channels": ch, "bits": sw * 8, "frames": n2,
        "duration_s": round(n2 / sr, 3),
        "left_voice": {"rms": lr, "peak": lp, "clip": lc, "identical_to_input_ch0": bool(same_l)},
        "right_doubao": {"rms": rr, "peak": rp, "clip": rc, "identical_to_input_ch0": bool(same_r)},
    }
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if not rep["ok"]:
        sys.exit(4)


if __name__ == "__main__":
    main()