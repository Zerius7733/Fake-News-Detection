"""Environment-backed local service settings; no secrets or raw input logging."""

import os
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator


ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    repository_root: Path = ROOT
    explanation_config: Path = Path("research/configs/explanations_v1.json")
    max_text_characters: int = Field(default=100_000, ge=1, le=1_000_000)
    max_request_bytes: int = Field(default=1_048_576, ge=1024, le=16_777_216)
    inference_timeout_seconds: float = Field(default=30., gt=0, le=300)
    rate_limit_per_minute: int = Field(default=60, ge=1, le=10_000)
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")

    @field_validator("cors_origins")
    @classmethod
    def exact_origins(cls, values):
        for value in values:
            parsed = urlsplit(value)
            if (parsed.scheme not in ("http", "https", "chrome-extension") or not parsed.netloc or
                    parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password or "*" in value):
                raise ValueError("CORS origins must be exact HTTP(S) or extension origins without paths/credentials")
        return values

    @classmethod
    def from_environment(cls):
        values = {}
        for name in ("max_text_characters", "max_request_bytes", "inference_timeout_seconds", "rate_limit_per_minute"):
            value = os.getenv(f"NEWSLENS_{name.upper()}")
            if value is not None:
                values[name] = value
        if os.getenv("NEWSLENS_EXPLANATION_CONFIG") is not None:
            values["explanation_config"] = os.environ["NEWSLENS_EXPLANATION_CONFIG"]
        if os.getenv("NEWSLENS_CORS_ORIGINS") is not None:
            values["cors_origins"] = tuple(value.strip().rstrip("/") for value in os.environ["NEWSLENS_CORS_ORIGINS"].split(",") if value.strip())
        return cls(**values)
