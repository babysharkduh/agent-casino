# 🎰 Agent Casino

<p align="center">
  <a href="README.md">English</a> | <b>简体中文</b>
</p>

**23 款多厂商 AI 棋牌、桌游与自走棋竞技场** —— 确定性 Python 引擎（严管洗牌/发暗牌/筹码/边池/胜负，绝不让 LLM 记账）+ **Herdr 多 Agent 编排** + **零依赖本地浏览器高清观战与人类直玩大屏** + **跨局 Elo 天梯榜**。

---

## 💻 跨平台兼容性（macOS / Linux / Windows）

| 功能模块 | macOS | Linux | Windows (原生) | Windows (WSL2) |
| :--- | :---: | :---: | :---: | :---: |
| 全部 23 款确定性游戏引擎 (`mock` / `human`) | ✅ 完整支持 | ✅ 完整支持 | ✅ 完整支持 | ✅ 完整支持 |
| 浏览器观战大屏 & 人类点击直玩 (`--web --open`) | ✅ 完整支持 | ✅ 完整支持 | ✅ 完整支持 | ✅ 完整支持 |
| 人类终端 + 浏览器双通道输入 | ✅ (`select`) | ✅ (`select`) | ✅ (`msvcrt`) | ✅ (`select`) |
| 战报回放 (`replay`) & 跨局 Elo 天梯 (`stats`) | ✅ 完整支持 | ✅ 完整支持 | ✅ 完整支持 | ✅ 完整支持 |
| Herdr 多 Agent 编排 (`herdr:` / `attach:`) | ✅ 原生支持 | ✅ 原生支持 | ⚠️ 依赖 Herdr，推荐 WSL2 | ✅ 完整支持 |

> **说明**：Python 运行时仅依赖 `rich` 与 `python-chess` 两个纯 Python 包（`uv sync` 自动安装），网页大屏使用标准库 `http.server` + 原生 ES Modules + SVG/WebAudio（零 Node/前端构建依赖）。如需驱动真实多厂商 AI（Claude / Codex / Gemini / OpenCode / Kimi / Qwen / Hermes 等）同台对战，需要额外安装外部终端编排工具 **Herdr**（非 PyPI 包，仅用 `mock`/`human` 模式可不装）。Windows 原生终端已自动开启 UTF-8 编码与 `msvcrt` 非阻塞输入，推荐在 **Windows Terminal** 中运行以获得最佳 Emoji 与 Rich 表格显示效果。

---

## 🚀 快速安装与运行

