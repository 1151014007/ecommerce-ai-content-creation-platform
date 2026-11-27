# 发布验证 · 2026-11-27

- Python：150项测试通过，含真实本地媒体、两进程竞争/退出恢复、隐私、版本、费用、内容包及中文多行/空行排版。
- 前端：20项单元测试、Vite构建通过；6条Edge完整流程通过，新增长列表滚动和四种窗口宽度的侧栏对齐检查。
- 实际云：七类小样各一次提交，文件哈希/尺寸/时长见联调摘要；无重复生成。
- 本机：空白独立库全部迁移/初始化两次通过；schema与19个媒体文件恢复核验通过；原配置在初始化/备份过程中保持不变。
- 本地工具、数据库迁移、handler注册和Git私有文件候选检查通过。
- 8张截图已替换为三张CC0实拍贯穿的咖啡创作案例，来自Docker生产构建的实际运行页面；统一1600×1060窗口，图片/字体/视频已加载，页面错误0。长列表在内容区滚动，固定侧栏不再与整页截图错位。
- 容器：2026-11-27完成真实构建/初始化、抠图、中文PNG、H.264/AAC字幕视频、ZIP校验、重启持久化和Edge生产页面验证；详见 [Docker验收](docker-verification.md)。
- 发布目标为 [ecommerce-ai-content-creation-platform](https://github.com/1151014007/ecommerce-ai-content-creation-platform)，用户已于2026-11-27授权推送。每次推送的Linux离线验证结果见 [GitHub Actions](https://github.com/1151014007/ecommerce-ai-content-creation-platform/actions/workflows/ci.yml)；本地验证不替代远端CI结果。

咖啡案例已在原生和Docker环境完成真实抠图、分层图片、3200px详情、海报/横幅/封面和720×1280带音轨短片；本机已核验产物哈希、解码和版本确认后的交付ZIP。来源与脱敏结果见 [摄影案例](../examples/coffee-campaign/README.md) 和 [验收摘要](evidence/2026-11-27-photo-campaign.json)。本轮新增云请求为零；口播为本地合成导入，字幕人工校时。

默认云/批量开关关闭，额度上限零；此前七类云验收通过独立进程临时放行，没有要求新Key或更换生成供应商。实际Credits未计量，700人工预留仍待控制台核对。账号、密钥、私有媒体原件、权重和原响应均不在公开候选中。

独立审查后的问题、修复回归与全部取舍见 [实施记录](implementation-record.md)。没有再次消费云模型进行本轮修复。
