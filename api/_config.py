"""
Shared configuration loader for the daily assistant.

User preferences live in JSON config. Secrets and deployment settings stay in
environment variables. Set DAILY_ASSISTANT_CONFIG to override the config path.
"""

from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "user.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "user": {
        "name": "User",
        "primary_email": "",
        "timezone": "Asia/Singapore",
        "working_hours": {"start": "09:30", "end": "19:30"},
    },
    "briefing": {
        "recipient_email": "",
        "allowed_viewer_emails": [],
        "vip_contacts": [],
        "key_domains": [],
        "key_domain_terms": [],
    },
    "features": {
        "email_send": False,
        "seatalk": False,
    },
    "models": {
        "briefing": ["compass-max", "claude-haiku-4-5-20251001", "claude-sonnet-4-6"],
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _csv_env(name: str) -> list[str] | None:
    raw = os.environ.get(name)
    if raw is None:
        return None
    return [item.strip() for item in raw.split(",") if item.strip()]


def _bool_env(name: str) -> bool | None:
    raw = os.environ.get(name)
    if raw is None:
        return None
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _set_if_env(config: dict[str, Any], path: tuple[str, ...], env_name: str) -> None:
    value = os.environ.get(env_name)
    if value is None:
        return
    target = config
    for part in path[:-1]:
        target = target.setdefault(part, {})
    target[path[-1]] = value


def load_config() -> dict[str, Any]:
    config = deepcopy(DEFAULT_CONFIG)
    config_path = Path(os.environ.get("DAILY_ASSISTANT_CONFIG", DEFAULT_CONFIG_PATH))

    if config_path.exists():
        with config_path.open(encoding="utf-8") as f:
            config = _deep_merge(config, json.load(f))

    _set_if_env(config, ("user", "name"), "USER_NAME")
    _set_if_env(config, ("user", "primary_email"), "PRIMARY_EMAIL")
    _set_if_env(config, ("user", "timezone"), "TIMEZONE")
    _set_if_env(config, ("user", "working_hours", "start"), "WORKING_HOURS_START")
    _set_if_env(config, ("user", "working_hours", "end"), "WORKING_HOURS_END")
    _set_if_env(config, ("briefing", "recipient_email"), "RECIPIENT_EMAIL")

    allowed = _csv_env("ALLOWED_VIEWER_EMAILS")
    if allowed is not None:
        config["briefing"]["allowed_viewer_emails"] = allowed

    vip_contacts = _csv_env("VIP_CONTACTS")
    if vip_contacts is not None:
        config["briefing"]["vip_contacts"] = vip_contacts

    key_domains = _csv_env("KEY_DOMAINS")
    if key_domains is not None:
        config["briefing"]["key_domains"] = key_domains

    key_terms = _csv_env("KEY_DOMAIN_TERMS")
    if key_terms is not None:
        config["briefing"]["key_domain_terms"] = key_terms

    for feature, env_name in (
        ("email_send", "ENABLE_EMAIL_SEND"),
        ("seatalk", "ENABLE_SEATALK"),
    ):
        enabled = _bool_env(env_name)
        if enabled is not None:
            config["features"][feature] = enabled

    briefing_models = _csv_env("BRIEFING_MODELS")
    if briefing_models is not None:
        config["models"]["briefing"] = briefing_models

    recipient = config["briefing"].get("recipient_email") or config["user"].get("primary_email", "")
    config["briefing"]["recipient_email"] = recipient

    if not config["briefing"].get("allowed_viewer_emails"):
        primary = config["user"].get("primary_email")
        config["briefing"]["allowed_viewer_emails"] = [primary] if primary else []

    if not config["briefing"].get("key_domain_terms"):
        config["briefing"]["key_domain_terms"] = [
            domain.lower() for domain in config["briefing"].get("key_domains", [])
        ]

    return config


def format_list(items: list[str], fallback: str = "None configured") -> str:
    return ", ".join(items) if items else fallback
