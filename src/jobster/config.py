"""Configuration loading and saving (~/.jobster/config.toml)."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG_DIR = Path.home() / ".jobster"
CONFIG_FILE = CONFIG_DIR / "config.toml"


@dataclass
class Config:
    name: str = ""
    email: str = ""
    gemini_api_key: str = ""
    cv_path: str | None = None
    template_path: str | None = None

    @classmethod
    def load(cls) -> Config:
        if not CONFIG_FILE.exists():
            return cls()
        with open(CONFIG_FILE, "rb") as f:
            data = tomllib.load(f)
        return cls(
            name=data.get("name", ""),
            email=data.get("email", ""),
            gemini_api_key=data.get("gemini_api_key", ""),
            cv_path=data.get("cv_path") or None,
            template_path=data.get("template_path") or None,
        )

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        lines = [
            f'name = "{self.name}"',
            f'email = "{self.email}"',
            f'gemini_api_key = "{self.gemini_api_key}"',
        ]
        if self.cv_path is not None:
            lines.append(f'cv_path = "{self.cv_path}"')
        if self.template_path is not None:
            lines.append(f'template_path = "{self.template_path}"')
        CONFIG_FILE.write_text("\n".join(lines) + "\n")
