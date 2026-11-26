"""Build local editable deliverables from the existing cloud case; zero generation requests."""
import asyncio
from copy import deepcopy
from uuid import UUID
from sqlalchemy import select
from app.contracts import Actor, CapabilityCommand
from app.core.config import get_settings
from app.core.db import Database
from app.features.cards.service import owned_revision
from app.features.layouts.service import build_document
from app.features.templates.schemas import FromWork
from app.features.templates.service import from_work
from app.features.works.schemas import WorkInput
from app.features.works.service import owned_work_revision, save_work
from app.jobs.load import load_handlers
from app.jobs.service import JobService
from app.jobs.worker import run_once
from app.models import User
from scripts.verify_cloud import read_case, write_case


async def main():
    cfg = get_settings().model_copy(update={'cloud_enabled': False, 'cloud_bulk_enabled': False})
    load_handlers()
    db, case = Database(cfg.database_url), read_case()
    try:
        async with db.session() as s:
            actor = Actor((await s.scalar(select(User).where(User.username == cfg.bootstrap_admin_username))).id)
            card = await owned_revision(s, actor, UUID(case['card_revision_id']))
            image = await owned_work_revision(s, actor, UUID(case['works']['image.edit']))
            audio = await owned_work_revision(s, actor, UUID(case['works']['audio.tts']))
            transcript = await owned_work_revision(s, actor, UUID(case['works']['audio.asr']))
            cloud_video = await owned_work_revision(s, actor, UUID(case['works']['video.generate']))
        runner = JobService(db, cfg)
        async def build(key, title, kind, doc, operation):
            if key in case['works']:
                return
            r = await save_work(db, actor, None, WorkInput(title=title, kind=kind, card_revision_id=case['card_revision_id'],
                asset_ids=[case['source_id'], case['foreground_id']], document=doc))
            cmd = CapabilityCommand(operation=operation, work_id=r['work_id'], base_revision_id=r['id'])
            q = await runner.preview(actor, cmd)
            assert q['metrics']['requests'] == 0
            job = await runner.execute(actor, cmd, UUID(q['id']), 'local-showcase:' + key)
            await run_once(runner, 'local-case-builder')
            done = await runner.get(actor, UUID(job['id']))
            if done['status'] != 'succeeded':
                raise RuntimeError('Local showcase render failed: ' + key)
            case['works'][key] = done['result']['proposed_revision_id']
            write_case(case)
        for kind, title in [('detail', '随行杯 · 商品详情长图'), ('poster', '随行杯 · 上新海报')]:
            doc = build_document(kind, card.data, UUID(case['foreground_id'])).model_dump(mode='json')
            doc['modules'][0]['background_asset_id'] = image.data['document']['background_asset_id']
            await build('layout.' + kind, title, 'layout', doc, 'layout.render')
        generated = cloud_video.data['document']['shots'][0]
        timeline = {'kind': 'timeline', 'canvas': {'width': 720, 'height': 1280, 'color': '#f4f2ee'}, 'fps': 24,
            'shots': [{'id': 'opening', 'asset_id': image.data['document']['preview_asset_id'], 'duration_ms': 2000, 'crop': 'contain'},
                      {**generated, 'duration_ms': 3000, 'crop': 'contain'}],
            'voice': {'asset_id': audio.data['document']['audio_asset_id'], 'volume': 1},
            'subtitles': deepcopy(transcript.data['document']['cues']),
            'subtitle_source_audio_id': audio.data['document']['audio_asset_id']}
        await build('video.final', '随行杯 · 上新短片', 'video', timeline, 'video.render')
        if not case.get('recipes_saved'):
            for key, name in [('copy.generate', '上新卖点 · 简洁自然'), ('image.edit', '晨光主图 · 独立文字层'), ('layout.detail', '商品详情 · 四段模块')]:
                await from_work(db, actor, FromWork(revision_id=case['works'][key], name=name))
            case['recipes_saved'] = True
            write_case(case)
        print('Local detail, poster, final video and three private recipes are ready. Extra model requests: 0')
    finally:
        await db.close()


if __name__ == '__main__':
    asyncio.run(main())
