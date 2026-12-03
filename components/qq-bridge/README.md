# Windows QQ 桥接

本机 QQ 通过 LuckyLilliaBot 把 OneBot v11 消息转发到 AstrBot。电脑关机或休眠时，QQ 桥接也会离线。本文以 LuckyLilliaBot 9.0.11 和 OneBot v11 插件 1.1.0 为例。

## 配置本机实例

1. 安装 QQ、Node.js 和 LuckyLilliaBot。通过 LuckyLilliaBot 的实例配置设置 QQ 客户端路径，在本机完成账号登录。
2. 在 AstrBot 启用 OneBot v11 反向 WebSocket，配置私网访问和鉴权。在本机 OneBot 插件添加反向连接，使地址、路径和鉴权设置与 AstrBot 一致。
3. 确认 QQ 侧能连接 AstrBot，再分别核对文本和语音消息。

默认实例把插件设置保存在安装目录下的 `data/instances/default/plugins.json`。下面两段分别展示已有协议和 OneBot 插件条目中的 `config` 字段。通过实例界面修改并保留现有的插件条目。

QQ 协议插件的配置字段

```json
{
  "mode": "native",
  "nativeQQ": {
    "qqPath": "<本机 QQ.exe 的绝对路径>"
  }
}
```

OneBot v11 插件的配置字段

```json
{
  "connect": [
    {
      "enable": true,
      "type": "ws-reverse",
      "url": "wss://onebot.example.invalid/onebot"
    }
  ]
}
```

把示例 URL 换成 AstrBot 实际可达的私网入口。实例配置、账号和授权信息保存在本机。

## 前台启动

先退出已经在运行的同一桥接实例，然后用 PowerShell 执行。脚本使用实例里已保存的设置，并补建协议插件用于语音输出的临时目录。

```powershell
.\Start-QqBridge.ps1 -BridgeRoot 'C:\Apps\LuckyLilliaBot'
```

Node.js 已在 `PATH` 时可直接执行。也可提供 `-NodePath` 指定 `node.exe`，用 `-QQPath` 检查实例所用的 QQ 路径，或用 `-FfmpegBin` 为本次启动提供包含 `ffmpeg.exe` 的目录。
