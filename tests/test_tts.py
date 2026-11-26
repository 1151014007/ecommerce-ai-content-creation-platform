import json

import httpx


async def test_aliyun_native_audio_contract(settings):
    from app.providers.aliyun.audio import AudioProvider
    seen = []
    async def respond(request):
        seen.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={'output': {'audio': {'url': 'https://result.aliyuncs.com/voice.mp3'}}})
    provider = AudioProvider(settings, httpx.MockTransport(respond))
    await provider.tts('商品介绍', 'longanlingxin')
    await provider.asr('data:audio/wav;base64,YQ==')
    await provider.close()
    assert seen[0][0].endswith('/audio/tts/SpeechSynthesizer')
    assert seen[0][1]['input']['voice'] == 'longanlingxin'
    assert seen[1][0].endswith('/multimodal-generation/generation')
    assert seen[1][1]['input']['messages'][0]['content'][0]['input_audio']['data'].startswith('data:audio/wav')
