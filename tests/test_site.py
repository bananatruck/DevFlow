"""The landing page in site/: what it loads, what it says and the files it names."""

import json
import re
import struct
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from src import demo
from src.config import Settings

SITE = Path(__file__).resolve().parent.parent / "site"
URL = "https://bananatruck.github.io/DevFlow/"
PAGES = {"index.html": URL, "privacy.html": URL + "privacy.html"}
CAPTION = "The model's answers in this run are fixed. The branch, tests, repair and commit are real."
LOADING_RELS = {"stylesheet", "icon", "preload", "apple-touch-icon", "manifest", "preconnect", "dns-prefetch"}


class Page(HTMLParser):
    def __init__(self, name: str):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []
        self.text = ""
        self.json_ld = ""
        self._in: str | None = None
        self.feed((SITE / name).read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag in ("script", "style"):
            self._in = tag

    def handle_endtag(self, tag):
        if tag == self._in:
            self._in = None

    def handle_data(self, data):
        if self._in == "script":
            self.json_ld += data
        elif not self._in:
            self.text += data

    def find(self, tag, **wanted):
        return [a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in wanted.items())]

    def loaded(self) -> list[str]:
        """Every address a browser fetches to show the page."""
        found = []
        for tag, attrs in self.tags:
            if tag == "link" and not LOADING_RELS & set(attrs.get("rel", "").split()):
                continue
            keys = ("href",) if tag == "link" else ("src", "srcset", "poster", "data")
            found += [attrs[key].split()[0] for key in keys if attrs.get(key)]
        return found


def css_urls() -> list[str]:
    return [u for f in SITE.rglob("*.css") for u in re.findall(r"url\(\s*['\"]?([^'\")]+)", f.read_text())]


def test_nothing_is_loaded_from_another_host():
    addresses = css_urls() + [a for name in PAGES for a in Page(name).loaded()]
    assert addresses
    assert [a for a in addresses if re.match(r"[a-z]+:|//", a)] == []
    assert not any("@import" in f.read_text() for f in SITE.rglob("*.css"))


def test_the_local_files_that_are_named_exist():
    links = [a["href"] for name in PAGES for _, a in Page(name).tags if a.get("href")]
    local = [a for a in links + css_urls() + [a for n in PAGES for a in Page(n).loaded()] if not re.match("[a-z]+:", a)]
    for address in local:
        path = address.partition("#")[0]
        target = SITE / ("index.html" if path in ("", "./") else path)
        assert target.is_file(), address
    for name in PAGES:
        page = Page(name)
        ids = {a.get("id") for _, a in page.tags}
        assert [a for _, a in page.tags if a.get("href", "").startswith("#") and a["href"][1:] not in ids] == []


def test_the_share_image_is_1200_by_630():
    data = (SITE / "og.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (1200, 630)


def test_each_page_names_its_address_and_the_sitemap_lists_it():
    sitemap = (SITE / "sitemap.xml").read_text()
    assert sorted(re.findall("<loc>(.*?)</loc>", sitemap)) == sorted(PAGES.values())
    for name, url in PAGES.items():
        page = Page(name)
        assert page.find("link", rel="canonical")[0]["href"] == url
        assert len(page.find("h1")) == 1
    index = Page("index.html")
    assert index.find("meta", name="description") and index.find("meta", name="twitter:card")
    assert index.find("meta", property="og:image")[0]["content"] == URL + "og.png"
    data = json.loads(index.json_ld)
    assert data["@type"] == "SoftwareApplication" and "aggregateRating" not in data


def test_the_run_on_the_page_is_the_demo_and_says_so():
    text = " ".join(Page("index.html").text.split())
    assert CAPTION in text
    assert demo.REQUEST in text
    assert "for _ in range(1, attempts):" in text and "for _ in range(attempts):" in text
    assert "assert 2 == 3" in text
    assert "has not been run with a live model" in text
    assert "not a sandbox" in text


def test_no_cookies_storage_or_scripts():
    for name in PAGES:
        page = Page(name)
        assert [a for a in page.find("script") if a.get("type") != "application/ld+json"] == []
        assert [k for _, a in page.tags for k in a if k.startswith("on")] == []
        assert page.find("a", href="privacy.html") or name == "privacy.html"
    assert list(SITE.rglob("*.js")) == []


def test_the_privacy_page_names_the_hosts_that_get_code():
    settings = Settings(_env_file=None)
    text = Page("privacy.html").text
    for url in (settings.deepseek_base_url, settings.kimi_base_url):
        assert urlsplit(url).hostname in text
    assert "GitHub Pages" in text
