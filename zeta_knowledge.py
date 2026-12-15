"""Lightweight local retrieval over reviewed project documents (no embeddings/model download)."""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS = (
    "README.md",
    "JURY_READINESS_AUDIT.md",
    "DEPLOYMENT_CHECKLIST.md",
    "SECURITY_AUDIT.md",
    "content.py",
)
_TOKEN = re.compile(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9_+-]{2,}", re.UNICODE)
_STOP = {
    "ve", "veya", "ile", "icin", "için", "ama", "ancak", "gibi", "olan", "olarak", "bir", "bu", "şu", "the", "and", "for", "from", "that", "this", "with", "are", "was", "were", "can", "will", "should", "must", "you", "your", "what", "when", "where", "how", "why",
}


def _tokens(text: str) -> list[str]:
    return [t.casefold() for t in _TOKEN.findall(text or "") if t.casefold() not in _STOP]


def _split_chunks(text: str, max_chars: int = 1050) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= max_chars:
            if len(paragraph) > 80:
                chunks.append(paragraph)
            continue
        pieces = re.split(r"(?<=[.!?])\s+", paragraph)
        current = ""
        for piece in pieces:
            if not piece:
                continue
            if current and len(current) + len(piece) + 1 > max_chars:
                if len(current) > 80:
                    chunks.append(current)
                current = piece
            else:
                current = f"{current} {piece}".strip()
        if len(current) > 80:
            chunks.append(current)
    return chunks


_INDEX: list[dict] | None = None
_IDF: dict[str, float] = {}
_AVG_LEN = 1.0


def _load_index() -> None:
    global _INDEX, _IDF, _AVG_LEN
    if _INDEX is not None:
        return
    docs: list[dict] = []
    for rel_path in DOCS:
        path = ROOT / rel_path
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        # Never index runtime secrets, credentials, user profiles or uploaded measurements.
        for chunk in _split_chunks(text):
            tokens = _tokens(chunk)
            if len(tokens) < 7:
                continue
            docs.append({"source": rel_path, "text": chunk, "tokens": tokens, "tf": Counter(tokens)})
    df = Counter()
    total_len = 0
    for row in docs:
        df.update(set(row["tokens"]))
        total_len += len(row["tokens"])
    n = max(1, len(docs))
    _IDF = {term: math.log(1 + (n - freq + .5) / (freq + .5)) for term, freq in df.items()}
    _AVG_LEN = max(1.0, total_len / n)
    _INDEX = docs


def retrieve_project_knowledge(query: str, max_chunks: int = 4, max_chars: int = 6200) -> str:
    """Return the best local documentation excerpts for a project question."""
    _load_index()
    q = _tokens(query)
    if not _INDEX or not q:
        return ""
    q_terms = set(q)
    ranked = []
    k1, b = 1.35, .72
    for row in _INDEX:
        length = len(row["tokens"])
        score = 0.0
        for term in q_terms:
            tf = row["tf"].get(term, 0)
            if not tf:
                continue
            idf = _IDF.get(term, 0.0)
            score += idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * length / _AVG_LEN))
        if score > 0:
            ranked.append((score, row))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    selected = []
    used = 0
    seen = set()
    for _, row in ranked:
        key = (row["source"], row["text"][:80])
        if key in seen:
            continue
        seen.add(key)
        excerpt = row["text"][:1500]
        if used + len(excerpt) > max_chars:
            break
        selected.append((row["source"], excerpt))
        used += len(excerpt)
        if len(selected) >= max(1, min(6, max_chunks)):
            break
    if not selected:
        return ""
    lines = ["YEREL PROJE BİLGİSİ (dosya alıntıları; canlı web kaynaklarından ayrı değerlendirilmelidir):"]
    for index, (source, excerpt) in enumerate(selected, 1):
        lines.append(f"[P{index}] {source}\n{excerpt}")
    lines.append("Bu dosyalar proje dokümantasyonudur; gerekirse güncel haricî kaynaklarla karşılaştır ve çelişki varsa belirt.")
    return "\n\n".join(lines)
