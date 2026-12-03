import re
from typing import Any

from bs4 import BeautifulSoup
from bs4.element import Tag


def _text(el: Tag | None) -> str | None:
    return el.get_text(" ", strip=True) if el else None


def _paren(el: Tag | None) -> str | None:
    # "(October 30, 2026 10:00 AM)" -> "October 30, 2026 10:00 AM"
    return el.get_text(strip=True).strip("()") if el else None


def _href(el: Tag | None) -> str | None:
    return str(el["href"]) if el and el.has_attr("href") else None


def _num(el: Tag | None) -> float | None:
    # "#1,234" -> 1234.0, "8.5" -> 8.5, "N/A" -> None
    m = re.search(r"\d[\d,]*(?:\.\d+)?", el.get_text(strip=True) if el else "")
    return float(m.group().replace(",", "")) if m else None


def _rank(card: Tag, cls: str) -> int | None:
    n = _num(card.select_one(f".{cls} .stats-num"))
    return int(n) if n is not None else None


def _base(card: Tag) -> dict[str, Any]:
    btn = card.select_one("[data-id]")
    img = card.select_one("img")
    # cards past the first few are lazy-loaded: the url is in data-src
    cover = img and (img.get("src") or img.get("data-src"))
    return {
        "id": int(n) if btn and (n := str(btn["data-id"])).isdigit() else None,
        "cover": str(cover) if cover else None,
    }


def parse_quarter(html: str) -> list[dict[str, Any]]:
    """Parse an `/episode-calendar/qN-YYYY?fragment=1` page."""
    items: list[dict[str, Any]] = []
    category = None
    # section headers (Drama / Movie / TV Show) are siblings of their cards
    for el in BeautifulSoup(html, "lxml").select("h2, .episode-card-large"):
        if el.name == "h2":
            category = el.get_text(strip=True)
            continue

        title = el.select_one(".cover-content .title a")
        items.append(
            {
                **_base(el),
                "title": _text(title),
                "url": _href(title),
                "category": category,
                "type": _text(el.select_one(".content-type")),
                "released": _text(el.select_one(".release-time")),
                "rating": _num(el.select_one(".score")),
                "ranked": _rank(el, "ranking"),
                "popularity": _rank(el, "popularity"),
                "synopsis": _text(el.select_one(".synopsis")),
                "genres": [g.get_text(strip=True) for g in el.select(".genre")],
            }
        )
    return items


def parse_schedule(html: str) -> list[dict[str, Any]]:
    """Parse an `/episode-calendar?fragment=1` page: the next 7 days of releases."""
    days = []
    for day in BeautifulSoup(html, "lxml").select("div[id^=d]:has(> h2)"):
        items = []
        for card in day.select(".el-card"):
            title = card.select_one("a._600")
            items.append(
                {
                    **_base(card),
                    "title": _text(title),
                    "url": _href(title),
                    "time": _text(card.select_one(".release-time")),
                    "timezone": _text(card.select_one(".calendar-popover-title")),
                    "info": _text(card.select_one(".episode-card-sm > div:last-child")),
                    "episodes": [
                        {
                            "title": _text(line.a),
                            "url": _href(line.a),
                            "time": _text(line.b),
                            "date": _paren(line.select_one(".text-muted")),
                        }
                        for line in card.select(".calendar-popover-line")
                    ],
                }
            )
        days.append(
            {"date": _text(day.small), "weekday": _text(day.h2), "items": items}
        )
    return days
