# 运行与维护

## 本机

`scripts.configure_local` 只在 `.env` 不存在时创建独立随机密码，重复执行保留现有字节。不要用公开模板覆盖已填配置。

准备 PostgreSQL18 独立用户/业务库 `content_creator` 和测试库 `content_creator_test`，按 `.env` 参数创建。本机验证端口15434，不与其他项目共库。填好实际 FFmpeg/ffprobe 和合法中文字体路径。

执行 `uv sync --frozen`、`uv run python -m scripts.bootstrap`、`uv run python -m scripts.prepare_media_assets --download-cutout`。初始化运行全部迁移并保留已有账号。前端 `npm ci`；API、worker、Vite 为三个常驻进程。

端口冲突先识别占用者，修改本项目端口/代理，不关闭其他项目。自动化启动使用隐藏窗口，正常开发也可自己开终端。

## 容器

先生成/填写 `.env`，检查web端口，再运行：

```sh
docker compose config --quiet
docker compose up -d --build
docker compose run --rm api uv run --no-dev python -m scripts.prepare_media_assets --download-cutout
```

仅创建本项目 db/migrate/api/worker/web 与独立 PostgreSQL/media/models 卷；数据库不向宿主暴露。API/worker使用非root用户、Noto CJK、系统FFmpeg，权重需显式准备。2026-11-27已完成真实容器构建与媒体/导出/重启验证，见 [Docker验收](docker-verification.md)。同时保留原生预览时，容器使用localhost:18094，原生使用127.0.0.1:18083，避免端口和会话冲突。

公网部署要用HTTPS，配套 `APP_ENV=production`、`COOKIE_SECURE=true`、精确CORS；不要直接公开本机开发端口。

## 检查与故障

`uv run python -m scripts.verify_release --offline` 检查迁移/数据库、H.264、ffprobe、字体、权重、handler与Git秘密候选，不调用生成模型。`/health/ready` 检查数据库；worker常驻状态仍需查看服务/进程和任务，不把handler注册当成心跳。

云/批量开关默认关闭，人工额度上限零。开启前改本机配置并重启API/worker，页面先预览确认。预留不是账单预测或实际扣减上限，无实耗保持held。

`needs_check` 先查控制台。已有task ID用“继续查询已有任务”；完整响应下载失败用“恢复已返回产物”。只有证实未执行且未收费才释放占用。已执行无产物仍记录实耗或保留未知占用。

TOS失败清理保留日志，用 `uv run python -m scripts.cleanup_transfers --help` 查看补清理。不要删除日志后假装已清理。

真实新验收：`uv run python -m scripts.verify_cloud --capability <能力> --max-requests 1`。先准备自有输入，停止同库其他worker避免抢占；脚本临时开启有界进程，不改原云开关。完整报告只在 `.local/reports`，不公开原响应与签名地址。

## 备份恢复

本机已实测新空库全部迁移/两次bootstrap，并将schema和媒体恢复到另一个独立库，核验账号/素材数量、文件与原配置不变。

```powershell
uv run python -m scripts.backup create --pg-bin D:/PostgreSQL/18/bin
uv run python -m scripts.backup restore-test --directory <备份目录> --target-database creator_restore_check_test --pg-bin D:/PostgreSQL/18/bin
```

先单独创建空 `creator_restore_*_test` 库。工具不带 `--clean`，不覆盖业务库；媒体解压到新 `restored-media` 目录，不覆盖当前媒体。备份含私有检查点，与 `.env` 一起自行加密保管，不提交Git。

## 验证与公开

测试使用 `_test` 库与UUID schema，E2E自建18013/18093隔离服务和worker，运行时禁止付费外网。CI仅准备阶段下载公开依赖/权重，无个人云密钥。

公开前核验源码、截图、依赖与素材来源，运行release检查。用户已授权发布到 [独立内容平台仓库](https://github.com/1151014007/ecommerce-ai-content-creation-platform)，默认分支为 `main`。CI使用临时数据库和本地媒体处理，不需要在GitHub配置个人云密钥；每次推送后检查Actions结果。
