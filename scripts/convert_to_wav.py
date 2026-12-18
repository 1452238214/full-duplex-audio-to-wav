#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把原始录音 / 录屏文件转换为项目规范 WAV（48 kHz / 16 bit / Signed PCM）。

用法:
  python scripts/convert_to_wav.py --input 原始文件.m4a --role voice
  python scripts/convert_to_wav.py --input 录屏.mp4 --role doubao
  python scripts/convert_to_wav.py --input 原始文件 --role auto

role 说明:
  voice  : 用户侧人声。只取左声道 ch0，输出 48 kHz / 16 bit 单声道 WAV。
  doubao : 豆包（助手）侧，通常来自录屏文件。输出 48 kHz / 16 bit 双声道 WAV。
  auto   : 视频扩展名 -> doubao；音频扩展名 -> voice。

依赖: Python 3.9+（仅标准库） + ffmpeg / ffprobe（需在 PATH 中）。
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

TARGET_SR = 48000
TARGET_BITS = 16
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".flv", ".m4v", ".ts", ".3gp"}
AUDIO_EXTS = {".m4a", ".wav", ".mp3", ".aac", ".flac", ".ogg", ".opus", ".amr", ".wma", ".aiff", ".aif", ".caf"}


def die(msg, code=2):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def require_tools():
    for t in ("ffmpeg", "ffprobe"):
        if shutil.which(t) is None:
            die(f"找不到 {t}。请先安装 ffmpeg（需包含 ffprobe）并确保它在 PATH 中："
                f"Windows 可用 winget install Gyan.FFmpeg；macOS 可用 brew install ffmpeg。", 3)


def probe(path):
    cmd = ["ffprobe", "-v", "error", "-show_entries",
           "format=duration,size,bit_rate:stream=index,codec_type,codec_name,sample_rate,channels,channel_layout,bits_per_sample",
           "-of", "json", path]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        die("ffprobe 读取失败: " + (r.stderr or "").strip())
    j = json.loads(r.stdout)
    streams = [s for s in j.get("streams", []) if s.get("codec_type") == "audio"]
    if not streams:
        die("输入文件里没有音频流: " + path)
    fmt = j.get("format", {})
    a = streams[0]
    return {
        "duration_s": float(fmt.get("duration", 0) or 0),
        "size_bytes": int(fmt.get("size", 0) or 0),
        "bit_rate": int(fmt.get("bit_rate", 0) or 0),
        "audio_streams": len(streams),
        "codec": a.get("codec_name"),
        "sample_rate": int(a.get("sample_rate", 0) or 0),
        "channels": int(a.get("channels", 0) or 0),
        "channel_layout": a.get("channel_layout"),
        "bits_per_sample": int(a.get("bits_per_sample", 0) or 0),
    }


def wav_stats(path):
    """用标准库读取 wav 并返回格式与电平统计。"""
    with wave.open(path, "rb") as w:
        ch = w.getnchannels()
        sw = w.getsampwidth()
        sr = w.getframerate()
        n = w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        die(f"输出不是 16bit PCM: {path}")
    a = array.array("h")
    a.frombytes(raw)
    if sys.byteorder == "big":
        a.byteswap()
    total = sum(v * v for v in a)
    rms = math.sqrt(total / max(len(a), 1))
    peak = max((abs(v) for v in a), default=0)
    clip = sum(1 for v in a if abs(v) >= 32760)
    zeros = sum(1 for v in a if v == 0)
    return {
        "sample_rate": sr, "channels": ch, "bits": sw * 8,
        "frames": n, "duration_s": round(n / sr, 6),
        "rms": round(rms, 1), "peak": peak, "clip_samples": clip,
        "zero_sample_pct": round(100.0 * zeros / max(len(a), 1), 2),
    }


def convert(inp, role, out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    common = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", inp,
              "-vn", "-map", "0:a:0"]
    if role == "voice":
        # 只取左声道并输出单声道，再重采样到 48 kHz / 16 bit
        af = "pan=mono|c0=c0"
        cmd = common + ["-af", af, "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", out_path]
    else:
        # 豆包录屏音轨：保留双声道，统一 48 kHz / 16 bit
        cmd = common + ["-ar", str(TARGET_SR), "-ac", "2", "-c:a", "pcm_s16le", out_path]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        die("ffmpeg 转换失败: " + (r.stderr or "").strip())


def main():
    ap = argparse.ArgumentParser(description="原始录音/录屏 -> 项目规范 WAV (48kHz/16bit PCM)")
    ap.add_argument("--input", required=True, help="原始文件路径（m4a/mp4/wav/mp3...）")
    ap.add_argument("--role", choices=["voice", "doubao", "auto"], default="auto",
                    help="voice=用户人声(取左声道, mono)；doubao=豆包录屏(双声道)；auto=按扩展名判断")
    ap.add_argument("--output", default="", help="输出 wav 路径（默认与输入同目录）")
    ap.add_argument("--outdir", default="", help="输出目录（与 --output 二选一；默认与输入同目录）")
    args = ap.parse_args()

    inp = os.path.abspath(args.input)
    if not os.path.isfile(inp):
        die("输入文件不存在: " + inp)
    require_tools()

    role = args.role
    ext = os.path.splitext(inp)[1].lower()
    if role == "auto":
        if ext in VIDEO_EXTS:
            role = "doubao"
        elif ext in AUDIO_EXTS:
            role = "voice"
        else:
            die("无法按扩展名判断文件类型，请用 --role voice 或 --role doubao 明确指定")

    stem = os.path.splitext(os.path.basename(inp))[0]
    if args.output:
        out_path = os.path.abspath(args.output)
    else:
        outdir = os.path.abspath(args.outdir) if args.outdir else os.path.dirname(inp)
        suffix = "voice_48k16bit_mono" if role == "voice" else "doubao_48k16bit_stereo"
        out_path = os.path.join(outdir, f"{stem}_{suffix}.wav")

    src = probe(inp)
    convert(inp, role, out_path)
    out = wav_stats(out_path)
    ok = (out["sample_rate"] == TARGET_SR and out["bits"] == TARGET_BITS and
          out["channels"] == (1 if role == "voice" else 2))
    report = {
        "ok": ok, "role": role, "rule": "用户侧只取左声道 mono" if role == "voice" else "豆包侧 stereo",
        "input": inp, "input_probe": src, "output": out_path, "output_stats": out,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not ok:
        die("输出格式复核不通过，请检查上面的报告", 4)


if __name__ == "__main__":
    main()