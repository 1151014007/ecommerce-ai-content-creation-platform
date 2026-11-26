from types import SimpleNamespace
from uuid import UUID, uuid4

from PIL import Image

from app.contracts import Actor, CapabilityCommand
from app.features.assets.service import save_bytes


async def test_region_background_edit_survives_later_text_render(db, settings, seeded_user, monkeypatch):
    from app.features.images import service
    from app.features.images.compositor import png_bytes
    from app.features.images.schemas import ImageLayout
    actor = Actor(seeded_user.id)
    fg = await save_bytes(db, settings, actor, 'subject.png', png_bytes(Image.new('RGBA', (20, 30), 'red')), 'image/png')
    bg = await save_bytes(db, settings, actor, 'background.png', png_bytes(Image.new('RGB', (100, 100), 'white')), 'image/png')
    class Transport:
        def __init__(self, cfg): pass
        async def share(self, *args, **kwargs): return 'private-key', 'https://example.invalid/input'
        async def cleanup(self, key): pass
    class Provider:
        def __init__(self, cfg): pass
        async def image(self, *args, **kwargs): return {'output': {'choices': [{'message': {'content': [{'image': 'https://example.invalid/output'}]}}]}}
        async def close(self): pass
    async def download(*args, **kwargs): return png_bytes(Image.new('RGB', (100, 100), 'blue'))
    async def external(key, action): return await action()
    monkeypatch.setattr(service, 'TosTransport', Transport)
    monkeypatch.setattr(service, 'ImageProvider', Provider)
    monkeypatch.setattr(service, 'download_result', download)
    ctx = SimpleNamespace(db=db, cfg=settings, actor=actor, lease=SimpleNamespace(job_id=uuid4()), external=external)
    layout = {'canvas': {'width': 100, 'height': 100}, 'foreground_asset_id': fg['id'], 'background_asset_id': bg['id'],
        'transform': {'x': 50, 'y': 50, 'width': 20, 'height': 30}, 'text_layers': []}
    cmd = CapabilityCommand(operation='image.edit', work_id=uuid4(), base_revision_id=uuid4(), params={
        'asset_id': bg['id'], 'layout': layout, 'prompt': '蓝色背景', 'region': [0, 0, 25, 25], 'edit_target': 'background'})
    edited = await service.generate(ctx, cmd, {})
    assert edited['document']['background_asset_id'] != bg['id']
    assert edited['document']['foreground_asset_id'] == fg['id']
    again = await service.render_layout(ctx, ImageLayout.model_validate(edited['document']))
    _, image = await service.read_image(ctx, UUID(again['document']['preview_asset_id']))
    assert image.getpixel((10, 10))[:3] == (0, 0, 255)
    assert image.getpixel((35, 35))[:3] == (255, 255, 255)
    assert image.getpixel((55, 55))[:3] == (255, 0, 0)


def test_retimed_cues_are_derived_instead_of_measured_word_timing():
    from app.features.audio.schemas import SubtitleCue
    from app.features.audio.subtitles import retime
    c = SubtitleCue(id='one', text='随行', start_ms=100, end_ms=600, timing_source='word')
    out = retime([c], 1000, 800)
    assert out[0].timing_source == 'retimed'
    assert out[0].start_ms == 80
