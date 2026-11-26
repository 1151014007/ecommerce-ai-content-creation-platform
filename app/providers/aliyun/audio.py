from app.providers.aliyun.text import AliyunProvider


class AudioProvider(AliyunProvider):
    async def tts(self, text, voice):
        return await self.request('POST', '/api/v1/services/audio/tts/SpeechSynthesizer', {
            'model': self.cfg.tts_model, 'input': {'text': text, 'voice': voice, 'format': 'mp3', 'sample_rate': 22050}})

    async def asr(self, audio):
        return await self.request('POST', '/api/v1/services/aigc/multimodal-generation/generation', {
            'model': self.cfg.asr_model, 'input': {'messages': [{'role': 'user', 'content': [
                {'type': 'input_audio', 'input_audio': {'data': audio}}]}]}, 'parameters': {'format': 'wav'}})
