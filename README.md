# galgame-cg-toolkit

把 Galgame（美少女游戏）的 CG/立绘/背景从加密归档里解析成平铺 PNG 的工具箱 + 通用决策树文档。

> 本项目只做**格式解析与图片导出**，不包含任何游戏本体、CG 图片或解密密钥。请仅对你合法持有的游戏副本使用，并遵守当地法律与游戏 EULA。

## 它解决什么

不同 Galgame 用不同的打包/加密方案，成熟工具（GARbro 等）经常识别不了，或识别出却漏掉嵌套资源。本项目把一次长期实践中积累的：

1. **决策树** — 看归档格式/索引特征 → 选哪套工具
2. **工具箱** — 自己写的 extractor/converter 源码 + 构建命令
3. **游戏档案表** — 哪款游戏用什么引擎/scheme/工具/坑

打成一个可复用的包。核心工具是纯 Python/C# 脚本，与具体 AI 平台无关；决策树是普通 Markdown，任何 AI agent 都能读。

## 目录结构

```
galgame-cg-toolkit/
├── AGENTS.md                    # 通用 agent 规则入口（决策树摘要）
├── skills/galgame-cg/SKILL.md   # Agent Skills 格式 skill（精简决策树）
├── tools/
│   ├── csharp/                  # C# 导出器源码 + build.ps1
│   └── python/                  # Python 脚本
├── registry/games.json          # 游戏档案表（不含密钥）
├── docs/                        # 格式细节、踩坑、验收
└── .gitignore                   # 排除游戏/图片/密钥/二进制
```

## 在 AI 工具里使用

决策树和工具调用说明都在 `skills/galgame-cg/SKILL.md`，采用 Anthropic Agent Skills 的 `SKILL.md`（YAML frontmatter + Markdown）格式：

- **Claude Code / DSH 等支持 Agent Skills 的工具**：把 `skills/galgame-cg/` 放到该工具约定的 skills 目录（如 `<工具配置目录>/skills/galgame-cg/`），即可通过自然语言触发"把 X 游戏的 CG 解析出来"。
- **其他 agent（Cursor / Cline / Copilot / ChatGPT 等）**：让 AI 读取本仓库的 `AGENTS.md`（通用规则文件）和 `skills/galgame-cg/SKILL.md` 即可，无需安装。也可以把 SKILL.md 的内容贴进对话。

skill 只是大脑；工具箱和档案表用仓库内的相对路径引用——clone 后保持目录结构即可。不用任何 AI 也能直接用工具：见 `tools/README.md` 的调用表。

## 快速开始

1. 看决策树（`AGENTS.md` 或 `SKILL.md`）识别游戏归档格式。
2. 查 `registry/games.json` 确认该游戏用哪个工具、有什么坑。
3. 按需编译 C# 工具（`tools/csharp/build.ps1`）或直接跑 Python 脚本。
4. 输出到 `D:\Galgame\CG\<游戏名>\`，跑收尾校验。

## 密钥与第三方依赖

- **密钥/控制块不入库**：从你自己合法持有的游戏副本里按 `docs/` 的步骤生成；`registry/games.json` 只记录参数名和获取方式。
- **GARbroMod / garbro-cli 等第三方二进制不入库**：只放调用约定，使用者自行下载并放到 `third_party/`。

## 许可

见 `LICENSE`。本项目代码 MIT；第三方工具各自遵循其原许可。
