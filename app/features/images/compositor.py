from io import BytesIO
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps

from app.contracts import DomainError


def png_bytes(image):
    buf = BytesIO()
    image.save(buf, 'PNG')
    return buf.getvalue()


def paste_region(original, generated, box):
    x0, y0, x1, y1 = box
    if not 0 <= x0 < x1 <= original.width or not 0 <= y0 < y1 <= original.height:
        raise DomainError(422, 'invalid_region', '选择区域超出图片边界')
    output = original.convert('RGBA').copy()
    generated = generated.convert('RGBA').resize(original.size, Image.Resampling.LANCZOS)
    output.paste(generated.crop(box), (x0, y0))
    return output


def wrap_text(draw, text, font, width):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    lines = []
    for paragraph in text.split('\n'):
        if any(draw.textlength(c, font=font) > width for c in paragraph):
            raise DomainError(422, 'text_overflow', '文字框太窄，请减小字号或加宽文字框')
        line = ''
        for char in paragraph:
            if line and draw.textlength(line + char, font=font) > width:
                lines.append(line)
                line = ''
            line += char
        lines.append(line)
    return lines


def draw_text_layers(image, layers, font_path):
    if layers and not (font_path and Path(font_path).is_file()):
        raise DomainError(503, 'font_missing', '中文字体未准备，请在本地配置字体文件')
    draw = ImageDraw.Draw(image)
    for layer in layers:
        if not layer.text:
            continue
        font = ImageFont.truetype(font_path, layer.font_size)
        usable = min(layer.width, image.width - layer.x)
        if usable <= 0:
            raise DomainError(422, 'text_overflow', '文字框超出画布')
        lines = wrap_text(draw, layer.text, font, usable)
        line_h = int(layer.font_size * 1.45)
        if layer.y + len(lines) * line_h > image.height:
            raise DomainError(422, 'text_overflow', '文字超出画布，请移动位置或减少内容')
        for i, line in enumerate(lines):
            length = draw.textlength(line, font=font)
            offset = (usable - length) / 2 if layer.align == 'center' else usable - length if layer.align == 'right' else 0
            draw.text((layer.x + offset, layer.y + i * line_h), line, font=font, fill=layer.color, anchor='lt')


def compose(layout, foreground, background, font_path, logo=None):
    size = (layout.canvas.width, layout.canvas.height)
    out = Image.new('RGBA', size, ImageColor.getcolor(layout.canvas.color, 'RGBA'))
    if background:
        out.alpha_composite(ImageOps.fit(background.convert('RGBA'), size, method=Image.Resampling.LANCZOS))
    if foreground:
        t = layout.transform
        fg = ImageOps.contain(foreground.convert('RGBA'), (t.width, t.height), Image.Resampling.LANCZOS)
        out.alpha_composite(fg, (t.x + (t.width - fg.width) // 2, t.y + (t.height - fg.height) // 2))
    if logo:
        logo = ImageOps.contain(logo.convert('RGBA'), (int(size[0] * .16), int(size[1] * .08)))
        out.alpha_composite(logo, (int(size[0] * .06), size[1] - logo.height - int(size[0] * .05)))
    draw_text_layers(out, layout.text_layers, font_path)
    return png_bytes(out)
