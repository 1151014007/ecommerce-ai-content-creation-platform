# Commerce Studio implementation

- Active plan: docs/superpowers/plans/2026-11-26-Web电商内容平台实施计划书-v2.md; design: docs/superpowers/specs/2026-11-26-web-creator-design-v2.md.
- User approved implementation on 2026-11-26. Execute continuously in this independent directory, preserving existing .env. Do not change the AI-DMP or MediaAtlas applications, databases, containers or configuration.
- The 15-task implementation is complete. Read docs/implementation-record.md and docs/release-verification.md before resuming. Final regression: pytest148, Vitest19, EdgeE2E5; review fixes complete. Do not reimplement finished tasks. Docker runtime was verified on 2026-11-27 (docs/docker-verification.md), isolated project commerce-studio-check at localhost:18094; native preview stays at 127.0.0.1:18083. On 2026-11-27 the user authorized publication to https://github.com/1151014007/ecommerce-ai-content-creation-platform.git on main; preserve other repositories and never force-push.
- User explicitly selected the existing Token Plan key and endpoint. ALIYUN_API_PROFILE=token_plan; no normal-Key prerequisite or silent provider fallback. SiliconFlow is embedding only; TOS uses content-creator/development/.
- Tests never infer on real cloud by default. Real probes are small, explicit, recorded business cases. Never print credentials, auth headers or signed URLs.
- Python tests must use an explicit TEST_DATABASE_URL ending in _test and isolated schemas. Use uv run pytest; frontend npm run test, npm run build, npx playwright test.
- Keep real editing/exports and task recovery; no fabricated success, synthetic business statistics or empty feature pages. Scope remains lightweight Web creation, not enterprise management.
- Keep .env, media, local reports and model weights out of Git. Do not publish or push without user instruction.
