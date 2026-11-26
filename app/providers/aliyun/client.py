import httpx

from app.providers.contracts import ProviderError


class AliyunClient:
    def __init__(self, cfg, transport=None):
        self.cfg = cfg
        self.http = httpx.AsyncClient(transport=transport, timeout=httpx.Timeout(240, connect=15),
            follow_redirects=False, trust_env=False,
            headers={'Authorization': 'Bearer ' + cfg.dashscope_api_key.get_secret_value()})

    async def close(self):
        await self.http.aclose()

    async def request(self, method, path, body=None, *, chat=False, asynchronous=False):
        origin = self.cfg.dashscope_base_url.rstrip('/') if chat else self.cfg.model_origin
        headers = {'X-DashScope-Async': 'enable'} if asynchronous else {}
        try:
            r = await self.http.request(method, origin + path, json=body, headers=headers)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise ProviderError('无法连接模型服务，未提交生成', no_charge=True) from None
        except (httpx.TimeoutException, httpx.TransportError):
            raise ProviderError('模型请求中断，执行结果未知，请核对', uncertain=True) from None
        if r.status_code >= 400:
            safe = {401: '模型密钥无效', 403: '模型权限不足', 429: '模型服务限流或额度不足'}
            raise ProviderError(safe.get(r.status_code, f'模型服务返回错误（HTTP {r.status_code}）'),
                                uncertain=r.status_code >= 500, no_charge=r.status_code in {401, 403, 429})
        try:
            result = r.json()
            if not isinstance(result, dict):
                raise ValueError('Expected object')
            return result
        except ValueError:
            raise ProviderError('模型返回格式异常，需要核对结果', uncertain=True) from None
