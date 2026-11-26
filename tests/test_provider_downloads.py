import pytest

from app.contracts import DomainError


@pytest.mark.parametrize('url', ['http://oss.aliyuncs.com/a', 'https://127.0.0.1/a',
    'https://aliyuncs.com.evil.test/a', 'https://metadata.google.internal/a', 'https://user:pass@oss.aliyuncs.com/a'])
def test_untrusted_result_url_never_downloads(url):
    from app.providers.downloads import check_url
    with pytest.raises(DomainError):
        check_url(url)


def test_public_ip_check_rejects_metadata_and_dns_rebinding():
    from app.providers.downloads import require_public_ips
    for ips in [['169.254.169.254'], ['127.0.0.1'], ['::1'], ['8.8.8.8', '10.0.0.1']]:
        with pytest.raises(DomainError):
            require_public_ips(ips)
    require_public_ips(['8.8.8.8'])
