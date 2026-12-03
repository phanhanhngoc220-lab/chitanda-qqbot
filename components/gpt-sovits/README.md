# GPT-SoVITS 本地推理补丁

补丁基于 [GPT-SoVITS](https://github.com/RVC-Boss/GPT-SoVITS) 的提交 `d7c2210da8c013e81a94bfc7b811a477c99fd506`。上游 MIT 许可证和版权声明见 [LICENSE](LICENSE)。

## 补丁内容

- `aux_only_timbre` 默认为 `false`。开启并提供有效辅助参考时，GPT 语义引导仍使用主参考，SoVITS 的音色条件使用辅助参考。
- v3/v4 声码器链路支持独立的 `timbre_ref_audio_path`、`timbre_prompt_text` 和 `timbre_prompt_lang`。切换声学权重时清空参考缓存，辅助参考的频谱处理保持主参考的原始音频缓存。
- 普通话分词在缺少 `jieba_fast` 时回退到 `jieba`。离线环境可设 `GPT_SOVITS_USE_G2PW=0`，回退到 `pypinyin`。
- 本地声纹预处理适配 PyTorch 2.7 的权重载入行为。训练脚本可通过 `S2_NUM_WORKERS` 限制数据加载进程数。其中声纹预处理使用 `weights_only=False` 兼容旧检查点。只对来源可信且已校验摘要的权重执行这一步。

## 应用补丁

从本组件目录运行。也可以用已存在的同版本干净上游检出代替 `upstream`。

```powershell
$patch = (Resolve-Path .\local-changes.patch).Path
git clone --filter=blob:none https://github.com/RVC-Boss/GPT-SoVITS.git upstream
git -C upstream checkout --detach d7c2210da8c013e81a94bfc7b811a477c99fd506
git -C upstream apply --check $patch
if ($LASTEXITCODE -ne 0) { throw '补丁检查失败' }
git -C upstream apply $patch
```

## 本地推理

部署所用版本为 Python 3.10、PyTorch 和 torchaudio `2.7.0+cu126`、NumPy `1.26.4`。按上游说明安装运行环境并配置自备权重。在上游目录中使用 `api_v2.py` 的 `-c` 选择推理 YAML，`-a localhost` 将服务限制在本机。用 `POST /tts` 验证接口，提交有授权的参考音频路径及其转写。纯中文、纯日文请求可分别使用语言参数 `all_zh`、`all_ja`。

导出时已在干净上游快照验证补丁可正向应用、可反向检查，且补丁后的八个文件与本地源码一致。
