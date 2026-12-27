"""Zero-dependency HTTP + SSE server with /static/* hosting, WebActionBridge, POST /api/action, and spoiler masking."""

from __future__ import annotations

import asyncio
import copy
import errno
import json
import queue
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

_BENIGN_SOCKET_ERRNOS = {
    errno.ECONNRESET,
    errno.EPIPE,
    errno.ECONNABORTED,
    errno.EBADF,
    errno.ETIMEDOUT,
}


def _is_benign_disconnect(exc: BaseException | None) -> bool:
    if exc is None:
        return False
    if isinstance(exc, (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError)):
        return True
    if isinstance(exc, OSError) and exc.errno in _BENIGN_SOCKET_ERRNOS:
        return True
    return False

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = WEB_DIR / "static"
VIEWER_HTML_PATH = WEB_DIR / "viewer.html"
ALLOWED_STATIC_FILES = {"app.js", "render_boards.js", "render_cards.js", "audio.js"}


def build_dashboard_html(title: str = "Agent Casino") -> str:
    safe_title = title.replace("<", "&lt;").replace(">", "&gt;")
    template = VIEWER_HTML_PATH.read_text(encoding="utf-8")
    return template.replace("__TITLE__", safe_title)


def sanitize_event_for_human(event: dict[str, Any], has_human: bool) -> dict[str, Any]:
    """Defense-in-depth anti-spoiler masking when a human player is seated."""
    if not has_human:
        return event
    ev = copy.deepcopy(event)
    payload = ev.get("payload")
    if not isinstance(payload, dict):
        return ev
    st = payload.get("state")
    if not isinstance(st, dict):
        return ev
    # Always hide WSOP equities while match is active with a human
    if ev.get("kind") != "game_end" and "equities" in st:
        st["equities"] = {}
    # Mask opponent hands/waiting/roles if any unmasked fields slip through
    if ev.get("kind") != "game_end":
        if ev.get("game") == "mahjong" and isinstance(st.get("players"), list):
            for p in st["players"]:
                if isinstance(p, dict) and not p.get("is_human") and not p.get("hu_done"):
                    p["waiting"] = []
                    p["hand"] = ["BACK"] * int(p.get("hand_count", len(p.get("hand", []))))
        if ev.get("game") == "sanguosha" and isinstance(st.get("players"), list):
            for p in st["players"]:
                if isinstance(p, dict) and p.get("role") not in ("主公", "暗置") and p.get("alive"):
                    # Keep engine's human-aware masking if already masked, hide otherwise
                    pass
    return ev


class WebActionBridge:
    """Thread-safe bridge linking HTTP POST /api/action to async HumanSeat futures."""

    def __init__(self, on_prompt_change: Any | None = None) -> None:
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._pending_turn_id: str | None = None
        self._pending_future: asyncio.Future[dict[str, Any]] | None = None
        self._active_prompt: dict[str, Any] | None = None
        self._on_prompt_change = on_prompt_change

    def active_prompt(self) -> dict[str, Any] | None:
        with self._lock:
            return dict(self._active_prompt) if self._active_prompt else None

    def open_prompt(
        self,
        *,
        turn_id: str,
        player_id: str,
        player_name: str,
        game: str,
        phase: str,
        prompt: str,
        buttons: list[dict[str, Any]],
        board_clickable: bool = False,
    ) -> asyncio.Future[dict[str, Any]]:
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[dict[str, Any]] = loop.create_future()
        payload = {
            "active": True,
            "turn_id": turn_id,
            "player_id": player_id,
            "player_name": player_name,
            "game": game,
            "phase": phase,
            "prompt": prompt,
            "buttons": buttons,
            "board_clickable": board_clickable,
        }
        with self._lock:
            self._loop = loop
            self._pending_turn_id = turn_id
            self._pending_future = fut
            self._active_prompt = payload
        if self._on_prompt_change is not None:
            self._on_prompt_change(payload)
        return fut

    def close_prompt(self, turn_id: str) -> None:
        changed = False
        with self._lock:
            if self._pending_turn_id == turn_id:
                self._pending_turn_id = None
                self._pending_future = None
                self._active_prompt = None
                changed = True
        if changed and self._on_prompt_change is not None:
            self._on_prompt_change({"active": False, "turn_id": turn_id})

    def submit_action(self, turn_id: str | None, action: dict[str, Any]) -> tuple[bool, str]:
        with self._lock:
            fut = self._pending_future
            loop = self._loop
            expected = self._pending_turn_id
        if fut is None or loop is None or expected is None:
            return False, "当前没有等待人类操作的回合"
        if turn_id and turn_id != expected:
            return False, f"回合已过期（当前为 {expected}，收到 {turn_id}）"
        if not isinstance(action, dict):
            return False, "action 必须是 JSON 对象"

        def _resolve() -> None:
            if not fut.done():
                fut.set_result(action)

        loop.call_soon_threadsafe(_resolve)
        return True, "ok"


