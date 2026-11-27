import asyncio
import hashlib
import json
from datetime import datetime, timezone
from io import BytesIO
from uuid import UUID, uuid4
from zipfile import ZipFile, ZIP_DEFLATED

from sqlalchemy import select
from pydantic import ValidationError

from app.contracts import DomainError
from app.features.assets.service import owned_asset
from app.features.assets.store import AssetStore, MIMES
from app.features.audio.schemas import SubtitleCue
from app.features.audio.subtitles import to_srt, validate_cues
from app.features.cards.models import ProductCard
from app.features.cards.service import owned_revision
from app.features.copy.service import grounding_issues, markdown
from app.features.exports.models import Confirmation, Export
from app.features.templates.schemas import reject_private_configuration
from app.features.templates.service import asset_refs
from app.features.works.service import owned_work_revision, owned_work


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode('utf-8')


MAX_EXPORT_BYTES = 250 * 1024**2


def verify_file(store, key, checksum):
    digest = hashlib.sha256()
    try:
        with store.path(key).open('rb') as f:
            while chunk := f.read(1024**2):
                digest.update(chunk)
    except OSError:
        raise DomainError(409, 'file_missing', '产物文件缺失，请重新生成') from None
    if digest.hexdigest() != checksum:
        raise DomainError(409, 'checksum_mismatch', '文件校验未通过，请重新生成')


def verified_read(store, key, checksum):
    try:
        data = store.path(key).read_bytes()
    except OSError:
        raise DomainError(409, 'file_missing', '产物文件缺失，请重新生成') from None
    if hashlib.sha256(data).hexdigest() != checksum:
        raise DomainError(409, 'checksum_mismatch', '文件校验未通过，请重新生成')
    return data


async def validate_revision(s, cfg, actor, rid, confirmed=True):
    r = await owned_work_revision(s, actor, rid)
    await owned_work(s, actor, r.work_id, lock=True)
    if r.data.get('card_revision_id'):
        c = await owned_revision(s, actor, UUID(r.data['card_revision_id']))
        current = await s.get(ProductCard, c.card_id, with_for_update=True)
        if current.revision != c.revision:
            raise DomainError(409, 'source_updated', '商品资料已更新，请使用最新资料检查并保存作品')
        until = c.data.get('price_valid_until')
        if until and datetime.fromisoformat(until) <= datetime.now(timezone.utc):
            raise DomainError(409, 'price_expired', '商品价格有效期已过，请更新资料后重新检查')
    d = r.data['document']
    if r.data['kind'] in {'image', 'layout'} and d.get('canvas') and not d.get('preview_asset_id'):
        raise DomainError(409, 'render_required', '当前图文尚未渲染，请先生成这一版本的实际图片')
    if r.data['kind'] == 'video' and (d.get('composition_required') or (d.get('shots') and not d.get('video_asset_id'))):
        raise DomainError(409, 'render_required', '镜头已修改，请重新渲染完整成片')
    blocks = list(d.get('blocks') or [])
    layers = [*d.get('text_layers', []), *[t for m in d.get('modules', []) for t in m.get('text_layers', [])],
              *d.get('cues', []), *d.get('subtitles', [])]
    blocks += [{'text': x.get('text', ''), 'fact_refs': x.get('fact_refs', [])} for x in layers]
    if d.get('text'):
        blocks.append({'text': d['text']})
    issues = grounding_issues(blocks, r.snapshot.get('confirmed_facts', []))
    if issues:
        raise DomainError(409, 'review_issues', '；'.join(issues)[:900])
    if d.get('needs_revoice') or d.get('review_revoice'):
        raise DomainError(409, 'revoice_required', '译稿尚未重新配音，请完成配音和校时')
    try:
        reject_private_configuration(d)
        refs = set(asset_refs(d)) | {UUID(a) for a in r.data.get('asset_ids', [])}
    except (ValueError, TypeError):
        raise DomainError(409, 'invalid_document', '作品包含无效素材引用或临时授权信息') from None
    assets = []
    store = AssetStore(cfg.media_root)
    for aid in refs:
        a = await owned_asset(s, actor, aid)
        await asyncio.to_thread(verify_file, store, a.storage_key, a.sha256)
        assets.append(a)
    if r.data['kind'] in {'image', 'layout'} and d.get('canvas'):
        preview = next((a for a in assets if str(a.id) == d.get('preview_asset_id')), None)
        if not preview or any(preview.info.get(k) != d['canvas'].get(k) for k in ['width', 'height']):
            raise DomainError(409, 'render_required', '图片尺寸与当前画布不一致，请重新渲染')
    cues = d.get('cues') or d.get('subtitles')
    if cues:
        try:
            parsed = [SubtitleCue.model_validate(c) for c in cues]
            duration = d.get('duration_ms')
            av = next((a for a in assets if str(a.id) == d.get('audio_asset_id') or str(a.id) == d.get('video_asset_id')), None)
            if av:
                duration = round(av.info.get('duration', 0) * 1000)
            if not duration:
                raise ValueError('missing duration')
            validate_cues(parsed, duration)
        except (ValidationError, ValueError):
            raise DomainError(409, 'subtitle_review', '请核实字幕时间及对应音视频') from None
    if confirmed:
        confirmation = await s.get(Confirmation, r.id)
        if not confirmation or confirmation.content_hash != r.content_hash:
            raise DomainError(409, 'confirmation_required', '请先检查并确认这一版本的内容')
    return r, assets


