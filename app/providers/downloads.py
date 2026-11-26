import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

import httpcore
import httpx
from httpcore._backends.auto import AutoBackend

from app.contracts import DomainError


def secure_result_url(url):
    u = urlsplit(url)
    if u.scheme == 'http' and u.hostname and '.oss-' in u.hostname and u.hostname.endswith('.aliyuncs.com') and not u.username and not u.password and u.port in (None, 80):
        url = u._replace(scheme='https', netloc=u.hostname).geturl()
    check_url(url)
    return url


def check_url(url):
    u = urlsplit(url)
    if u.scheme != 'https' or u.username or u.password or u.port not in (None, 443) or \
            not u.hostname or not u.hostname.endswith('.aliyuncs.com'):
        raise DomainError(422, 'untrusted_result', '模型产物地址未通过来源检查')
    return u.hostname


def require_public_ips(addresses):
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise DomainError(422, 'private_address', '拒绝访问非公网媒体地址')


class PinnedPublicBackend(httpcore.AsyncNetworkBackend):
    """Resolve once, validate every address, connect to a checked IP; TLS retains original host."""
    def __init__(self):
        self.backend = AutoBackend()

    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        addresses = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(a[4][0] for a in addresses))
        require_public_ips(ips)
        return await self.backend.connect_tcp(ips[0], port, timeout, local_address, socket_options)

    async def connect_unix_socket(self, *args, **kwargs):
        raise DomainError(422, 'unsupported_transport', '不支持该媒体传输')

    async def sleep(self, seconds):
        await asyncio.sleep(seconds)


async def download_result(url, max_bytes=100 * 1024**2):
    transport = httpx.AsyncHTTPTransport(retries=0)
    # httpx/httpcore are lockfile-pinned. This narrow adapter pins the TCP destination before TLS.
    transport._pool._network_backend = PinnedPublicBackend()
    async with httpx.AsyncClient(transport=transport, follow_redirects=False, trust_env=False,
                                  timeout=httpx.Timeout(120, connect=15)) as client:
        for _ in range(4):
            url = secure_result_url(url)
            async with client.stream('GET', url) as response:
                if response.status_code in {301, 302, 303, 307, 308}:
                    url = str(response.url.join(response.headers['location']))
                    continue
                if response.status_code != 200:
                    raise DomainError(502, 'result_unavailable', '模型产物无法下载，可能已过期；不会自动再次生成')
                chunks, size = [], 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > max_bytes:
                        raise DomainError(413, 'result_too_large', '模型产物超过文件限制')
                    chunks.append(chunk)
                return b''.join(chunks)
    raise DomainError(502, 'redirect_limit', '模型产物重定向过多')
