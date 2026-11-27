# Docker 实际验收 · 2026-11-27

本次已完成镜像构建、首次初始化、真实本地媒体处理、重启持久化和浏览器验证。独立项目名为 `commerce-studio-check`，使用独立数据库/媒体/模型卷；Web 只绑定宿主机回环地址的18094端口。

容器入口：[http://localhost:18094](http://localhost:18094)。原生预览仍使用127.0.0.1:18083。两种不同主机名可避免浏览器中同名会话Cookie相互覆盖。容器库与原生库独立，原生展示作品没有迁移或覆盖。

## 实际检查

| 检查 | 结果 |
|---|---|
| PostgreSQL、迁移、API、worker、Nginx | 首次启动成功，迁移正常退出，API/数据库健康 |
| 进程权限 | API与worker均为UID10001 |
| 登录与前端 | 生产构建可登录，四个导航正常，保存的视频可在Edge播放，页面错误0 |
| 抠图 | 使用已校验的u2netp权重，实际输出带透明Alpha的PNG |
| 中文排版 | 容器Noto CJK字体实际渲染1080×1440图片 |
| 视频 | 容器FFmpeg实际编码360×640、2秒H.264/AAC、中文字幕 |
| 独立解码 | 宿主机FFmpeg重新解码容器输出；字幕显示时段与结束后的帧像素存在实际变化 |
| 交付 | 版本确认、ZIP下载和每个文件SHA256核验通过 |
| 重启 | 数据库、API、worker停止后重新启动，作品及媒体SHA256保持一致 |
| 模型消耗 | 云与云批量关闭，所有任务预览请求数为0，未调用生成模型 |

脱敏摘要见 [容器证据](evidence/2026-11-27-container-summary.json)。完整报告和验收产物只在 `.local/`，不进入Git。

同日追加：容器已重建并导入 [咖啡实拍案例](../examples/coffee-campaign/README.md)，实际完成多行中文排版、抠图、物料与带口播字幕短片。当前README八张截图来自这个更新后的生产构建，统一窗口尺寸且页面错误0。案例进度放在媒体卷的 `.cases/coffee-campaign.json`；旧容器验收作品保留。

## 可重复操作

已有原生预览时，可在PowerShell中单独指定容器端口，随后恢复终端环境变量：

```powershell
$previousWebPort = $env:WEB_PORT
try {
  $env:WEB_PORT = '18094'
  docker compose --project-name commerce-studio-check up -d --build
} finally {
  $env:WEB_PORT = $previousWebPort
}
```

抠图权重需要显式准备。可以按运行文档下载并校验；已有经过校验的本机权重时，也可以复制到本项目模型卷：

```powershell
docker compose --project-name commerce-studio-check cp .local/models/u2netp.onnx api:/data/models/u2netp.onnx
uv run python -m scripts.verify_container --origin http://localhost:18094
# 重启数据库/API/worker并等待就绪后：
uv run python -m scripts.verify_container --origin http://localhost:18094 --check-existing
```

脚本会在该独立容器库创建有明确名称的最小验收作品，使用仓库自制图片/测试音频。它拒绝外部站点和云任务报价，账号只从本地配置读取，不打印密码或密钥。

## 本轮构建修复

Docker Hub初始连接失败后，使用现有本机代理、逐个预取官方基础镜像；只对本轮CLI设置代理，没有更改Docker Desktop或其他项目配置。构建阶段的Debian源改用官方HTTPS，加入有限重试和APT/uv下载缓存，避免网络中断后反复下载。

此前文档中的“容器运行未验收”已由本次真实结果更新。远端Linux验证另见 [GitHub Actions](https://github.com/1151014007/ecommerce-ai-content-creation-platform/actions/workflows/ci.yml)，本次结果不替代所有部署环境的验收。
