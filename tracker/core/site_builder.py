"""Render the tracker as a static, read-only website (for GitHub Pages)."""
import html
import re
import shutil
from pathlib import Path
from urllib.parse import parse_qsl, urljoin, urlsplit

from django.test import Client, override_settings
from django.utils.text import slugify

STATIC_DIR = Path(__file__).parent / "static"
SKIP = ("/edit/", "/new/", "/agree/", "/gate/", "/operator/", "/links/", "/clear/", "/submit/", "/sign/",
        "/implement/", "/delete/", "/evidence/", "/admin/")
ATTR = re.compile(r'(href|src|action)="([^"]*)"')


class SiteBuildError(Exception):
    pass


def page_path(url):
    """The directory, relative to the site root, that a page URL is written to."""
    parts = urlsplit(url)
    path = parts.path.strip("/")
    pairs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if v != ""]
    if pairs == [("page", "1")]:
        pairs = []
    if pairs:
        q = "--".join(f"{slugify(k)}-{slugify(v)}" for k, v in pairs)
        path = f"{path}/q/{q}" if path else f"q/{q}"
    return path


def _classify(current, raw):
    """('external'|'fragment'|'static'|'skip'|'page', absolute internal url)."""
    value = html.unescape(raw)
    if not value or value.startswith("#"):
        return "fragment", value
    if re.match(r"^[a-z][a-z0-9+.-]*:", value, re.I) or value.startswith("//"):
        return "external", value
    absolute = urljoin(current, value)
    if absolute.startswith("/static/"):
        return "static", absolute
    if any(s in urlsplit(absolute).path for s in SKIP):
        return "skip", absolute
    return "page", absolute


def _site_url(base, url):
    path = page_path(url)
    fragment = urlsplit(url).fragment
    return base + (path + "/" if path else "") + (f"#{fragment}" if fragment else "")


def build_site(out_dir, base="/"):
    out_dir = Path(out_dir)
    if not base.endswith("/"):
        base += "/"
    pages, failures = {}, []
    with override_settings(TRACKER_READ_ONLY=True, ALLOWED_HOSTS=["*"]):
        client = Client()
        queue, seen = ["/"], {""}
        while queue:
            url = queue.pop(0)
            resp = client.get(url)
            if resp.status_code != 200:
                failures.append(f"{url} → {resp.status_code}")
                continue
            text = resp.content.decode()
            pages[url] = text
            for _attr, raw in ATTR.findall(text):
                kind, target = _classify(url, raw)
                if kind == "page":
                    key = page_path(target)
                    if key not in seen:
                        seen.add(key)
                        queue.append(target)
    if failures:
        raise SiteBuildError("Pages linked from the site didn't render: " + "; ".join(failures))

    if out_dir.exists():
        shutil.rmtree(out_dir)
    written = []
    for url, text in pages.items():
        def rewrite(match, current=url):
            attr, raw = match.groups()
            kind, target = _classify(current, raw)
            if kind == "static":
                return f'{attr}="{base}{target[1:]}"'
            if kind == "page":
                return f'{attr}="{html.escape(_site_url(base, target))}"'
            if kind == "skip":
                return f'{attr}="#"'
            return match.group(0)

        path = out_dir / page_path(url) / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(ATTR.sub(rewrite, text), encoding="utf-8")
        written.append(path)
    shutil.copytree(STATIC_DIR, out_dir / "static")
    (out_dir / "404.html").write_text(
        f'<!DOCTYPE html><meta charset="utf-8"><title>Not found · Klapaucius V1</title>'
        f'<link rel="stylesheet" href="{base}static/core/app.css"><main><h1>Page not found</h1>'
        f'<p><a href="{base}">Go to the dashboard</a></p></main>', encoding="utf-8")
    return written
