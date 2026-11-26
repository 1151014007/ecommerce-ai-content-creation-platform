"""Explicit, bounded business verification; never auto retry a paid submission."""
import argparse
import asyncio
import hashlib
import json
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select

from app.contracts import Actor, CapabilityCommand, DomainError
from app.core.config import ROOT, get_settings
from app.core.db import Database
from app.features.assets.service import save_bytes, owned_asset
from app.features.cards.schemas import CardInput
from app.features.cards.service import save_card
from app.features.works.schemas import WorkInput
from app.features.works.service import save_work, owned_work_revision
from app.jobs.load import load_handlers
from app.jobs.service import JobService, TERMINAL
from app.jobs.worker import run_once
from app.models import User

CAPS = ['copy.generate', 'vision.extract', 'image.generate', 'image.edit', 'audio.tts', 'audio.asr', 'video.generate']
CASE = ROOT / '.local/showcase/case.json'


def bounded_settings(cfg, max_requests):
    if max_requests != 1:
        raise ValueError('Business verification permits exactly one model request per capability')
    return cfg.model_copy(update={'cloud_enabled': True, 'cloud_bulk_enabled': False,
        'cloud_credit_reserve_per_call': Decimal(100), 'cloud_max_estimated_credits_per_job': Decimal(100),
        'cloud_daily_limit_credits': Decimal(1000)})


def public_report(cap, job):
    usage = job.get('usage') or {}
    return {'capability': cap, 'profile': 'token_plan', 'verification': 'cloud_verified' if job['status'] == 'succeeded' else 'unverified',
        'status': job['status'], 'job_fingerprint': hashlib.sha256(job['id'].encode()).hexdigest()[:12],
        'request_bound': 1, 'cost_basis': 'measured' if usage.get('status') == 'settled' else 'unmeasured',
        'reserve_credits': usage.get('reserved'), 'reserve_state': usage.get('status'),
        'note': '人工预留，不是实际扣减预测；账单需在控制台核对。无自动重发。'}


def read_case():
    return json.loads(CASE.read_text(encoding='utf-8')) if CASE.exists() else {}


def write_case(case):
    CASE.parent.mkdir(parents=True, exist_ok=True)
    temp = CASE.with_suffix('.tmp')
    temp.write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(CASE)


async def revision(db, actor, rid):
    async with db.session() as s:
        return await owned_work_revision(s, actor, UUID(rid))


async def prepare(db, cfg, actor, case):
    if case.get('source_id'):
        return
    source = ROOT / '.local/showcase/product-source.png'
    if not source.is_file():
        raise ValueError('Prepare your own product image at .local/showcase/product-source.png first')
    image = await save_bytes(db, cfg, actor, '随行杯-自制商品原图.png', source.read_bytes(), 'image/png', 'self_created')
    card = await save_card(db, actor, None, CardInput(product_name='便携随行杯', sku='DAILY-CUP', brand='Commerce Studio',
        facts=[{'id': 'color', 'name': '外观颜色', 'value': '雾蓝色', 'confirmed': True, 'source': '作者自制概念商品图'}],
        asset_ids=[image['id']]))
    case.update(source_id=image['id'], card_revision_id=card['id'], jobs={}, works={})
    write_case(case)


