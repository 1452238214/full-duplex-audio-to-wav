# 全双工录音 · 原始文件转项目规范 WAV（full-duplex-audio-to-wav）

把员工直接上传的**原始录音**（m4a / wav / mp3…）和**豆包录屏**（mp4 / mov…）转换成项目要求的标准 WAV 声轨，供之后对时间线、合成、送检。

## 这个仓库解决什么问题

- 原始人声录音是 m4a / 采样率不对 / 位深不对 / 双声道双麦 → 按项目规范输出 **48 kHz / 16 bit PCM、左声道 ch0、单声道 WAV**；
- 豆包录屏 mp4 的音轨是 44.1 kHz AAC 等 → 抽出音轨并统一输出 **48 kHz / 16 bit PCM、双声道 WAV**；
- 需要时把两条已标准化的声轨合成为项目交付用的双声道文件：**左声道=人声、右声道=豆包**；
- 输出后自动体检格式与电平，给出机器可读的 JSON 报告。

## 输入 → 输出

| 角色 | 典型输入 | 输出 | 规范 |
|---|---|---|---|
| `voice` 用户侧人声 | 手机 / 录音笔 / 微信 m4a、wav、mp3… | `<名字>_voice_48k16bit_mono.wav` | 48 kHz / 16 bit PCM，**只取左声道 ch0，单声道** |
| `doubao` 豆包助手侧 | 豆包对话录屏 mp4 / mov… | `<名字>_doubao_48k16bit_stereo.wav` | 48 kHz / 16 bit PCM，双声道 |
| 合成（可选） | 上面两条 WAV | `合成双声道_人声左_豆包右.wav` | 48 kHz / 16 bit PCM 双声道；左=人声 ch0，右=豆包 ch0 |

> 转换只统一“容器/编码格式”和采样率、位深、声道规则，不做降噪、不改变音色、不裁剪时长。

## 环境要求

- Python 3.9+（**只用标准库**，不需要 pip 安装任何包）
- `ffmpeg` 与 `ffprobe` 在 PATH 中
  - Windows：`winget install Gyan.FFmpeg`（装完重开终端）
  - macOS：`brew install ffmpeg`
  - Ubuntu/Debian：`sudo apt install ffmpeg`

## 快速开始

```bash
# 1) 人声原始录音 -> 标准单声道 WAV（只取左声道）
python scripts/convert_to_wav.py --input "人声原始.m4a" --role voice

# 2) 豆包录屏 -> 标准双声道 WAV
python scripts/convert_to_wav.py --input "豆包录屏.mp4" --role doubao

# 3) 不确定角色时可写 auto：视频扩展名按 doubao，音频扩展名按 voice
python scripts/convert_to_wav.py --input "xxx.m4a" --role auto

# 4) 体检（格式 + 电平 + 30ms 帧占比）
python scripts/check_wav.py --input "人声原始_voice_48k16bit_mono.wav" --role voice
python scripts/check_wav.py --input "豆包录屏_doubao_48k16bit_stereo.wav" --role doubao

# 5) 两条声轨合成双声道（左=人声、右=豆包）
python scripts/merge_tracks.py --voice "人声原始_voice_48k16bit_mono.wav" --doubao "豆包录屏_doubao_48k16bit_stereo.wav" --output "合成双声道.wav"
```

输出默认写到输入文件同目录，也可以用 `--outdir 目录` 或 `--output 指定文件.wav`。

### 参数速查

`scripts/convert_to_wav.py`

| 参数 | 说明 |
|---|---|
| `--input` | 原始文件路径（必填） |
| `--role voice|doubao|auto` | 角色；`auto` 时视频→doubao，音频→voice |
| `--output` / `--outdir` | 指定输出文件 / 输出目录（二选一，可省略） |

`scripts/check_wav.py --input <wav> --role voice|doubao|any`：打印 JSON 体检结果，格式不符时退出码 4。

`scripts/merge_tracks.py --voice <wav> --doubao <wav> --output <wav> [--strict]`：两条时长不一致时默认以长的为准、短的尾部补静音（会打印 WARNING）；加 `--strict` 直接报错，等人工剪齐再合成。

## 验收口径 / 自检指标

- 格式：`sample_rate == 48000`、`bits == 16`、`codec == pcm_s16le`、`voice` 为 1 声道、`doubao` 为 2 声道；
- 帧数不变（转换前后时长一致）；`clip_samples == 0`；
- 合成后：左右声道与各自输入 ch0 逐样本一致、互不串音。

## 仓库结构

```
README.md
SKILL.md          # 给 AI（豆包工作）看的操作说明；员工不用读
scripts/
  convert_to_wav.py   # 原始录音/录屏 -> 标准 WAV
  check_wav.py        # 标准 WAV 快速体检
  merge_tracks.py     # 人声(左) + 豆包(右) 合成双声道
requirements.txt      # 无第三方依赖
LICENSE
```

## 常见问题

- **找不到 ffmpeg**：按上面装好并重开终端；`ffprobe` 也必须在 PATH。
- **人声为什么只取左声道？** 项目规则要求左声道为用户侧；双麦手机录音的两个声道并不完全相同，统一取 ch0 避免前后不一致。
- **录屏里有 11–12 kHz 黑线、或人声 15–20 kHz 有贯穿线？** 这不是格式问题，请用对应的专项修复仓库处理后再合成：
  - 豆包端 12k 黑直线：<https://github.com/1452238214/doubao-12k-blackline-fix>
  - 人声端 15–20k 贯穿线：<https://github.com/1452238214/voice-16k-bandstop-fix>
- **能处理视频里的其他声音/系统提示音吗？** 不能，本脚本只做格式标准化，不做内容层面的清理。

## License

MIT
