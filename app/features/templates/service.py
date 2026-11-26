from copy import deepcopy
from uuid import UUID

from sqlalchemy import select

from app.contracts import DomainError
from app.features.assets.service import owned_asset
from app.features.cards.service import owned_revision
from app.features.templates.models import Template
from app.features.templates.schemas import TemplateInput
from app.features.works.schemas import WorkInput
from app.features.works.service import owned_work_revision, save_work


def asset_refs(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key.endswith('asset_id') and value:
                yield UUID(str(value))
            elif key.endswith('asset_ids') and isinstance(value, list):
                yield from (UUID(str(v)) for v in value)
            else:
                yield from asset_refs(value)
    elif isinstance(node, list):
        for value in node:
            yield from asset_refs(value)


def view(t):
    return {'id': str(t.id), 'name': t.name, 'kind': t.kind, 'revision': t.revision,
            'schema_version': 1, 'document': t.document, 'brand_recipe': t.brand_recipe}


async def owned_template(session, actor, template_id, lock=False):
    q = select(Template).where(Template.id == template_id, Template.owner_id == actor.user_id)
    t = await session.scalar(q.with_for_update() if lock else q)
    if t is None:
        raise DomainError(404, 'template_missing', '模板不存在')
    return t


async def save_template(db, actor, data, template_id=None):
    async with db.session() as s:
        try:
            refs = list(asset_refs(data.document))
        except (ValueError, TypeError):
            raise DomainError(422, 'invalid_asset_reference', '模板素材需要稳定的素材 ID') from None
        for aid in refs:
            await owned_asset(s, actor, aid)
        source = (await owned_revision(s, actor, data.source_card_revision_id)).data if data.source_card_revision_id else {}
        if template_id:
            t = await owned_template(s, actor, template_id, lock=True)
            if t.revision != data.expected_revision:
                raise DomainError(409, 'revision_conflict', '模板已有新版本，请刷新')
            t.revision += 1
            t.name, t.kind, t.document, t.brand_recipe, t.source_card = data.name, data.kind, data.document, data.brand_recipe, source
        else:
            t = Template(owner_id=actor.user_id, name=data.name, kind=data.kind, document=data.document,
                         brand_recipe=data.brand_recipe, source_card=source)
            s.add(t)
        await s.flush()
        return view(t)


async def from_work(db, actor, body):
    async with db.session() as s:
        r = await owned_work_revision(s, actor, body.revision_id)
        data = TemplateInput(name=body.name, kind=r.data['kind'], document=r.data['document'],
            brand_recipe=r.data['brand_recipe'], source_card_revision_id=r.data['card_revision_id'])
    return await save_template(db, actor, data)


async def apply(db, actor, template_id, body):
    async with db.session() as s:
        t = await owned_template(s, actor, template_id)
        base = await owned_work_revision(s, actor, body.base_revision_id)
        target_card = base.snapshot.get('card') or {}
        if not target_card:
            raise DomainError(422, 'product_required', '请先为当前作品选择商品资料并保存')
        images = []
        for aid in base.data.get('asset_ids', []) + target_card.get('asset_ids', []):
            a = await owned_asset(s, actor, UUID(aid))
            if a.mime.startswith('image/'):
                images.append(a)
        primary = next((a.id for a in images if a.source == 'local_cutout'), images[0].id if images else None)
        replacements = {t.source_card.get(k, ''): target_card.get(k, '') for k in ['product_name', 'brand', 'sku'] if t.source_card.get(k)}
        facts = {f['name']: f for f in target_card.get('facts', [])}
        ref_map = {}
        for old in t.source_card.get('facts', []):
            current = facts.get(old['name'])
            replacements[old['value']] = current['value'] if current and current.get('confirmed') else ''
            if current:
                ref_map[old['id']] = current['id']

        def bind(node):
            if isinstance(node, list):
                return [bind(v) for v in node]
            if isinstance(node, dict):
                result = {k: bind(v) for k, v in node.items()}
                for key in ['foreground_asset_id', 'source_asset_id']:
                    if key in result:
                        result[key] = str(primary) if primary else None
                for key in ['preview_asset_id', 'video_asset_id', 'audio_asset_id', 'subtitle_asset_id']:
                    if key in result:
                        result[key] = None
                if 'fact_refs' in result:
                    result['fact_refs'] = [ref_map[x] for x in node['fact_refs'] if x in ref_map]
                return result
            if isinstance(node, str):
                for original in sorted(replacements, key=len, reverse=True):
                    node = node.replace(original, replacements[original])
            return node
        document = bind(deepcopy(t.document))
        data = WorkInput.model_validate({**base.data, 'kind': t.kind, 'document': document, 'brand_recipe': t.brand_recipe})
    return await save_work(db, actor, base.work_id, data, body.expected_revision)
