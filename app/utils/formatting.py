"""Human-friendly time and text formatting."""

from __future__ import annotations

from datetime import datetime, timezone


def to_local(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc).astimezone()
    return value.astimezone()


def relative_time(value: datetime | None) -> str:
    local = to_local(value)
    if local is None:
        return "—"
    now = datetime.now(timezone.utc).astimezone()
    seconds = (now - local).total_seconds()
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        minutes = int(seconds // 60)
        return f"{minutes} min ago"
    if seconds < 86_400:
        hours = int(seconds // 3600)
        return f"{hours} hr ago" if hours > 1 else "1 hr ago"
    days = int(seconds // 86_400)
    if days == 1:
        return "yesterday"
    if days < 7:
        return f"{days} days ago"
    return local.strftime("%d %b %Y")


def format_duration(seconds: int | float | None) -> str:
    total = int(seconds or 0)
    if total <= 0:
        return "—"
    minutes, secs = divmod(total, 60)
    if minutes >= 60:
        hours, minutes = divmod(minutes, 60)
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def truncate(text: str, limit: int) -> str:
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"
