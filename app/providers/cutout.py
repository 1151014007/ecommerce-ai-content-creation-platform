import hashlib
import os
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from app.contracts import DomainError

MODEL_MD5 = '8e83ca70e441ab06c318d82300c84806'


@lru_cache(maxsize=2)
def session_for(path: str):
    import onnxruntime as ort
    from rembg.sessions.u2netp import U2netpSession

    class OfflineSession(U2netpSession):
        @classmethod
        def download_models(cls, *args, **kwargs):
            return path
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    return OfflineSession('u2netp', options, providers=['CPUExecutionProvider'])


def remove_background(image, weights_dir):
    path = (Path(weights_dir) / 'u2netp.onnx').resolve()
    if not path.is_file() or hashlib.md5(path.read_bytes()).hexdigest() != MODEL_MD5:
        raise DomainError(503, 'cutout_weights_missing', '抠图权重未准备或校验失败，请执行 prepare_media_assets')
    # Alpha matting is not used. Avoid eager Numba compilation for rembg's unused matting helpers.
    os.environ.setdefault('NUMBA_DISABLE_JIT', '1')
    from rembg import remove
    result = remove(image.convert('RGB'), session=session_for(str(path)), post_process_mask=True)
    out = BytesIO()
    result.save(out, 'PNG')
    return out.getvalue()
