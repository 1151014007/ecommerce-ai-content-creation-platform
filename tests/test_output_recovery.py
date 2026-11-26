from pydantic import SecretStr
from app.contracts import DomainError
from app.jobs.handlers import HANDLERS
from app.jobs.service import JobService
from app.jobs.worker import run_once


async def test_returned_checkpoint_can_recover_with_cloud_off_and_no_new_request(client, db, settings, monkeypatch):
    settings.cloud_enabled = True
    settings.dashscope_api_key = SecretStr('offline')
    settings.cloud_daily_limit_credits = 200
    settings.cloud_max_estimated_credits_per_job = 100
    w = (await client.post('/api/v1/works', json={'title': '产物恢复'})).json()
    c = {'operation': 'copy.generate', 'work_id': w['work_id'], 'base_revision_id': w['id'], 'params': {}}
    q = (await client.post('/api/v1/capabilities/copy.generate/preview', json=c)).json()
    j = (await client.post('/api/v1/capabilities/copy.generate/run', json={'command': c, 'quote_id': q['id']}, headers={'Idempotency-Key': 'recover-output'})).json()
    calls, broken = [], [True]
    async def handler(ctx, cmd, snapshot):
        async def action():
            calls.append('billed')
            return {'text': '已返回文本'}
        response = await ctx.external('copy', action)
        if broken[0]:
            raise DomainError(502, 'output_unavailable', '受控文件保存失败')
        return {'document': {'text': response['text']}, 'asset_ids': []}
    monkeypatch.setitem(HANDLERS, 'copy.generate', handler)
    runner = JobService(db, settings)
    await run_once(runner)
    response = await client.post(f"/api/v1/jobs/{j['id']}/recover-output")
    assert response.status_code == 200, response.text
    settings.cloud_enabled = False
    broken[0] = False
    await run_once(runner)
    assert calls == ['billed']
    assert (await client.get(f"/api/v1/jobs/{j['id']}")).json()['status'] == 'succeeded'


def test_http_oss_media_can_be_upgraded_without_downgrading_validation():
    from app.providers.downloads import secure_result_url
    import pytest
    u = 'http://dashscope-result-bj.oss-cn-beijing.aliyuncs.com/a?Signature=test'
    assert secure_result_url(u) == u.replace('http:', 'https:', 1)
    with pytest.raises(DomainError):
        secure_result_url('http://127.0.0.1/a')
    with pytest.raises(DomainError):
        secure_result_url('http://aliyuncs.com.evil.invalid/a')
