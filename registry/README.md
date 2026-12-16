# registry/

- `games.json` — 游戏档案表：游戏 → 引擎 → 归档格式 → scheme 参数名 → 工具 → 已知坑。
- **密钥 / 控制块 (CB) / 具体参数值不入库**。请从你自己合法持有的游戏副本里按 `docs/` 的步骤生成，放在本地的 `secrets.local.json`（已在 .gitignore 中排除）。
- `schema_version` 目前为 1；新增游戏直接往 `games` 数组追加对象，字段说明见 `games.json` 顶部的 `_readme`。
