"""Persistent UI preferences stored locally in Python outside temporary bundles."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.core.config import UI_PREFERENCES_PATH, ensure_runtime_directories

logger = logging.getLogger("isms.preferences")

VALID_THEMES = {"light", "dark"}
DEFAULT_PREFERENCES: dict[str, Any] = {
    "theme": "light",
    "sidebar_collapsed": False,
}


def load_ui_preferences(path: Path | None = None) -> dict[str, Any]:
    """Load persisted UI preferences, falling back safely to defaults."""
    target = path or UI_PREFERENCES_PATH
    prefs = dict(DEFAULT_PREFERENCES)

    if not target.is_file():
        return prefs

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            theme = raw.get("theme")
            if isinstance(theme, str) and theme in VALID_THEMES:
                prefs["theme"] = theme
            sidebar_collapsed = raw.get("sidebar_collapsed")
            if isinstance(sidebar_collapsed, bool):
                prefs["sidebar_collapsed"] = sidebar_collapsed
    except (OSError, ValueError):
        logger.warning("Failed to parse UI preferences at %s; using defaults", target)

    return prefs


def save_ui_preferences(
    updates: dict[str, Any],
    path: Path | None = None,
) -> dict[str, Any]:
    """Validate and persist UI preference updates atomically."""
    target = path or UI_PREFERENCES_PATH
    ensure_runtime_directories()
    target.parent.mkdir(parents=True, exist_ok=True)

    current = load_ui_preferences(target)

    if "theme" in updates:
        theme = updates["theme"]
        if not isinstance(theme, str) or theme not in VALID_THEMES:
            raise ValueError("Theme must be 'light' or 'dark'.")
        current["theme"] = theme

    if "sidebar_collapsed" in updates:
        collapsed = updates["sidebar_collapsed"]
        if not isinstance(collapsed, bool):
            raise ValueError("sidebar_collapsed must be a boolean.")
        current["sidebar_collapsed"] = collapsed

    tmp_path = target.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(current, indent=2), encoding="utf-8")
    tmp_path.replace(target)
    logger.info("Saved UI preferences: theme=%s, sidebar_collapsed=%s", current["theme"], current["sidebar_collapsed"])
    return current
