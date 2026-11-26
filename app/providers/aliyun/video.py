import re

from app.contracts import DomainError
from app.providers.aliyun.text import AliyunProvider


class VideoProvider(AliyunProvider):
    async def submit_video(self, image, prompt, duration, resolution='720P', ratio='adaptive'):
        return await self.request('POST', '/api/v1/services/aigc/video-generation/video-synthesis', {
            'model': self.cfg.video_model, 'input': {'prompt': prompt, 'media': [{'type': 'first_frame', 'url': image}]},
            'parameters': {'resolution': resolution, 'ratio': ratio, 'duration': duration,
                           'watermark': True, 'prompt_extend': False, 'audio': True},
        }, asynchronous=True)

    async def poll_video(self, task_id):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', task_id):
            raise DomainError(422, 'invalid_provider_task', '供应商任务标识无效')
        return await self.request('GET', '/api/v1/tasks/' + task_id)
