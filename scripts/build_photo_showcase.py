"""Import the licensed coffee campaign and render real local works; requires a running worker."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from app.contracts import Actor, CapabilityCommand
from app.core.config import ROOT, get_settings
from app.core.db import Database
from app.features.assets.service import save_bytes
from app.features.cards.schemas import CardInput
from app.features.cards.service import save_card
from app.features.templates.schemas import FromWork
from app.features.templates.service import from_work
from app.features.works.schemas import WorkInput
from app.features.works.service import owned_work_revision, save_work, view
from app.jobs.load import load_handlers
from app.jobs.service import JobService
from app.models import User

SOURCE = ROOT / 'examples/coffee-campaign'


def text(key, value, y, size=60, color='#27372f', x=80, width=920):
    return {'id': key, 'text': value, 'x': x, 'y': y, 'width': width, 'font_size': size, 'color': color}


def module(key, title, height, layers, *, photo=None, foreground=None, color='#f8f5ee', transform=None):
    return {'id': key, 'title': title, 'height': height, 'color': color,
            'background_asset_id': photo, 'foreground_asset_id': foreground,
            'transform': transform or {'x': 80, 'y': 260, 'width': 920, 'height': height - 300},
            'text_layers': layers}


async def build(state_file):
    cfg = get_settings().model_copy(update={'cloud_enabled': False, 'cloud_bulk_enabled': False})
    load_handlers()
    brief = json.loads((SOURCE / 'campaign.json').read_text(encoding='utf-8'))
    manifest = json.loads((SOURCE / 'media-manifest.json').read_text(encoding='utf-8'))
    narration = json.loads((SOURCE / 'narration.json').read_text(encoding='utf-8'))
    # Verify the exact reviewed photographs before importing into private storage.
    for asset in manifest['assets']:
        assert hashlib.sha256((SOURCE / asset['local_path']).read_bytes()).hexdigest() == asset['sha256']
    state_file = Path(state_file)
    state = json.loads(state_file.read_text(encoding='utf-8')) if state_file.exists() else {
        'assets': {}, 'drafts': {}, 'jobs': {}, 'works': {}, 'templates': {}, 'collection_query': '山野咖啡'}

    def persist():
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')

    db = Database(cfg.database_url)
    try:
        async with db.session() as s:
            user = await s.scalar(select(User).where(User.username == cfg.bootstrap_admin_username))
            if user is None:
                raise RuntimeError('Initialize the local admin account first.')
            actor = Actor(user.id)
        if state.get('owner_id') and state['owner_id'] != str(actor.user_id):
            raise RuntimeError('This state belongs to another local account; use a new --state path.')
        state['owner_id'] = str(actor.user_id)
        for photo in manifest['assets']:
            key = photo['id']
            if key not in state['assets']:
                a = await save_bytes(db, cfg, actor, photo['local_path'], (SOURCE / photo['local_path']).read_bytes(),
                    'image/jpeg', 'licensed_photo', {'source_page': photo['source_page'], 'author': photo['author'],
                                                  'license': photo['license_name']})
                state['assets'][key] = a['id']
                persist()
        if 'narration' not in state['assets']:
            a = await save_bytes(db, cfg, actor, '山野咖啡-口播.wav', (SOURCE / 'narration.wav').read_bytes(),
                'audio/wav', 'local_narration', {'creation_note': narration['source']})
            state['assets']['narration'] = a['id']
            persist()
        photos = [state['assets'][a['id']] for a in manifest['assets']]
        if 'card_revision_id' not in state:
            card = await save_card(db, actor, None, CardInput(**{k: brief[k] for k in
                ['product_name', 'sku', 'brand', 'facts']}, asset_ids=photos))
            state['card_revision_id'] = card['id']
            persist()
        runner = JobService(db, cfg)

        async def work(key, title, kind, document, operation=None, params=None):
            if key in state['works']:
                async with db.session() as s:
                    return view(await owned_work_revision(s, actor, UUID(state['works'][key])))
            if key not in state['drafts']:
                draft = await save_work(db, actor, None, WorkInput(title='山野咖啡 · ' + title, kind=kind,
                    card_revision_id=state['card_revision_id'], asset_ids=list(state['assets'].values()),
                    brand_recipe={k: brief[k] for k in ['tone', 'accent_color']}, document=document))
                state['drafts'][key] = draft
                persist()
            draft = state['drafts'][key]
            if operation:
                if key not in state['jobs']:
                    cmd = CapabilityCommand(operation=operation, work_id=draft['work_id'],
                        base_revision_id=draft['id'], params=params or {})
                    quote = await runner.preview(actor, cmd)
                    if quote['metrics']['requests'] != 0:
                        raise RuntimeError('This importer only permits zero-cloud-request operations.')
                    job = await runner.execute(actor, cmd, UUID(quote['id']), 'photo-case:' + draft['id'])
                    state['jobs'][key] = job['id']
                    persist()
                for _ in range(600):
                    job = await runner.get(actor, UUID(state['jobs'][key]))
                    if job['status'] == 'succeeded':
                        break
                    if job['status'] in {'failed', 'needs_check', 'cancelled'}:
                        raise RuntimeError(f'Local render {key}: {job["status"]}. Inspect the local task; no automatic resubmit.')
                    await asyncio.sleep(.5)
                else:
                    raise RuntimeError('Local worker timeout; start the worker and rerun with the same state file.')
                state['works'][key] = job['result']['proposed_revision_id']
            else:
                state['works'][key] = draft['id']
            persist()
            print('Saved local work:', key, flush=True)
            async with db.session() as s:
                return view(await owned_work_revision(s, actor, UUID(state['works'][key])))

        cutout = await work('image.cutout', '整豆透明抠图', 'image', {}, 'image.cutout',
                            {'asset_id': state['assets']['beans-white']})
        foreground = cutout['data']['document']['foreground_asset_id']
        state['assets']['cutout'] = foreground
        life, macro = state['assets']['coffee-lifestyle'], state['assets']['beans-macro']
        await work('audio.narration', '日常手冲口播与字幕', 'audio', {
            'kind': 'voice', 'language': 'zh-CN', 'audio_asset_id': state['assets']['narration'],
            'duration_ms': narration['duration_ms'], 'text': narration['text'], 'cues': narration['cues'],
            'voice': 'local-import', 'speed': 1})
        await work('copy.draft', '日常手冲商品文案', 'copy', {'kind': 'selling_points', 'language': 'zh-CN',
            'blocks': brief['blocks'], 'grounding_issues': [], 'review_status': 'needs_review',
            'brief': {'channel': '淘宝 / 天猫', 'tone': brief['tone']}})
        hero = await work('image.main', '日常手冲主视觉', 'image', {
            'canvas': {'width': 1080, 'height': 1440, 'color': '#f8f5ee'}, 'background_asset_id': life,
            'source_asset_id': life, 'text_layers': [text('brand', 'SHAN YE  /  COFFEE JOURNAL', 80, 23),
                text('headline', '把日常，\n慢慢冲好。', 185, 90),
                text('footer', '山野咖啡  ·  日常手冲系列', 1290, 28, '#ffffff')]}, 'image.compose')
        detail = {'kind': 'detail', 'canvas': {'width': 1080, 'height': 3200}, 'modules': [
            module('hero', '日常主视觉', 1100, [text('brand', 'SHAN YE / DAILY BREW', 65, 23),
                text('headline', '一杯咖啡的\n日常提案', 160, 78)], photo=life),
            module('beans', '烘焙整豆细节', 850, [text('heading', '从整豆开始', 65, 66),
                text('body', '按喜欢的方式研磨与冲煮', 170, 30)], foreground=foreground, color='#ffffff',
                transform={'x': 50, 'y': 275, 'width': 980, 'height': 530}),
            module('texture', '真实咖啡豆近景', 700, [text('heading', '看见每一颗的纹理', 55, 62),
                text('body', '磨豆 · 注水 · 等待香气展开', 150, 28)], photo=macro),
            module('closing', '选购与使用说明', 550, [text('heading', '给喜欢的节奏，\n留一席位置。', 65, 66),
                text('body', '规格、产地与保存方式以实际商品包装为准。', 330, 27),
                text('brand', '山野咖啡  /  DAILY BREW COLLECTION', 460, 22)])]}
        await work('layout.detail', '日常系列商品详情', 'layout', detail, 'layout.render')
        duration = narration['duration_ms']
        cuts = [narration['cues'][1]['start_ms'], narration['cues'][2]['start_ms']]
        timeline = {'kind': 'timeline', 'canvas': {'width': 720, 'height': 1280, 'color': '#f8f5ee'}, 'fps': 24,
            'shots': [{'id': 'scene', 'asset_id': life, 'duration_ms': cuts[0], 'crop': 'cover'},
                {'id': 'texture', 'asset_id': macro, 'duration_ms': cuts[1] - cuts[0], 'crop': 'cover'},
                {'id': 'brand', 'asset_id': hero['data']['document']['preview_asset_id'],
                 'duration_ms': duration - cuts[1], 'crop': 'cover'}],
            'voice': {'asset_id': state['assets']['narration'], 'volume': .9},
            'subtitles': narration['cues'], 'subtitle_source_audio_id': state['assets']['narration']}
        await work('video.final', '日常手冲竖版短片', 'video', timeline, 'video.render')
        layouts = [
            ('poster', '周末咖啡海报', 1440, [text('brand', 'WEEKEND / SLOW MOMENTS', 85, 24),
                text('headline', '慢一点，\n也很好。', 190, 100),
                text('footer', '山野咖啡  ·  给自己一杯的时间', 1295, 28, '#ffffff')], life, None, None),
            ('banner', '店铺上新横幅', 450, [text('brand', 'SHAN YE / DAILY BREW', 50, 19, width=500),
                text('headline', '为下一杯\n留一点期待', 115, 54, width=500),
                text('footer', '山野咖啡 · 日常手冲系列', 330, 23, width=500)], None,
                state['assets']['beans-white'], {'x': 580, 'y': 60, 'width': 450, 'height': 330}),
            ('cover', '手冲教程视频封面', 608, [text('brand', 'COFFEE AT HOME', 70, 22, width=500),
                text('headline', '在家，\n冲一杯喜欢的。', 155, 59, width=520),
                text('footer', '山野咖啡 / 日常手冲', 500, 24, width=500)], None,
                life, {'x': 610, 'y': 0, 'width': 470, 'height': 608})]
        for kind, title, height, layers, bg, fg, transform in layouts:
            doc = {'kind': kind, 'canvas': {'width': 1080, 'height': height},
                'modules': [module(kind, title, height, layers, photo=bg, foreground=fg,
                                   color='#ffffff' if kind == 'banner' else '#f8f5ee', transform=transform)]}
            await work('layout.' + kind, title, 'layout', doc, 'layout.render')
        await work('image.beans', '烘焙整豆商品主图', 'image', {
            'canvas': {'width': 1080, 'height': 1080, 'color': '#ffffff'}, 'foreground_asset_id': foreground,
            'source_asset_id': state['assets']['beans-white'],
            'transform': {'x': 40, 'y': 370, 'width': 1000, 'height': 600},
            'text_layers': [text('brand', 'SHAN YE  /  DAILY BREW', 70, 24),
                text('headline', '日常手冲\n从整豆开始', 150, 78)]}, 'image.compose')
        for key, name in [('copy.draft', '山野咖啡 · 日常表达'), ('image.main', '山野咖啡 · 摄影主视觉'),
                          ('layout.detail', '山野咖啡 · 四段商品详情')]:
            if key not in state['templates']:
                template = await from_work(db, actor, FromWork(revision_id=state['works'][key], name=name))
                state['templates'][key] = template['id']
                persist()
        print('Coffee campaign ready. Licensed photographs: 3. Cloud requests: 0. Existing works preserved.')
    finally:
        await db.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, default=ROOT / '.local/showcase-photos/case.json')
    asyncio.run(build(parser.parse_args().state))
