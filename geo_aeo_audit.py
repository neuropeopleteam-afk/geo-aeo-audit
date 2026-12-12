#!/usr/bin/env python3
"""geo_aeo_audit.py — Zero-dependency Python CLI to audit SEO, GEO & AEO readiness.

Checks robots.txt (including AI crawlers), sitemap.xml, llms.txt, canonical,
meta tags, OpenGraph, and Schema.org JSON-LD blocks on any public URL.

License: MIT
Author: ООО «НЕЙРОПИПЛ» (https://neuropeople.pro | https://neuropeople.shop)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from typing import Any

USER_AGENT = "geo-aeo-audit/1.0 (+https://github.com/neuropeopleteam-afk/geo-aeo-audit)"
AI_BOTS = [
    "GPTBot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "ClaudeBot",
    "PerplexityBot",
    "Google-Extended",
    "YandexBot",
]


def fetch_text(url: str, timeout: int = 12) -> tuple[int, str, dict[str, str]]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.getcode() or 200
            raw = resp.read(2_000_000)
            charset = resp.headers.get_content_charset() or "utf-8"
            return status, raw.decode(charset, errors="replace"), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, "", {}
    except Exception as exc:  # noqa: BLE001
        return 0, str(exc), {}


class HeadParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.in_jsonld = False
        self.title = ""
        self.meta: dict[str, str] = {}
        self.canonical = ""
        self.jsonld_raw: list[str] = []
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        if t == "title":
            self.in_title = True
        elif t == "meta":
            key = (amap.get("name") or amap.get("property") or "").lower()
            if key and amap.get("content"):
                self.meta[key] = amap["content"].strip()
        elif t == "link" and amap.get("rel", "").lower() == "canonical":
            self.canonical = amap.get("href", "").strip()
        elif t == "script" and "ld+json" in amap.get("type", "").lower():
            self.in_jsonld = True
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self.in_title = False
        elif t == "script" and self.in_jsonld:
            self.in_jsonld = False
            self.jsonld_raw.append("".join(self._buf).strip())

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data
        elif self.in_jsonld:
            self._buf.append(data)


def extract_schema_types(blocks: list[str]) -> list[str]:
    types: list[str] = []

    def walk(obj: Any) -> None:
        if isinstance(obj, dict):
            t = obj.get("@type")
            if isinstance(t, str):
                types.append(t)
            elif isinstance(t, list):
                types.extend(str(x) for x in t)
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    for raw in blocks:
        try:
            walk(json.loads(raw))
        except json.JSONDecodeError:
            continue
    return sorted(set(types))


def analyze_robots(robots_txt: str) -> dict[str, Any]:
    sitemaps = re.findall(r"(?im)^Sitemap:\s*(\S+)", robots_txt)
    blocked_bots: list[str] = []
    current_agents: list[str] = []
    for line in robots_txt.splitlines():
        clean = line.split("#", 1)[0].strip()
        if not clean:
            current_agents = []
            continue
        if clean.lower().startswith("user-agent:"):
            current_agents.append(clean.split(":", 1)[1].strip())
        elif clean.lower().startswith("disallow:"):
            rule = clean.split(":", 1)[1].strip()
            if rule == "/":
                for bot in AI_BOTS:
                    if any(a.lower() == bot.lower() for a in current_agents):
                        blocked_bots.append(bot)
    return {"sitemaps": sitemaps, "blocked_ai_bots": sorted(set(blocked_bots))}


def audit_url(target: str) -> dict[str, Any]:
    if not target.startswith(("http://", "https://")):
        target = "https://" + target
    parsed = urllib.parse.urlparse(target)
    origin = f"{parsed.scheme}://{parsed.netloc}"

    page_status, html, _ = fetch_text(target)
    robots_status, robots_txt, _ = fetch_text(f"{origin}/robots.txt")
    sitemap_status, sitemap_xml, _ = fetch_text(f"{origin}/sitemap.xml")
    llms_status, llms_txt, _ = fetch_text(f"{origin}/llms.txt")

    parser = HeadParser()
    if page_status == 200 and html:
        parser.feed(html)

    schema_types = extract_schema_types(parser.jsonld_raw)
    robots_info = analyze_robots(robots_txt) if robots_status == 200 else {"sitemaps": [], "blocked_ai_bots": []}
    sitemap_urls = len(re.findall(r"<loc>", sitemap_xml)) if sitemap_status == 200 else 0

    score = 0
    if page_status == 200:
        score += 15
    if parser.title.strip():
        score += 10
    if parser.meta.get("description"):
        score += 10
    if parser.canonical:
        score += 10
    if parser.meta.get("og:title") and parser.meta.get("og:description"):
        score += 10
    if schema_types:
        score += 15
    if robots_status == 200 and not robots_info["blocked_ai_bots"]:
        score += 10
    if sitemap_status == 200 and sitemap_urls > 0:
        score += 10
    if llms_status == 200 and len(llms_txt.strip()) >= 80:
        score += 10

    return {
        "url": target,
        "score": score,
        "http_status": page_status,
        "title": parser.title.strip(),
        "description_len": len(parser.meta.get("description", "")),
        "canonical": parser.canonical,
        "og_complete": bool(parser.meta.get("og:title") and parser.meta.get("og:description")),
        "schema_types": schema_types,
        "robots_txt": {"status": robots_status, **robots_info},
        "sitemap_xml": {"status": sitemap_status, "url_count": sitemap_urls},
        "llms_txt": {"status": llms_status, "bytes": len(llms_txt.encode("utf-8")) if llms_status == 200 else 0},
    }


def format_markdown(res: dict[str, Any]) -> str:
    lines = [
        f"# GEO / AEO / SEO Audit: {res['url']}",
        "",
        f"- **Score:** {res['score']} / 100",
        f"- **HTTP status:** {res['http_status']}",
        f"- **Title:** {res['title'] or '(missing)'}",
        f"- **Meta description length:** {res['description_len']} chars",
        f"- **Canonical:** {res['canonical'] or '(missing)'}",
        f"- **OpenGraph complete:** {'yes' if res['og_complete'] else 'no'}",
        f"- **Schema.org JSON-LD types:** {', '.join(res['schema_types']) or '(none)'}",
        f"- **robots.txt:** HTTP {res['robots_txt']['status']} | blocked AI bots: {', '.join(res['robots_txt']['blocked_ai_bots']) or 'none'}",
        f"- **sitemap.xml:** HTTP {res['sitemap_xml']['status']} | URLs: {res['sitemap_xml']['url_count']}",
        f"- **llms.txt:** HTTP {res['llms_txt']['status']} | size: {res['llms_txt']['bytes']} bytes",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit SEO, GEO and AEO technical readiness of a website.")
    ap.add_argument("url", help="Target URL (e.g. https://neuropeople.pro)")
    ap.add_argument("--json", action="store_true", help="Output result as JSON")
    args = ap.parse_args()

    result = audit_url(args.url)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(result))
    return 0 if result["http_status"] == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