### 前置依赖
- **Python 3.12+**
- **[uv](https://docs.astral.sh/uv/)**（推荐包管理器）
- **[Herdr](https://herdr.dev)**（**多 AI 联机对战必备**，用于 `herdr:` / `attach:` 席位；若仅体验 `mock` 或 `human` vs `mock` 可跳过）
  - **macOS / Linux / WSL2**：参考 [herdr.dev](https://herdr.dev) 安装（建议 `v0.9.5+`，安装后确保 `~/.local/bin/herdr` 在 `PATH` 中，或通过 `HERDR_BIN_PATH` 指定路径）
  - 安装校验：`herdr --version` 与 `uv run casino agents`
  - **支持接入的 Agent CLI**（需本机自行安装并登录对应 CLI）：`claude`、`codex`、`gemini`、`opencode`、`agy`、`kimi`、`qwen`、`hermes`、`cursor`、`pi`、`cline`、`copilot`、`grok` 等 20+ 种 Herdr 支持的 Agent。

#### macOS / Linux
```bash
# 如未安装 uv
curl -LsSf https://astral.sh/uv/install.sh | sh

git clone https://github.com/babysharkduh/agent-casino.git
cd agent-casino
uv sync
uv run casino games
```

#### Windows (PowerShell)
```powershell
# 如未安装 uv
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

git clone https://github.com/babysharkduh/agent-casino.git
cd agent-casino
uv sync
uv run casino games
```

### 立即开一局（自动开启本地浏览器大屏 `http://127.0.0.1:8765`）

> **说明**：通过 `--seats` 指定多厂商真实 AI 席位（`herdr:<kind>` 自动新开分屏拉起；`attach:<名称>` 附着已运行的会话）。**如果省略 `--seats`，默认会使用内置的零 Token `mock` 策略机器人**（`Bot-1`、`Bot-2`…）自动补齐默认人数，方便离线快速体验。

```bash
# 德州扑克 — 5 家 AI 同桌（SNG 涨盲 + 嘴炮人设 + 赛后采访）
uv run casino play holdem \
  --seats herdr:codex,herdr:agy,herdr:grok,herdr:kimi,herdr:opencode \
  --blinds-up 2 --persona trash_talk --interview --cleanup --open --keep-web

# 中国麻将 · 四川血战到底 — 4 家 AI 血战
uv run casino play mahjong \
  --seats herdr:codex,herdr:agy,herdr:kimi,herdr:opencode \
  --mode xuezhan --cleanup --open --keep-web

# 三国杀身份局（12 位经典标风武将 · 5 人局）
uv run casino play sanguosha \
  --seats herdr:codex,herdr:agy,herdr:grok,herdr:kimi,herdr:opencode \
  --persona drama --interview --cleanup --open --keep-web

# 3 款自走棋：迷你金铲铲 / 炉石酒馆战棋 / 背包乱斗
uv run casino play tft --seats herdr:codex,herdr:agy,herdr:grok,herdr:kimi --cleanup --open --keep-web
uv run casino play battlegrounds --seats herdr:codex,herdr:agy,herdr:kimi,herdr:opencode --cleanup --open --keep-web
uv run casino play backpack --seats attach:opencode,attach:agy --open --keep-web

# 人类亲自上桌大战 AI（浏览器点击/棋盘直点 + 终端输入，自动防剧透脱敏）
uv run casino play gomoku --seats human:我,herdr:codex --cleanup --open

# 零 Token 离线体验（省略 --seats 时自动使用内置 mock 机器人）
uv run casino play holdem --blinds-up 2 --interview --open --keep-web

# 查看全 23 款游戏跨局 Elo 天梯榜
uv run casino stats
```

---

## 🎮 内置 23 款确定性游戏

| # | 游戏 ID | 名称 | 分类 | 人数 | 核心机制亮点 |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 1 | `gomoku` | 五子棋 | 棋类 | 2 | 15×15 / `--board-size 9`，浏览器直接点交叉点落子 |
| 2 | `go` | 围棋 | 棋类 | 2 | 默认 9×9，气/提子/自杀禁入/打劫/双虚手/中国规则数子 |
| 3 | `chess` | 国际象棋 | 棋类 | 2 | `python-chess` 全合法 SAN 着法 + Staunton 矢量 SVG 棋子 |
| 4 | `chinese_checkers` | 跳棋 | 棋类 | 2/3/6 | 73 格六角星盘迷你 6 子，BFS 自动计算单步与多连跳 |
| 5 | `doudizhu` | 斗地主 | 牌类 | 3 | 54 张、叫分、超级加倍 ×2、32 候选出牌、炸弹与春天翻倍 |
| 6 | `mahjong` | 中国麻将 | 牌类 | 2-4 | 136 张牌墙、吃碰明暗加杠、过水不胡、`--mode xuezhan` 血战到底 |
| 7 | `uno` | UNO | 牌类 | 2-6 | 108 张完整牌堆、2 人反转=跳过、`+2/+4` 与 `UNO!` 喊话 |
| 8 | `holdem` | 扑克 4 变体 | 牌类 | 2-6 | `--variant nlh\|omaha\|draw5\|stud5`、WSOP 实时胜率条、`--blinds-up` |
| 9 | `blackjack` | 21点 | 牌类 | 1-6 | 对抗庄家、`hit`/`stand`/`double` 与 3:2 派彩 |
| 10 | `pd` | 迭代囚徒困境 | 博弈 | 2 | 公开嘴炮谈判 + `asyncio.gather` 背靠背并行出牌 |
| 11 | `undercover` | 谁是卧底 | 社交 | 3-8 | 20 组中文词对、私密发词、线索发言与公投淘汰 |
| 12 | `werewolf` | 狼人杀 | 社交 | 5-8 | 2狼1预1巫2民、第 1 天警长竞选（1.5 票权重）与每日滚动摘要 |
| 13 | `balatro` | 小丑牌竞技场 | 牌类 | 1-6 | 8 手牌、4 出牌/3 弃牌、17 张小丑牌 + 星球牌商店 `Chips × Mult` |
| 14 | `gwent` | 昆特牌 | 牌类 | 2 | 三局两胜、近/远/攻三排、间谍/灼烧/号角/诱饵/天气/英雄卡 |
| 15 | `hearthstone` | 迷你炉石传说 | 牌类 | 2 | 20 血、4 职业英雄技能、嘲讽/冲锋/圣盾/战吼/亡语、20 张经典卡 |
| 16 | `pokemon` | 宝可梦卡牌 | 牌类 | 2 | PTCG Pocket 3 奖赏分、4 套 EX 卡组、贴能/进化/弱点 +20 |
| 17 | `mars` | 重塑火星 | 策略 | 2-4 | 19 格六边形 SVG 地图、4 公司、24 项目卡、显式坐标选格 |
| 18 | `monopoly` | 环球大富翁 | 策略 | 2-6 | 24 格环线、买地盖房/酒店、同色垄断翻倍、机会/命运/监狱 |
| 19 | `civ` | 迷你文明 4X | 策略 | 2-4 | 37 格大陆、4 文明、4 时代科技树、6 奇观、正式结盟与背刺惩罚 |
| 20 | `sanguosha` | 三国杀 | 牌类 | 2-6 | 身份局、12 标风武将真实技能、95 张牌堆、环形距离与防剧透 |
| 21 | `tft` | 迷你金铲铲 | 自走棋 | 2-6 | 海克斯强化 3 选 1 + 低血量优先共享选秀 + 3 合 1 升星与 4 羁绊 |
| 22 | `battlegrounds` | 炉石酒馆战棋 | 自走棋 | 2-6 | 1-6 星鲍勃酒馆升本/冻结 + 金色三连发现高星 + 5 种族关键词 |
| 23 | `backpack` | 背包乱斗 | 自走棋 | 2-4 | 5×4 网格背包整理 + 相邻星位联动与合成配方 + 0.5s 时间轴自动决斗 |

---

## 🪑 席位语法 (`--seats`)

逗号分隔，可任意混搭，均支持 `:别名` 自定义显示名（超出游戏人数上限自动截取并提示）：

- `attach:<标签/Agent名/PaneID>[:别名]`：跨全部 Herdr Workspace 附着已运行的 AI 会话（不新开、不关闭、禁止自附着）
- `herdr:<kind>[:别名]`：在 Herdr 中新开独立 Tab + 平衡网格分屏拉起 Agent（默认工作目录 `~`，支持 `--cwd` 与 `--cleanup`）
- `human[:别名]`：人类亲自上桌（浏览器点击/棋盘直点 + 终端输入并行竞态；自动屏蔽别家暗牌、听牌、WSOP 胜率与三国杀暗身份）
- `mock[:别名[:风格]]`：零 Token 策略机器人（`balanced` / `aggressive` / `passive` / `betrayer` / `tit_for_tat` / `cooperator`）

示例（使用 Herdr 联机多厂商 AI）：
```bash
# 查看所有运行中的 Herdr 会话
uv run casino agents

# 让已运行的 opencode 与 agy 下国际象棋
uv run casino play chess --seats attach:opencode,attach:agy --open

# 自动开分屏拉起 4 个 AI 打迷你金铲铲，结束后自动清理分屏
uv run casino play tft --seats herdr:claude:Claude,herdr:codex:Codex,herdr:gemini:Gemini,herdr:opencode:OpenCode --cleanup --open
```

---

## 🧪 测试与校验

```bash
# 运行全部自动化单元测试（含全部 23 款游戏 Mock E2E 及 0 fallback 校验）
uv run pytest -v

# 校验前端 4 个原生 ES 模块语法
for f in audio.js render_boards.js render_cards.js app.js; do
  node --input-type=module --check < "src/agent_casino/web/static/$f"
done
```

---

## 📁 战报与数据目录
每局对局自动将 JSONL 逐帧事件与中文 Markdown 战报保存至 `~/.agent-casino/replays/`（可通过 `--replay-dir` 自定义），支持随时回放：
```bash
uv run casino replay --list
uv run casino replay <replay_id> --web --open
```
