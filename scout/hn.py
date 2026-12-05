"""HN source: founding-engineer posts in the latest 'Ask HN: Who is hiring?' thread."""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass

from .http import fetch

THREADS_URL = (
    "https://hn.algolia.com/api/v1/search_by_date"
    "?tags=story,author_whoishiring&hitsPerPage=10"
)
ITEM_URL = "https://hn.algolia.com/api/v1/items/{id}"
FOUNDING_RE = re.compile(r"\b(founding|first)\s+(\w+\s+){0,2}engineer", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+(?:@|\s*\[at\]\s*|\s+at\s+)[\w-]+(?:\.|\s*\[dot\]\s*|\s+dot\s+)[\w.-]+", re.I)
TAG_RE = re.compile(r"<[^>]+>")
VISA_YES_RE = re.compile(r"visa\s+sponsor|sponsor(ship)?\s+(visas?|available)|will\s+sponsor", re.I)
VISA_NO_RE = re.compile(r"no\s+visa|not\s+sponsor|cannot\s+sponsor|without\s+sponsorship", re.I)
REMOTE_RE = re.compile(r"\bremote\b", re.I)


@dataclass(frozen=True)
class HNLead:
    company: str
    headline: str
    hn_user: str
    emails: tuple[str, ...]
    remote: bool
    visa: str  # "yes" | "no" | ""
    post_url: str
    snippet: str


def latest_thread_id() -> tuple[str, str]:
    hits = json.loads(fetch(THREADS_URL, cache_hours=6))["hits"]
    for h in hits:
        if h["title"].startswith("Ask HN: Who is hiring?"):
            return h["objectID"], h["title"]
    raise RuntimeError("no 'Who is hiring?' thread found")


def to_text(comment_html: str) -> str:
    text = comment_html.replace("<p>", "\n")
    return html.unescape(TAG_RE.sub("", text)).strip()


def parse_comment(item: dict) -> HNLead | None:
    """Turn a top-level hiring comment into a lead if it mentions a founding engineer."""
    raw = item.get("text") or ""
    text = to_text(raw)
    if not FOUNDING_RE.search(text):
        return None
    headline = text.splitlines()[0][:200]
    visa = "no" if VISA_NO_RE.search(text) else "yes" if VISA_YES_RE.search(text) else ""
    return HNLead(
        company=headline.split("|")[0].strip()[:80],
        headline=headline,
        hn_user=item.get("author") or "",
        emails=tuple(dict.fromkeys(m.group(0) for m in EMAIL_RE.finditer(text))),
        remote=bool(REMOTE_RE.search(headline)),
        visa=visa,
        post_url=f"https://news.ycombinator.com/item?id={item['id']}",
        snippet=" ".join(text.split())[:400],
    )


def collect(log=print) -> list[HNLead]:
    thread_id, title = latest_thread_id()
    thread = json.loads(fetch(ITEM_URL.format(id=thread_id), cache_hours=6))
    top = [c for c in thread.get("children") or [] if c.get("text")]
    leads = [lead for c in top if (lead := parse_comment(c))]
    log(f"HN: {title}: {len(top)} posts, {len(leads)} mention a founding/first engineer")
    return leads
