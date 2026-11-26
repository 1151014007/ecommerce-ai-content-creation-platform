from io import BytesIO

from PIL import Image

from app.features.images.compositor import compose, png_bytes
from app.features.images.schemas import ImageLayout, Canvas


def render(layout, images, font_path):
    out = Image.new('RGBA', (layout.canvas.width, layout.canvas.height), (0, 0, 0, 0))
    offset = 0
    for module in layout.modules:
        image_layout = ImageLayout(canvas=Canvas(width=layout.canvas.width, height=module.height, color=module.color),
            transform=module.transform, text_layers=module.text_layers)
        data = compose(image_layout, images.get(str(module.foreground_asset_id)),
                       images.get(str(module.background_asset_id)), font_path, images.get(str(module.logo_asset_id)))
        with Image.open(BytesIO(data)) as tile:
            out.paste(tile, (0, offset))
        offset += module.height
    return png_bytes(out)
