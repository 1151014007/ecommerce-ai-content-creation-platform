from tests.media_config import media_font
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from pydantic import ValidationError


def test_product_foreground_is_preserved_and_image_is_real(settings):
    from app.features.images.compositor import compose
    from app.features.images.schemas import ImageLayout
    fg = Image.new('RGBA', (50, 80), '#ab5533')
    layout = ImageLayout.model_validate({'canvas': {'width': 200, 'height': 240, 'color': '#ffffff'},
        'transform': {'x': 60, 'y': 80, 'width': 50, 'height': 80}, 'text_layers': []})
    data = compose(layout, fg, None, settings.chinese_font_path)
    image = Image.open(BytesIO(data))
    assert image.size == (200, 240)
    assert image.getpixel((65, 85))[:3] == (171, 85, 51)


def test_local_text_layers_edit_without_model_call(settings):
    from app.features.images.compositor import compose
    from app.features.images.schemas import ImageLayout
    font = media_font()
    assert Path(font).exists()
    doc = {'canvas': {'width': 400, 'height': 400}, 'text_layers': [
        {'id': 'title', 'text': '每日随行', 'x': 25, 'y': 25, 'width': 330, 'font_size': 28}]}
    a = compose(ImageLayout.model_validate(doc), None, None, font)
    doc['text_layers'][0]['text'] = '轻装出行'
    b = compose(ImageLayout.model_validate(doc), None, None, font)
    assert a != b and Image.open(BytesIO(b)).size == (400, 400)
    with pytest.raises(ValidationError):
        ImageLayout.model_validate({'canvas': {'width': 100000, 'height': 200}})


async def test_unauthorized_source_rejected_before_any_cloud(client, db, settings, seeded_user):
    from app.jobs.worker import Context
    from app.features.images.service import cutout
    from app.contracts import Actor, CapabilityCommand, DomainError
    from app.jobs.service import JobService
    from app.jobs.schemas import JobLease
    from uuid import uuid4
    cmd = CapabilityCommand(operation='image.cutout', work_id=uuid4(), base_revision_id=uuid4(), params={'asset_id': str(uuid4())})
    ctx = Context(JobService(db, settings), JobLease(job_id=uuid4(), fence=1, worker_id='test', command=cmd), Actor(seeded_user.id))
    with pytest.raises(DomainError) as err:
        await cutout(ctx, cmd, {'document': {}})
    assert err.value.status == 404


@pytest.mark.parametrize('newline', ['\n', '\r\n'])
def test_multiline_chinese_headlines_preserve_intentional_blank_lines(newline):
    from PIL import ImageChops
    from app.features.images.compositor import compose
    from app.features.images.schemas import ImageLayout
    layout = ImageLayout.model_validate({'canvas': {'width': 500, 'height': 300}, 'text_layers': [
        {'id': 'headline', 'text': newline.join(['把日常，', '', '慢慢冲好。']),
         'x': 30, 'y': 30, 'width': 440, 'font_size': 40}]})
    image = Image.open(BytesIO(compose(layout, None, None, media_font()))).convert('RGB')
    ink = ImageChops.difference(image, Image.new('RGB', image.size, 'white'))
    assert ink.crop((30, 30, 470, 80)).getbbox() is not None
    assert ink.crop((30, 90, 470, 140)).getbbox() is None
    assert ink.crop((30, 146, 470, 200)).getbbox() is not None
