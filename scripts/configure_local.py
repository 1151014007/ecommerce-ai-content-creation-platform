"""Create a private local configuration once; existing bytes are never rewritten."""
import secrets
from pathlib import Path
from dotenv import dotenv_values
from app.core.config import ROOT


def initialize_env(target=ROOT / '.env'):
    target = Path(target)
    if target.exists():
        return False
    text = (ROOT / '.env.example').read_text(encoding='utf-8')
    password = secrets.token_urlsafe(24)
    cfg = dotenv_values(stream=__import__('io').StringIO(text))
    replacements = {'POSTGRES_PASSWORD': password, 'SESSION_SECRET': secrets.token_urlsafe(48),
        'BOOTSTRAP_ADMIN_PASSWORD': secrets.token_urlsafe(18),
        'DATABASE_URL': f'postgresql+asyncpg://content_creator:{password}@127.0.0.1:15434/content_creator',
        'TEST_DATABASE_URL': f'postgresql+asyncpg://content_creator:{password}@127.0.0.1:15434/content_creator_test'}
    fonts = ['C:/Windows/Fonts/msyh.ttc', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
    replacements['CHINESE_FONT_PATH'] = next((f for f in fonts if Path(f).is_file()), cfg.get('CHINESE_FONT_PATH', ''))
    lines = [line.split('=', 1)[0] + '=' + replacements[line.split('=', 1)[0]] if '=' in line and not line.startswith('#') and line.split('=', 1)[0] in replacements else line for line in text.splitlines()]
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open('x', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
    except FileExistsError:
        return False
    return True


if __name__ == '__main__':
    print('Created local .env; inspect credentials locally.' if initialize_env() else 'Existing .env preserved byte for byte.')
