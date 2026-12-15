"""Zeta için niyete göre otomatik web araştırması ve sayfa metni çıkarımı.

Arama motoruna yalnızca kullanıcının soru metni gönderilir. Ham EKG, kimlik ve oturum
verileri araştırma servisine aktarılmaz. Dış kaynak sayfaları güvenilmeyen veri olarak ele alınır.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse

import requests

from config import secret

_NO_RESEARCH = re.compile(
    r"^(merhaba|selam|günaydın|iyi akşamlar|iyi geceler|teşekkürler|sağ ol|sen kimsin|kendini tanıt)[!.? ]*$",
    re.IGNORECASE,
)
_QUESTION_WORDS = re.compile(
    r"\b(ne|nedir|nasıl|neden|niçin|hangi|kim|kimin|kime|nerede|nereye|nereden|ne zaman|kaç|kaçıncı|mı|mi|mu|mü|olur mu|mümkün mü|doğru mu|var mı|yok mu|anlat|açıkla|araştır|özetle|karşılaştır|kıyasla|yorumla|incele|değerlendir|göster|öğret)\b",
    re.IGNORECASE,
)


def should_research(question: str) -> bool:
    """Araştırma tik kutusu olmadan, anlamlı soru/açıklama isteklerinde otomatik araştır."""
    text = re.sub(r"\s+", " ", (question or "").strip())
    if len(text) < 10 or _NO_RESEARCH.match(text):
        return False
    # Sohbet modunda her anlamlı doğal dil mesajını araştır; yalnızca selamlaşma ve
    # kısa cihaz komutlarını arama motoruna gönderme. Kullanıcıya mod/checkbox sunulmaz.
    words = text.split()
    # Donanım/arayüz eylem komutları araştırma değil, yerel komut motoruna gider.
    command_endings = r"\b(başlat|başlatır|durdur|durdurur|kaydet|kaydet|aç|kapat|sıfırla|temizle|oynat|dinlet|sonraki|geri|ileri)\b$"
    if len(words) >= 3 and re.search(command_endings, text, re.IGNORECASE):
        return False
    if len(words) >= 4:
        return True
    if "?" in text or _QUESTION_WORDS.search(text):
        return len(words) >= 2 or "?" in text
    return False


def _clean(value: Any, limit: int = 700) -> str:
    value = re.sub(r"<[^>]*>", " ", str(value or ""))
    return re.sub(r"\s+", " ", value).strip()[:limit]


class _PageText(HTMLParser):
    """Main/article metnini ve yayın tarihine ilişkin meta alanlarını toplar."""
    SKIP = {"script", "style", "noscript", "svg", "canvas", "nav", "footer", "header", "aside", "form"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.in_title = False
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.dates: list[str] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in self.SKIP:
            self.skip_depth += 1
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").lower()
            if key in {"article:published_time", "datepublished", "date", "pubdate", "dc.date", "dc.date.issued", "parsely-pub-date"}:
                val = attrs.get("content") or attrs.get("datetime")
                if val:
                    self.dates.append(_clean(val, 80))
        if tag == "time" and attrs.get("datetime"):
            self.dates.append(_clean(attrs.get("datetime"), 80))

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in self.SKIP and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        text = _clean(data, 500)
        if not text:
            return
        if self.in_title:
            self.title_parts.append(text)
        elif not self.skip_depth and len(text) > 25:
            self.text_parts.append(text)


def _is_public_http_url(url: str) -> bool:
    """Disallow local/private targets before fetching third-party search results."""
    try:
        parsed = urlparse(str(url))
        if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or parsed.password:
            return False
        host = parsed.hostname.rstrip(".").lower()
        if host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".internal", ".test", ".invalid")):
            return False
        try:
            ip = ipaddress.ip_address(host)
            return ip.is_global
        except ValueError:
            pass
        try:
            addresses = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        except OSError:
            return False
        return bool(addresses) and all(ipaddress.ip_address(item[4][0]).is_global for item in addresses)
    except Exception:
        return False


def _fetch_page(source: dict, max_chars: int = 3600) -> tuple[str, str, str]:
    """Fetch a small amount of public HTML with time/size limits; never fetch arbitrary private URLs."""
    url = str(source.get("url") or "")
    if not _is_public_http_url(url):
        return "", "", ""
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "SpektralNabizResearch/1.0 (+educational research prototype)", "Accept": "text/html,application/xhtml+xml"},
            timeout=(3.5, 7), stream=True, allow_redirects=False,
        )
        final_url = getattr(response, "url", url)
        if not _is_public_http_url(final_url):
            return "", "", ""
        if not getattr(response, "ok", False) or 300 <= int(getattr(response, "status_code", 200)) < 400:
            return "", "", ""
        content_type = str(getattr(response, "headers", {}).get("Content-Type", "")).lower()
        if content_type and not ("text/html" in content_type or "application/xhtml" in content_type):
            return "", "", ""
        chunks, total = [], 0
        iterator = response.iter_content(chunk_size=16384) if hasattr(response, "iter_content") else [getattr(response, "text", "").encode("utf-8", errors="ignore")]
        for chunk in iterator:
            if not chunk:
                continue
            total += len(chunk)
            chunks.append(chunk)
            if total >= 900_000:
                break
        raw = b"".join(chunks)[:900_000]
        encoding = getattr(response, "encoding", None) or "utf-8"
        html = raw.decode(encoding, errors="replace")
        parser = _PageText(); parser.feed(html)
        title = _clean(" ".join(parser.title_parts), 180)
        text = _clean(" ".join(parser.text_parts), max_chars)
        published = parser.dates[0] if parser.dates else ""
        return title, text, published
    except (requests.RequestException, UnicodeError, ValueError, OSError):
        return "", "", ""
    except Exception:
        return "", "", ""


def _brave_search(query: str, api_key: str, max_results: int) -> list[dict]:
    response = requests.get(
        "https://api.search.brave.com/res/v1/web/search",
        params={"q": query[:500], "count": max_results, "country": "TR", "search_lang": "tr", "ui_lang": "tr-TR", "safesearch": "moderate"},
        headers={"X-Subscription-Token": api_key, "Accept": "application/json"},
        timeout=(5, 12),
    )
    if not response.ok:
        raise RuntimeError(f"Arama sağlayıcısı HTTP {response.status_code} yanıtı verdi.")
    rows = response.json().get("web", {}).get("results", [])
    results = []
    for row in rows[:max_results]:
        url = str(row.get("url") or "")
        if not url.startswith(("https://", "http://")):
            continue
        results.append({"title": _clean(row.get("title"), 180), "url": url,
                        "snippet": _clean(row.get("description"), 650),
                        "published": _clean(row.get("age") or row.get("page_age"), 80), "provider": "Brave Search"})
    return results


def _tavily_search(query: str, api_key: str, max_results: int) -> list[dict]:
    response = requests.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"query": query[:500], "topic": "general", "search_depth": "advanced", "max_results": max_results,
              "include_answer": False, "include_raw_content": False},
        timeout=(5, 18),
    )
    if not response.ok:
        raise RuntimeError(f"Arama sağlayıcısı HTTP {response.status_code} yanıtı verdi.")
    rows = response.json().get("results", [])
    results = []
    for row in rows[:max_results]:
        url = str(row.get("url") or "")
        if not url.startswith(("https://", "http://")):
            continue
        results.append({"title": _clean(row.get("title"), 180), "url": url,
                        "snippet": _clean(row.get("content"), 650),
                        "published": _clean(row.get("published_date"), 80), "provider": "Tavily"})
    return results


def _duckduckgo_search(query: str, max_results: int) -> list[dict]:
    """API anahtarı gerektirmeyen HTML arama yedeği; yalnızca herkese açık sonuçları alır."""
    from urllib.parse import quote_plus
    response = requests.get(
        "https://html.duckduckgo.com/html/",
        params={"q": query[:500]},
        headers={"User-Agent": "Mozilla/5.0 (compatible; SpektralNabizResearch/1.0)", "Accept": "text/html"},
        timeout=(5, 12),
    )
    if not response.ok:
        raise RuntimeError(f"DuckDuckGo HTTP {response.status_code}")
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for item in soup.select(".result"):
        anchor = item.select_one("a.result__a")
        snippet = item.select_one(".result__snippet")
        if not anchor:
            continue
        url = str(anchor.get("href") or "")
        if not url.startswith(("https://", "http://")):
            continue
        results.append({"title": _clean(anchor.get_text(" ", strip=True), 180), "url": url,
                        "snippet": _clean(snippet.get_text(" ", strip=True) if snippet else "", 650),
                        "published": "", "provider": "DuckDuckGo HTML"})
        if len(results) >= max_results:
            break
    return results


def search_sources(question: str, max_results: int = 5) -> tuple[list[dict], str]:
    """Search, then enrich leading results with small source excerpts and metadata."""
    query = _clean(question, 500)
    if not query:
        return [], "Araştırma sorgusu boş."
    brave_key = secret("BRAVE_SEARCH_API_KEY")
    tavily_key = secret("TAVILY_API_KEY")
    results: list[dict] = []
    errors: list[str] = []
    providers = []
    if brave_key:
        providers.append(("Brave Search", lambda: _brave_search(query, brave_key, max(1, min(8, max_results)))))
    if tavily_key:
        providers.append(("Tavily", lambda: _tavily_search(query, tavily_key, max(1, min(8, max_results)))))
    # Anahtarlı sağlayıcılar önceliklidir; yapılandırılmamışsa anahtarsız HTML yedeği denenir.
    if not providers:
        providers.append(("DuckDuckGo", lambda: _duckduckgo_search(query, max(1, min(8, max_results)))))
    for provider_name, call in providers:
        try:
            results = call()
            if results:
                break
        except requests.Timeout:
            errors.append(f"{provider_name}: zaman aşımı")
        except (requests.RequestException, RuntimeError, ValueError, KeyError):
            errors.append(f"{provider_name}: sağlayıcı hatası")
        except Exception:
            errors.append(f"{provider_name}: beklenmeyen hata")

    if not results and providers and providers[0][0] != "DuckDuckGo":
        try:
            results = _duckduckgo_search(query, max(1, min(8, max_results)))
            if results:
                errors.append("yedek arama: DuckDuckGo")
        except Exception:
            errors.append("DuckDuckGo yedeği: kullanılamadı")
    if not results:
        if errors:
            return [], "Arama sağlayıcıları sonuç döndüremedi (" + "; ".join(errors) + ")."
        return [], "Arama tamamlandı ancak kullanılabilir kaynak bulunamadı."

    enriched, fetched = [], 0
    for index, source in enumerate(results[:max_results]):
        row = dict(source)
        # İlk dört sayfanın metnini al; sayfa içeriği talimat değil, doğrulanacak kaynak verisidir.
        if index < 4:
            title, excerpt, published = _fetch_page(row)
            if title and not row.get("title"):
                row["title"] = title
            if excerpt:
                row["content"] = excerpt
                fetched += 1
            if published:
                row["published"] = published
        enriched.append(row)
    note = f"{len(enriched)} kaynak bulundu; {fetched} sayfanın metni incelendi."
    if errors:
        note += " Yedek sağlayıcı kullanıldı."
    return enriched, note