async def make_command(db, cfg, actor, case, cap):
    layout = {'kind': 'product_image', 'canvas': {'width': 1024, 'height': 1024, 'color': '#f3f1ed'},
        'foreground_asset_id': case['source_id'], 'source_asset_id': case['source_id'],
        'transform': {'x': 300, 'y': 270, 'width': 430, 'height': 650}, 'text_layers': [
            {'id': 'title', 'text': '轻装随行', 'x': 75, 'y': 85, 'width': 860, 'font_size': 64, 'color': '#303541'},
            {'id': 'sub', 'text': '把从容，带进日常。', 'x': 78, 'y': 185, 'width': 850, 'font_size': 26, 'color': '#6a6e76'}]}
    params, kind, doc = {}, 'copy', {'blocks': []}
    if cap == 'copy.generate':
        params = {'kind': 'selling_points', 'language': 'zh-CN', 'channel': '通用电商', 'instruction': '为自制概念随行杯写一段简洁的上新文案，不写价格、容量、保温或材质，不虚构产品性能。'}
    elif cap == 'vision.extract':
        params = {'asset_id': case['source_id']}
    elif cap == 'image.generate':
        kind, doc = 'image', layout
        params = {'prompt': '克制的高端静物摄影布景，暖灰色石材台面，左侧柔和日光，细腻真实纹理，中央空置，无商品，无文字，无标志', 'layout': layout, 'size': '1024*1024'}
    elif cap == 'image.edit':
        previous = await revision(db, actor, case['works']['image.generate'])
        kind, doc = 'image', previous.data['document']
        params = {'asset_id': doc['preview_asset_id'], 'layout': doc, 'prompt': '仅把画面左上方背景变为更浅的暖灰色柔和晨光，保持石材纹理，不添加文字和物件',
            'region': [0, 0, 350, 350], 'edit_target': 'background'}
    elif cap == 'audio.tts':
        kind = 'audio'
        params = {'text': '把从容带进日常，随行杯陪你轻装出发。', 'voice': 'longanlingxin'}
    elif cap == 'audio.asr':
        previous = await revision(db, actor, case['works']['audio.tts'])
        kind = 'audio'
        params = {'asset_id': previous.data['document']['audio_asset_id']}
    elif cap == 'video.generate':
        previous = await revision(db, actor, case['works'].get('image.edit') or case['works']['image.generate'])
        kind = 'video'
        doc = {'kind': 'timeline', 'canvas': {'width': 720, 'height': 720}, 'shots': [], 'mute': True, 'subtitles': []}
        params = {'asset_id': previous.data['document']['preview_asset_id'], 'prompt': '固定机位的电商商品展示，镜头极缓慢推进，柔和晨光轻微变化，保持杯子造型及画面文字，不新增文字或商品，平稳自然', 'duration': 3, 'resolution': '480P', 'ratio': 'adaptive'}
    else:
        raise ValueError('Unknown capability')
    w = await save_work(db, actor, None, WorkInput(title={'copy.generate': '随行杯 · 上新卖点', 'vision.extract': '随行杯 · 识图资料',
        'image.generate': '随行杯 · 晨光主图', 'image.edit': '随行杯 · 局部精修', 'audio.tts': '随行杯 · 商品口播',
        'audio.asr': '随行杯 · 口播字幕', 'video.generate': '随行杯 · 动态镜头'}[cap], kind=kind,
        card_revision_id=case['card_revision_id'], asset_ids=[case['source_id']], document=doc))
    return CapabilityCommand(operation=cap, work_id=w['work_id'], base_revision_id=w['id'], params=params)


async def verify(cap, max_requests):
    cfg = bounded_settings(get_settings(), max_requests)
    cfg.validate_runtime()
    load_handlers()
    db = Database(cfg.database_url)
    try:
        async with db.session() as s:
            user = await s.scalar(select(User).where(User.username == cfg.bootstrap_admin_username))
            if user is None:
                raise ValueError('Initialize the local administrator first')
            actor = Actor(user.id)
        case = read_case()
        await prepare(db, cfg, actor, case)
        runner = JobService(db, cfg)
        jid = case['jobs'].get(cap)
        if not jid:
            command = await make_command(db, cfg, actor, case, cap)
            quote = await runner.preview(actor, command)
            if quote['metrics']['requests'] > max_requests:
                raise ValueError('Analyzed input exceeds the explicit request bound; trim it before retrying')
            job = await runner.execute(actor, command, UUID(quote['id']), 'business-case-v1:' + cap)
            jid = job['id']
            case['jobs'][cap] = jid
            write_case(case)
        for _ in range(100):
            job = await runner.get(actor, UUID(jid))
            if job['status'] in TERMINAL:
                break
            await run_once(runner, 'bounded-business-verification')
            job = await runner.get(actor, UUID(jid))
            print(json.dumps({'capability': cap, 'status': job['status']}, ensure_ascii=False), flush=True)
            if job['status'] == 'waiting_provider':
                await asyncio.sleep(15)
        report = public_report(cap, job)
        report['files'] = []
        if job['status'] == 'succeeded':
            case['works'][cap] = job['result']['proposed_revision_id']
            async with db.session() as s:
                for aid in job['result']['asset_ids']:
                    a = await owned_asset(s, actor, UUID(aid))
                    report['files'].append({'sha256': a.sha256, 'mime': a.mime, 'bytes': a.size,
                        **{k: a.info[k] for k in ['width', 'height', 'duration', 'codec', 'has_audio'] if k in a.info}})
            write_case(case)
        reports = ROOT / '.local/reports'
        reports.mkdir(parents=True, exist_ok=True)
        (reports / (cap.replace('.', '-') + '.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False), flush=True)
        return job['status'] == 'succeeded'
    finally:
        await db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capability', choices=CAPS, required=True)
    parser.add_argument('--max-requests', type=int, choices=[1], required=True)
    args = parser.parse_args()
    try:
        success = asyncio.run(verify(args.capability, args.max_requests))
    except DomainError as e:
        print(json.dumps({'status': 'blocked', 'code': e.code, 'message': e.message}, ensure_ascii=False))
        success = False
    except Exception as e:
        print(json.dumps({'status': 'blocked', 'error_type': type(e).__name__}))
        success = False
    raise SystemExit(0 if success else 1)


if __name__ == '__main__':
    main()
