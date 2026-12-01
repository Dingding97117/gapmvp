"""Local user-defined OpenAI-compatible model configuration.

The key is written only to ``mvp/.model_config.json`` with mode 0600 and is
never returned by the public payload, logged, or stored in the database.
"""

import json
import os
from typing import Any, Dict, Optional

from . import config


CONFIG_PATH = config.BASE_DIR / ".model_config.json"


def load() -> Dict[str, Any]:
    try:
        raw = CONFIG_PATH.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        "label": str(data.get("label") or "").strip()[:80],
        "base_url": str(data.get("base_url") or "").strip().rstrip("/")[:500],
        "model": str(data.get("model") or "").strip()[:200],
        "api_key": str(data.get("api_key") or "").strip()[:500],
    }


def public() -> Dict[str, Any]:
    data = load()
    has_key = bool(data.get("api_key"))
    return {
        "configured": bool(
            has_key and data.get("base_url") and data.get("model")
        ),
        "label": data.get("label") or "自定义模型",
        "base_url": data.get("base_url") or "",
        "model": data.get("model") or "",
        "has_key": has_key,
    }


def configured() -> bool:
    return bool(public()["configured"])


def save(
    label: str,
    base_url: str,
    model: str,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    existing = load()
    key = (api_key or "").strip() or existing.get("api_key") or ""
    data = {
        "label": (label or "自定义模型").strip()[:80] or "自定义模型",
        "base_url": (base_url or "").strip().rstrip("/")[:500],
        "model": (model or "").strip()[:200],
        "api_key": key[:500],
    }
    CONFIG_PATH.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    try:
        os.chmod(CONFIG_PATH, 0o600)
    except OSError:
        pass
    return public()


def clear() -> Dict[str, Any]:
    try:
        CONFIG_PATH.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass
    return public()
