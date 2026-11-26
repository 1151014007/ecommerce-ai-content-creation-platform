from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.contracts import DomainError
from app.providers.storage import TosTransport


async def test_storage_stays_private_and_records_cleanup_failure(settings, tmp_path):
    class Client:
        def put_object_from_file(self, bucket, key, path, **kwargs):
            self.key = key
        def pre_signed_url(self, *args, **kwargs):
            return SimpleNamespace(signed_url='https://private.example/secret-signature')
        def delete_object(self, *args):
            raise OSError('simulated')
    fake = Client()
    a = SimpleNamespace(id=uuid4(), owner_id=uuid4(), mime='image/png', sha256='b' * 64)
    p = tmp_path / 'image.png'
    p.write_bytes(b'image')
    t = TosTransport(settings, fake)
    key, signed = await t.share(a, p, transfer_id=uuid4())
    assert key.startswith('content-creator/development/')
    assert signed.endswith('secret-signature')
    with pytest.raises(OSError):
        await t.cleanup(key)
    records = list((settings.media_root.parent / 'transfers').glob('*.json'))
    assert len(records) == 1
    assert 'cleanup_failed' in records[0].read_text()
    assert 'secret-signature' not in records[0].read_text()
    with pytest.raises(DomainError):
        await t.cleanup('media-atlas/development/other')
