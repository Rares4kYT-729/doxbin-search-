import time
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text
import requests

BASE_URL = "https://doxbin.com"
SEARCH_PATH = "/search"
MAX_PAGES = 3
PAGE_DELAY_SECONDS = 1.0

# Adjust these CSS selectors after inspecting Doxbin's live search HTML if needed.
RESULT_ROW_SELECTORS = [
    "table tbody tr",
    "div.search-results .result-item",
    "div.list-group a.list-group-item",
    "article",
]
TITLE_SELECTORS = ["a.title", "h3 a", "h2 a", "td.title a", "a"]
DATE_SELECTORS = ["time", ".date", ".timestamp", "td.date", "span.date"]
SNIPPET_SELECTORS = [".snippet", ".description", ".preview", "p", "td.snippet"]

CLOUDFLARE_MARKERS = (
    "cf-browser-verification",
    "challenge-platform",
    "just a moment...",
    "attention required! | cloudflare",
    "__cf_chl_",
)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": f"{BASE_URL}/",
    "Connection": "keep-alive",
}

ASCII_BANNER = """\
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢠⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⠔⡿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠹⡒⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⡖⠁⣸⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣧⠈⢳⣄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢠⡟⠀⠀⣿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀  ⁶⁶⁶⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢻⡄⠀⢹⣆⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢠⡿⠀⠀⢠⡗⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⢻⡆⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣾⠁⠀⠀⢸⣿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠈⣯⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢰⡞⠀⠀⠀⠈⢻⡀⠀⠀⠀⠀⠀⣀⣤⡴⠶⠞⠛⠛⠛⠛⠛⠻⠶⢶⣤⣀⠀⠀⠀⠀⠀⠀⣿⠃⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠘⣷⡀⠀⣀⡴⢛⡉⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⡛⢦⣄⠀⠀⣼⠇⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⢰⡀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠈⠳⣾⣭⢤⣄⠘⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠃⢀⡤⣈⣷⠞⠃⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⡄⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⢸⢷⡀⠀⠈⣿⠀⠀⠀⠀⠀⠀⠀⠀⠈⢉⡏⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡍⠀⠀⠀⠀⠀⠀⠀⠀⠀⣼⠃⠀⠀⡜⡇⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠈⣇⠱⣄⠀⠸⣧⠀⠀⠀⠀⠀⠄⣀⣀⣼⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢷⣀⣀⠠⠀⠀⠀⠀⠀⣰⠇⠀⢀⠞⢰⠃⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⢿⠀⠈⢦⡀⠘⢷⣄⠀⢀⣀⡀⣀⡼⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⢷⣀⣀⡀⢀⠀⣠⡼⠋⢀⡴⠁⠀⣹⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠸⡄⠑⡀⠉⠢⣀⣿⠛⠒⠛⠛⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⠛⠛⠒⠋⢻⣀⠴⠋⢀⠄⢀⡇⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⢣⠀⠈⠲⢄⣸⡇⠀⠀⠀⠠⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢔⠀⠀⠀⠘⣏⣀⠔⠁⠂⡸⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠘⡄⠀⠀⠀⠉⢻⡄⠀⠀⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢠⡾⠋⠀⠀⠀⢠⠇⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠙⢶⠀⠀⠀⢀⡿⠀⠤⣄⣀⠀⠀⠀⠀⠀⠀⠀⠀⢠⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⡠⠤⠀⢾⡀⠀⠀⠀⡴⠎⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠙⢦⡀⣸⠇⠀⠀⠀⠈⠹⡑⠲⠤⣀⡀⠀⠀⢸⠀⠀⠀⠀⠀⠀⠀⣀⡤⠖⢊⠍⠃⠀⠀⠀⠘⣧⢀⡤⠊⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⣿⠀⠀⠀⠀⠀⠀⠈⠒⢤⠤⠙⠗⠦⠼⠀⠀⠀⠠⠴⠺⠟⠤⡤⠔⠁⠀⠀⠀⠀⠀⠀⢸⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠻⣦⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣠⠟⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⢳⣄⠀⠀⡑⢯⡁⠀⠀⠀⠀⠀⠇⠀⠀⠀⠰⠀⠀⠀⠀⠀⢈⡩⢋⠀⠀⢠⡾⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢻⡆⠀⠈⠀⠻⢦⠀⠀⠀⡰⠀⠀⠀⠀⠀⢇⠀⠀⠀⡠⡛⠀⠁⠀⢰⡿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⣇⠀⠀⠀⠀⢡⠑⠤⣀⠈⢢⠀⠀⠀⡴⠃⣀⠤⠊⡄⠀⠀⠀⠀⢸⠇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠙⢶⣄⠀⠀⠀⠳⠀⢀⠉⠙⢳⠀⡜⠉⠁⡀⠀⠼⠀⠀⠀⣠⡴⠛⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠻⣦⠀⠘⣆⠐⠐⠌⠂⠚⠀⠡⠊⠀⢠⠃⠀⣠⠞⠉⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⣧⠠⠈⠢⣄⡀⠀⠀⠀⢀⣀⠴⠃⠀⣴⠇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠙⢦⡁⠐⠀⠈⠉⠁⠈⠁⠀⠒⢀⡴⠛⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠙⣦⠀⠀⠀⠀⠀⠀⠀⣰⠟⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⢧⣄⣀⣀⣀⣀⣼⠃⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠉⠉⠉⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀"""

