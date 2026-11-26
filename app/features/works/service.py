import hashlib
import json
from copy import deepcopy
from uuid import UUID

from sqlalchemy import select

from app.contracts import DomainError
from app.features.assets.service import owned_asset
from app.features.cards.service import owned_revision
from app.features.works.models import Work, WorkRevision
from app.features.works.schemas import WorkInput


def content_hash(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def view(r):
    return {'id': str(r.id), 'work_id': str(r.work_id), 'revision': r.revision, 'candidate': r.candidate,
            'parent_id': str(r.parent_id) if r.parent_id else None, 'data': r.data,
            'content_hash': r.content_hash, 'created_at': r.created_at.isoformat()}


async def owned_work(session, actor, work_id, lock=False):
    query = select(Work).where(Work.id == work_id, Work.owner_id == actor.user_id)
    if lock:
        query = query.with_for_update()
    work = await session.scalar(query)
    if work is None:
        raise DomainError(404, 'work_missing', '作品不存在')
    return work


async def owned_work_revision(session, actor, revision_id):
    r = await session.scalar(select(WorkRevision).join(Work).where(
        WorkRevision.id == revision_id, Work.owner_id == actor.user_id))
    if r is None:
        raise DomainError(404, 'revision_missing', '作品版本不存在')
    return r


async def build_snapshot(session, actor, data):
    card = None
    asset_ids = set(data.asset_ids)
    if data.card_revision_id:
        c = await owned_revision(session, actor, data.card_revision_id)
        card = c.data
        asset_ids.update(UUID(a) for a in card.get('asset_ids', []))
    assets = []
    for aid in sorted(asset_ids, key=str):
        a = await owned_asset(session, actor, aid)
        assets.append({'id': str(a.id), 'sha256': a.sha256, 'mime': a.mime, 'source': a.source})
    return {'card_revision_id': str(data.card_revision_id) if data.card_revision_id else None, 'card': card,
            'confirmed_facts': [f for f in (card or {}).get('facts', []) if f['confirmed']],
            'assets': assets, 'brand_recipe': data.brand_recipe}


async def append_revision(session, work, data, snapshot, parent_id, candidate=False):
    work.revision += 1
    r = WorkRevision(work_id=work.id, revision=work.revision, data=data, snapshot=snapshot,
                     content_hash=content_hash({'data': data, 'snapshot': snapshot}),
                     parent_id=parent_id, candidate=candidate)
    session.add(r)
    await session.flush()
    if not candidate:
        work.current_revision_id = r.id
        work.title, work.kind = data['title'], data['kind']
    return view(r)


async def save_work(db, actor, work_id, data, expected_revision=0):
    async with db.session() as session:
        if work_id:
            work = await owned_work(session, actor, work_id, lock=True)
        else:
            work = Work(owner_id=actor.user_id, revision=0, title=data.title, kind=data.kind)
            session.add(work)
            await session.flush()
        if work.revision != expected_revision:
            raise DomainError(409, 'revision_conflict', '作品已有新版本，请刷新后再编辑')
        snapshot = await build_snapshot(session, actor, data)
        return await append_revision(session, work, data.model_dump(mode='json'), snapshot, work.current_revision_id)


async def get_snapshot(db, actor, revision_id):
    async with db.session() as session:
        r = await owned_work_revision(session, actor, revision_id)
        return {'work_id': str(r.work_id), 'revision_id': str(r.id), 'content_hash': r.content_hash,
                'document': r.data['document'], **deepcopy(r.snapshot)}


async def propose_result(db, actor, base_revision_id, document, asset_ids=()):
    async with db.session() as session:
        return await propose_in_session(session, actor, base_revision_id, document, asset_ids)


async def propose_in_session(session, actor, base_revision_id, document, asset_ids=()):
    base = await owned_work_revision(session, actor, base_revision_id)
    work = await owned_work(session, actor, base.work_id, lock=True)
    data = deepcopy(base.data)
    data['document'] = document
    data['asset_ids'] = list(dict.fromkeys([*data.get('asset_ids', []), *map(str, asset_ids)]))
    snapshot = await build_snapshot(session, actor, WorkInput.model_validate(data))
    return await append_revision(session, work, data, snapshot, base.id, work.current_revision_id != base.id)


async def restore_work(db, actor, work_id, body):
    async with db.session() as session:
        work = await owned_work(session, actor, work_id, lock=True)
        r = await owned_work_revision(session, actor, body.revision_id)
        if r.work_id != work.id:
            raise DomainError(404, 'revision_missing', '作品版本不存在')
        if work.revision != body.expected_revision:
            raise DomainError(409, 'revision_conflict', '作品已有新版本，请刷新')
        return await append_revision(session, work, deepcopy(r.data), deepcopy(r.snapshot), work.current_revision_id)
