#!/usr/bin/env python3
"""Stage only reviewed public assets and verify an explicitly supplied canary URL."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
import argparse
import hashlib
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "dist"
STAGE = ROOT / "tmp/cloudflare-canary"
MAX_FILES = 20_000
MAX_SIZE = 25 * 1024 * 1024
WORKER = "padic-logic-canary"

class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key not in {"src", "href"} or not value:
                continue
            parsed = urlsplit(value)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            path = unquote(parsed.path).lstrip("/")
            if path:
                self.paths.add(path)


def public_files(folder):
    if not folder.is_dir() or folder.is_symlink():
        raise SystemExit(f"Missing or unsafe asset directory: {folder}")
    files = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise SystemExit(f"Symlink rejected: {path}")
        if path.is_dir():
            continue
        rel = path.relative_to(folder).as_posix()
        if not path.is_file() or path.stat().st_size > MAX_SIZE:
            raise SystemExit(f"Unsafe or oversized asset: {rel}")
        files[rel] = path
    if len(files) > MAX_FILES:
        raise SystemExit("Free-tier file-count limit exceeded")
    return files


def validate_source():
    files = public_files(SOURCE)
    required = {"index.html", "favicon.svg"}
    if not required.issubset(files):
        raise SystemExit("Missing application HTML or favicon")
    for rel in files:
        if rel not in required and not re.fullmatch(r"assets/[A-Za-z0-9_.-]+\.(js|css)", rel):
            raise SystemExit(f"Unreviewed generated asset: {rel}")
    if not any(rel.startswith("assets/searchWorker-") and rel.endswith(".js") for rel in files):
        raise SystemExit("Missing browser search Web Worker")
    parser = References()
    parser.feed(files["index.html"].read_text(encoding="utf-8"))
    missing = parser.paths - files.keys()
    if missing:
        raise SystemExit(f"Missing local HTML references: {sorted(missing)}")
    print(f"Validated {len(files)} source assets; {sum(p.stat().st_size for p in files.values()):,} bytes total; largest {max(p.stat().st_size for p in files.values()):,} bytes")
    return files


def prepare():
    files = validate_source()
    if STAGE.exists() or STAGE.is_symlink():
        raise SystemExit(f"Staging path already exists; remove only {STAGE} explicitly before a new build")
    STAGE.mkdir(parents=True)
    for rel, path in files.items():
        target = STAGE / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    (STAGE / "_headers").write_text("/*\n  X-Robots-Tag: noindex\n", encoding="utf-8")
    if len(files) + 1 > MAX_FILES:
        raise SystemExit("Free-tier file-count limit exceeded including _headers")


class LocalRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(req.full_url).netloc != urlsplit(newurl).netloc or urlsplit(newurl).scheme != "https":
            raise ValueError("Canary verification refused off-site redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def verify(base):
    domain = urlsplit(base)
    if domain.scheme != "https" or not re.fullmatch(re.escape(WORKER) + r"\.[a-z0-9][a-z0-9-]*\.workers\.dev", domain.netloc) or domain.path not in {"", "/"} or domain.query or domain.fragment:
        raise SystemExit("Expected the specific HTTPS workers.dev canary URL, not a live domain")
    opener = build_opener(LocalRedirect())
    files = validate_source()
    types = {".html": {"text/html"}, ".png": {"image/png"}, ".pdf": {"application/pdf"}, ".md": {"text/markdown", "text/plain"}, ".csv": {"text/csv", "text/plain", "application/csv"}, ".svg": {"image/svg+xml"}, ".css": {"text/css"}, ".js": {"application/javascript", "text/javascript"}}
    for rel, path in files.items():
        url = base.rstrip("/") + "/" + ("" if rel == "index.html" else quote(rel, safe="/"))
        with opener.open(Request(url, headers={"User-Agent": "padic-static-canary-check/1"}), timeout=30) as response:
            body = response.read(MAX_SIZE + 1)
            if response.status != 200 or hashlib.sha256(body).digest() != hashlib.sha256(path.read_bytes()).digest():
                raise SystemExit(f"Canary byte comparison failed for {rel}")
            if response.headers.get_content_type() not in types[path.suffix]:
                raise SystemExit(f"Unexpected MIME for {rel}: {response.headers.get_content_type()}")
            if "noindex" not in response.headers.get("X-Robots-Tag", "").lower():
                raise SystemExit(f"Canary missing noindex header: {rel}")
    try:
        opener.open(base.rstrip("/") + "/__canary_missing_asset_404__.js", timeout=30)
    except HTTPError as exc:
        if exc.code != 404:
            raise
    else:
        raise SystemExit("Missing asset must return 404")
    print(f"Verified all {len(files)} served source assets: bytes, MIME, noindex and 404")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", metavar="HTTPS_CANARY_URL")
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        prepare()
