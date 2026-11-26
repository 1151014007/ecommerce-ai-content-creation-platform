from io import BytesIO

import pytest
from PIL import Image

from app.contracts import DomainError


def facts():
    return {'product_name': '随行杯', 'brand': 'MORI', 'facts': [
        {'id': 'capacity', 'name': '容量', 'value': '350ml', 'confirmed': True},
        {'id': 'guess', 'name': '材质', 'value': '未提供', 'confirmed': False}]}


@pytest.mark.parametrize('kind', ['main', 'selling', 'detail', 'poster', 'cover', 'live_overlay'])
def test_six_actual_materials_render_and_keep_editable_structure(kind):
    from app.features.layouts.service import build_document
    from app.features.layouts.renderer import render
    layout = build_document(kind, facts(), None)
    assert layout.kind == kind and layout.modules
    assert not any('价格' in layer.text or '元' in layer.text for m in layout.modules for layer in m.text_layers)
    image = Image.open(BytesIO(render(layout, {}, 'C:/Windows/Fonts/msyh.ttc')))
    assert image.format == 'PNG'
    if kind == 'detail':
        assert image.height > image.width * 2
    if kind == 'live_overlay':
        assert image.mode == 'RGBA' and image.getchannel('A').getextrema()[0] == 0


def test_module_reorder_and_text_edit_preserve_foreground():
    from app.features.layouts.service import build_document
    from app.features.layouts.renderer import render
    from uuid import uuid4
    aid = uuid4()
    layout = build_document('detail', facts(), aid)
    foreground = Image.new('RGBA', (120, 200), '#e0bd88')
    a = Image.open(BytesIO(render(layout, {str(aid): foreground}, 'C:/Windows/Fonts/msyh.ttc')))
    # Parameter and instructions modules have distinct content and can be rearranged.
    layout.modules[1], layout.modules[2] = layout.modules[2], layout.modules[1]
    b = Image.open(BytesIO(render(layout, {str(aid): foreground}, 'C:/Windows/Fonts/msyh.ttc')))
    assert a.tobytes() != b.tobytes()
    layout.modules[0].text_layers[0].text = '今日随行'
    c = Image.open(BytesIO(render(layout, {str(aid): foreground}, 'C:/Windows/Fonts/msyh.ttc')))
    module = layout.modules[0]
    t = module.transform
    assert b.getpixel((t.x + t.width // 2, t.y + t.height // 2)) == c.getpixel((t.x + t.width // 2, t.y + t.height // 2))


def test_missing_font_and_overflow_stop_broken_exports():
    from app.features.layouts.service import build_document
    from app.features.layouts.renderer import render
    layout = build_document('poster', facts(), None)
    with pytest.raises(DomainError, match='字体'):
        render(layout, {}, '')
    layout.modules[0].text_layers[0].text = '很长的商品文案' * 500
    with pytest.raises(DomainError, match='超出'):
        render(layout, {}, 'C:/Windows/Fonts/msyh.ttc')