console = Console()


def build_gradient_banner(art: str) -> Text:
    lines = art.splitlines()
    total = max(len(lines) - 1, 1)
    styled = Text()

    for idx, line in enumerate(lines):
        ratio = idx / total
        r = int(0 + ratio * 235)
        g = int(235 * (1.0 - ratio * 0.78))
        b = int(245 * (1.0 - ratio * 0.80))
        color = f"#{r:02x}{g:02x}{b:02x}"
        styled.append(line + ("\n" if idx < len(lines) - 1 else ""), style=f"bold {color}")

    return styled


def sanitize_target(raw_target: str) -> tuple[str, str]:
    cleaned = " ".join(raw_target.strip().split())
    encoded = quote_plus(cleaned)
    return cleaned, encoded


def build_search_url(encoded_target: str, page: int) -> str:
    base = f"{BASE_URL}{SEARCH_PATH}?q={encoded_target}"
    return base if page <= 1 else f"{base}&page={page}"


def is_blocked_or_challenge(status_code: int, html: str) -> bool:
    if status_code in (403, 429, 503):
        return True
    lowered = (html or "").lower()
    if len(lowered.strip()) < 120:
        return True
    return any(marker in lowered for marker in CLOUDFLARE_MARKERS)


def fetch_with_requests(session: requests.Session, url: str) -> tuple[str | None, bool]:
    try:
        resp = session.get(url, headers=DEFAULT_HEADERS, timeout=20)
        html = resp.text or ""
        if is_blocked_or_challenge(resp.status_code, html):
            return None, True
        return html, False
    except requests.RequestException:
        return None, True


def _launch_system_browser(playwright_instance):
    # Prefer installed Chrome or Edge over headless-shell.exe to reduce behavioral detections.
    for channel in ("chrome", "msedge"):
        try:
            return playwright_instance.chromium.launch(channel=channel, headless=True)
        except Exception:
            continue
    return playwright_instance.chromium.launch(headless=True)


def fetch_with_playwright(url: str) -> str:
    selector_wait = ", ".join(RESULT_ROW_SELECTORS)
    try:
        with sync_playwright() as p:
            browser = _launch_system_browser(p)
            context = browser.new_context(
                user_agent=DEFAULT_HEADERS["User-Agent"],
                locale="en-US",
            )
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            try:
                page.wait_for_selector(selector_wait, timeout=8000)
            except PlaywrightTimeoutError:
                page.wait_for_timeout(1500)
            html = page.content()
            browser.close()
            return html
    except Exception as exc:
        console.print(f"[red]Playwright fallback failed:[/red] {exc}")
        return ""


def _first_match_text(node, selectors: list[str]) -> str:
    for sel in selectors:
        try:
            found = node.select_one(sel)
            if found:
                txt = " ".join(found.get_text(" ", strip=True).split())
                if txt:
                    return txt
        except Exception:
            continue
    return ""


def _extract_link(node, title_el) -> str:
    href = ""
    try:
        if node.name == "a" and node.has_attr("href"):
            href = str(node["href"]).strip()
        elif title_el is not None and title_el.name == "a" and title_el.has_attr("href"):
            href = str(title_el["href"]).strip()
        else:
            anchor = node.select_one("a[href]")
            if anchor and anchor.has_attr("href"):
                href = str(anchor["href"]).strip()
    except Exception:
        href = ""

    if not href or href.startswith("#") or href.lower().startswith("javascript:"):
        return ""
    return urljoin(BASE_URL, href)


