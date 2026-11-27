# 发布验证 · 2026-11-27

- Python：148项测试通过，含真实本地媒体、两进程竞争/退出恢复、隐私、版本、费用与内容包。
- 前端：19项单元测试、Vite构建通过；5条Edge完整流程通过，无页面错误。
- 实际云：七类小样各一次提交，文件哈希/尺寸/时长见联调摘要；无重复生成。
- 本机：空白独立库全部迁移/初始化两次通过；schema与19个媒体文件恢复核验通过；原配置在初始化/备份过程中保持不变。
- 本地工具、数据库迁移、handler注册和Git私有文件候选检查通过。
- 8张截图来自已加载完成的实际运行页面；Linear式灰白工作区、深色侧栏、克制紫色强调。
- 容器：2026-11-27完成真实构建/初始化、抠图、中文PNG、H.264/AAC字幕视频、ZIP校验、重启持久化和Edge生产页面验证；详见 [Docker验收](docker-verification.md)。
- 发布目标为 [ecommerce-ai-content-creation-platform](https://github.com/1151014007/ecommerce-ai-content-creation-platform)，用户已于2026-11-27授权推送。每次推送的Linux离线验证结果见 [GitHub Actions](https://github.com/1151014007/ecommerce-ai-content-creation-platform/actions/workflows/ci.yml)；本地验证不替代远端CI结果。

默认云/批量开关关闭，额度上限零；这轮验证仅通过独立进程临时放行，没有要求新Key或更换生成供应商。实际Credits未计量，700人工预留仍待控制台核对。账号、密钥、媒体原件、权重和原响应均不在公开候选中。

独立审查后的问题、修复回归与全部取舍见 [实施记录](implementation-record.md)。没有再次消费云模型进行本轮修复。
