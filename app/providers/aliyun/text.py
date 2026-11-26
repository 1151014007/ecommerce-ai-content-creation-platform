from app.providers.aliyun.client import AliyunClient


class AliyunProvider(AliyunClient):
    async def text(self, messages, *, max_tokens=2000, model=None):
        return await self.request('POST', '/chat/completions', {
            'model': model or self.cfg.answer_model, 'messages': messages, 'max_tokens': min(max_tokens, 2000),
            'enable_thinking': False, 'response_format': {'type': 'json_object'}, 'stream': False,
        }, chat=True)
