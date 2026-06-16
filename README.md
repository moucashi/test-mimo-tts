# MiMo TTS CLI Demo

这是一个对接 Xiaomi MiMo-V2.5-TTS 的命令行 demo，基于 OpenAI 兼容接口调用 `chat.completions` 生成音频文件。

参考文档：[Speech Synthesis (MiMo-V2.5-TTS Series)](https://mimo.mi.com/docs/zh-CN/quick-start/usage-guide/audio/speech-synthesis-v2.5)

## 准备

安装依赖：

```powershell
uv sync
```

设置密钥：

```powershell
$env:MIMO_API_KEY="sk-你的密钥"
```

如果使用 Token Plan，可以改写接口地址：

```powershell
$env:MIMO_BASE_URL="https://token-plan-cn.xiaomimimo.com/v1"
```

## 使用

使用内置音色生成 WAV：

```powershell
uv run mimo-tts-demo --text "你好，我是 MiMo TTS 命令行演示。"
```

未指定 `--output` 时，会自动生成类似 `mimo-tts-20260616-103015-a1b2c3d4.wav` 的文件名。

指定音色和风格：

```powershell
uv run mimo-tts-demo `
  --text "老板，好消息！这次结果出来了，我们真的做到了。" `
  --style "明亮、轻快、带一点难掩的兴奋，语速稍快。" `
  --voice Chloe `
  --output good-news.wav
```

流式输出会按文档要求请求 `pcm16`，并保存为 24kHz、单声道、PCM16 WAV：

```powershell
uv run mimo-tts-demo --text "这是一段流式语音合成测试。" --stream --output stream.wav
```

使用音色设计：

```powershell
uv run mimo-tts-demo `
  --voice-description "年轻男性，声音干净明亮，语气亲切自然，像在做播客开场。" `
  --text "欢迎收听今天的技术播客，我们来聊聊语音合成。" `
  --output design.wav
```

使用音色克隆：

```powershell
uv run mimo-tts-demo `
  --voice-sample .\voice.mp3 `
  --text "这段文本会使用参考音频的音色来合成。" `
  --output clone.wav
```

也可以不安装脚本入口，直接从源码运行：

```powershell
uv run python -m mimo_tts_cli --text "直接运行模块也可以。" --output output.wav
```

## 重要参数

- `--text`：要合成的文本。CLI 会把它放到 `assistant` 消息中，这是 MiMo TTS 文档要求的调用方式。
- `--style`：语气、情绪、语速等自然语言控制说明。CLI 会把它放到 `user` 消息中，不会被直接朗读。
- `--voice`：内置音色 ID，默认 `mimo_default`。示例文档中也使用了 `Chloe`。
- `--voice-description`：音色设计描述；传入后默认使用 `mimo-v2.5-tts-voicedesign`。
- `--voice-sample`：用于音色克隆的 `.mp3` 或 `.wav` 参考音频；传入后默认使用 `mimo-v2.5-tts-voiceclone`。
- `--stream`：启用流式输出；请求格式会切换为 `pcm16`，本地封装成 WAV 文件。
- `--output`：输出音频路径；省略时自动生成文件名。非流式扩展名跟随 `--format`，流式固定为 `.wav`。
- `--base-url`：覆盖接口地址，默认读取 `MIMO_BASE_URL`，再回退到 `https://api.xiaomimimo.com/v1`。

查看完整参数：

```powershell
uv run mimo-tts-demo --help
```
