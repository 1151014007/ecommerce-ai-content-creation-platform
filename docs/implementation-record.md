# 实施取舍与最终审查记录

日期：2026-11-27。实施计划共15项已落地，本机可运行。用户已提供 [独立内容平台仓库](https://github.com/1151014007/ecommerce-ai-content-creation-platform) 并授权发布至 `main`，本地 `feat/web-creator` 保留。下文逐项取舍保留当时状态；后续Docker验收与远程发布进展不改写历史决定。

## 最终审查与回归

对初始实现进行一次独立完整代码审查（gpt-6.2-astra，bb66052..5c1b83e），收到11项重要和2项次要发现。按实际用户影响，将“历史任务被截断”和“大文件包读入内存后才超限”也提升为重要，纳入同一轮修复，没有再重复派发审查。

| 修复范围 | 验证 |
|---|---|
| 分段已调用部分的费用保留、运行中禁止核销、停止后阻止新调用、取消恢复仍保留旧用量 | test_final_review_state.py，先失败后通过 |
| 已完成视频先恢复下载，新增/替换镜头后旧成片失效 | test_final_review_video.py，分阶段复现后通过 |
| 数字/单位完整匹配、ASR多句文本和实际句时间保留 | test_final_review_state.py，先失败后通过 |
| 先按作品过滤历史再分页、内容包预检和流式写入、未渲染图片拒绝最终交付 | test_final_review_state.py，先失败后通过 |
| 历史/候选稿同步商品资料、导出确认绑定版本、改比例清旧图、口播编辑保存并清旧音轨 | 新增5项Vue回归，先失败后通过 |

最终后端148项、前端19项、Edge完整流程5条均通过；构建、ruff、Git差异检查与私有候选检查通过。本轮修复没有再请求云模型。没有暂缓的代码次要项。

## 暂未验收的外部范围

- Docker早期镜像连接受阻已于2026-11-27解决，并补齐实际构建、媒体处理、导出、重启和浏览器验证；历史取舍保留在下文，当前状态见 [Docker验收](docker-verification.md)。
- GitHub CI已配置，发布后的各次远端结果见 [Actions](https://github.com/1151014007/ecommerce-ai-content-creation-platform/actions/workflows/ci.yml)，不以本机测试代替远端执行。
- 七类云小样已各一次验证；其余组合和云批量不借此声称通过。实际Credits仍未计量，人工预留待控制台核对。
- 临时执行目录的递归清理被自动执行策略拦截，未提供更具体原因；决定保留在 Git 忽略目录。代价仅为少量本地空间，不影响应用与公开候选。

## 实拍案例与页面修复 · 2026-11-27

用户反馈概念水杯不适合展示，要求改为真实照片并更新远端。选择三张逐项核对CC0声明的咖啡摄影，制作“山野咖啡”自编创作案例。原生和Docker均实际导入并制作抠图、分层图片、详情/海报/横幅/封面、导入口播与字幕、竖版短片；保留旧作品和历史云验收，不复用不相干的旧语音或将本地编排声称为新增云生成。本轮新增云请求0。照片、来源清单和可重复导入脚本公开，私人配置及完整运行状态继续忽略。

复现旧作品页时，文档高1630px而固定侧栏只有1060px，整页截图将侧栏下方拼成空白。现改为工作区内滚动，统一真实窗口截图；浏览器回归覆盖1440/1280/768/390宽度、长列表滚动后导航和账号仍可见。实际多行中文标题又暴露Pillow逐字符测量换行符失败的问题；新增LF/CRLF及保留空行的真实PNG回归，先复现失败再修复。图片编辑器重开竖版画布时比例仍显示1:1，也补充先失败后通过的测试，现按保存尺寸显示比例或自定义尺寸，不触发额外编辑。

本轮后端150项、前端20项、Edge完整流程6条和生产构建通过。八张旧截图已逐一覆盖，当前图均来自已更新的Docker生产页面，页面错误0；照片案例产物哈希、解码及内容包核验见 [摘要](evidence/2026-11-27-photo-campaign.json)。此前独立审查与全部历史取舍保留如下。

## 全部实施取舍

以下逐项保留当时决定与判断失误的代价；不会把环境限制、接口简化或未验证范围隐藏为“全部通过”。

1. Ruling: This prepared directory is an independent new repository, not a checkout of either existing app; initialize feat/web-creator here instead of creating an extra linked worktree. Cost if wrong: separate checkout conveniences, not cross-project modifications.
2. Ruling: No Git Bash is installed; use native Windows/Python bookkeeping for brief extraction, BASE and completion records in the same plan-scoped workspace. Cost if wrong: helper portability only; verification commands and commits remain explicit.
3. Ruling: Original source has no visible license grant and unsafe import-time behavior. Retain architecture/workflow knowledge and provenance, implement the tested new modules here rather than copying unlicensed runtime files. Cost if wrong: some extra implementation work.
4. Ruling: Docker daemon unavailable; use an independently initialized native PostgreSQL 18 cluster at 127.0.0.1:15434 and separate dev/test databases — avoids touching other projects — deployment containers still require later verification.
5. Ruling: User approval supersedes the planning-only sentence in the plan; update that sentence, retaining scope and budgets.
6. Task 2: Ruling: expected_revision counts all immutable revisions including branch candidates; GET latest adds head_revision for optimistic writes. Original test used the current version number after candidate insertion; corrected to head_revision — stale writes remain 409.
7. Task 3: Ruling: public Token Plan docs describe dynamic Credits but no stable coefficient was verified; quotes explicitly use operator-reserve-v1, disclose that this is an administrative reservation rather than a billing forecast, and retain unmeasured usage for reconciliation. Default caps remain zero — possible actual consumption above the reserve remains visible and is not claimed to be financially capped.
8. Task 3: Ruling: JobService owns the capability-runner contract directly; no redundant forwarding service. LangGraph orchestration is introduced with copy creation in Task 4, keeping side effects in durable Context.external.
9. Task 4: Ruling: use persisted incremental event polling with authoritative snapshots in the first Web client, alongside the SSE endpoint; fewer EOF failure modes and no extra paid requests — latency up to one polling interval.
10. Task 5: Ruling: GitHub/Hugging Face weight downloads unavailable directly; obtained the unchanged u2netp file via a Chinese mirror and verified both upstream MD5 and SHA256. No provider route changed. Added explicit --mirror cn option to preparation script — future availability still depends on mirror.
11. Task 5: Ruling: disable unused Numba matting JIT in the isolated creator process; rembg ONNX CPU inference remains real. Initial import 81s reduced to 2.54s for both cutout checks — alpha-matting enhancement is outside current scope.
12. Task 6: Ruling: /layouts/build prepares an editable document without persistence; the common versioned save path persists it before render. This avoids hidden intermediate versions — unsaved preset changes require Save. Presets are typed constants instead of a redundant JSON file.
13. Task 7: Ruling: sync ASR uses documented base64 audio rather than TOS; real local energy segmentation is quoted first, up to six nonempty segments, each with a durable step. Longer fragmented audio needs trimming — limits spend and avoids extra storage traffic.
14. Task 7: Ruling: TTS supports one request or up to three explicit text segments; each cue uses decoded segment duration. Speed adjustment is a separate local capability with actual audio probing and proportional cue retiming, avoiding repeated cloud synthesis.
15. Task 8: Ruling: Wan3 first-frame uses input.media/type=first_frame, ratio adaptive by default, 3/5 seconds and 480P/720P only in this first UI. Opaque RGB PNG is prepared locally; transparent frames must be composed first. Native output dimensions are probed, not inferred from requested resolution — longer/high-resolution choices remain outside this cost-bounded first UI.
16. Task 8: Ruling: transient poll failures retry GET on the same task ID; three failures require explicit resume-provider. This read-only continuation is separate from a new billed run. No cancellation/refund guarantee.
17. Task 9: Ruling: first timeline supports explicit cut transitions, contain/cover, fixed output canvases and real voice/music mixing. Subtitle text is rasterized with Pillow and overlaid as PNG, keeping user text out of FFmpeg filter commands. Trimming clips clips only out-of-range cues and labels those manual rather than fabricating word alignment — more transition effects remain extension work.
18. Task 10: Ruling: long modular detail pages retain their section structure instead of compressing the entire page to a square; ratio adaptation targets product images, single design canvases and video. All three preset ratios produce real renders — multi-module recomposition remains manual editing.
19. Task 10: Ruling: translated voice text is a draft requiring new synthesis; prior audio is retained as a source reference and not passed off as target-language audio. Video captions flag re-voicing/review rather than inventing translated speech timing.
20. Task 11: Ruling: independent variants share one immutable source Work/base revision; results become current/candidate revisions rather than creating phantom works during preview — each still has its own job and assets. Cost if wrong: navigation preference only.
21. Task 11: Ruling: cloud failed-item retries require a fresh explicit batch preview/start; automatic retry endpoint handles local failures only — prevents hidden paid repeats. Cost if wrong: an extra deliberate preview.
22. Task 12: Ruling: bounded local ZIP packaging returns a verified export artifact synchronously (250 MiB maximum, offloaded CPU) instead of another queue Job — no provider call, checks repeated before file commit and download. Cost if wrong: long local HTTP wait for large packages.
23. Task 12: Ruling: direct TXT/Markdown/SRT remain explicitly labelled editing drafts; final delivery ZIP requires exact revision confirmation and source/hash checks. Raw private media routes must remain usable for editors. Cost if wrong: users can share an unreviewed draft outside the final-delivery flow.
24. Task 13: Ruling: reference edits default to the separate background layer; explicitly selected full-image edits create a flattened raster base and clear stale foreground/text references — avoids ghost layers and lost edits. Cost if wrong: whole-image edits require adding new text layers afterward.
25. Task 13: Ruling: browser tests use a disposable _test database schema, own localhost ports and a real local worker; paid external HTTP is denied. Production APIs are reused without test-only application endpoints. Cost if wrong: cloud-specific visuals still need the separate real case.
26. Task 14: Ruling: trust-bound OSS media URLs may be upgraded from HTTP to HTTPS before the existing domain/DNS/IP/redirect checks; no HTTP download or arbitrary-host exemption. Reuse complete returned checkpoints to recover local artifacts even with cloud off; never reissue a model call. Cost if wrong: an incompatible signed URL would still fail without resubmission.
27. Task 14: Ruling: prepare Task15 offline release tests while async cloud video waits — independent filesystem work, no extra cloud call or agent. Cost if wrong: minor ordering complexity in the ledger.
28. Task 15: Ruling: batch ZIP is generated locally on demand, with exact content hashes and separate revision manifests for selected completed items; batch listing restores it after refresh — no new billed job. Cost if wrong: large synchronous ZIP wait, bounded at250MiB.
29. Task 15: Ruling: Docker became reachable and isolated launch was attempted on18094/project commerce-studio-check; Docker Hub token connection interrupted Python image pull. Keep Compose/CI prepared and explicitly unverified for runtime; native blank DB/bootstrap twice and backup/restore prove local path. Cost if wrong: container-specific problems remain to be found when registry access returns.
30. Task 15: Ruling: keep the feature branch locally with no integration menu because existing user authorization already defers remote publication until their new repository instruction; do not ask for that choice again. Cost if wrong: user supplies integration preference later.
31. Final: Ruling: Docker runtime and live provider billing were declined by reviewer — retain explicit unverified Docker status and unmeasured held Credits; no further model calls are needed for this fix pass. Cost if wrong: environment/provider-specific behavior remains outside this offline review.
