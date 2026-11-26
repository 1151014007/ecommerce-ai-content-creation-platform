"""Catch import-time model requests, unsafe secrets, and wrong credential routing."""
import importlib
from pathlib import Path

import pytest


def test_import_without_cloud_credentials_does_not_create_media(monkeypatch, tmp_path):
    monkeypatch.setenv("CREATOR_ENV_FILE", str(tmp_path / "absent.env"))
    monkeypatch.setenv("MEDIA_ROOT", str(tmp_path / "uncreated"))
    module = importlib.import_module("app.main")
    assert callable(module.create_app)
    assert not (tmp_path / "uncreated").exists()


def test_selected_token_plan_never_changes_host():
    from app.core.config import Settings

    settings = Settings(_env_file=None, DASHSCOPE_API_KEY="private-test-key")
    assert settings.model_origin == "https://token-plan.cn-beijing.maas.aliyuncs.com"
    assert settings.chat_url.endswith("/compatible-mode/v1/chat/completions")


def test_mixed_profile_hosts_are_rejected_without_key_echo():
    from app.core.config import Settings

    secret = "do-not-echo-this-test-credential"
    with pytest.raises(ValueError) as exc:
        Settings(_env_file=None, DASHSCOPE_API_KEY=secret,
                 DASHSCOPE_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1")
    assert secret not in str(exc.value)


def test_database_guard_refuses_business_database():
    from app.core.db import assert_test_database

    with pytest.raises(ValueError, match="_test"):
        assert_test_database("postgresql+asyncpg://user:password@localhost:15434/content_creator")
    assert_test_database("postgresql+asyncpg://user:password@localhost:15434/content_creator_test")


def test_configuration_repr_does_not_expose_credentials():
    from app.core.config import Settings

    cfg = Settings(_env_file=None, DASHSCOPE_API_KEY="never-show-cloud-key", SESSION_SECRET="private" * 8)
    assert "never-show-cloud-key" not in repr(cfg)
    assert "privateprivate" not in repr(cfg)


def test_runtime_requires_real_secret_and_database():
    from app.core.config import Settings

    cfg = Settings(_env_file=None)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        cfg.validate_runtime()


def test_private_configuration_is_not_a_public_template():
    root = Path(__file__).parents[1]
    from dotenv import dotenv_values

    public = dotenv_values(root / ".env.example")
    for name in ["DASHSCOPE_API_KEY", "TEXT_EMBEDDING_API_KEY", "TOS_ACCESS_KEY", "TOS_SECRET_KEY",
                 "SESSION_SECRET", "BOOTSTRAP_ADMIN_PASSWORD"]:
        assert not public[name]
