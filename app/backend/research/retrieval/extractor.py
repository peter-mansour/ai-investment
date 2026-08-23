"""Filing extractor — SEC HTML → text sections → chunks → FTS5.

Pipeline:
  SEC HTML bytes
    → BeautifulSoup (lxml)
    → detect Item sections (1, 1A, 7, 7A for 10-K; 1, 2 for 10-Q)
    → chunk (~1000 tokens, ~120 token overlap)
    → list[ChunkData]

No DB calls — returns plain data objects.
"""
from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Approximate tokens: 1 token ≈ 4 chars (conservative)
CHARS_PER_TOKEN = 4
TARGET_TOKENS = 1000
OVERLAP_TOKENS = 120
TARGET_CHARS = TARGET_TOKENS * CHARS_PER_TOKEN
OVERLAP_CHARS = OVERLAP_TOKENS * CHARS_PER_TOKEN


@dataclass
class ChunkData:
    chunk_index: int
    section: str | None
    subsection: str | None
    text: str
    token_count: int
    content_hash: str


# ── Section detection ────────────────────────────────────────────────────────

# 10-K priority sections
SECTION_PATTERNS_10K = [
    (re.compile(r"item\s+1a[\.\s]", re.IGNORECASE), "Item 1A", "Risk Factors"),
    (re.compile(r"item\s+1[\.\s]", re.IGNORECASE), "Item 1", "Business"),
    (re.compile(r"item\s+7a[\.\s]", re.IGNORECASE), "Item 7A", "Quantitative Disclosures"),
    (re.compile(r"item\s+7[\.\s]", re.IGNORECASE), "Item 7", "MD&A"),
]

# 10-Q priority sections
SECTION_PATTERNS_10Q = [
    (re.compile(r"item\s+1[\.\s]", re.IGNORECASE), "Item 1", "Financial Statements"),
    (re.compile(r"item\s+2[\.\s]", re.IGNORECASE), "Item 2", "MD&A"),
]


def extract_chunks(html_bytes: bytes, form: str) -> list[ChunkData]:
    """Extract and chunk text from a SEC filing HTML document."""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html_bytes, "lxml")
        # Remove script/style noise
        for tag in soup(["script", "style", "table"]):
            tag.decompose()
        full_text = soup.get_text(separator="\n", strip=True)
    except Exception as exc:
        logger.warning("HTML parsing failed: %s", exc)
        return []

    patterns = SECTION_PATTERNS_10K if "10-K" in form else SECTION_PATTERNS_10Q
    sections = _split_into_sections(full_text, patterns)

    chunks: list[ChunkData] = []
    idx = 0
    for section_name, subsection_name, text in sections:
        for chunk_text in _chunk_text(text):
            token_count = len(chunk_text) // CHARS_PER_TOKEN
            content_hash = hashlib.sha256(chunk_text.encode()).hexdigest()[:16]
            chunks.append(ChunkData(
                chunk_index=idx,
                section=section_name,
                subsection=subsection_name,
                text=chunk_text,
                token_count=token_count,
                content_hash=content_hash,
            ))
            idx += 1

    if not chunks:
        # Fallback: chunk the whole document if section detection failed
        logger.debug("No sections detected — chunking full document")
        for chunk_text in _chunk_text(full_text):
            token_count = len(chunk_text) // CHARS_PER_TOKEN
            content_hash = hashlib.sha256(chunk_text.encode()).hexdigest()[:16]
            chunks.append(ChunkData(
                chunk_index=idx,
                section=None,
                subsection=None,
                text=chunk_text,
                token_count=token_count,
                content_hash=content_hash,
            ))
            idx += 1

    logger.info("Extracted %d chunks from %s filing", len(chunks), form)
    return chunks


def _split_into_sections(
    text: str,
    patterns: list[tuple[re.Pattern, str, str]],
) -> list[tuple[str | None, str | None, str]]:
    """Split text into (section, subsection, text) by matching Item headers."""
    # Find positions of all section headers
    positions: list[tuple[int, str, str]] = []
    for pattern, section, subsection in patterns:
        for m in pattern.finditer(text):
            positions.append((m.start(), section, subsection))

    if not positions:
        return [(None, None, text)]

    positions.sort(key=lambda x: x[0])

    sections = []
    for i, (start, section, subsection) in enumerate(positions):
        end = positions[i + 1][0] if i + 1 < len(positions) else len(text)
        section_text = text[start:end].strip()
        if len(section_text) > 200:  # skip tiny/empty sections
            sections.append((section, subsection, section_text))

    return sections if sections else [(None, None, text)]


def _chunk_text(text: str) -> list[str]:
    """Split text into overlapping chunks of ~TARGET_CHARS characters."""
    text = _clean_text(text)
    if len(text) <= TARGET_CHARS:
        return [text] if text.strip() else []

    chunks = []
    start = 0
    while start < len(text):
        end = start + TARGET_CHARS
        if end < len(text):
            # Try to break at a sentence boundary
            boundary = text.rfind(". ", start, end)
            if boundary > start + TARGET_CHARS // 2:
                end = boundary + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = end - OVERLAP_CHARS
    return chunks


def _clean_text(text: str) -> str:
    """Remove excessive whitespace and non-printable characters."""
    text = re.sub(r"\s{3,}", "\n\n", text)
    text = re.sub(r"[^\x20-\x7E\n]", " ", text)
    return text.strip()
