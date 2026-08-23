"""SEC EDGAR provider — fetches submissions, company facts, and filing documents via httpx."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

from app.backend.providers.http.client import build_client, get_json

logger = logging.getLogger(__name__)

SEC_BASE = "https://data.sec.gov"
EDGAR_BASE = "https://www.sec.gov"


@dataclass
class SECFiling:
    accession_number: str
    form: str
    filing_date: date | None
    period_end: date | None
    primary_document: str | None
    filing_url: str | None


@dataclass
class SECCompany:
    cik: str          # zero-padded 10-digit
    name: str
    filings: list[SECFiling] = field(default_factory=list)


class SECDataProvider:
    """Fetches SEC data directly via httpx. No third-party SEC SDK."""

    def __init__(self, user_agent: str) -> None:
        self._client = build_client(
            headers={
                "User-Agent": user_agent,
                "Accept": "application/json",
            }
        )

    # ── Company metadata ─────────────────────────────────────────────────

    async def get_company(self, cik: str) -> SECCompany:
        padded = _pad_cik(cik)
        url = f"{SEC_BASE}/submissions/CIK{padded}.json"
        data = await get_json(self._client, url)
        filings = _parse_filings(data, padded)
        return SECCompany(cik=padded, name=data.get("name", ""), filings=filings)

    # ── CIK lookup by ticker ─────────────────────────────────────────────

    async def search_cik(self, ticker: str) -> str | None:
        """Look up CIK for a ticker via the EDGAR company search API."""
        url = f"{EDGAR_BASE}/cgi-bin/browse-edgar"
        params = {
            "company": "",
            "CIK": ticker,
            "type": "10-K",
            "dateb": "",
            "owner": "include",
            "count": "1",
            "search_text": "",
            "action": "getcompany",
            "output": "atom",
        }
        try:
            resp = await self._client.get(url, params=params)
            # EDGAR returns Atom XML — parse out CIK from the URL
            text = resp.text
            import re
            m = re.search(r"CIK=(\d+)", text)
            if m:
                return _pad_cik(m.group(1))
        except Exception as exc:
            logger.warning("CIK lookup failed for %s: %s", ticker, exc)
        return None

    async def get_cik_from_tickers_json(self, ticker: str) -> str | None:
        """Use SEC company_tickers.json for reliable ticker→CIK mapping."""
        url = f"{EDGAR_BASE}/files/company_tickers.json"
        try:
            data = await get_json(self._client, url)
            ticker_upper = ticker.upper()
            for entry in data.values():
                if entry.get("ticker", "").upper() == ticker_upper:
                    return _pad_cik(str(entry["cik_str"]))
        except Exception as exc:
            logger.warning("company_tickers.json lookup failed: %s", exc)
        return None

    # ── XBRL company facts ───────────────────────────────────────────────

    async def get_company_facts(self, cik: str) -> dict:
        """Return raw companyfacts JSON (us-gaap taxonomy facts)."""
        padded = _pad_cik(cik)
        url = f"{SEC_BASE}/api/xbrl/companyfacts/CIK{padded}.json"
        return await get_json(self._client, url)

    # ── Filing document download ─────────────────────────────────────────

    async def download_filing(self, cik: str, accession_number: str, primary_document: str) -> bytes:
        """Download the primary HTML document for a filing."""
        acc_nodash = accession_number.replace("-", "")
        url = f"{EDGAR_BASE}/Archives/edgar/data/{int(cik)}/{acc_nodash}/{primary_document}"
        resp = await self._client.get(url)
        resp.raise_for_status()
        return resp.content

    async def close(self) -> None:
        await self._client.aclose()


# ── Helpers ──────────────────────────────────────────────────────────────────

def _pad_cik(cik: str) -> str:
    return str(cik).lstrip("0").zfill(10)


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _parse_filings(data: dict, cik: str) -> list[SECFiling]:
    recent = data.get("filings", {}).get("recent", {})
    accessions = recent.get("accessionNumber", [])
    forms = recent.get("form", [])
    dates = recent.get("filingDate", [])
    periods = recent.get("reportDate", [])
    docs = recent.get("primaryDocument", [])

    result: list[SECFiling] = []
    for i, acc in enumerate(accessions):
        form = forms[i] if i < len(forms) else ""
        if form not in ("10-K", "10-Q"):
            continue
        acc_nodash = acc.replace("-", "")
        filing_date = _parse_date(dates[i] if i < len(dates) else None)
        period_end = _parse_date(periods[i] if i < len(periods) else None)
        primary_doc = docs[i] if i < len(docs) else None
        filing_url = (
            f"{EDGAR_BASE}/Archives/edgar/data/{int(cik)}/{acc_nodash}/{primary_doc}"
            if primary_doc else None
        )
        result.append(SECFiling(
            accession_number=acc,
            form=form,
            filing_date=filing_date,
            period_end=period_end,
            primary_document=primary_doc,
            filing_url=filing_url,
        ))
    return result
