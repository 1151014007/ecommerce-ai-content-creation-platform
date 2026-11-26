import asyncio
from uuid import uuid4

from app.features.images.schemas import TextLayer, Transform, Canvas
from app.features.images.service import read_image, save_render
from app.features.layouts.schemas import LayoutDocument, LayoutModule, RenderParams
from app.features.layouts.renderer import render
from app.jobs.handlers import register

PRESETS = [
    {'kind': 'main', 'name': '商品主图', 'ratio': '1:1'},
    {'kind': 'selling', 'name': '卖点图文', 'ratio': '3:4'},
    {'kind': 'detail', 'name': '详情长图', 'ratio': '长图'},
    {'kind': 'poster', 'name': '活动海报', 'ratio': '3:4'},
    {'kind': 'cover', 'name': '视频封面', 'ratio': '16:9'},
    {'kind': 'live_overlay', 'name': '直播贴片', 'ratio': '9:16'},
    {'kind': 'banner', 'name': '活动横幅', 'ratio': '12:5'},
]


def text(content, x=70, y=85, width=940, size=64, color='#303539'):
    return TextLayer(id=uuid4().hex, text=content, x=x, y=y, width=width, font_size=size, color=color)


def build_document(kind, card, foreground_id):
    name = card['product_name']
    brand = card.get('brand') or ''
    facts = [f for f in card.get('facts', []) if f.get('confirmed')]
    points = '\n'.join(f"{f['name']}  {f['value']}" for f in facts[:5])
    hero_h = {'main': 1080, 'selling': 1440, 'detail': 1300, 'poster': 1440, 'cover': 608, 'live_overlay': 1920, 'banner': 450}[kind]
    layers = [text(name), text(points, y=220, size=28)]
    t = Transform(x=180, y=380, width=720, height=max(400, hero_h - 440))
    color = '#f1eee7'
    if kind == 'cover':
        layers = [text(name, y=100, width=520, size=58), text(points, y=270, width=470, size=25)]
        t = Transform(x=610, y=65, width=390, height=480)
    elif kind == 'live_overlay':
        color = '#ffffff00'
        layers = [text(name, y=1580, width=780, size=58), text(points, y=1680, width=780, size=25)]
        t = Transform(x=790, y=1530, width=230, height=330)
    if brand:
        layers.append(text(brand, y=hero_h - 65, size=20, color='#80827b'))
    if kind == 'banner':
        layers = [text(name, y=55, width=540, size=52), text(points, y=165, width=500, size=25)]
        t = Transform(x=680, y=45, width=330, height=360)
    modules = [LayoutModule(id=uuid4().hex, title='商品主视觉', height=hero_h, color=color,
        foreground_asset_id=foreground_id, transform=t, text_layers=layers)]
    if kind == 'detail':
        modules.extend([
            LayoutModule(id=uuid4().hex, title='卖点与场景', height=850, color='#e8ece5',
                foreground_asset_id=foreground_id, transform=Transform(x=600, y=210, width=380, height=570),
                text_layers=[text('属于日常的好设计', width=900, size=64), text(points, y=250, width=470, size=30)]),
            LayoutModule(id=uuid4().hex, title='参数说明', height=650, color='#fbfaf7',
                text_layers=[text('产品信息', size=58), text(points, y=230, size=30)]),
            LayoutModule(id=uuid4().hex, title='使用与养护', height=600, color='#f1eee7',
                text_layers=[text('使用与养护', size=58), text('\n'.join(f['value'] for f in facts if any(
                    key in f['name'] for key in ['使用', '清洁', '养护'])), y=230, size=30)]),
        ])
    return LayoutDocument(kind=kind, canvas=Canvas(width=1080), modules=modules, source_asset_id=foreground_id)


@register('layout.render')
async def render_document(ctx, command, snapshot):
    params = RenderParams.model_validate(command.params)
    layout = params.layout or LayoutDocument.model_validate(snapshot['document'])
    images, ids = {}, set()
    for module in layout.modules:
        ids.update(x for x in [module.foreground_asset_id, module.background_asset_id, module.logo_asset_id] if x)
    for aid in ids:
        images[str(aid)] = (await read_image(ctx, aid))[1]
    data = await asyncio.to_thread(render, layout, images, ctx.cfg.chinese_font_path)
    result = await save_render(ctx, layout.model_dump(mode='json'), data)
    result['asset_ids'].extend(map(str, ids))
    return result
