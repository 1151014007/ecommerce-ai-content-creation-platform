from app.providers.aliyun.text import AliyunProvider
from app.providers.contracts import ProviderError


class ImageProvider(AliyunProvider):
    async def image(self, prompt, *, size='1024*1024', references=()):
        content = [{'image': url} for url in references] + [{'text': prompt}]
        return await self.request('POST', '/api/v1/services/aigc/multimodal-generation/generation', {
            'model': self.cfg.image_edit_model if references else self.cfg.image_model,
            'input': {'messages': [{'role': 'user', 'content': content}]},
            'parameters': {'size': size, 'n': 1},
        })


def image_url(response):
    try:
        content = response['output']['choices'][0]['message']['content']
        return next(c['image'] for c in content if c.get('image'))
    except (KeyError, IndexError, StopIteration, TypeError):
        raise ProviderError('图片模型未返回有效产物；不会自动重复生成') from None
