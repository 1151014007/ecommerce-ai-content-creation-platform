import httpx
import pytest
from app.providers.aliyun.client import AliyunClient
from app.providers.contracts import ProviderError


async def test_success_status_non_object_is_unknown_not_free(settings):
    provider = AliyunClient(settings, httpx.MockTransport(lambda r: httpx.Response(200, json=[])))
    with pytest.raises(ProviderError) as exc:
        await provider.request('POST', '/route', {})
    assert exc.value.uncertain and not exc.value.no_charge
    await provider.close()
