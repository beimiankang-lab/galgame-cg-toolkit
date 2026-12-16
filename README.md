# galgame-cg-toolkit

把 Galgame（美少女游戏）的 CG/立绘/背景从加密归档里解析成平铺 PNG 的工具箱 + DSH skill。

> 本项目只做**格式解析与图片导出**，不包含任何游戏本体、CG 图片或解密密钥。请仅对你合法持有的游戏副本使用，并遵守当地法律与游戏 EULA。

## 它解决什么

不同 Galgame 用不同的打包/加密方案，成熟工具（GARbro 等）经常识别不了，或识别出却漏掉嵌套资源。本项目把一次长期实践中积累的：

1. **决策树** — 看归档格式/索引特征 → 选哪套工具
2. **工具箱** — 自己写的 extractor/converter 源码 + 构建命令
3. **游戏档案表** — 哪款游戏用什么引擎/scheme/工具/坑

打成一个可复用的包。

## 目录结构

```
galgame-cg-toolkit/
├── skills/galgame-cg/SKILL.md   # DSH skill 入口（精简决策树）
├── tools/
│   ├── csharp/                  # C# 导出器源码 + build.ps1
│   └── python/                  # Python 脚本
├── registry/games.json          # 游戏档案表（不含密钥）
├── docs/                        # 格式细节、踩坑、验收
└── .gitignore                   # 排除游戏/图片/密钥/二进制
```

## 安装 skill

DSH 会话里加载本仓库的 `skills/galgame-cg`：

- 把 `skills/galgame-cg/` 目录复制或软链到 `<DSH_HOME>/skills/galgame-cg/`
- 重启会话后即可通过自然语言触发："把 X 游戏的 CG 解析出来"

skill 只是大脑，工具箱和档案表用仓库里的相对路径引用——clone 后保持目录结构即可。

## 快速开始

1. 看 skill 的"决策树"识别游戏归档格式。
2. 查 `registry/games.json` 确认该游戏用哪个工具、有什么坑。
3. 按需编译 C# 工具（`tools/csharp/build.ps1`）或直接跑 Python 脚本。
4. 输出到 `D:\Galgame\CG\<游戏名>\`，跑收尾校验。

## 密钥与第三方依赖

- **密钥/控制块不入库**：从你自己合法持有的游戏副本里按 `docs/` 的步骤生成；`registry/games.json` 只记录参数名和获取方式。
- **GARbroMod / garbro-cli 等第三方二进制不入库**：只放调用约定，使用者自行下载并放到 `third_party/`。

## 许可

见 `LICENSE`。本项目代码 MIT；第三方工具各自遵循其原许可。
