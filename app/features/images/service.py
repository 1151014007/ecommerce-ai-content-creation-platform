import asyncio
from copy import deepcopy
from io import BytesIO
from uuid import UUID

from PIL import Image, ImageOps, ImageColor

from app.contracts import DomainError
from app.features.assets.service import owned_asset, save_bytes
from app.features.assets.store import AssetStore
from app.features.images.compositor import compose, paste_region, png_bytes
from app.features.images.schemas import ImageLayout, ImageParams, Canvas, Transform
from app.jobs.handlers import register
from app.providers.aliyun.images import ImageProvider, image_url
from app.providers.cutout import remove_background
from app.providers.downloads import download_result
from app.providers.storage import TosTransport


async def read_image(ctx, asset_id):
    async with ctx.db.session() as s:
        a = await owned_asset(s, ctx.actor, UUID(str(asset_id)))
        if not a.mime.startswith('image/'):
            raise DomainError(422, 'image_required', '请选择图片素材')
        path = AssetStore(ctx.cfg.media_root).path(a.storage_key)
        try:
            with Image.open(path) as image:
                image.load()
                return a, ImageOps.exif_transpose(image).convert('RGBA')
        except OSError:
            raise DomainError(410, 'asset_missing', '图片文件缺失或已损坏') from None


async def save_render(ctx, document, data, source='local_composition', extra=None):
    a = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'product-content.png', data, 'image/png', source, extra)
    document = deepcopy(document)
    document['preview_asset_id'] = a['id']
    return {'document': document, 'asset_ids': [a['id']], 'usage': {}}


@register('image.cutout')
async def cutout(ctx, command, snapshot):
    params = ImageParams.model_validate(command.params)
    if not params.asset_id:
        raise DomainError(422, 'image_required', '请先选择商品原图')
    asset, image = await read_image(ctx, params.asset_id)
    data = await asyncio.to_thread(remove_background, image, ctx.cfg.cutout_weights_dir)
    fg = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'product-cutout.png', data, 'image/png', 'local_cutout',
                          {'original_asset_id': str(asset.id), 'model': 'u2netp'})
    layout = ImageLayout(canvas=Canvas(width=image.width, height=image.height, color='#ffffff00'),
        foreground_asset_id=fg['id'], source_asset_id=asset.id, preview_asset_id=fg['id'],
        transform=Transform(x=0, y=0, width=image.width, height=image.height))
    return {'document': layout.model_dump(mode='json'), 'asset_ids': [fg['id']], 'usage': {}}


async def render_layout(ctx, layout):
    fg = (await read_image(ctx, layout.foreground_asset_id))[1] if layout.foreground_asset_id else None
    bg = (await read_image(ctx, layout.background_asset_id))[1] if layout.background_asset_id else None
    logo = (await read_image(ctx, layout.logo_asset_id))[1] if layout.logo_asset_id else None
    data = await asyncio.to_thread(compose, layout, fg, bg, ctx.cfg.chinese_font_path, logo)
    result = await save_render(ctx, layout.model_dump(mode='json'), data)
    result['asset_ids'].extend(str(a) for a in [layout.foreground_asset_id, layout.background_asset_id,
                                              layout.logo_asset_id] if a)
    return result


@register('image.compose')
async def composite(ctx, command, snapshot):
    params = ImageParams.model_validate(command.params)
    layout = params.layout or ImageLayout.model_validate(snapshot['document'])
    if not layout.foreground_asset_id and not layout.background_asset_id and not layout.text_layers:
        raise DomainError(422, 'empty_layout', '请添加商品图或文字图层')
    return await render_layout(ctx, layout)


@register('image.generate')
@register('image.edit')
async def generate(ctx, command, snapshot):
    params = ImageParams.model_validate(command.params)
    if not params.prompt.strip():
        raise DomainError(422, 'prompt_required', '请描述要生成的场景或修改要求')
    layout = params.layout or ImageLayout.model_validate(snapshot['document'])
    transport, key, references, original = None, None, [], None
    if command.operation == 'image.edit':
        if not params.asset_id:
            raise DomainError(422, 'image_required', '请选择需要修改的图片')
        if params.edit_target == 'background':
            # Edit only the background; text and product remain independent editable layers.
            size = (layout.canvas.width, layout.canvas.height)
            original = Image.new('RGBA', size, ImageColor.getcolor(layout.canvas.color, 'RGBA'))
            if layout.background_asset_id:
                _, bg = await read_image(ctx, layout.background_asset_id)
                original.alpha_composite(ImageOps.fit(bg, size))
            base = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'background-reference.png', png_bytes(original),
                                    'image/png', 'local_composition')
            async with ctx.db.session() as s:
                a = await owned_asset(s, ctx.actor, UUID(base['id']))
        else:
            a, original = await read_image(ctx, params.asset_id)
        if params.edit_target == 'flatten' and not params.region and not params.allow_product_change:
            raise DomainError(422, 'edit_intent_required', '全图修改可能改变商品外观，请明确确认后执行')
        if params.region:
            paste_region(original, original, params.region)  # Validate before any paid request.
        transport = TosTransport(ctx.cfg)
        key, url = await transport.share(a, AssetStore(ctx.cfg.media_root).path(a.storage_key), transfer_id=ctx.lease.job_id)
        references = [url]
    provider = ImageProvider(ctx.cfg)
    try:
        prompt = params.prompt if references else '只生成电商商品摄影背景，不生成商品、不添加文字，留出主体摆放空间。' + params.prompt
        response = await ctx.external('image', lambda: provider.image(prompt, size=params.size, references=references))
        data = await download_result(image_url(response), max_bytes=20 * 1024**2)
        with Image.open(BytesIO(data)) as image:
            if image.width * image.height > 32_000_000:
                raise DomainError(422, 'image_too_large', '模型返回图片像素超限')
            image.load()
            image = image.convert('RGBA')
        if original is not None:
            image = paste_region(original, image, params.region) if params.region else image
            edited = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'edited-background.png', png_bytes(image), 'image/png',
                'aliyun_image_edit', {'model': ctx.cfg.image_edit_model, 'original_asset_id': str(params.asset_id)})
            if params.edit_target == 'flatten':
                # A requested full-image edit is a new raster base, never stale layer references.
                layout.foreground_asset_id, layout.logo_asset_id, layout.text_layers = None, None, []
            layout.background_asset_id = UUID(edited['id'])
            result = await render_layout(ctx, layout)
        else:
            bg = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'generated-background.png', png_bytes(image), 'image/png',
                                  'aliyun_generation', {'model': ctx.cfg.image_model})
            layout.background_asset_id = UUID(bg['id'])
            result = await render_layout(ctx, layout)
            result['asset_ids'].append(bg['id'])
        result['usage'] = response.get('usage') or {'basis': 'unknown'}
        if key:
            try:
                await transport.cleanup(key)
            except Exception:
                pass  # TosTransport durably records the failed cleanup for retry.
        return result
    finally:
        await provider.close()
