"""Modular HTTP + SSE web dashboard package."""

from .server import WebActionBridge, WebDashboardServer, build_dashboard_html, sanitize_event_for_human

__all__ = [
    "WebActionBridge",
    "WebDashboardServer",
    "build_dashboard_html",
    "sanitize_event_for_human",
]
