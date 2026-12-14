from typing import Literal

from pydantic import HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="forbid",
        hide_input_in_errors=True,
        str_strip_whitespace=True,
        str_min_length=1,
    )

    gemini_model: str
    google_api_key: SecretStr
    tavily_api_key: SecretStr
    n8n_api_url: str
    n8n_api_key: SecretStr
    webhook_security_mode: Literal["strict", "moderate"] = "strict"
    workflow_agent_key: SecretStr
    workflow_callback_url: HttpUrl
