from io import BytesIO

import pytest
from PIL import Image


@pytest.mark.parametrize('ratio,expected', [('1:1', (1080, 1080)), ('3:4', (1080, 1440)), ('9:16', (1080, 1920))])
def test_ratio_adaptation_protects_product_and_renders_real_pixels(ratio, expected):
    from app.features.adapt.service import resize_document
    from app.features.images.schemas import ImageLayout
    from app.features.images.compositor import compose
    doc = {'canvas': {'width': 1080, 'height': 1080, 'color': '#ffffff'}, 'transform': {
        'x': 140, 'y': 230, 'width': 800, 'height': 750}, 'text_layers': []}
    result = resize_document(doc, ratio)
    t = result['transform']
    assert 0 <= t['x'] and t['x'] + t['width'] <= expected[0]
    assert 0 <= t['y'] and t['y'] + t['height'] <= expected[1]
    image = Image.new('RGBA', (100, 160), '#dcac91')
    rendered = Image.open(BytesIO(compose(ImageLayout.model_validate(result), image, None, '')))
    assert rendered.size == expected
