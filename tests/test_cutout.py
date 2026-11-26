from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from app.contracts import DomainError


def product_image():
    im = Image.new('RGB', (320, 320), '#f5eee0')
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle((110, 60, 210, 270), radius=24, fill='#555f72')
    draw.rounded_rectangle((125, 40, 195, 80), radius=8, fill='#282e3c')
    draw.rectangle((124, 135, 196, 175), fill='#e1ddd1')
    return im


def test_missing_weights_never_download(tmp_path):
    from app.providers.cutout import remove_background
    with pytest.raises(DomainError, match='权重'):
        remove_background(product_image(), tmp_path)
    assert not list(tmp_path.iterdir())


def test_real_cpu_cutout_has_foreground_and_transparency():
    from app.providers.cutout import remove_background
    from app.core.config import get_settings
    data = remove_background(product_image(), get_settings().cutout_weights_dir)
    image = Image.open(BytesIO(data))
    assert image.mode == 'RGBA'
    alpha = image.getchannel('A')
    assert alpha.getextrema()[0] < 10 and alpha.getextrema()[1] > 240
    assert alpha.getpixel((160, 150)) > 200
    assert alpha.getpixel((5, 5)) < 20