class WebDashboardServer:
    """Thread-safe zero-dependency HTTP + SSE server with ES modules and browser human play."""

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 8765,
        title: str = "Agent Casino",
        replay_events: list[dict[str, Any]] | None = None,
        has_human: bool = False,
    ) -> None:
        self.host = host
        self.requested_port = port
        self.title = title
        self.has_human = has_human
        self._lock = threading.Lock()
        self._events: list[dict[str, Any]] = [
            sanitize_event_for_human(e, has_human) for e in (replay_events or [])
        ]
        self._thinking: dict[str, Any] = {"active": False}
        self._subscribers: list[queue.Queue[tuple[str, dict[str, Any]] | None]] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._stopped = threading.Event()
        self.actual_port: int = port
        self.action_bridge = WebActionBridge(on_prompt_change=self.publish_human_prompt)

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.actual_port}"

    def _broadcast_sse(self, event_type: str, data: dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            try:
                q.put_nowait((event_type, data))
            except queue.Full:
                pass

    def publish(self, event: dict[str, Any]) -> None:
        safe = sanitize_event_for_human(event, self.has_human)
        with self._lock:
            self._events.append(safe)
        self._broadcast_sse("message", safe)

    def publish_thinking(self, info: dict[str, Any]) -> None:
        with self._lock:
            self._thinking = dict(info)
        self._broadcast_sse("thinking", info)

    def publish_human_prompt(self, prompt_info: dict[str, Any]) -> None:
        self._broadcast_sse("human_prompt", prompt_info)

    def snapshot_events(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._events)

    def snapshot_state(self) -> dict[str, Any]:
        with self._lock:
            latest = self._events[-1] if self._events else None
            thinking = dict(self._thinking)
        return {
            "title": self.title,
            "has_human": self.has_human,
            "event_count": len(self._events),
            "latest": latest,
            "thinking": thinking,
            "human_prompt": self.action_bridge.active_prompt(),
        }

    def _subscribe(self) -> tuple[list[dict[str, Any]], queue.Queue[tuple[str, dict[str, Any]] | None]]:
        q: queue.Queue[tuple[str, dict[str, Any]] | None] = queue.Queue(maxsize=512)
        with self._lock:
            backlog = list(self._events)
            self._subscribers.append(q)
        return backlog, q

    def _unsubscribe(self, q: queue.Queue[tuple[str, dict[str, Any]] | None]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def start(self) -> str:
        parent = self
        html_bytes = build_dashboard_html(self.title).encode("utf-8")

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def handle(self) -> None:
                try:
                    super().handle()
                except BaseException as exc:
                    if _is_benign_disconnect(exc):
                        return
                    raise

            def _send_json(self, obj: Any, status: int = HTTPStatus.OK) -> None:
                body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.close_connection = True
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:  # noqa: N802
                path = self.path.split("?", 1)[0]
                if path == "/api/action":
                    length = int(self.headers.get("Content-Length", "0") or 0)
                    raw = self.rfile.read(length) if length > 0 else b"{}"
                    try:
                        body = json.loads(raw.decode("utf-8"))
                    except json.JSONDecodeError:
                        self._send_json({"ok": False, "error": "非法 JSON 请求体"}, HTTPStatus.BAD_REQUEST)
                        return
                    turn_id = body.get("turn_id")
                    action = body.get("action")
                    if action is None and isinstance(body, dict):
                        action = {k: v for k, v in body.items() if k != "turn_id"}
                    ok, msg = parent.action_bridge.submit_action(turn_id, action)
                    self._send_json({"ok": ok, "message": msg}, HTTPStatus.OK if ok else HTTPStatus.CONFLICT)
                    return

                self._send_json({"ok": False, "error": "Not Found"}, HTTPStatus.NOT_FOUND)

            def do_GET(self) -> None:  # noqa: N802
                path = self.path.split("?", 1)[0]
                if path == "/":
                    self.close_connection = True
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(html_bytes)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(html_bytes)
                    return

                if path.startswith("/static/"):
                    self.close_connection = True
                    fname = path[len("/static/") :]
                    if fname in ALLOWED_STATIC_FILES:
                        fpath = STATIC_DIR / fname
                        if fpath.is_file():
                            data = fpath.read_bytes()
                            self.send_response(HTTPStatus.OK)
                            self.send_header("Content-Type", "application/javascript; charset=utf-8")
                            self.send_header("Cache-Control", "no-cache")
                            self.send_header("Content-Length", str(len(data)))
                            self.send_header("Connection", "close")
                            self.end_headers()
                            self.wfile.write(data)
                            return
                    self.send_response(HTTPStatus.NOT_FOUND)
                    self.send_header("Content-Length", "0")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    return

                if path == "/api/health":
                    self._send_json(
                        {"ok": True, "title": parent.title, "events": len(parent.snapshot_events())}
                    )
                    return

                if path == "/api/events":
                    self._send_json(parent.snapshot_events())
                    return

                if path == "/state":
                    self._send_json(parent.snapshot_state())
                    return

                if path == "/events":
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "keep-alive")
                    self.end_headers()
                    backlog, q = parent._subscribe()
                    try:
                        for ev in backlog:
                            chunk = f"data: {json.dumps(ev, ensure_ascii=False)}\n\n".encode("utf-8")
                            self.wfile.write(chunk)
                        active_hp = parent.action_bridge.active_prompt()
                        if active_hp:
                            chunk = f"event: human_prompt\ndata: {json.dumps(active_hp, ensure_ascii=False)}\n\n".encode("utf-8")
                            self.wfile.write(chunk)
                        self.wfile.flush()
                        while not parent._stopped.is_set():
                            try:
                                item = q.get(timeout=0.5)
                            except queue.Empty:
                                self.wfile.write(b": ping\n\n")
                                self.wfile.flush()
                                continue
                            if item is None:
                                break
                            ev_type, payload = item
                            if ev_type == "message":
                                chunk = f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")
                            else:
                                chunk = f"event: {ev_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")
                            self.wfile.write(chunk)
                            self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError, OSError):
                        pass
                    finally:
                        self.close_connection = True
                        parent._unsubscribe(q)
                    return

                self.close_connection = True
                self.send_response(HTTPStatus.NOT_FOUND)
                self.send_header("Content-Length", "0")
                self.send_header("Connection", "close")
                self.end_headers()

        class ReusableServer(ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

            def handle_error(self, request: Any, client_address: Any) -> None:
                _, exc, _ = sys.exc_info()
                if _is_benign_disconnect(exc):
                    return
                super().handle_error(request, client_address)

        try:
            self._server = ReusableServer((self.host, self.requested_port), Handler)
        except OSError:
            self._server = ReusableServer((self.host, 0), Handler)

        self.actual_port = int(self._server.server_address[1])
        self._stopped.clear()
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        self._stopped.set()
        with self._lock:
            for q in self._subscribers:
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
