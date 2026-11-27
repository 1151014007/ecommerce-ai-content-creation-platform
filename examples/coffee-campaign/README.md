# 山野咖啡 · 实拍创作案例

三张真实摄影贯穿商品文案、主视觉、透明抠图、商品详情、海报、店铺横幅、视频封面、口播字幕和竖版短片。图片及视频通过应用原有的本地渲染任务实际生成，保留图层、模块和镜头；导入过程不调用云模型。

“山野咖啡”是本案例自编的创作品牌与 Brief，不代表摄影中的咖啡馆或实际销售商家。照片不证明某个 SKU 的产地、风味、规格或销量，因此案例没有补造这些商品参数。

## 摄影来源

| 文件 | 摄影者 | 来源与许可 |
|---|---|---|
| `beans-white.jpg` | Raysonho @ Open Grid Scheduler / Grid Engine | [CoffeeBeansWhiteBackground](https://commons.wikimedia.org/wiki/File:CoffeeBeansWhiteBackground.jpg)，CC0 1.0 |
| `beans-macro.jpg` | Nicolas / undulatus | [Coffee-230022](https://commons.wikimedia.org/wiki/File:Coffee-230022.jpg)，CC0 1.0 |
| `coffee-lifestyle.jpg` | Jeremy Yap | [Focus 1](https://commons.wikimedia.org/wiki/File:Focus_1_%28Unsplash%29.jpg)，2017-01-27发布，Commons记录为CC0 1.0 |

照片按最长边1600px缩小并重新编码。完整下载来源、作者、尺寸、SHA256、修改说明与审核记录见 [media-manifest.json](media-manifest.json)。摄影按各自的 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) 使用；不暗示摄影者或原咖啡馆为本项目背书。

`campaign.json` 是自编文案与资料来源；`narration.wav` 是对应文案使用本机 Windows Huihui Desktop 离线合成后导入的口播，长约11.5秒。`narration.json` 保留逐句人工校时，不把它标成云ASR识别结果。音频不含第三方音乐、真实用户录音或克隆音色；未分发语音引擎。

## 导入与重新制作

先按根目录说明准备本地数据库、管理员、字体、FFmpeg及抠图权重，保持一个 worker 运行。另一个终端执行：

```sh
uv run python -m scripts.build_photo_showcase
```

脚本将案例导入本机管理员的私有空间，提交零云请求的真实抠图、图片排版、长图和视频任务。已有作品与历史任务保留；本次案例的完成进度在 `.local/showcase-photos/case.json`。重复执行复用已完成的案例，不重新创建相同作品；如果渲染失败，保留失败任务并停止，需核查后明确补做。

容器启动并准备好模型后，也可以显式导入。将进度文件放在本项目的媒体卷中，容器重建后仍可复用：

```sh
docker compose exec -T api uv run --no-dev python -m scripts.build_photo_showcase --state /data/media/.cases/coffee-campaign.json
```

运行页面截图脚本时，账号只通过环境变量传入。默认使用上述私有状态文件，作品集合通过真实搜索框筛选“山野咖啡”。截图保持1600×1060窗口尺寸，先等待图片、字体与视频解码，不拼接固定侧栏。
