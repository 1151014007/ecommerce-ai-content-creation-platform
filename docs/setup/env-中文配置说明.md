# 本地 .env 与 API 配置说明

日期：2026-11-26；以用户最新选择为准：直接沿用素材中心昨天已测的阿里 Key 与专属地址，不要求额外普通 Key。应用已实施并完成七类最小真实业务调用；详细边界见 [联调记录](../integration-status.md)。

## 1. 现在需要补什么

**当前无需补新的 API Key。** 原阿里 Key/兼容地址、原生地址、文本及 ASR 配置已经复用；TOS 仍用火山，只有 Embedding 用硅基。

实际配置在根目录 [.env](../../.env)，公开模板是 [.env.example](../../.env.example)。后续只编辑真实 .env，不在对话、前端变量、日志、README 或截图中展示密钥。素材中心原配置没有改动。

## 2. 当前采用的阿里路由

- MODEL_PROVIDER=aliyun
- ALIYUN_API_PROFILE=token_plan
- DASHSCOPE_API_KEY：已复制原值，不需要重新填写。
- DASHSCOPE_BASE_URL：原专属兼容地址，供文本/视觉协议使用。
- DASHSCOPE_NATIVE_BASE_URL：同一专属服务的根地址，供图像/音视频原生协议使用。

运行时按明确 profile 选择协议，不自动改用普通按量地址，不借用硅基生成接口。旧版本“必须先补 DASHSCOPE_APP_API_KEY”的要求已被用户本轮选择替代，该字段已移除。

## 3. 模型及实际验证状态

2026-11-26 已使用原路由分别完成最小业务验收，不再把目录可见当作通过。

| 功能 | 配置 | 验证范围 |
|---|---|---|
| 文案、脚本、翻译 | ANSWER_MODEL=qwen3.7-plus | 卖点一例真实通过，其他类型/翻译为离线验证 |
| 商品视觉 | VISION_MODEL=qwen3.7-plus | 识图建议一例真实通过，结果待作者核实 |
| 背景生成 | IMAGE_MODEL=wan2.7-image | 1024×1024一例 |
| 参考/区域编辑 | IMAGE_EDIT_MODEL=qwen-image-3.0-pro | 区域背景精修一例，整图编辑未真实调用 |
| 图生镜头 | VIDEO_MODEL=wan3.0-video | 3秒480P一例，实际640×640 H.264 |
| 配音 | TTS_MODEL=qwen-audio-3.0-tts-plus | TTS_VOICE=longanlingxin 一例，已设为本项目默认 |
| 转写 | ASR_MODEL=qwen-audio-3.0-asr-flash | 复用本次配音，真实词级时间 |

原视觉候选 qwen3-vl-flash 不在本次账号模型清单，所以本项目改用支持视觉的 qwen3.7-plus；素材中心原值不动。目录可见不等于所有能力实际调用成功，也不证明剩余额度或效果已通过。

协议依据：[文本及视觉模型](https://help.aliyun.com/zh/model-studio/token-plan-personal-overview)、[图像生成与编辑](https://help.aliyun.com/zh/model-studio/token-plan-image-generation)、[视频提交与查询](https://help.aliyun.com/zh/model-studio/token-plan-video-generation)、[语音合成](https://help.aliyun.com/zh/model-studio/token-plan-speech-synthesis)、[语音识别](https://help.aliyun.com/zh/model-studio/token-plan-speech-recognition)。具体请求参数按所选模型处理，不从其他模型照抄。

## 4. TOS 与 Embedding

TOS_ACCESS_KEY/SECRET_KEY/REGION/ENDPOINT/BUCKET 已复制；TOS_PREFIX 使用 content-creator/development/，不改原 media-atlas/development/ 对象。作品默认本地私有保存；需要公网输入 URL 时使用本项目前缀的临时对象与短期授权。

TEXT_EMBEDDING_* 原样复用硅基流动 BAAI/bge-m3、1024 维及已填 Key。当前 EMBEDDING_ENABLED=false，核心创作不依赖语义检索，不产生额外向量调用。

TOS 和 BGE-M3 均有昨天成功记录；这不能替代新项目完整素材生命周期或检索的验收。

## 5. 本地工具与初始化

智能抠图使用本地 CPU 预处理；图片图层排版、详情/海报合成、字幕编辑、比例适配、视频混剪和导出使用本地代码及 FFmpeg，不增加新的云 API 供应商。

实施时安装媒体依赖、显式准备抠图权重与字体。真实 .env 中已填本机可用中文字体路径，系统字体不随仓库公开。数据库密码、会话密钥及初始管理员密码独立生成；账号和独立数据库已初始化；容器使用独立卷，验证结果见运行文档。

## 6. 数量与额度控制

CLOUD_ENABLED=false、CLOUD_BULK_ENABLED=false；默认不会因填入 Key 自动推理，真实验证脚本仅在自己的进程临时开启。套餐按 Credits 计量，CLOUD_QUOTA_UNIT=credits；每任务和每日 Credits 上限默认 0，不能拿普通 API 的 CNY 单价直接混算。

新业务调用先预览调用数、tokens/音视频秒数和可取得的 Credits 估算。缺乏可靠换算时标明未知，采用明确的单次有界测试，不把零估算当成额度保证。昨日文本/ASR 的成功记录直接复用，首次业务任务作为验收，不重复发“回复 OK”之类请求。

图片、视频和配音最小业务组合已逐项记录，其他组合继续明确区分未验证。遇到明确不支持的模型或协议，再告诉用户具体缺什么；不会自动换供应商、换计费地址或索要重复配置。
