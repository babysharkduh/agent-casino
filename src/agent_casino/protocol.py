"""Turn-ID anti-noise action protocol for LLM & Herdr agent seats."""

from __future__ import annotations

import json
import re
import secrets
from dataclasses import dataclass
from typing import Any

ACTION_PREFIX = "CASINO_ACTION"

# Strip CSI, OSC, and simple 2-byte ANSI escape sequences.
_ANSI_RE = re.compile(
    r"\x1B(?:"
    r"\[[0-?]*[ -/]*[@-~]"
    r"|\][^\x07\x1B]*(?:\x07|\x1B\\)"
    r"|[@-Z\\-_]"
    r")"
)
# Match canonical `CASINO_ACTION[turn_id]:` as well as Markdown-TUI-stripped variants
# (e.g. OpenCode strips `[...]` -> `CASINO_ACTIONR10S19-5c71: {...}`) and full-width colons.
_TURN_MARKER_RE = re.compile(
    r"CASINO_ACTION(?:\s*[\[\(]\s*([^\]\)\s:：]+)\s*[\]\)]|\s*([A-Za-z0-9_-]{3,40}))\s*[:：]"
)
_EXAMPLE_HINTS = (
    "格式:",
    "格式：",
    "示例",
    "example",
    "输出格式",
    "最后一行必须输出",
    "must output",
    "template",
)


@dataclass(slots=True)
class ParsedAction:
    turn_id: str
    action: dict[str, Any]
    thought: str
    raw_json: str


def generate_turn_id(round_no: int = 1, step_no: int = 1) -> str:
    """Create a short collision-resistant Turn-ID."""
    nonce = secrets.token_hex(2)
    return f"R{round_no}S{step_no}-{nonce}"


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences and normalize carriage returns."""
    cleaned = _ANSI_RE.sub("", text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    return cleaned


def format_action_line(turn_id: str, payload: dict[str, Any]) -> str:
    """Format a canonical action line."""
    return f"{ACTION_PREFIX}[{turn_id}]: {json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}"


def build_turn_prompt(
    *,
    turn_id: str,
    inbox_messages: list[str],
    prompt_body: str,
    schema_hint: str,
    retry_feedback: str | None = None,
) -> str:
    """Assemble the complete prompt sent to an agent seat."""
    sections: list[str] = []
    if inbox_messages:
        sections.append("【此前牌桌动态（未读汇总）】\n" + "\n".join(f"- {m}" for m in inbox_messages))
    sections.append(prompt_body.strip())
    if retry_feedback:
        sections.append(f"【上一次动作纠错】\n{retry_feedback}\n请重新决策并输出合法 JSON。")
    sections.append(
        "【回复要求】\n"
        "你可以先简短写出你的局势分析与内心想法（观战大屏可见），"
        f"最后一行必须严格以 `{ACTION_PREFIX}[{turn_id}]: ` 开头并紧跟单行合法 JSON。\n"
        f"JSON 结构说明：{schema_hint}"
    )
    return "\n\n".join(sections)


def _extract_balanced_json(text: str, start_idx: int) -> tuple[str, int] | None:
    """Extract the first balanced JSON object starting at or after start_idx."""
    i = start_idx
    n = len(text)
    while i < n and text[i] in " \t":
        i += 1
    if i >= n or text[i] != "{":
        return None
    depth = 0
    in_string = False
    escaped = False
    for j in range(i, n):
        ch = text[j]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[i : j + 1], j + 1
    return None


def _is_prompt_example_line(cleaned: str, match_start: int, raw_json: str) -> bool:
    """Detect echoed prompt instructions or placeholder templates."""
    line_start = cleaned.rfind("\n", 0, match_start) + 1
    prefix = cleaned[line_start:match_start].strip().lower()
    if any(hint in prefix for hint in _EXAMPLE_HINTS):
        return True
    if "`" in prefix or "严格以" in prefix or "开头" in prefix:
        return True
    if "<" in raw_json and ">" in raw_json:
        return True
    if "..." in raw_json:
        return True
    return False


def _extract_thought(cleaned: str, match_start: int, turn_id: str) -> str:
    """Extract readable inner monologue before the matched action line."""
    # Look backwards to the end of any echoed prompt block if present.
    window = cleaned[:match_start]
    marker_anchors = (
        f"最后一行必须严格以 `{ACTION_PREFIX}[{turn_id}]: `",
        "JSON 结构说明：",
    )
    cut = 0
    for anchor in marker_anchors:
        idx = window.rfind(anchor)
        if idx != -1:
            nl = window.find("\n", idx)
            cut = max(cut, nl + 1 if nl != -1 else len(window))
    snippet = window[cut:].strip()
    # Keep last 600 chars of non-empty lines, filtering out TUI prompt box borders & status chrome.
    lines: list[str] = []
    for ln in snippet.splitlines():
        s = ln.strip()
        if not s or _TURN_MARKER_RE.search(s):
            continue
        if s.startswith(("┃", "│", "╹", "▀", "▣", "+ Thought:")):
            continue
        lines.append(s)
    thought = "\n".join(lines[-8:]).strip()
    if len(thought) > 500:
        thought = thought[-500:]
    return thought


def parse_turn_action(raw_text: str, turn_id: str) -> ParsedAction | None:
    """Parse the LAST valid JSON action matching the exact turn_id.

    - Strips ANSI escape codes.
    - Handles both `CASINO_ACTION[turn_id]: {...}` and Markdown-stripped `CASINO_ACTION<turn_id>: {...}`.
    - Ignores actions from previous turns (mismatched turn_id).
    - Skips prompt instruction / placeholder lines.
    - Returns the last valid JSON dict for the current turn_id.
    """
    cleaned = strip_ansi(raw_text)
    last_valid: ParsedAction | None = None

    for match in _TURN_MARKER_RE.finditer(cleaned):
        found_id = (match.group(1) or match.group(2) or "").strip()
        if found_id != turn_id:
            continue
        extracted = _extract_balanced_json(cleaned, match.end())
        if extracted is None:
            continue
        raw_json, _end_pos = extracted
        if _is_prompt_example_line(cleaned, match.start(), raw_json):
            continue
        try:
            obj = json.loads(raw_json)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        thought = _extract_thought(cleaned, match.start(), turn_id)
        last_valid = ParsedAction(
            turn_id=turn_id,
            action=obj,
            thought=thought,
            raw_json=raw_json,
        )

    return last_valid
