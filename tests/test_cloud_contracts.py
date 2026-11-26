from decimal import Decimal
import pytest


def test_cloud_smoke_enforces_one_request_before_loading_secrets(settings):
    from scripts.verify_cloud import bounded_settings
    with pytest.raises(ValueError):
        bounded_settings(settings, 2)
    cfg = bounded_settings(settings, 1)
    assert cfg.aliyun_api_profile == 'token_plan'
    assert cfg.chat_url == 'https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/chat/completions'
    assert cfg.model_origin == 'https://token-plan.cn-beijing.maas.aliyuncs.com'
    assert cfg.cloud_bulk_enabled is False and cfg.cloud_enabled is True
    assert cfg.cloud_max_estimated_credits_per_job == Decimal(100)
    assert settings.cloud_enabled is False


def test_report_never_exports_private_provider_checkpoint():
    from scripts.verify_cloud import public_report
    report = public_report('image.edit', {'id': 'job', 'status': 'needs_check', 'error': 'safe',
        'external_reference': {'task_id': 'private-task', 'request_id': 'private-trace'},
        'usage': {'reserved': '100', 'unit': 'credits', 'status': 'held', 'evidence': {'private_url': 'never-publish'}},
        'result': {}, 'command': {'authorization': 'never-publish'}})
    assert 'never-publish' not in str(report) and 'private-task' not in str(report)
    assert report['verification'] == 'unverified' and report['cost_basis'] == 'unmeasured'
