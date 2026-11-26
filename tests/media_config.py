from pathlib import Path
from dotenv import dotenv_values
from app.core.config import ROOT


def media_font():
    cfg = dotenv_values(ROOT / '.env')
    options = [cfg.get('CHINESE_FONT_PATH'), 'C:/Windows/Fonts/msyh.ttc', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
    return next(str(p) for p in options if p and Path(p).is_file())
