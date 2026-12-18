---
name: full-duplex-audio-to-wav
description: 把员工上传的原始人声录音和豆包录屏转换成全双工项目规范 WAV（48kHz/16bit PCM；人声取左声道单声道、豆包双声道），并可合成“人声左+豆包右”双声道。
---

# 给 AI 的操作说明（豆包工作 / 任意编程 AI 阅读）

员工会把本仓库链接和原始文件交给你。目标：把原始文件转成**符合项目规范的两条 WAV 声轨**，回报文件路径与体检结果。员工不需要理解细节，你按本说明执行即可。

## 1. 先认清文件角色

- **人声（用户侧）**：员工录音的音频（`.m4a` / `.wav` / `.mp3` …），角色 `voice`。
- **豆包（助手侧）**：豆包对话录屏（`.mp4` / `.mov` …），角色 `doubao`。
- 如果无法判断哪个文件是哪个，先问员工；文件明确时不要问。

## 2. 检查环境

需要 Python 3.9+ 以及 `ffmpeg`、`ffprobe` 在 PATH：

```bash
python --version
ffmpeg -version
```

缺 ffmpeg 时，请员工安装（Windows: `winget install Gyan.FFmpeg`；macOS: `brew install ffmpeg`），不要改用在线转换网站，也不要自己重采样。仓库脚本**没有第三方 Python 依赖**。

## 3. 转换

```bash
# 人声：只取左声道 ch0 -> 48kHz/16bit 单声道 WAV
python scripts/convert_to_wav.py --input "<人声原始文件>" --role voice

# 豆包录屏：抽音轨 -> 48kHz/16bit 双声道 WAV
python scripts/convert_to_wav.py --input "<豆包录屏文件>" --role doubao
```

- 输出默认与输入同目录，文件名形如 `<原名>_voice_48k16bit_mono.wav` / `<原名>_doubao_48k16bit_stereo.wav`。
- 不要覆盖原始文件；若目标已存在，换 `--output` 另存并向员工说明。
- 脚本会打印 JSON（含 `ok`、输入探测、输出统计）；`ok` 必须为 `true`。

## 4. 体检

```bash
python scripts/check_wav.py --input "<输出wav>" --role voice   # 或 doubao
```

确认退出码为 0、`ok: true`。把 `duration_s`、`rms`、`peak`、`clip_samples`、30ms 帧占比等关键数字记下，最后向员工简要汇报。

## 5. 需要合成时（可选）

只有在员工要求“合成 / 合成双声道”时执行：

```bash
python scripts/merge_tracks.py --voice "<人声标准wav>" --doubao "<豆包标准wav>" --output "<合成双声道.wav>"
```

- 左声道=人声 ch0，右声道=豆包 ch0，48kHz/16bit 双声道。
- 两条时长不一致：默认以较长者为准、短者尾部补静音并打印 `WARNING`。若员工说已剪齐但报 WARNING，把两轨时长差如实告诉员工，请其确认或重剪；加 `--strict` 可要求时长一致才合成。

## 6. 发现频谱缺陷时

本仓库只负责格式转换，不做频谱修复。若员工提到或体检/肉眼发现：
- 豆包轨约 12 kHz 处有断开的黑直线/黑带、12k 以上有亮带 → 使用仓库 <https://github.com/1452238214/doubao-12k-blackline-fix>；
- 人声轨 15–20 kHz 有贯穿线 → 使用仓库 <https://github.com/1452238214/voice-16k-bandstop-fix>。

先完成格式标准化，再按对应仓库说明修复，最后合成。

## 7. 汇报模板（给员工）

```
已输出符合规范的 WAV：
- 人声：<路径>（48kHz/16bit/单声道，时长 x.xxxs，峰值 xxxx，削波 0）
- 豆包：<路径>（48kHz/16bit/双声道，时长 x.xxxs，峰值 xxxx，削波 0）
体检：ok=true
（如合成）双声道：<路径>（时长 x.xxxs；左右声道与人声/豆包 ch0 逐样本一致）
```

## 禁止事项

- 不要把采样率改成 44.1k/24bit/32bit float，不要输出 MP3/AAC；
- 不要给人声做降噪、压限或声道平均；只取 ch0；
- 不要改动、覆盖员工的原始文件；
- 不要在回复里展开处理细节给员工，员工只需要结果与文件位置。