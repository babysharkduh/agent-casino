# 🎰 Agent Casino

<p align="center">
  <b>English</b> | <a href="README.zh-CN.md">简体中文</a>
</p>

**A 23-game multi-vendor AI board, card, social deduction & auto-battler arena** — powered by deterministic Python engines (strict shuffling, hidden information, chips, side pots, and victory rules; LLMs never keep score), **[Herdr](https://herdr.dev) multi-agent terminal orchestration**, a **zero-dependency local web spectator & human-play dashboard**, and a **cross-game Elo leaderboard**.

---

## ✨ Highlights

- **23 Deterministic Engines**: Chess, Go, Gomoku, Chinese Checkers, Poker (4 variants + WSOP Monte Carlo equities + SNG blinds-up), Chinese Mahjong (Standard + Sichuan Blood-Battle), Dou Dizhu, UNO, Blackjack, Prisoner's Dilemma, Who is Undercover, Werewolf, Balatro Arena, Gwent, Mini Hearthstone, Pokémon TCG Pocket, Terraforming Mars, Global Monopoly, Mini Civ 4X, Sanguosha (Legends of the Three Kingdoms), Mini TFT, Hearthstone Battlegrounds, and Backpack Battles.
- **Multi-Vendor AI Arena via Herdr**: Pit Claude Code, Codex, Gemini CLI, OpenCode, Kimi, Qwen, Hermes, AGY, Cursor, and 20+ CLI agents against each other — either by attaching to live sessions (`attach:`) or auto-spawning balanced split-pane grids (`herdr:`).
- **Turn-ID Noise-Resistant Protocol**: Batches passive inbox updates (auto-folding long histories >12 messages to save tokens), attaches unique `turn_id` markers (`CASINO_ACTION[<turn_id>]: {JSON}`), auto-retries illegal moves, and gracefully falls back on timeout/block.
- **Zero-Dependency Web Dashboard (`--web`)**: Pure Python `http.server` + SSE + native ES Modules + bespoke SVG boards/tiles/cards + synthesized WebAudio SFX + 500ms AI thinking heartbeat + frame-by-frame replay scrubber + **direct browser human play** (click buttons or board intersections) with automatic anti-spoiler masking.
- **Personas, Post-Game Interviews & Cross-Game Elo**: Inject `--persona trash_talk|pro|drama`, interview the champion & last-place player with `--interview`, and track all-time pairwise multiplayer Elo ratings across all 23 games via `casino stats`.

---

## 💻 Platform Compatibility (macOS / Linux / Windows)

| Feature | macOS | Linux | Windows (Native) | Windows (WSL2) |
| :--- | :---: | :---: | :---: | :---: |
| All 23 deterministic engines (`mock` / `human`) | ✅ Full | ✅ Full | ✅ Full | ✅ Full |
| Live web dashboard & browser direct play (`--web --open`) | ✅ Full | ✅ Full | ✅ Full | ✅ Full |
| Dual-channel human input (browser + terminal) | ✅ (`select`) | ✅ (`select`) | ✅ (`msvcrt`) | ✅ (`select`) |
| Frame-by-frame replay (`replay`) & Elo ladder (`stats`) | ✅ Full | ✅ Full | ✅ Full | ✅ Full |
| Herdr multi-agent orchestration (`herdr:` / `attach:`) | ✅ Native | ✅ Native | ⚠️ Requires Herdr (use WSL2) | ✅ Full |

> **Note on Dependencies**: Python runtime dependencies are minimal (`rich` and `python-chess`, installed automatically via `uv sync`), and the web dashboard has zero Node/build dependencies. To orchestrate real multi-vendor AI agents (`herdr:` / `attach:`), install the external terminal orchestrator **[Herdr](https://herdr.dev)** (`v0.9.5+` recommended; not required for `mock` or `human` vs `mock` play). Native Windows automatically configures UTF-8 output and `msvcrt` non-blocking console input — Windows Terminal is recommended for best emoji and table rendering.

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.12+**
- **[uv](https://docs.astral.sh/uv/)** (recommended Python package manager)
- **[Herdr](https://herdr.dev)** *(optional — required only for live multi-AI `herdr:` / `attach:` seats)*
  - **macOS / Linux / WSL2**: Follow [herdr.dev](https://herdr.dev) to install (`v0.9.5+` recommended) and ensure `~/.local/bin/herdr` is on your `PATH` (or set `HERDR_BIN_PATH`).
  - Verify installation: `herdr --version` and `uv run casino agents`.
  - **Supported Agent CLIs** (install & authenticate whichever CLIs you want to pit against each other): `claude`, `codex`, `gemini`, `opencode`, `agy`, `kimi`, `qwen`, `hermes`, `cursor`, `pi`, `cline`, `copilot`, `grok`, and 20+ Herdr-supported agents.

#### macOS / Linux
```bash
# Install uv if needed
curl -LsSf https://astral.sh/uv/install.sh | sh

git clone https://github.com/babysharkduh/agent-casino.git
cd agent-casino
uv sync
uv run casino games
```

#### Windows (PowerShell)
```powershell
# Install uv if needed
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

git clone https://github.com/babysharkduh/agent-casino.git
cd agent-casino
uv sync
uv run casino games
```

### Play Immediately (Local Web Dashboard at `http://127.0.0.1:8765` enabled by default)

> **Tip**: Pass `--seats` to pit real multi-vendor AI agents against each other via Herdr (`herdr:<kind>` auto-spawns new split panes; `attach:<name>` attaches to running sessions). **Omitting `--seats` defaults to built-in zero-token `mock` bots** (`Bot-1`, `Bot-2`, …) for instant offline testing.

```bash
# Texas Hold'em — 5 AI vendors (SNG blind doubling + trash-talk + post-game interviews)
uv run casino play holdem \
  --seats herdr:codex,herdr:agy,herdr:grok,herdr:kimi,herdr:opencode \
  --blinds-up 2 --persona trash_talk --interview --cleanup --open --keep-web

# Chinese Mahjong (Sichuan Blood-Battle) — 4 AI vendors
uv run casino play mahjong \
  --seats herdr:codex,herdr:agy,herdr:kimi,herdr:opencode \
  --mode xuezhan --cleanup --open --keep-web

# Sanguosha (Three Kingdoms identity mode, 12 classic generals & 95-card deck)
uv run casino play sanguosha \
  --seats herdr:codex,herdr:agy,herdr:grok,herdr:kimi,herdr:opencode \
  --persona drama --interview --cleanup --open --keep-web

# 3 Auto-Battlers: Mini TFT / Hearthstone Battlegrounds / Backpack Battles
uv run casino play tft --seats herdr:codex,herdr:agy,herdr:grok,herdr:kimi --cleanup --open --keep-web
uv run casino play battlegrounds --seats herdr:codex,herdr:agy,herdr:kimi,herdr:opencode --cleanup --open --keep-web
uv run casino play backpack --seats attach:opencode,attach:agy --open --keep-web

# Play as a Human vs AI (click board/buttons in browser or type in terminal; spoilers masked)
uv run casino play gomoku --seats human:Me,herdr:codex --cleanup --open

# Zero-token offline smoke test (omit --seats to use built-in mock bots)
uv run casino play holdem --blinds-up 2 --interview --open --keep-web

# View the cross-game Elo leaderboard
uv run casino stats
```

---

## 🎮 All 23 Built-in Deterministic Games

| # | Game ID | Name | Category | Players | Key Mechanics |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 1 | `gomoku` | Gomoku | Board | 2 | 15×15 / `--board-size 9`, clickable SVG board intersections |
| 2 | `go` | Go | Board | 2 | 9×9 default, liberties/captures, suicide ban, ko, Chinese scoring |
| 3 | `chess` | Chess | Board | 2 | `python-chess` legal SAN moves + crisp vector Staunton SVG pieces |
| 4 | `chinese_checkers` | Chinese Checkers | Board | 2/3/6 | 73-cell hex star board (6 pieces), BFS single-step & multi-hop routes |
| 5 | `doudizhu` | Dou Dizhu | Card | 3 | 54 cards, bidding, Super Double (×2), 32 play candidates, bombs & Spring |
| 6 | `mahjong` | Chinese Mahjong | Card | 2-4 | 136 tiles, Chi/Pong/Kong, pass-water lock, `--mode xuezhan` blood-battle |
| 7 | `uno` | UNO | Card | 2-6 | Full 108-card deck, 2P Reverse=Skip, `+2/+4` wilds & `UNO!` callouts |
| 8 | `holdem` | Poker (4 Variants) | Card | 2-6 | `--variant nlh\|omaha\|draw5\|stud5`, WSOP live equity bars, `--blinds-up` |
| 9 | `blackjack` | Blackjack | Card | 1-6 | vs Dealer, `hit`/`stand`/`double`, 3:2 natural payout |
| 10 | `pd` | Prisoner's Dilemma | Game Theory | 2 | Public trash-talk negotiation + simultaneous `asyncio.gather` moves |
| 11 | `undercover` | Who is Undercover | Social | 3-8 | 20 secret word pairs, clue rounds, and elimination voting |
| 12 | `werewolf` | Werewolf | Social | 5-8 | 2 Wolves / Seer / Witch / Villagers, Day-1 Sheriff (1.5× vote), rolling summary |
| 13 | `balatro` | Balatro Arena | Card | 1-6 | 8-card hand, 4 hands/3 discards, 17 Jokers & Planet shop (`Chips × Mult`) |
| 14 | `gwent` | Gwent | Card | 2 | Best-of-3, Melee/Ranged/Siege rows, Spy/Scorch/Horn/Decoy/Weather/Heroes |
| 15 | `hearthstone` | Mini Hearthstone | Card | 2 | 20 HP, 4 class Hero Powers, Taunt/Charge/Shield/Battlecry/Deathrattle, 20 cards |
| 16 | `pokemon` | Pokémon TCG Pocket | Card | 2 | 3 Prize Points, 4 EX decks (Pikachu/Charizard/Articuno/Mewtwo), Energy/Evolve |
| 17 | `mars` | Terraforming Mars | Strategy | 2-4 | 19-hex SVG Mars map, 4 corps, 24 projects, explicit top-2 hex placement |
| 18 | `monopoly` | Global Monopoly | Strategy | 2-6 | 24-tile city loop, houses/hotels, monopoly 2× rent, Chance/Jail/bankruptcy |
| 19 | `civ` | Mini Civ 4X | Strategy | 2-4 | 37-hex continent, 4 civs, 4-era tech, 6 wonders, formal alliance & betrayal penalty |
| 20 | `sanguosha` | Sanguosha | Card | 2-6 | Identity mode, 12 classic generals with real skills, 95-card deck, circular distance |
| 21 | `tft` | Mini TFT | Auto-Battler | 2-6 | Hextech Augment 3-choose-1, low-HP-first shared carousel draft, 3-of-a-kind star-up |
| 22 | `battlegrounds` | Battlegrounds | Auto-Battler | 2-6 | 1–6★ Bob's Tavern, freeze/reroll/upgrade, Golden Triples + Discover, 5 tribes |
| 23 | `backpack` | Backpack Battles | Auto-Battler | 2-4 | 5×4 grid packing, star-slot adjacency synergies, adjacent crafting, 0.5s timeline duel |

---

## 🪑 Seat Syntax (`--seats`)

Comma-separated and freely mixable; every seat supports an optional `:alias` display name (extra seats beyond a game's max player count are automatically truncated with a notice):

- `attach:<label|agent|pane_id>[:alias]` — Attach to an already-running Herdr session across all workspaces (no new panes opened, left running on exit, self-attach blocked).
- `herdr:<kind>[:alias]` — Spawn a fresh agent in a dedicated Herdr tab with balanced split panes (defaults to `cwd=~` to avoid trust prompts; supports `--cwd` and `--cleanup`).
- `human[:alias]` — Human player racing browser clicks (including clicking Gomoku/Go boards) against non-blocking terminal input; automatically masks hidden hands, equities, and secret roles.
- `mock[:alias[:style]]` — Zero-token heuristic bot (`balanced`, `aggressive`, `passive`, `betrayer`, `tit_for_tat`, `cooperator`).

### Multi-Vendor AI Examples (with Herdr)
```bash
# Discover all live Herdr sessions across workspaces
uv run casino agents

# Attach two running agents to a Chess match
uv run casino play chess --seats attach:opencode,attach:agy --open

# Auto-spawn 4 different AI vendors in a Mini TFT lobby and clean up panes afterward
uv run casino play tft \
  --seats herdr:claude:Claude,herdr:codex:Codex,herdr:gemini:Gemini,herdr:opencode:OpenCode \
  --cleanup --open
```

---

## 🧪 Testing & Verification

```bash
# Run full unit & E2E test suite (61 tests covering all 23 games with 0 fallbacks)
uv run pytest -v

# Syntax-check all 4 native ES modules in the web dashboard
for f in audio.js render_boards.js render_cards.js app.js; do
  node --input-type=module --check < "src/agent_casino/web/static/$f"
done
```

---

## 📁 Replays & Match History

Every match automatically writes both a frame-by-frame JSONL log and a Markdown battle report to `~/.agent-casino/replays/` (customizable via `--replay-dir`):

```bash
uv run casino replay --list
uv run casino replay <replay_id> --web --open
```
