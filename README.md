# 千反田语音与双通道机器人

用 Windows 上的 GPT-SoVITS 做语音合成，用 Linux VPS 上的 AstrBot 处理对话、转写和消息路由。已有 OneBot v11 端点可接入 QQ，Telegram 通道使用官方 Bot API。Windows 语音服务离线时，VPS 语音桥可改用 Edge TTS。

```mermaid
flowchart LR
    QQ["QQ 会话"] <-->|"OneBot v11"| Astr["AstrBot · VPS"]
    TG["Telegram 会话"] <-->|"官方 Bot API"| Astr
    Astr -->|"对话与语音识别"| AI["OpenAI 兼容服务"]
    Astr -->|"语音合成"| Bridge["TTS 桥 · VPS"]
    Bridge -->|"私网 · WAV"| GPU["GPT-SoVITS · Windows"]
    Bridge -.->|"本地 GPU 不可用"| Edge["Edge TTS"]
```

## 从哪里开始

| 路径 | 内容 |
| --- | --- |
| [部署与运维手册](docs/部署与运维.md) | 组件版本、私网拓扑、健康检查、语音降级和排障 |
| [语音配置与实测记录](docs/语音配置.md) | 中文与日文参数、参考音频分工、训练记录与已知问题 |
| [GPT-SoVITS 补丁](components/gpt-sovits/) | 固定上游提交、补丁和应用校验 |
| [OneBot 桥接说明](components/qq-bridge/) | 本机桥接的安装前提和启动示例 |
| [VPS 组件](components/vps/) | TTS 桥示例、AstrBot 调整和依赖说明 |

在自己的设备上按目录说明准备上游程序、模型权重和有权使用的参考录音。为机器人使用独立的授权凭证，并在本机或 VPS 的受保护配置中维护实际地址和连接参数。各组件的上游版本与许可见对应目录。

整理记录基于 2026-12-03 的部署。文中的性能数据对应原平台及样本，部署验收以本机测量为准。
