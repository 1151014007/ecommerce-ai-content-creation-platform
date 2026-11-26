# 真实联调记录 · 2026-11-26

使用现有阿里 Token Plan Key 和专属原生/兼容地址，全程未切换供应商。测试输入为作者自制概念随行杯图，展示工程能力，不声称真实商家业务成绩。每类只有一次生成提交，共 7 次；视频状态 GET 查询不重新提交生成。

| 能力 | 模型 | 验证 | 实际结果 |
|---|---|---|---|
| 商品卖点文案 | qwen3.7-plus | cloud_verified | 结构化文本块，继续编辑并保存 |
| 商品识图 | qwen3.7-plus | cloud_verified | 资料建议，全部待作者核实 |
| 场景背景 | wan2.7-image | cloud_verified | 实际 1024 × 1024 图片，与原主体/文字分层合成 |
| 局部背景精修 | qwen-image-3.0-pro | cloud_verified | 实际图片、区域保护与后续图层重绘 |
| 配音 | qwen-audio-3.0-tts-plus / longanlingxin | cloud_verified | 3.99675 秒 PCM WAV，原响应恢复，无重复生成 |
| 语音转写 | qwen-audio-3.0-asr-flash | cloud_verified | 使用上述配音，实际字幕与时间边界 |
| 图生镜头 | wan3.0-video | cloud_verified | 3 秒/480P 档请求，实际 640 × 640、3.018005 秒 H.264、有音轨 |

原生文件的 SHA256、大小、实际尺寸/时长见 [脱敏证据](evidence/2026-11-26-cloud-summary.json)。完整响应和临时授权 URL 只留在本机任务检查点，未公开。TOS 仅用 `content-creator/development/`，临时输入在成功后清理。

配音服务返回了 HTTP OSS URL。下载器仅将可信 OSS 源升级成 HTTPS，继续检查域名、DNS、公网地址、重定向和文件大小；恢复使用原已返回检查点，没有再请求模型。失败项的预留不伪装成退款。

套餐没有在响应中提供可核对的实际 Credits 扣减。每项 100 Credits 是人工行政预留，共 700，仍标为 held/unmeasured，**不等于实际花费，也不是实际扣减上限**，待控制台核对。真实 `.env` 仍关闭云生成和云批量，额度上限仍为零；验证脚本仅在本次进程中临时开启有界调用。

局部改写、英文翻译、其他五类文案、其他音色/比例/分辨率的组合分支经过离线契约或本地渲染验证，未逐项消费云额度验证。3 项批次是实际本地渲染验证，云批量未开启。数字人、虚拟试穿、自动发布、效果归因和桌面总调度属于后续扩展，没有空入口。

协议来源：[图片](https://help.aliyun.com/zh/model-studio/token-plan-image-generation)、[视频](https://help.aliyun.com/zh/model-studio/token-plan-video-generation)、[配音](https://help.aliyun.com/zh/model-studio/token-plan-speech-synthesis)、[识别](https://help.aliyun.com/zh/model-studio/token-plan-speech-recognition)。
