from functools import lru_cache
from decimal import Decimal
import os
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", extra="ignore", populate_by_name=True,
        alias_generator=str.upper, hide_input_in_errors=True,
    )
    app_env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 18003
    web_port: int = 18083
    cors_origins: str = "http://127.0.0.1:18083,http://localhost:18083"
    database_url: str = Field(default="", repr=False)
    test_database_url: str = Field(default="", repr=False)
    session_secret: SecretStr = Field(default=SecretStr(""), repr=False)
    bootstrap_admin_username: str = "admin"
    bootstrap_admin_password: SecretStr = Field(default=SecretStr(""), repr=False)
    cookie_secure: bool = False
    public_signup_enabled: bool = False
    media_root: Path = ROOT / ".local/media"
    model_provider: str = "aliyun"
    aliyun_api_profile: str = "token_plan"
    dashscope_api_key: SecretStr = Field(default=SecretStr(""), repr=False)
    dashscope_base_url: str = "https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
    dashscope_native_base_url: str = "https://token-plan.cn-beijing.maas.aliyuncs.com"
    answer_model: str = "qwen3.7-plus"
    vision_model: str = "qwen3.7-plus"
    asr_model: str = "qwen-audio-3.0-asr-flash"
    image_model: str = "wan2.7-image"
    image_edit_model: str = "qwen-image-3.0-pro"
    video_model: str = "wan3.0-video"
    tts_model: str = "qwen-audio-3.0-tts-plus"
    tts_voice: str = "longanhuan_v3.6"
    cloud_enabled: bool = False
    cloud_bulk_enabled: bool = False
    cloud_max_concurrency: int = 1
    cloud_quota_unit: str = "credits"
    cloud_max_estimated_credits_per_job: Decimal = Decimal('0')
    cloud_daily_limit_credits: Decimal = Decimal('0')
    cloud_credit_reserve_per_call: Decimal = Decimal('100')
    batch_max_items: int = 3
    tos_access_key: SecretStr = Field(default=SecretStr(""), repr=False)
    tos_secret_key: SecretStr = Field(default=SecretStr(""), repr=False)
    tos_region: str = "cn-beijing"
    tos_endpoint: str = "https://tos-cn-beijing.volces.com"
    tos_bucket: str = Field(default="", repr=False)
    tos_prefix: str = "content-creator/development/"
    tos_presign_ttl_seconds: int = 3600
    external_media_transport: str = "tos"
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"
    chinese_font_path: str = ""
    cutout_model: str = "u2netp"
    cutout_weights_dir: Path = ROOT / ".local/models"
    video_generation_seconds: int = 5
    video_generation_resolution: str = "720P"
    video_output_max_seconds: int = 60
    video_render_timeout_seconds: int = 300
    job_lease_seconds: int = 60
    job_heartbeat_seconds: int = 20

    @model_validator(mode="after")
    def matching_route(self):
        origin = "https://token-plan.cn-beijing.maas.aliyuncs.com"
        if self.model_provider != "aliyun" or self.aliyun_api_profile != "token_plan":
            raise ValueError("Only the explicitly selected aliyun/token_plan profile is configured")
        for value in (self.dashscope_base_url, self.dashscope_native_base_url):
            u = urlsplit(value)
            if f"{u.scheme}://{u.netloc}" != origin or u.query or u.fragment or u.username:
                raise ValueError("The selected profile requires its matching service origin")
        if self.dashscope_base_url.rstrip("/") != origin + "/compatible-mode/v1":
            raise ValueError("The chat base must end in /compatible-mode/v1")
        if self.dashscope_native_base_url.rstrip("/") != origin:
            raise ValueError("The native base must be the service origin")
        return self

    @property
    def model_origin(self) -> str:
        return self.dashscope_native_base_url.rstrip("/")

    @property
    def chat_url(self) -> str:
        return self.dashscope_base_url.rstrip("/") + "/chat/completions"

    def validate_runtime(self):
        if not self.database_url:
            raise ValueError("DATABASE_URL is required")
        if len(self.session_secret.get_secret_value()) < 32:
            raise ValueError("SESSION_SECRET must have at least 32 characters")
        if self.app_env == "production" and not self.cookie_secure:
            raise ValueError("Production requires secure cookies and HTTPS")


@lru_cache
def get_settings() -> Settings:
    return Settings(_env_file=os.environ.get("CREATOR_ENV_FILE", str(ROOT / ".env")))
