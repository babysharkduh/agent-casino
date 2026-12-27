"""Herdr CLI adapter: multi-workspace discovery, Codex update-banner auto-skip, and balanced grids."""

from __future__ import annotations

import asyncio
import json
import math
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .protocol import ParsedAction, parse_turn_action, strip_ansi

SUPPORTED_HERDR_KINDS: tuple[str, ...] = (
    "pi",
    "claude",
    "codex",
    "gemini",
    "cursor",
    "devin",
    "agy",
    "cline",
    "omp",
    "mastracode",
    "opencode",
    "copilot",
    "kimi",
    "kiro",
    "droid",
    "amp",
    "grok",
    "hermes",
    "kilo",
    "qodercli",
    "qwen",
    "letta",
    "maki",
    "muse",
)

# Strictly harmless update prompts (e.g. Codex CLI "Update available ... esc to skip").
# Never match trust, login, auth, or dangerous command approval prompts!
_DANGEROUS_PROMPT_KEYWORDS = (
    "trust this folder",
    "do you trust",
    "sign in",
    "log in",
    "login",
    "authenticate",
    "api key",
    "allow execution",
    "dangerous",
    "permission",
    "approve",
)


def is_harmless_update_prompt(screen_text: str) -> bool:
    """Confirm screen tail is strictly a harmless version-update banner skippable via Esc."""
    low = strip_ansi(screen_text).lower()
    if not low.strip():
        return False
    if any(bad in low for bad in _DANGEROUS_PROMPT_KEYWORDS):
        return False
    has_update = (
        "update available" in low
        or "new version" in low
        or "upgrade available" in low
        or "release notes" in low
    )
    has_skip_esc = (
        "esc" in low
        and any(tok in low for tok in ("skip", "dismiss", "cancel", "later", "ignore", "continue", "not now"))
    )
    return has_update and has_skip_esc


class HerdrError(RuntimeError):
    """Base error for Herdr CLI operations."""


class AgentBlockedError(HerdrError):
    """Raised when Herdr reports agent_blocked."""


class AgentPromptStalledError(HerdrError):
    """Raised when prompt stalled even after grace polling."""


@dataclass(slots=True)
class HerdrTarget:
    pane_id: str
    agent_name: str = ""
    agent_kind: str = ""
    workspace_id: str = ""
    tab_id: str = ""
    tab_label: str = ""
    terminal_title: str = ""
    status: str = ""
    source: str = ""

    @property
    def prompt_target(self) -> str:
        return self.pane_id or self.agent_name


def find_herdr_bin() -> str:
    env_bin = os.environ.get("HERDR_BIN_PATH")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    found = shutil.which("herdr")
    if found:
        return found
    local = Path.home() / ".local" / "bin" / ("herdr.exe" if os.name == "nt" else "herdr")
    if local.is_file():
        return str(local)
    raise HerdrError("未找到 herdr 可执行文件，请先安装 Herdr 并加入 PATH（Windows 推荐在 WSL2 下使用 Herdr 多 Agent 模式）。")


