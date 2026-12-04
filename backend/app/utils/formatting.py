from datetime import date, datetime, timezone


def format_display_date(value: datetime | date | None, fallback: str = "To be confirmed") -> str:
    """Format dates consistently for the Project DNA UI (e.g. 'Nov 02, 2026')."""
    if value is None:
        return fallback
    return value.strftime("%b %d, %Y")


def relative_time(dt: datetime) -> str:
    """Human-readable relative timestamp for notifications."""
    now = datetime.now(timezone.utc)
    target = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    seconds = max(0, int((now - target).total_seconds()))
    if seconds < 60:
        return "Just now"
    if seconds < 3600:
        return f"{seconds // 60}m ago"
    if seconds < 86400:
        return f"{seconds // 3600}h ago"
    return target.strftime("%b %d, %Y")
