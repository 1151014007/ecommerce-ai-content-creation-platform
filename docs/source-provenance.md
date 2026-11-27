# 来源与实现边界

原始参考是用户提供的自媒体运营课程项目，路径记录在执行设计。审查时确认的主要结构为 FastAPI、Vue、PostgreSQL 和 LangGraph 选题/人工审稿流程。

原目录没有可见的开源许可文件。当前新工程保留技术栈和工作流经验，配置在用户授权下本地复用；不直接公开复制原项目的无许可运行源码、私有素材或密钥。本仓库中的新业务实现通过独立测试建立，源文件校验记录保存在本地审计目录。

登录页静物 SVG 为本工程代码绘制，不代表真实销售素材或生成成果。后续案例产物单独记录输入素材和模型来源，不以装饰图冒充功能证据。

依赖与后续字体、抠图权重、音乐和案例素材的许可分别核验；不为未知来源文件擅自附加开源许可。发布前会再次检查实际公开文件范围。

## 当前公开材料

业务模块为本工程独立实现，未复制无授权课程运行源码。登录页静物SVG和自动化测试PNG由本工程代码绘制；此前概念随行杯仅保留在历史云验收记录和本机历史作品中。

2026-11-27起，当前README的八张截图改用咖啡实拍案例：三张照片各自核对Commons文件描述页的CC0声明，摄影者分别为Raysonho、Nicolas / undulatus和Jeremy Yap。公开的缩小版照片、哈希、出处、署名和修改记录见 [案例清单](../examples/coffee-campaign/media-manifest.json)。口播使用自编文字在本机离线合成后导入，逐句人工校时；图片/详情/海报/横幅/视频由应用真实制作，本轮没有新增云推理。自编品牌不代表摄影中的咖啡馆或真实经营数据，不使用品牌Logo、第三方音乐或未知许可商品图。

## 第三方运行组件

- rembg 为MIT；模型权重的许可独立于库，见 [官方说明](https://github.com/danielgatis/rembg)。这里只显式下载u2netp并校验，不随Git分发权重。
- U²-Net源项目采用Apache-2.0，见 [上游LICENSE](https://github.com/xuebinqin/U-2-Net/blob/master/LICENSE)。当前ONNX文件MD5为 `8e83ca70e441ab06c318d82300c84806`；镜像仅作为同字节传输来源，不推定其他模型权利。
- 容器/CI通过系统包安装Noto CJK，遵循 [SIL OFL](https://github.com/notofonts/noto-cjk/blob/main/Sans/LICENSE)。Windows本机使用已有中文字体，不把字体文件放入仓库。
- FFmpeg构建及libx264遵循其各自许可证；本地Gyan构建只在忽略目录，不分发二进制。容器从系统包安装，见 [FFmpeg许可说明](https://ffmpeg.org/legal.html)。
- Python/npm具体版本见uv.lock与package-lock.json；本工程没有为第三方依赖重写许可。本仓库源码总许可留给所有者决定。