async def confirm(db, cfg, actor, rid, digest):
    async with db.session() as s:
        r, _ = await validate_revision(s, cfg, actor, rid, False)
        if digest != r.content_hash:
            raise DomainError(409, 'content_changed', '作品内容已变化，请重新打开并检查')
        c = await s.get(Confirmation, rid)
        if c is None:
            s.add(Confirmation(revision_id=rid, content_hash=digest))
        return {'revision_id': str(rid), 'content_hash': digest, 'confirmed': True}


def view(e):
    return {'id': str(e.id), 'revision_id': str(e.revision_id), 'sha256': e.sha256, 'manifest': e.manifest,
            'created_at': e.created_at.isoformat()}


def package(cfg, r, assets, selection):
    doc, files, provenance = r.data['document'], {}, []
    if selection.text and doc.get('blocks'):
        files['content.md'] = markdown(doc).encode('utf-8')
        files['content.txt'] = '\n\n'.join(b['text'] for b in doc['blocks']).encode('utf-8')
    if selection.text and doc.get('text'):
        files['script.txt'] = doc['text'].encode('utf-8')
    if selection.editable:
        files['editable/document.json'] = json_bytes(doc)
    if selection.srt and (doc.get('cues') or doc.get('subtitles')):
        files['subtitles.srt'] = to_srt([SubtitleCue.model_validate(c) for c in doc.get('cues') or doc['subtitles']]).encode('utf-8')
    output_ids = {doc.get(k) for k in ['preview_asset_id', 'video_asset_id', 'audio_asset_id', 'subtitle_asset_id']}
    chosen = [a for a in assets if selection.editable or (str(a.id) in output_ids and (
        (selection.images and a.mime.startswith('image/')) or (selection.video and a.mime.startswith('video/')) or
        (selection.audio and a.mime.startswith('audio/')) or (selection.srt and a.mime == 'application/x-subrip')))]
    expected = sum(map(len, files.values())) + sum(a.size for a in chosen)
    if (not files and not chosen) or expected > MAX_EXPORT_BYTES:
        raise DomainError(422, 'export_size', '内容包为空或超过 250 MiB，请减少选择')
    entries = [{'path': name, 'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data)} for name, data in sorted(files.items())]
    b, used = BytesIO(), sum(map(len, files.values()))
    with ZipFile(b, 'w', ZIP_DEFLATED) as z:
        for name, data in sorted(files.items()):
            z.writestr(name, data)
        for asset in chosen:
            name = f'assets/{asset.id}{MIMES[asset.mime]}'
            digest, size = hashlib.sha256(), 0
            try:
                with AssetStore(cfg.media_root).path(asset.storage_key).open('rb') as source, z.open(name, 'w') as target:
                    while chunk := source.read(1024**2):
                        used += len(chunk)
                        size += len(chunk)
                        if used > MAX_EXPORT_BYTES:
                            raise DomainError(422, 'export_size', '内容包超过 250 MiB，请减少选择')
                        digest.update(chunk)
                        target.write(chunk)
            except OSError:
                raise DomainError(409, 'file_missing', '产物文件缺失，请重新生成') from None
            if digest.hexdigest() != asset.sha256 or size != asset.size:
                raise DomainError(409, 'checksum_mismatch', '文件校验未通过，请重新生成')
            entries.append({'path': name, 'sha256': asset.sha256, 'size': size})
            provenance.append({'asset_id': str(asset.id), 'source': asset.source, 'model': asset.info.get('model'), 'path': name})
        manifest = {'schema_version': 1, 'work_id': str(r.work_id), 'revision_id': str(r.id), 'revision': r.revision,
            'content_hash': r.content_hash, 'source_card_revision_id': r.data.get('card_revision_id'),
            'selection': selection.model_dump(), 'sources': provenance, 'files': sorted(entries, key=lambda x: x['path'])}
        z.writestr('manifest.json', json_bytes(manifest))
    if b.tell() > MAX_EXPORT_BYTES:
        raise DomainError(422, 'export_size', '压缩包超过 250 MiB，请减少选择')
    return b.getvalue(), manifest


async def create(db, cfg, actor, body, key):
    store, path = AssetStore(cfg.media_root), None
    try:
        async with db.session() as s:
            r, assets = await validate_revision(s, cfg, actor, body.revision_id)
            existing = await s.scalar(select(Export).where(Export.owner_id == actor.user_id, Export.idempotency_key == key))
            if existing:
                if existing.revision_id != r.id or existing.selection != body.selection.model_dump():
                    raise DomainError(409, 'idempotency_conflict', '该导出键已用于另一版本或选择')
                return view(existing)
            data, manifest = await asyncio.to_thread(package, cfg, r, assets, body.selection)
            await validate_revision(s, cfg, actor, body.revision_id)
            eid = uuid4()
            storage_key = f'{actor.user_id}/exports/{eid}.zip'
            path = store.path(storage_key)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as f:
                f.write(data)
            e = Export(id=eid, owner_id=actor.user_id, revision_id=r.id, idempotency_key=key,
                selection=body.selection.model_dump(), storage_key=storage_key, sha256=hashlib.sha256(data).hexdigest(), manifest=manifest)
            s.add(e)
            await s.flush()
            return view(e)
    except BaseException:
        if path:
            path.unlink(missing_ok=True)
        raise


async def download(db, cfg, actor, eid):
    async with db.session() as s:
        e = await s.scalar(select(Export).where(Export.id == eid, Export.owner_id == actor.user_id))
        if e is None:
            raise DomainError(404, 'export_missing', '内容包不存在')
        await validate_revision(s, cfg, actor, e.revision_id)
        return await asyncio.to_thread(verified_read, AssetStore(cfg.media_root), e.storage_key, e.sha256)
