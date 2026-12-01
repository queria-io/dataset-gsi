"""www.gsi.go.jp からの取得。

www.gsi.go.jp は安全な再ネゴシエーション（RFC 5746）に対応しておらず、OpenSSL 3 の既定では
接続を拒否される。証明書の検証は既定のまま残し、この取得に限って旧方式の接続を許す。
shared.fetch.fetch_file は接続の設定を受け取らないので、取得したファイルの記録 (source_file の 1 行) もここで作る。
"""

import hashlib
import ssl
from datetime import datetime, timezone
from urllib.request import Request, urlopen

SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.options |= ssl.OP_LEGACY_SERVER_CONNECT

USER_AGENT = "dataset-gsi"


def fetch(url: str) -> bytes:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, context=SSL_CONTEXT) as resp:
        return resp.read()


def fetch_source(url: str, page_url: str) -> tuple[bytes, dict]:
    """url の本文と、source_file の 1 行（paths 以外）を返す。"""
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, context=SSL_CONTEXT) as resp:
        data = resp.read()
        headers = resp.headers
    return data, {
        "url": url,
        "page_url": page_url,
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "media_type": headers.get_content_type(),
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "etag": headers.get("ETag"),
        "last_modified": headers.get("Last-Modified"),
    }
