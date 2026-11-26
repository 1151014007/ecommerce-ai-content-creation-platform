import json

import httpx
import pytest


async def test_wan3_first_frame_native_payload_and_separate_ids(settings):
    from app.providers.aliyun.video import VideoProvider
    requests = []
    async def respond(request):
        requests.append(request)
        return httpx.Response(200, json={'output': {'task_id': 'task-123', 'task_status': 'PENDING'}, 'request_id': 'trace-456'})
    p = VideoProvider(settings, httpx.MockTransport(respond))
    result = await p.submit_video('https://private.volces.com/input', '镜头缓慢推近', 3, '480P', 'adaptive')
    await p.poll_video('task-123')
    await p.close()
    payload = json.loads(requests[0].content)
    assert payload['model'] == 'wan3.0-video'
    assert payload['input']['media'][0]['type'] == 'first_frame'
    assert payload['parameters']['duration'] == 3 and payload['parameters']['watermark'] is True
    assert requests[0].headers['X-DashScope-Async'] == 'enable'
    assert str(requests[1].url).endswith('/api/v1/tasks/task-123')
    assert result['output']['task_id'] != result['request_id']


@pytest.mark.parametrize('task_id', ['../jobs', 'task?secret=1', 'https://evil.test'])
async def test_task_ids_cannot_change_query_route(settings, task_id):
    from app.providers.aliyun.video import VideoProvider
    from app.contracts import DomainError
    p = VideoProvider(settings)
    try:
        with pytest.raises(DomainError):
            await p.poll_video(task_id)
    finally:
        await p.close()
