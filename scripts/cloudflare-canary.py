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
import time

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


def prepare(production=False):
    files = validate_source()
    if STAGE.exists() or STAGE.is_symlink():
        raise SystemExit(f"Staging path already exists; remove only {STAGE} explicitly before a new build")
    STAGE.mkdir(parents=True)
    for rel, path in files.items():
        target = STAGE / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    if not production:
        (STAGE / "_headers").write_text("/*\n  X-Robots-Tag: noindex\n", encoding="utf-8")
    if len(files) + 1 > MAX_FILES:
        raise SystemExit("Free-tier file-count limit exceeded including _headers")


class LocalRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(req.full_url).netloc != urlsplit(newurl).netloc or urlsplit(newurl).scheme != "https":
            raise ValueError("Canary verification refused off-site redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def verify(base, production=False):
    domain = urlsplit(base)
    correct_host = domain.netloc == "padic-logic.symmachus.org" if production else bool(re.fullmatch(re.escape(WORKER) + r"\.[a-z0-9][a-z0-9-]*\.workers\.dev", domain.netloc))
    if domain.scheme != "https" or not correct_host or domain.path not in {"", "/"} or domain.query or domain.fragment:
        raise SystemExit("Expected the exact approved HTTPS hostname for this deployment mode")
    opener = build_opener(LocalRedirect())
    files = validate_source()
    types = {".html": {"text/html"}, ".png": {"image/png"}, ".pdf": {"application/pdf"}, ".md": {"text/markdown", "text/plain"}, ".csv": {"text/csv", "text/plain", "application/csv"}, ".svg": {"image/svg+xml"}, ".css": {"text/css"}, ".js": {"application/javascript", "text/javascript"}}
    for rel, path in files.items():
        url = base.rstrip("/") + "/" + ("" if rel == "index.html" else quote(rel, safe="/"))
        with opener.open(Request(url, headers={"User-Agent": "PadicDeploymentCheck/1.0 (+https://github.com/solresol/padic-logic)", "Cache-Control": "no-cache"}), timeout=30) as response:
            body = response.read(MAX_SIZE + 1)
            local = path.read_bytes()
            if production and path.suffix == ".html" and body != local:
                # Existing zone Web Analytics inserts one verified provider script.
                body, count = CLOUDFLARE_BEACON.subn(b"", body)
                if count != 1:
                    raise ValueError(f"Byte comparison failed for {rel}")
            if response.status != 200 or body != local:
                raise ValueError(f"Byte comparison failed for {rel}")
            if response.headers.get_content_type() not in types[path.suffix]:
                raise ValueError(f"Unexpected MIME for {rel}: {response.headers.get_content_type()}")
            if ("noindex" in response.headers.get("X-Robots-Tag", "").lower()) == production:
                raise ValueError(f"Incorrect indexing header for {rel}")
    try:
        opener.open(Request(base.rstrip("/") + "/__canary_missing_asset_404__.js", headers={"User-Agent": "PadicDeploymentCheck/1.0 (+https://github.com/solresol/padic-logic)"}), timeout=30)
    except HTTPError as exc:
        if exc.code != 404:
            raise
    else:
        raise SystemExit("Missing asset must return 404")
    print(f"Verified all {len(files)} served source assets: bytes, MIME, indexing policy and 404")


# Accept precisely the known Cloudflare HTML beacon at the public hostname only.
CLOUDFLARE_BEACON = re.compile(
    rb'<script type="module" src="https://static\.cloudflareinsights\.com/beacon\.min\.js/[A-Za-z0-9]+" '
    rb'integrity="sha512-[A-Za-z0-9+/=]+" data-cf-beacon=\'[^\'\r\n]+\' '
    rb'crossorigin="anonymous"></script>\n(?=</body>)'
)


def verify_with_retry(base, production=False, wait_seconds=0):
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            return verify(base, production)
        except ValueError as err:
            if not str(err).startswith(("Byte comparison failed", "Incorrect indexing header")) or time.monotonic() >= deadline:
                raise
            print(f"Waiting for propagation: {err}", flush=True)
            time.sleep(min(10, max(0, deadline-time.monotonic())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", metavar="HTTPS_CANARY_URL")
    parser.add_argument("--production", action="store_true")
    parser.add_argument("--wait-seconds", type=int, choices=range(0,121), default=0)
    args = parser.parse_args()
    if args.verify:
        verify_with_retry(args.verify, args.production, args.wait_seconds)
    else:
        prepare(args.production)