def _parse_cli_records(output: str) -> list[dict[str, str]]:
    """Parse Herdr 0.9+ `{"result": {...}}` JSON envelopes or tabular CLI output."""
    text = strip_ansi(output).strip()
    if not text:
        return []
    if text[0] in "[{":
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                inner = data.get("result")
                if isinstance(inner, (dict, list)):
                    data = inner
            if isinstance(data, dict):
                for key in ("agents", "tabs", "panes", "workspaces", "items", "data"):
                    if isinstance(data.get(key), list):
                        data = data[key]
                        break
                else:
                    data = [data]
            if isinstance(data, list):
                out_rows: list[dict[str, str]] = []
                for item in data:
                    if not isinstance(item, dict):
                        continue
                    row: dict[str, str] = {}
                    for k, v in item.items():
                        if v is None:
                            continue
                        if isinstance(v, (str, int, float, bool)):
                            row[str(k).lower()] = str(v)
                        elif k == "agent_session" and isinstance(v, dict):
                            if v.get("agent"):
                                row["session_agent"] = str(v["agent"])
                    out_rows.append(row)
                return out_rows
        except json.JSONDecodeError:
            pass

    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []

    header_parts = re.split(r"\s{2,}|\t", lines[0].strip())
    if len(header_parts) >= 2 and any(
        tok in header_parts[0].lower() for tok in ("id", "pane", "name", "agent", "tab", "label", "workspace")
    ):
        headers = [re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_") for h in header_parts]
        records: list[dict[str, str]] = []
        for ln in lines[1:]:
            if set(ln.strip()) <= {"-", "=", "─", "━", " "}:
                continue
            cols = re.split(r"\s{2,}|\t", ln.strip())
            row = {"_raw": ln.strip()}
            for idx, col in enumerate(cols):
                key = headers[idx] if idx < len(headers) else f"col_{idx}"
                row[key] = col.strip()
            records.append(row)
        return records

    records = []
    for ln in lines:
        rec: dict[str, str] = {"_raw": ln.strip()}
        for m in re.finditer(r"([A-Za-z0-9_-]+)=([^\s,]+)", ln):
            rec[m.group(1).lower()] = m.group(2)
        pane_m = re.search(r"\b(w[0-9]+:p[A-Za-z0-9]+|pane[-_][A-Za-z0-9_-]+|%[0-9]+)\b", ln)
        if pane_m and "pane_id" not in rec:
            rec["pane_id"] = pane_m.group(1)
        records.append(rec)
    return records


def _extract_id(text: str, prefix_hint: str = "pane") -> str:
    cleaned = strip_ansi(text).strip()
    if not cleaned:
        return ""
    if cleaned[0] == "{":
        try:
            obj = json.loads(cleaned)
            res = obj.get("result") if isinstance(obj, dict) else None
            if isinstance(res, dict):
                for nested_key in ("pane", "root_pane", "move_result"):
                    sub = res.get(nested_key)
                    if isinstance(sub, str) and sub:
                        return sub
                    if isinstance(sub, dict):
                        for k in ("pane_id", "id"):
                            if sub.get(k):
                                return str(sub[k])
                        if isinstance(sub.get("pane"), dict) and sub["pane"].get("pane_id"):
                            return str(sub["pane"]["pane_id"])
                for k in ("pane_id", "id", "tab_id"):
                    if isinstance(res.get(k), str) and res[k]:
                        return str(res[k])
            if isinstance(obj, dict):
                for k in ("pane_id", "id", "pane", "tab_id"):
                    if isinstance(obj.get(k), str) and obj[k]:
                        return str(obj[k])
        except json.JSONDecodeError:
            pass
    for pattern in (
        r"(?:pane_id|pane|id)\s*[:=]\s*\"?([A-Za-z0-9_%:-]+)\"?",
        r"\b(w[0-9]+:p[A-Za-z0-9]+)\b",
        r"\b(pane[-_][A-Za-z0-9_-]+)\b",
        r"\b(tab[-_][A-Za-z0-9_-]+)\b",
        r"(%[0-9]+)",
    ):
        m = re.search(pattern, cleaned, re.IGNORECASE)
        if m:
            return m.group(1)
    first_tok = cleaned.splitlines()[-1].strip().split()
    return first_tok[-1] if first_tok else ""


class HerdrClient:
    """Async wrapper around the local `herdr` CLI with cross-workspace scanning."""

    def __init__(self, binary: str | None = None) -> None:
        self._binary = binary

    @property
    def binary(self) -> str:
        if not self._binary:
            self._binary = find_herdr_bin()
        return self._binary

    async def run(self, *args: str, timeout: float = 30.0) -> tuple[int, str, str]:
        proc = await asyncio.create_subprocess_exec(
            self.binary,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            raise HerdrError(f"herdr {' '.join(args)} 超时 ({timeout}s)")
        return (
            proc.returncode or 0,
            stdout_b.decode("utf-8", errors="replace"),
            stderr_b.decode("utf-8", errors="replace"),
        )

    async def list_workspaces(self) -> list[dict[str, str]]:
        rc, out, _ = await self.run("workspace", "list")
        return _parse_cli_records(out) if rc == 0 else []

    async def list_agents(self) -> list[dict[str, str]]:
        rc, out, _ = await self.run("agent", "list")
        return _parse_cli_records(out) if rc == 0 else []

    async def list_tabs(self, workspace_id: str | None = None) -> list[dict[str, str]]:
        args = ["tab", "list"]
        if workspace_id:
            args.extend(["--workspace", workspace_id])
        rc, out, _ = await self.run(*args)
        return _parse_cli_records(out) if rc == 0 else []

    async def list_panes(self, workspace_id: str | None = None) -> list[dict[str, str]]:
        args = ["pane", "list"]
        if workspace_id:
            args.extend(["--workspace", workspace_id])
        rc, out, _ = await self.run(*args)
        return _parse_cli_records(out) if rc == 0 else []

    async def discover_live_agents(self) -> list[HerdrTarget]:
        """Scan ALL workspaces (`herdr workspace list` -> per-workspace tabs/panes) joined with `herdr agent list`."""
        workspaces, agents = await asyncio.gather(
            self.list_workspaces(),
            self.list_agents(),
        )
        ws_ids: list[str] = []
        for ws in workspaces:
            wid = ws.get("workspace_id") or ws.get("id") or ""
            if wid and wid not in ws_ids:
                ws_ids.append(wid)

        tabs: list[dict[str, str]] = []
        panes: list[dict[str, str]] = []
        if ws_ids:
            tab_lists, pane_lists = await asyncio.gather(
                asyncio.gather(*(self.list_tabs(wid) for wid in ws_ids)),
                asyncio.gather(*(self.list_panes(wid) for wid in ws_ids)),
            )
            for tl in tab_lists:
                tabs.extend(tl)
            for pl in pane_lists:
                panes.extend(pl)
        else:
            tabs, panes = await asyncio.gather(self.list_tabs(), self.list_panes())

        tab_labels: dict[str, str] = {}
        for t in tabs:
            tid = t.get("tab_id") or t.get("id") or t.get("tab") or ""
            lbl = t.get("label") or t.get("title") or t.get("name") or ""
            if tid:
                tab_labels[tid] = lbl

        by_pane: dict[str, HerdrTarget] = {}
        for p in panes:
            pid = p.get("pane_id") or p.get("id") or p.get("pane") or ""
            if not pid:
                continue
            tid = p.get("tab_id") or p.get("tab") or ""
            wid = p.get("workspace_id") or (pid.split(":", 1)[0] if ":" in pid else "")
            by_pane[pid] = HerdrTarget(
                pane_id=pid,
                agent_name=p.get("name") or p.get("agent_name") or "",
                agent_kind=p.get("agent") or p.get("kind") or p.get("session_agent") or "",
                workspace_id=wid,
                tab_id=tid,
                tab_label=p.get("label") or tab_labels.get(tid, ""),
                terminal_title=p.get("terminal_title_stripped") or p.get("terminal_title") or p.get("title") or "",
                status=p.get("agent_status") or p.get("status") or p.get("state") or "",
                source="pane",
            )

        for a in agents:
            pid = a.get("pane_id") or a.get("pane") or a.get("id") or ""
            name = a.get("name") or a.get("agent_name") or ""
            kind = a.get("agent") or a.get("kind") or a.get("type") or a.get("session_agent") or ""
            tid = a.get("tab_id") or a.get("tab") or ""
            wid = a.get("workspace_id") or (pid.split(":", 1)[0] if ":" in pid else "")
            status = a.get("agent_status") or a.get("status") or a.get("state") or ""
            title = a.get("terminal_title_stripped") or a.get("terminal_title") or ""
            if pid and pid in by_pane:
                tgt = by_pane[pid]
                tgt.agent_name = name or tgt.agent_name
                tgt.agent_kind = kind or tgt.agent_kind
                tgt.workspace_id = wid or tgt.workspace_id
                tgt.status = status or tgt.status
                tgt.terminal_title = title or tgt.terminal_title
                if tid and not tgt.tab_id:
                    tgt.tab_id = tid
                if tid and not tgt.tab_label:
                    tgt.tab_label = tab_labels.get(tid, "")
                tgt.source = "agent+pane"
            else:
                key = pid or name or kind
                if key:
                    by_pane[key] = HerdrTarget(
                        pane_id=pid,
                        agent_name=name,
                        agent_kind=kind,
                        workspace_id=wid,
                        tab_id=tid,
                        tab_label=a.get("label") or tab_labels.get(tid, ""),
                        terminal_title=title,
                        status=status,
                        source="agent",
                    )

        return list(by_pane.values())

    async def discover_targets(self) -> list[HerdrTarget]:
        return await self.discover_live_agents()

    async def resolve_attach_target(self, query: str) -> HerdrTarget:
        """Match a running Herdr session across all workspaces and forbid self-attach."""
        current_pane = os.environ.get("HERDR_PANE_ID", "").strip()
        if current_pane and query.strip() == current_pane:
            raise HerdrError(f"禁止自附着当前所在 Pane ($HERDR_PANE_ID={current_pane})。")

        targets = await self.discover_live_agents()
        q = query.strip().lower()

        def score(t: HerdrTarget) -> tuple[int, int]:
            is_agent = 1 if (t.agent_kind or t.agent_name) else 0
            is_ready = 1 if t.status.lower() in ("idle", "done") else 0
            exact_fields = [t.pane_id, t.agent_name, t.agent_kind, t.tab_label]
            if any(f.lower() == q for f in exact_fields if f):
                return (3 + is_agent, is_ready)
            partial_fields = [t.pane_id, t.agent_name, t.agent_kind, t.tab_label, t.terminal_title]
            if any(q in f.lower() for f in partial_fields if f):
                return (1 + is_agent, is_ready)
            return (0, 0)

        ranked = sorted(
            ((score(t), t) for t in targets if score(t)[0] > 0),
            key=lambda x: x[0],
            reverse=True,
        )
        if not ranked:
            raise HerdrError(
                f"未在 Herdr 全部 Workspace 中找到匹配 '{query}' 的运行中会话（已联合检查 workspace/agent/tab/pane 列表）。"
            )

        best = ranked[0][1]
        if current_pane and best.pane_id and best.pane_id == current_pane:
            non_self = [t for _, t in ranked if t.pane_id != current_pane]
            if non_self:
                return non_self[0]
            raise HerdrError(
                f"匹配到的会话 '{best.agent_name or best.agent_kind or best.pane_id}' 正是当前所在 Pane ($HERDR_PANE_ID={current_pane})，禁止自附着。"
            )
        return best

    async def _start_agent_when_ready(
        self,
        agent_name: str,
        kind: str,
        pane_id: str,
        tab_label: str,
        start_timeout_ms: int = 60000,
        shell_ready_grace_sec: float = 15.0,
    ) -> HerdrTarget:
        """Start an agent in a fresh shell pane with .zshrc retry + safe Codex update-popup Esc skip."""
        deadline = asyncio.get_running_loop().time() + shell_ready_grace_sec
        esc_sent = False
        while True:
            rc, out, err = await self.run(
                "agent", "start", agent_name,
                "--kind", kind,
                "--pane", pane_id,
                "--timeout", str(start_timeout_ms),
                timeout=(start_timeout_ms / 1000.0) + 15.0,
            )
            if rc == 0:
                return HerdrTarget(
                    pane_id=pane_id,
                    agent_name=agent_name,
                    agent_kind=kind,
                    tab_label=tab_label,
                    status="idle",
                    source="spawned",
                )
            combined = f"{out}\n{err}"
            low = combined.lower()
            last_err = err.strip() or out.strip()

            # Safe auto-skip ONLY for harmless version-update prompts (e.g. Codex "Update available ... esc to skip").
            if "agent_blocked" in low and not esc_sent:
                tail = await self.read_pane_tail(pane_id, lines=30)
                if is_harmless_update_prompt(tail):
                    esc_sent = True
                    await self.run("pane", "send-keys", pane_id, "escape", timeout=10.0)
                    # Wait for agent to settle into idle after dismissing the update banner.
                    rc_w, _ow, _ew = await self.run(
                        "agent", "wait", pane_id, "--until", "idle", "--until", "done", "--timeout", "15000",
                        timeout=20.0,
                    )
                    if rc_w == 0:
                        return HerdrTarget(
                            pane_id=pane_id,
                            agent_name=agent_name,
                            agent_kind=kind,
                            tab_label=tab_label,
                            status="idle",
                            source="spawned",
                        )
                    continue

            is_busy = "agent_pane_busy" in low or "not an available shell" in low
            if is_busy and asyncio.get_running_loop().time() < deadline:
                await asyncio.sleep(0.6)
                continue
            raise HerdrError(f"在 Pane {pane_id} 启动 {kind} ({agent_name}) 失败: {last_err}")

    async def spawn_balanced_grid(
        self,
        agent_specs: list[tuple[str, str]],
        tab_label: str,
        cwd: str | None = None,
        start_timeout_ms: int = 60000,
    ) -> list[HerdrTarget]:
        """Create a dedicated tab with a balanced pane grid in the active workspace and launch agents."""
        work_dir = str(Path(cwd).expanduser()) if cwd else str(Path.home())
        n = len(agent_specs)
        if n == 0:
            return []

        tab_cmd = ["tab", "create", "--cwd", work_dir, "--label", tab_label, "--focus"]
        ws_id = os.environ.get("HERDR_WORKSPACE_ID", "").strip()
        if ws_id:
            tab_cmd.extend(["--workspace", ws_id])

        rc, out, err = await self.run(*tab_cmd)
        if rc != 0:
            raise HerdrError(f"创建 Herdr Tab 失败: {err.strip() or out.strip()}")
        first_pane = _extract_id(out, "pane")
        if not first_pane:
            panes = await self.list_panes(ws_id or None)
            first_pane = panes[-1].get("pane_id") or panes[-1].get("id") or "" if panes else ""
        if not first_pane:
            raise HerdrError(f"无法解析新 Tab 的首个 Pane ID: {out.strip()}")

        pane_ids = [first_pane]
        try:
            if n > 1:
                rows = 1 if n <= 2 else math.isqrt(n)
                cols_per_row = [n // rows + (1 if r < n % rows else 0) for r in range(rows)]
                row_roots = [first_pane]
                for _ in range(1, rows):
                    rc, out, err = await self.run(
                        "pane", "split", "--pane", row_roots[-1], "--direction", "down",
                        "--cwd", work_dir, "--no-focus",
                    )
                    if rc != 0:
                        raise HerdrError(f"纵向分屏失败: {err.strip() or out.strip()}")
                    pid = _extract_id(out, "pane")
                    if pid:
                        row_roots.append(pid)
                        pane_ids.append(pid)
                for root_id, col_count in zip(row_roots, cols_per_row):
                    curr = root_id
                    for _ in range(1, col_count):
                        rc, out, err = await self.run(
                            "pane", "split", "--pane", curr, "--direction", "right",
                            "--cwd", work_dir, "--no-focus",
                        )
                        if rc != 0:
                            raise HerdrError(f"横向分屏失败: {err.strip() or out.strip()}")
                        pid = _extract_id(out, "pane")
                        if pid:
                            curr = pid
                            pane_ids.append(pid)

            await asyncio.sleep(0.8)
            coros = [
                self._start_agent_when_ready(
                    agent_name=agent_name,
                    kind=kind,
                    pane_id=pane_ids[idx],
                    tab_label=tab_label,
                    start_timeout_ms=start_timeout_ms,
                )
                for idx, (agent_name, kind) in enumerate(agent_specs)
            ]
            return list(await asyncio.gather(*coros))
        except Exception:
            await self.close_panes(pane_ids)
            raise

    async def close_panes(self, pane_ids: list[str]) -> None:
        for pid in pane_ids:
            if not pid:
                continue
            try:
                await self.run("pane", "close", pid, timeout=10.0)
            except HerdrError:
                pass

    async def read_pane_tail(self, pane_id: str, lines: int = 35) -> str:
        rc, out, _ = await self.run("pane", "read", pane_id, "--lines", str(lines), timeout=10.0)
        if rc == 0 and out.strip():
            return out
        return await self.read_output(pane_id, lines=lines)

    async def read_output(self, target: str, lines: int = 150) -> str:
        rc, out, _ = await self.run(
            "agent", "read", target, "--source", "recent-unwrapped", "--lines", str(lines),
            timeout=15.0,
        )
        if rc == 0 and out.strip():
            return out
        rc2, out2, _ = await self.run("pane", "read", target, "--lines", str(lines), timeout=15.0)
        return out2 if rc2 == 0 else out

    async def prompt_for_action(
        self,
        target: str,
        prompt: str,
        turn_id: str,
        timeout_ms: int = 90000,
        stall_grace_sec: float = 12.0,
    ) -> tuple[ParsedAction | None, str]:
        """Submit prompt via `herdr agent prompt --wait` with 12s stall grace polling."""
        rc, out, err = await self.run(
            "agent", "prompt", target, prompt, "--wait", "--timeout", str(timeout_ms),
            timeout=(timeout_ms / 1000.0) + 15.0,
        )
        combined = f"{out}\n{err}".lower()

        if "agent_blocked" in combined:
            raise AgentBlockedError(f"Agent '{target}' 处于 agent_blocked 状态: {err.strip() or out.strip()}")

        if rc != 0 and ("agent_prompt_stalled" in combined or "herdr:agent_prompt_stalled" in combined):
            deadline = asyncio.get_running_loop().time() + stall_grace_sec
            last_screen = ""
            while asyncio.get_running_loop().time() < deadline:
                last_screen = await self.read_output(target, lines=150)
                parsed = parse_turn_action(last_screen, turn_id)
                if parsed is not None:
                    return parsed, last_screen
                await asyncio.sleep(1.0)
            raise AgentPromptStalledError(
                f"Agent '{target}' 触发 agent_prompt_stalled 且 {stall_grace_sec:.0f}s 宽限轮询未捕获动作。"
            )

        screen = await self.read_output(target, lines=160)
        parsed = parse_turn_action(screen, turn_id)
        if parsed is not None:
            return parsed, screen

        parsed_direct = parse_turn_action(out, turn_id)
        return parsed_direct, screen or out
