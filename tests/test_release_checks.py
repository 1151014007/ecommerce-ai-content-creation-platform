from pathlib import Path


def test_local_env_setup_never_overwrites_existing_private_file(tmp_path):
    from scripts.configure_local import initialize_env
    target = tmp_path / '.env'
    target.write_bytes(b'PRIVATE=keep-exactly\r\n')
    before = target.read_bytes()
    assert initialize_env(target) is False
    assert initialize_env(target) is False
    assert target.read_bytes() == before


def test_clean_env_setup_creates_independent_secrets_and_defaults_off(tmp_path):
    from dotenv import dotenv_values
    from scripts.configure_local import initialize_env
    assert initialize_env(tmp_path / '.env') is True
    cfg = dotenv_values(tmp_path / '.env')
    assert len(cfg['SESSION_SECRET']) >= 32
    assert len(cfg['BOOTSTRAP_ADMIN_PASSWORD']) >= 12
    assert cfg['POSTGRES_PASSWORD'] != cfg['BOOTSTRAP_ADMIN_PASSWORD']
    assert cfg['CLOUD_ENABLED'] == cfg['CLOUD_BULK_ENABLED'] == 'false'


def test_release_checks_detect_missing_media_tools_without_inference(settings, tmp_path):
    from scripts.verify_release import local_checks
    cfg = settings.model_copy(update={'ffmpeg_bin': str(tmp_path / 'missing-ffmpeg'),
        'ffprobe_bin': str(tmp_path / 'missing-ffprobe'), 'chinese_font_path': str(tmp_path / 'missing-font'),
        'cutout_weights_dir': tmp_path / 'missing-weights'})
    report = local_checks(cfg)
    assert all(report[k] is False for k in ['ffmpeg_h264', 'ffprobe', 'chinese_font', 'cutout_weights'])


def test_release_scan_finds_secret_bytes_and_private_paths(tmp_path):
    from scripts.verify_release import scan_files
    p = tmp_path / 'leak.txt'
    p.write_text('token = private-release-secret-123456789', encoding='utf-8')
    result = scan_files(tmp_path, ['leak.txt', '.env', '.local/media/file.png'], ['private-release-secret-123456789'])
    assert {'leak.txt', '.env', '.local/media/file.png'} <= set(result)


def test_export_source_is_not_hidden_by_runtime_ignore_rules():
    import subprocess
    from app.core.config import ROOT
    result = subprocess.run(['git', 'check-ignore', 'app/features/exports/service.py'], cwd=ROOT, capture_output=True)
    assert result.returncode == 1
    assert Path(ROOT / 'app/features/exports/service.py').is_file()