def parse_results(html: str) -> list[dict[str, str]]:
    """
    Parse search results defensively from HTML.
    If Doxbin changes its DOM layout, update RESULT_ROW_SELECTORS,
    TITLE_SELECTORS, DATE_SELECTORS, and SNIPPET_SELECTORS above.
    """
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    rows = []

    for row_sel in RESULT_ROW_SELECTORS:
        try:
            matched = soup.select(row_sel)
            if matched:
                rows = matched
                break
        except Exception:
            continue

    results: list[dict[str, str]] = []
    seen_links: set[str] = set()

    for row in rows:
        try:
            title_el = None
            for t_sel in TITLE_SELECTORS:
                try:
                    candidate = row.select_one(t_sel)
                    if candidate and candidate.get_text(strip=True):
                        title_el = candidate
                        break
                except Exception:
                    continue

            title = (
                " ".join(title_el.get_text(" ", strip=True).split())
                if title_el is not None
                else _first_match_text(row, TITLE_SELECTORS)
            )
            link = _extract_link(row, title_el)
            date_str = _first_match_text(row, DATE_SELECTORS) or "N/A"
            snippet = _first_match_text(row, SNIPPET_SELECTORS)

            if not snippet:
                full_text = " ".join(row.get_text(" ", strip=True).split())
                if title and full_text.startswith(title):
                    full_text = full_text[len(title) :].strip(" -|·:")
                snippet = full_text[:220] + ("..." if len(full_text) > 220 else "")

            if not title and not link:
                continue

            dedup_key = link or f"{title}|{date_str}"
            if dedup_key in seen_links:
                continue
            seen_links.add(dedup_key)

            results.append(
                {
                    "title": title or "Untitled",
                    "date": date_str,
                    "snippet": snippet or "No snippet available",
                    "link": link or "N/A",
                }
            )
        except Exception:
            continue

    return results


def has_next_page(html: str, current_page: int) -> bool:
    if current_page >= MAX_PAGES or not html:
        return False
    try:
        soup = BeautifulSoup(html, "html.parser")
        next_page_num = current_page + 1
        for a in soup.select("a[href]"):
            href = str(a.get("href", ""))
            label = a.get_text(" ", strip=True).lower()
            rel = " ".join(a.get("rel", [])).lower() if isinstance(a.get("rel"), list) else str(a.get("rel", "")).lower()
            if (
                f"page={next_page_num}" in href
                or "next" in rel
                or label in {"next", "next page", ">", "»", str(next_page_num)}
            ):
                return True
    except Exception:
        return False
    return False


def collect_results(encoded_target: str) -> list[dict[str, str]]:
    all_results: list[dict[str, str]] = []
    seen_keys: set[str] = set()
    use_playwright_session = False

    with requests.Session() as session:
        for page in range(1, MAX_PAGES + 1):
            if page > 1:
                time.sleep(PAGE_DELAY_SECONDS)

            url = build_search_url(encoded_target, page)
            html: str | None = None

            if not use_playwright_session:
                html, blocked = fetch_with_requests(session, url)
                if blocked:
                    console.print(
                        f"[yellow]HTTP challenge/block detected on page {page}; falling back to Playwright...[/yellow]"
                    )
                    use_playwright_session = True
                    html = fetch_with_playwright(url)
            else:
                html = fetch_with_playwright(url)

            page_items = parse_results(html or "")
            if not page_items and page == 1 and not use_playwright_session:
                console.print(
                    "[yellow]Empty/unparsed response from requests; retrying page 1 with Playwright...[/yellow]"
                )
                use_playwright_session = True
                html = fetch_with_playwright(url)
                page_items = parse_results(html or "")

            for item in page_items:
                key = item["link"] if item["link"] != "N/A" else f"{item['title']}|{item['date']}"
                if key not in seen_keys:
                    seen_keys.add(key)
                    all_results.append(item)

            if not page_items or not has_next_page(html or "", page):
                break

    return all_results


def render_results_table(target: str, results: list[dict[str, str]]) -> None:
    if not results:
        console.print("[bold yellow]No results found[/bold yellow]")
        return

    table = Table(
        title=f"Search Results for: {target}",
        show_header=True,
        header_style="bold cyan",
        expand=True,
    )
    table.add_column("Title", style="bold white", overflow="fold")
    table.add_column("Date", style="magenta", no_wrap=True)
    table.add_column("Snippet", style="dim white", overflow="fold")
    table.add_column("Link", style="green", overflow="fold")

    for item in results:
        table.add_row(item["title"], item["date"], item["snippet"], item["link"])

    console.print(table)


def main() -> None:
    banner_text = build_gradient_banner(ASCII_BANNER)
    console.print(
        Panel(
            banner_text,
            border_style="cyan",
            padding=(0, 1),
        )
    )

    raw_input_val = Prompt.ask("[bold cyan]Enter target name[/bold cyan]")
    cleaned_target, encoded_target = sanitize_target(raw_input_val)
    if not cleaned_target:
        console.print("[bold yellow]No results found[/bold yellow]")
        return

    results = collect_results(encoded_target)
    render_results_table(cleaned_target, results)


if __name__ == "__main__":
    main()