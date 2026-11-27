# Commerce Studio · 电商内容创作工作台

[![Offline verification](https://github.com/1151014007/ecommerce-ai-content-creation-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/1151014007/ecommerce-ai-content-creation-platform/actions/workflows/ci.yml)

从一份商品资料，完成文案、商品图、详情物料、口播字幕和短视频。面向电商运营的轻量 Web 工作台：**创作、模板、作品、设置**四个入口，保留可编辑源文件、版本与来源。

![商品图片工作区](docs/screenshots/02-product-image.png)

## 运营怎样使用

1. **准备商品**：上传图片，录入 SKU、品牌、参数与来源；识图建议先核实，再用于创作。
2. **选择产物**：六类文案、分层图片、主图/详情/海报/横幅/封面/直播贴片，或配音字幕和视频。
3. **预览任务**：先看模型、请求数、输出限制和人工 Credits 预留，确认后执行。本地排版与编码不调用云模型。
4. **继续编辑**：改字、换图、调模块与镜头顺序、音量、字幕时间；独立保存中英文和不同比例版本。
5. **检查交付**：比较并采用版本，保存配方，制作最多三项变体；失败项单独补做，核对后下载内容包。

## 实际页面

| 可编辑文案 | 商品详情 |
|---|---|
| ![商品文案与来源](docs/screenshots/01-copy.png) | ![详情模块与实际长图](docs/screenshots/03-detail.png) |

| 字幕校时 | 时间线成片 |
|---|---|
| ![真实口播与字幕校时](docs/screenshots/04-subtitles.png) | ![实际视频与时间线](docs/screenshots/05-video.png) |

| 私有配方 | 作品集合 |
|---|---|
| ![可复用模板](docs/screenshots/06-templates.png) | ![已保存产物](docs/screenshots/07-works.png) |

截图来自实际运行应用。三张有明确 CC0 来源的真实摄影贯穿“山野咖啡”创作案例，图片、详情和短片由应用实际渲染，保留可编辑图层、模块与时间线。口播为导入的本地合成音频，字幕人工校时。品牌与文案为自编创作案例，未编造商品规格、销量或提效比例。[案例与照片来源](examples/coffee-campaign/README.md) · [配置页面](docs/screenshots/08-settings.png)

## 能力与验证

| 模块 | 实现 |
|---|---|
| 商品资料 | 确认参数、来源、SKU、价格有效期、识图建议、品牌语气与颜色 |
| 文案 | 标题、卖点、详情、种草、视频脚本、直播话术；单块改写、Markdown/TXT |
| 图片与物料 | 真 ONNX 抠图、商品/背景/文字/Logo 分层、参考和区域编辑、七类物料与 PNG |
| 音频 | 配音、录音、音视频转写、时间来源标记、字幕编辑/SRT、本地调速 |
| 视频 | 原生云图生镜头与独立本地时间线；裁切/排序/时长、配音/音乐混音、中文字幕、MP4/封面 |
| 复用交付 | 中英文及比例适配、私有模板、三项批次与补做、版本包与批次包 |
| 可靠性 | 持久队列、租约/fence、幂等、异步续查、已返回产物恢复、候选分支与版本冲突保护 |

**真实云验证**：2026-11-26，现有阿里 Token Plan 路由完成文案、视觉、背景、区域编辑、配音、ASR、图生视频各一次，共七次生成提交。视频请求3秒/480P，实际文件 **640×640、3.018秒 H.264**，随后本地编排为竖版成片。配音复用原响应恢复下载，没有重复推理。

上述云验收使用此前自制概念源图，原始验证摘要保留。2026-11-27更新的咖啡实拍案例使用本地排版、配音导入与FFmpeg编排，新增云请求为零。

**本地验证**：真 PNG/WAV/MP4、字幕、三项渲染批次、受控云响应、两个真实 worker 进程竞争/退出恢复、隔离数据库和浏览器完整流程。

云批量与其他音色/组合未逐项消费额度验收。数字人、虚拟试穿、自动发布、效果归因及桌面总调度未实现。[能力矩阵](docs/capability-matrix.md) · [联调与脱敏证据](docs/integration-status.md)

## 本机启动

需要 Python 3.12、uv、Node.js 24、PostgreSQL 18、FFmpeg/ffprobe、合法中文字体。

```powershell
uv sync --frozen
uv run python -m scripts.configure_local
# 仅首次创建 .env；按中文说明准备独立数据库。
uv run python -m scripts.bootstrap
uv run python -m scripts.prepare_media_assets --download-cutout
# 国内网络确需镜像时追加 --mirror cn，仍强制校验。
uv run uvicorn app.main:app --host 127.0.0.1 --port 18003
```

另外两个终端分别运行：

```powershell
uv run python -m app.jobs.worker
```

```powershell
cd frontend
npm ci
npm run dev
```

访问 `http://127.0.0.1:18083`。独立随机账号密码在本机 `.env` 的 `BOOTSTRAP_ADMIN_*`，没有公开固定管理员密码，不开放注册。[中文配置](docs/setup/env-中文配置说明.md) · [容器、维护与备份](docs/operations.md)

## 云配置与费用

生成与视觉使用阿里，TOS 使用火山私有桶；硅基 BGE-M3 保留给向量接口，当前创作不依赖它。不会静默换供应商或计费地址。

默认云端/批量开关关闭，单任务/每日额度上限为零。人工预留**不是账单价格预测或实际扣减上限**；没有实际 Credits 时保持占用，待控制台核对。打开页面不调用模型。

## 测试

必须设置独立 `_test` 数据库，准备 FFmpeg、字体与抠图权重；每个测试再隔离自己的 schema。

```powershell
uv run ruff check app tests scripts
uv run pytest -q
uv run python -m scripts.verify_release --offline
cd frontend
npm run test
npm run build
npx playwright test
```

Windows 使用已安装 Edge，Linux 使用 Playwright Chromium。E2E 自建18013/18093端口和临时测试 schema，禁止付费外网；CI 不含个人云凭据。

## 工程边界

FastAPI / Vue / PostgreSQL / LangGraph；`app/features` 按创作领域组织，`jobs` 管理队列和用量，`providers` 隔离云协议，Pillow/ONNX/FFmpeg 负责本地真实产物。[架构取舍](docs/architecture.md) · [来源与许可](docs/source-provenance.md)

仓库不包含真实 `.env`、私有媒体原件、模型权重、数据库、原始模型响应或第三方课程运行代码。公开素材包括截图、脱敏摘要及附有来源清单的咖啡案例照片与自编口播。源码授权许可由仓库所有者决定，第三方组件与照片遵循各自许可。

[最终验证与限制](docs/release-verification.md) · [实施取舍与审查记录](docs/implementation-record.md)

Docker已完成真实启动、媒体与重启持久化验证：[容器验收与独立预览](docs/docker-verification.md)。
