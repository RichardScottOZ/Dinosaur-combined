"""
Live Paleontology API Fetchers (Python standard library only).

Provides bounded-timeout HTTP fetchers for open paleontology APIs:
- Paleobiology Database (PBDB v1.2): non-avian dinosaur taxa & fossil occurrences
- GBIF Occurrence API: natural history museum fossil specimens (AMNH, YPM, NHM, USNM, etc.)
"""

from __future__ import annotations

import json
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "dinosaur-combined/0.2.0 (https://github.com/RichardScottOZ/Dinosaur-combined)"

PBDB_BASE_URL = "https://paleobiodb.org/data1.2"
GBIF_BASE_URL = "https://api.gbif.org/v1"

# Major non-avian dinosaur clades queried cleanly in PBDB
PBDB_CLADE_QUERIES: tuple[tuple[str, str], ...] = (
    ("Theropoda", "Theropoda^Aves"),
    ("Sauropodomorpha", "Sauropodomorpha"),
    ("Ornithischia", "Ornithischia"),
)


def fetch_json_with_deadline(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    socket_timeout: float = 15.0,
    total_timeout: float = 30.0,
    chunk_size: int = 65536,
) -> dict[str, Any]:
    """Fetch and parse JSON from `url` while enforcing a total wall-clock deadline."""
    full_url = url
    if params:
        filtered = {k: v for k, v in params.items() if v is not None}
        if filtered:
            full_url = f"{url}?{urllib.parse.urlencode(filtered)}"

    request = urllib.request.Request(
        full_url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )

    deadline = time.monotonic() + total_timeout
    chunks: list[bytes] = []

    with urllib.request.urlopen(request, timeout=socket_timeout) as response:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(
                    f"Download from {url} exceeded total timeout of {total_timeout}s"
                )
            chunk = response.read(chunk_size)
            if not chunk:
                break
            chunks.append(chunk)

    raw_text = b"".join(chunks).decode("utf-8", errors="replace")
    return json.loads(raw_text)


class PBDBFetcher:
    """Live fetcher for the Paleobiology Database (PBDB v1.2 API)."""

    def __init__(self, base_url: str = PBDB_BASE_URL):
        self.base_url = base_url.rstrip("/")

    def fetch_occurrences(
        self,
        taxon: str = "Dinosauria^Aves",
        *,
        limit: int = 500,
        clade_hint: str | None = None,
        total_timeout: float = 30.0,
    ) -> list[dict[str, Any]]:
        """Fetch fossil occurrence records from PBDB `occs/list.json`."""
        params: dict[str, Any] = {
            "base_name": taxon,
            "show": "class,coords,strat,loc,ref",
            "vocab": "pbdb",
        }
        if limit is not None and limit > 0:
            params["limit"] = str(limit)

        payload = fetch_json_with_deadline(
            f"{self.base_url}/occs/list.json",
            params=params,
            total_timeout=total_timeout,
        )
        records = list(payload.get("records") or [])
        if clade_hint:
            for rec in records:
                rec.setdefault("clade", clade_hint)
        return records

    def fetch_taxa(
        self,
        taxon: str = "Dinosauria^Aves",
        *,
        rank: str = "species",
        limit: int = 500,
        clade_hint: str | None = None,
        total_timeout: float = 30.0,
    ) -> list[dict[str, Any]]:
        """Fetch taxonomic species/genus records from PBDB `taxa/list.json`."""
        params: dict[str, Any] = {
            "base_name": taxon,
            "rank": rank,
            "show": "class,app,ecospace,ref",
            "vocab": "pbdb",
        }
        if limit is not None and limit > 0:
            params["limit"] = str(limit)

        payload = fetch_json_with_deadline(
            f"{self.base_url}/taxa/list.json",
            params=params,
            total_timeout=total_timeout,
        )
        records = list(payload.get("records") or [])
        if clade_hint:
            for rec in records:
                rec.setdefault("clade", clade_hint)
        return records

    def fetch_all_clades(
        self,
        *,
        mode: str = "taxa",
        limit_per_clade: int = 250,
        total_timeout: float = 30.0,
    ) -> list[dict[str, Any]]:
        """
        Fetch non-avian dinosaurs across all three major clades separately so
        every record receives an accurate phylogenetic clade label.
        """
        all_records: list[dict[str, Any]] = []
        for clade_name, pbdb_query in PBDB_CLADE_QUERIES:
            if mode == "occurrences":
                recs = self.fetch_occurrences(
                    taxon=pbdb_query,
                    limit=limit_per_clade,
                    clade_hint=clade_name,
                    total_timeout=total_timeout,
                )
            else:
                recs = self.fetch_taxa(
                    taxon=pbdb_query,
                    limit=limit_per_clade,
                    clade_hint=clade_name,
                    total_timeout=total_timeout,
                )
            all_records.extend(recs)
        return all_records


class GBIFFetcher:
    """Live fetcher for museum fossil specimens via the GBIF Occurrence API."""

    def __init__(self, base_url: str = GBIF_BASE_URL):
        self.base_url = base_url.rstrip("/")

    def match_taxon_key(
        self, scientific_name: str, *, total_timeout: float = 15.0
    ) -> int | None:
        """Resolve a dinosaur scientific name to its GBIF backbone `usageKey`."""
        payload = fetch_json_with_deadline(
            f"{self.base_url}/species/match",
            params={"name": scientific_name},
            total_timeout=total_timeout,
        )
        usage_key = payload.get("usageKey")
        return int(usage_key) if usage_key is not None else None

    def fetch_fossil_specimens(
        self,
        *,
        taxon_name: str | None = None,
        taxon_key: int | None = None,
        institution_code: str | None = None,
        limit: int = 100,
        total_timeout: float = 30.0,
    ) -> list[dict[str, Any]]:
        """
        Fetch `FOSSIL_SPECIMEN` museum records from GBIF.

        If `taxon_name` is supplied without `taxon_key`, resolves the GBIF
        backbone `usageKey` first for accurate taxonomic filtering.
        """
        resolved_key = taxon_key
        if resolved_key is None and taxon_name:
            resolved_key = self.match_taxon_key(taxon_name, total_timeout=min(15.0, total_timeout))

        # GBIF caps single-page `limit` at 300; paginate up to requested `limit`
        target = max(1, int(limit))
        results: list[dict[str, Any]] = []
        offset = 0

        while len(results) < target:
            page_size = min(300, target - len(results))
            params: dict[str, Any] = {
                "basisOfRecord": "FOSSIL_SPECIMEN",
                "limit": str(page_size),
                "offset": str(offset),
            }
            if resolved_key is not None:
                params["taxonKey"] = str(resolved_key)
            elif taxon_name:
                params["scientificName"] = taxon_name
            if institution_code:
                params["institutionCode"] = institution_code

            payload = fetch_json_with_deadline(
                f"{self.base_url}/occurrence/search",
                params=params,
                total_timeout=total_timeout,
            )
            page = list(payload.get("results") or [])
            results.extend(page)
            if payload.get("endOfRecords") or not page:
                break
            offset += len(page)

        return results[:target]
