import httpx
import pytest

from app.providers.aliyun.client import AliyunClient
from app.providers.contracts import ProviderError


@pytest.mark.parametrize('status,uncertain,no_charge', [(401, False, True), (429, False, True),
    (500, True, False), (400, False, False)])
async def test_provider_http_errors_are_safe(settings, status, uncertain, no_charge):
    async def respond(request):
        return httpx.Response(status, json={'secret': 'RAW-PROVIDER-PRIVATE'})
    provider = AliyunClient(settings, httpx.MockTransport(respond))
    with pytest.raises(ProviderError) as err:
        await provider.request('POST', '/route', {})
    assert err.value.uncertain is uncertain and err.value.no_charge is no_charge
    assert 'RAW-PROVIDER-PRIVATE' not in str(err.value)
    await provider.close()


async def test_read_timeout_is_unknown_without_retries(settings):
    calls = []
    async def respond(request):
        calls.append(request.url)
        raise httpx.ReadTimeout('private-url-with-secret')
    provider = AliyunClient(settings, httpx.MockTransport(respond))
    with pytest.raises(ProviderError) as err:
        await provider.request('POST', '/route', {})
    assert err.value.uncertain and len(calls) == 1
    assert 'secret' not in str(err.value)
    await provider.close()
