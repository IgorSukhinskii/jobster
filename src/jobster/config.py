"""Configuration loading and saving (~/.jobster/config.toml)."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_DIR = Path.home() / ".jobster"
CONFIG_FILE = CONFIG_DIR / "config.toml"


@dataclass
class SmtpConfig:
    host: str = ""
    port: int = 587
    username: str = ""
    password: str = ""
    use_tls: bool = True


@dataclass
class Config:
    name: str = ""
    email: str = ""
    gemini_api_key: str = ""
    cv_path: str = ""
    template_path: str = ""
    smtp: SmtpConfig = field(default_factory=SmtpConfig)

    @classmethod
    def load(cls) -> Config:
        if not CONFIG_FILE.exists():
            return cls()
        with open(CONFIG_FILE, "rb") as f:
            data = tomllib.load(f)
        smtp_data = data.get("smtp", {})
        smtp = SmtpConfig(
            host=smtp_data.get("host", ""),
            port=smtp_data.get("port", 587),
            username=smtp_data.get("username", ""),
            password=smtp_data.get("password", ""),
            use_tls=smtp_data.get("use_tls", True),
        )
        return cls(
            name=data.get("name", ""),
            email=data.get("email", ""),
            gemini_api_key=data.get("gemini_api_key", ""),
            cv_path=data.get("cv_path", ""),
            template_path=data.get("template_path", ""),
            smtp=smtp,
        )

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        lines = [
            f'name = "{self.name}"',
            f'email = "{self.email}"',
            f'gemini_api_key = "{self.gemini_api_key}"',
            f'cv_path = "{self.cv_path}"',
            f'template_path = "{self.template_path}"',
            "",
            "[smtp]",
            f'host = "{self.smtp.host}"',
            f"port = {self.smtp.port}",
            f'username = "{self.smtp.username}"',
            f'password = "{self.smtp.password}"',
            f"use_tls = {'true' if self.smtp.use_tls else 'false'}",
        ]
        CONFIG_FILE.write_text("\n".join(lines) + "\n")
