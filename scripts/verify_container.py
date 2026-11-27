"""Verify a separately started localhost container stack with real local media and zero model calls."""
import argparse
import asyncio
import hashlib
import json
from io import BytesIO
from urllib.parse import urlsplit
from uuid import uuid4
from zipfile import ZipFile

import httpx
from PIL import Image

from app.core.config import ROOT, get_settings


async def verify(origin, existing=False):
    parsed = urlsplit(origin)
    if parsed.scheme != 'http' or parsed.hostname not in {'127.0.0.1', 'localhost'} or parsed.username or parsed.query:
        raise ValueError('Container verification requires an explicit localhost origin')
    cfg = get_settings()
    state_file = ROOT / '.local/container-verification-case.json'
    report = {'origin': origin, 'model_requests': 0, 'checks': {}}
    async with httpx.AsyncClient(base_url=origin, trust_env=False, timeout=45) as client:
        async def api(path, data=None, method=None):
            response = await client.request(method or ('POST' if data is not None else 'GET'), '/api/v1' + path, json=data)
            if not response.is_success:
                raise RuntimeError(f'Verification API {path.split("?")[0]} returned HTTP {response.status_code}')
            return response.json()

        async def content(aid):
            response = await client.get('/api/v1/assets/' + aid + '/content')
            if response.status_code != 200:
                raise RuntimeError('Private media download failed')
            return response.content

        async def job(work, operation, params=None):
            command = {'operation': operation, 'work_id': work['work_id'], 'base_revision_id': work['id'], 'params': params or {}}
            quote = await api('/capabilities/' + operation + '/preview', command)
            if quote['metrics']['requests'] != 0:
                raise RuntimeError('Container verification prohibits model calls')
            response = await client.post('/api/v1/capabilities/' + operation + '/run',
                json={'command': command, 'quote_id': quote['id']}, headers={'Idempotency-Key': uuid4().hex})
            if response.status_code != 202:
                raise RuntimeError('Local job could not be queued')
            jid = response.json()['id']
            for _ in range(240):
                result = await api('/jobs/' + jid)
                if result['status'] == 'succeeded':
                    return await api('/works/revisions/' + result['result']['proposed_revision_id'])
                if result['status'] in {'failed', 'needs_check', 'cancelled'}:
                    raise RuntimeError('Local ' + operation + ' failed: ' + (result.get('error') or result['status']))
                await asyncio.sleep(.5)
            raise RuntimeError('Container worker did not finish local ' + operation)

        ready = await client.get('/health/ready')
        if ready.status_code != 200:
            raise RuntimeError('Container API is not ready')
        await api('/auth/login', {'username': cfg.bootstrap_admin_username,
            'password': cfg.bootstrap_admin_password.get_secret_value()})
        client.headers['X-CSRF-Token'] = client.cookies['creator_csrf']
        status = await api('/settings/status')
        if status['cloud_enabled'] or status['cloud_bulk_enabled']:
            raise RuntimeError('Disable cloud and cloud bulk before container verification')
        report['checks']['login'] = True
        report['checks']['cloud_disabled'] = True
        report['checks']['ffmpeg_and_font'] = bool(status['media_tools'] and status['font_ready'])
        if not report['checks']['ffmpeg_and_font']:
            raise RuntimeError('Container media tools or font missing')

        if existing:
            state = json.loads(state_file.read_text(encoding='utf-8'))
            if state['origin'] != origin:
                raise ValueError('Saved verification origin differs')
            work = await api('/works/' + state['work_id'])
            data = await content(work['data']['document']['video_asset_id'])
            if hashlib.sha256(data).hexdigest() != state['video_sha256']:
                raise RuntimeError('Restarted container media checksum changed')
            report['checks']['database_and_media_after_restart'] = True
        else:
            async def upload(path, mime):
                response = await client.post('/api/v1/assets', files={'file': (path.name, path.read_bytes(), mime)}, data={'source': 'self_created'})
                if response.status_code != 201:
                    raise RuntimeError('Container upload failed')
                return response.json()

            image = await upload(ROOT / 'frontend/e2e/fixtures/product.png', 'image/png')
            audio = await upload(ROOT / 'frontend/e2e/fixtures/tone.wav', 'audio/wav')
            card = await api('/cards', {'product_name': '随行杯', 'sku': 'CONTAINER-CHECK',
                'facts': [{'id': 'color', 'name': '颜色', 'value': '雾蓝色', 'confirmed': True, 'source': '作者自制验收图片'}],
                'asset_ids': [image['id']]})
            base = await api('/works', {'title': '容器验收 · 商品抠图', 'kind': 'image', 'card_revision_id': card['id'], 'asset_ids': [image['id']]})
            cutout = await job(base, 'image.cutout', {'asset_id': image['id']})
            foreground = cutout['data']['document']['foreground_asset_id']
            with Image.open(BytesIO(await content(foreground))) as im:
                if im.mode != 'RGBA' or im.getchannel('A').getextrema()[0] != 0:
                    raise RuntimeError('Real cutout did not produce transparent alpha')
            report['checks']['real_onnx_cutout'] = True
            layout = await api('/layouts/build', {'kind': 'poster', 'card_revision_id': card['id'], 'foreground_asset_id': foreground})
            work = await api('/works', {'title': '容器验收 · 中文排版', 'kind': 'layout', 'card_revision_id': card['id'],
                'asset_ids': [foreground], 'document': layout})
            rendered = await job(work, 'layout.render')
            with Image.open(BytesIO(await content(rendered['data']['document']['preview_asset_id']))) as im:
                report['image_dimensions'] = list(im.size)
                if im.size != (1080, 1440):
                    raise RuntimeError('Unexpected container layout dimensions')
            report['checks']['chinese_layout_png'] = True
            timeline = {'kind': 'timeline', 'canvas': {'width': 360, 'height': 640}, 'fps': 24,
                'shots': [{'id': 'shot', 'asset_id': rendered['data']['document']['preview_asset_id'], 'duration_ms': 2000}],
                'voice': {'asset_id': audio['id'], 'volume': 1},
                'subtitles': [{'id': 'cue', 'text': '轻松随行', 'start_ms': 0, 'end_ms': 1800, 'timing_source': 'manual'}]}
            work = await api('/works', {'title': '容器验收 · 字幕成片', 'kind': 'video', 'card_revision_id': card['id'],
                'asset_ids': [rendered['data']['document']['preview_asset_id'], audio['id']], 'document': timeline})
            rendered = await job(work, 'video.render')
            doc = rendered['data']['document']
            if doc['render_info']['codec'] != 'h264' or not doc['render_info']['has_audio']:
                raise RuntimeError('Container output codec/audio incorrect')
            video_data = await content(doc['video_asset_id'])
            (ROOT / '.local/container-verification-video.mp4').write_bytes(video_data)
            report['checks']['h264_audio_subtitle_video'] = True
            report['video'] = doc['render_info']
            await api('/works/revisions/' + rendered['id'] + '/confirm', {'content_hash': rendered['content_hash']})
            response = await client.post('/api/v1/exports', json={'revision_id': rendered['id'], 'selection': {}},
                headers={'Idempotency-Key': uuid4().hex})
            if response.status_code != 201:
                raise RuntimeError('Container version export failed')
            bundle = await client.get('/api/v1/exports/' + response.json()['id'] + '/download')
            if bundle.status_code != 200:
                raise RuntimeError('Container ZIP download failed')
            with ZipFile(BytesIO(bundle.content)) as z:
                manifest = json.loads(z.read('manifest.json'))
                for entry in manifest['files']:
                    if hashlib.sha256(z.read(entry['path'])).hexdigest() != entry['sha256']:
                        raise RuntimeError('Container ZIP file checksum incorrect')
            report['checks']['confirmed_zip_with_checksums'] = True
            state_file.write_text(json.dumps({'origin': origin, 'work_id': rendered['work_id'],
                'video_sha256': hashlib.sha256(video_data).hexdigest()}), encoding='utf-8')
    folder = ROOT / '.local/reports'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ('container-restart.json' if existing else 'container-smoke.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--origin', default='http://127.0.0.1:18094')
    parser.add_argument('--check-existing', action='store_true')
    args = parser.parse_args()
    try:
        print(json.dumps(asyncio.run(verify(args.origin, args.check_existing)), ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({'status': 'failed', 'error_type': type(exc).__name__}, ensure_ascii=False))
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
