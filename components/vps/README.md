# 语音桥接与 AstrBot 适配

独立语音桥接服务以本地 GPT-SoVITS API 为主，可选用 Edge TTS 兜底。回复统一编码为 48 kHz、48 kbps 单声道 Ogg Opus。HTTP 服务默认监听回环地址。

## 运行语音桥接

需要 Python 3.11 或更高版本，以及 PATH 中支持 `libopus` 的 FFmpeg。

```sh
python -m pip install -r requirements.txt
export TTS_BACKEND_URL=http://127.0.0.1:9880
export TTS_PROFILE_FILE=/path/to/private-profiles.json
python tts_bridge.py
```

使用自己的音频和模型填写私有配置文件。下面仅展示字段结构。相对路径由 GPT-SoVITS 服务端解释。如果该服务已载入模型，可省略 `weights_path`。

```json
{
  "zh": {
    "request": {
      "ref_audio_path": "reference.wav",
      "prompt_text": "",
      "prompt_lang": "all_zh"
    }
  }
}
```

- `TTS_BACKEND_URL` 与 `TTS_PROFILE_FILE` 一起设置。配置文件可以包含 `zh` 和 `ja` 两组参数，桥接按文本选用。部署时将配置文件放在 Git 工作区之外。
- `TTS_ENABLE_EDGE_FALLBACK=1` 启用 Edge TTS。启用后，当本地合成不可用或请求选择兜底时，待合成的文本会发送给 Edge TTS。可用 `TTS_EDGE_VOICE_ZH` 和 `TTS_EDGE_VOICE_JA` 分别指定中文和日文音色。
- `TTS_BRIDGE_HOST` 和 `TTS_BRIDGE_PORT` 可以覆盖默认的 `127.0.0.1:8087`。

```sh
curl -fsS http://127.0.0.1:8087/health
curl -fsS http://127.0.0.1:8087/v1/audio/speech \
  -H 'Content-Type: application/json' \
  --data '{"input":"你好，语音桥接测试。"}' --output reply.ogg
```

语音接口读取 `input`，固定响应 `audio/ogg`。客户端调用超时需覆盖实际启用的合成和转码路径。本地合成、Edge TTS 与 FFmpeg 的单阶段上限分别为 33、20、10 秒。

## 应用 AstrBot 补丁

补丁基于 AstrBot v4.3.5 的 `7d776e0ce290b9340621fe5e4ba9348566801152`。它覆盖远端 OneBot 语音段拉取、Telegram 语音转码、SILK 识别、发送前文字降级和 SDK 重试设置。应用前先在对应上游版本目录验证。

```sh
git apply --check --whitespace=nowarn /path/to/astrbot-v4.3.5.patch
git apply --whitespace=nowarn /path/to/astrbot-v4.3.5.patch
```

补丁保留了上游对应文件的 CRLF 行尾。`--whitespace=nowarn` 避免将其误报成尾随空格。

## 来源与核验

- `tts_bridge.py` 由项目自用语音桥接代码整理而成，连接与语音参数由运行时配置注入。在本地用模拟 GPT-SoVITS 和 Edge TTS 验证了健康接口、参数检查、本地主路径和兜底，再用 FFmpeg/FFprobe 验证了实际 Opus 编码。发布包的测试使用合成测试音和模拟服务。
- AstrBot 补丁来自实际部署工作树与上述基线的差异。已用七个原始基线文件验证 `git apply --check`、应用和 Python 编译。这轮发布核验覆盖代码和补丁应用。上游许可随补丁保存。 [AstrBot 上游基线](https://github.com/AstrBotDevs/AstrBot/tree/7d776e0ce290b9340621fe5e4ba9348566801152) · [上游许可证](https://github.com/AstrBotDevs/AstrBot/blob/7d776e0ce290b9340621fe5e4ba9348566801152/LICENSE)
