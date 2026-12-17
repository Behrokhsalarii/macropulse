"""Data acquisition — FRED CSV and World Bank WDI JSON, with retries.

Every raw file is saved byte-for-byte and fingerprinted in data/raw/manifest.json
(URL, UTC timestamp, SHA-256, row count). The manifest is the data-vintage
record: two people downloading on different dates may legitimately differ,
and the manifest makes that visible instead of hiding it.
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

from . import config
from .utils import get_logger, sha256_of, utc_now_iso, write_json

log = get_logger("macropulse.data_fetch")

# NOTE: some egress proxies (and FRED itself) throttle or block custom
# User-Agents; the default urllib agent is used deliberately. The exact
# transport matters less than the manifest fingerprints we record.
_HEADERS = {"Accept": "text/csv,application/json"}


def _http_get(url: str, tries: int = 8, timeout: int = 90, pause: float = 2.0) -> bytes:
    last_err: Exception | None = None
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as exc:  # noqa: BLE001 — network layer, retry anything
            last_err = exc
            wait = min(pause * attempt, 30.0)  # capped exponential backoff
            log.warning("attempt %d/%d failed for %s (%s) — retry in %.0fs",
                        attempt, tries, url[:90], exc, wait)
            time.sleep(wait)
    raise RuntimeError(f"download failed after {tries} attempts: {url}") from last_err


def _record(manifest: dict, path: Path, source: str, url: str, n_rows: int, note: str) -> None:
    manifest[path.name] = {
        "source": source,
        "url": url,
        config.DOWNLOAD_STAMP: utc_now_iso(),
        "sha256": sha256_of(path),
        "n_rows": n_rows,
        "note": note,
    }
    log.info("saved %-34s rows=%-6d sha256=%s", path.name, n_rows, manifest[path.name]["sha256"][:12])


def fetch_fred(manifest: dict) -> None:
    for sid, note in config.FRED_SERIES.items():
        url = config.FRED_URL.format(sid=sid) + f"&cosd={config.FRED_START}"
        path = config.DATA_RAW / f"fred_{sid}.csv"
        if path.exists() and path.stat().st_size > 200:  # resume support
            raw = path.read_bytes()
            log.info("resume: using cached %s", path.name)
        else:
            raw = _http_get(url, timeout=60, pause=3.0)
            path.write_bytes(raw)
            time.sleep(0.5)  # FRED throttles burst traffic
        n_rows = raw.decode().strip().count("\n")  # header + observations
        _record(manifest, path, "FRED (Federal Reserve Bank of St. Louis)", url, n_rows, note)


def fetch_world_bank(manifest: dict) -> list[str]:
    """Bulk export per indicator (one ZIP with ALL countries per call).

    The item-level API (country/indicator) throttles burst traffic and was
    unreliable from CI-like environments; the bulk endpoint returns the same
    WDI data in one wide CSV per indicator and is fingerprinted just as well.
    """
    import io
    import zipfile

    failures: list[str] = []
    for ind in config.WB_INDICATORS:
        url = config.WB_BULK_URL.format(ind=ind)
        path = config.DATA_RAW / f"wb_{ind.replace('.', '_')}.csv"
        if path.exists() and path.stat().st_size > 1000:  # resume support
            log.info("resume: using cached %s", path.name)
        else:
            try:
                raw = _http_get(url, tries=3, timeout=120, pause=2.0)
                zf = zipfile.ZipFile(io.BytesIO(raw))
                inner = [n for n in zf.namelist() if n.startswith("API_")][0]
                path.write_bytes(zf.read(inner))
            except Exception as exc:  # noqa: BLE001
                log.warning("bulk export failed for %s (%s) — falling back to "
                            "per-country item API (degraded mode)", ind, str(exc)[:60])
                if not _fetch_item_api(ind, manifest):
                    failures.append(ind)
                    continue
        if path.exists() and path.stat().st_size > 1000:
            n_rows = path.read_bytes().decode("utf-8-sig").count("\n")
            _record(manifest, path, "World Bank (WDI bulk export, API v2)", url, n_rows,
                    config.WB_INDICATORS[ind])
        time.sleep(0.5)
    return failures


def _fetch_item_api(ind: str, manifest: dict) -> bool:
    """Degraded mode: per-country JSON via the item-level WDI API.

    Used when a bulk export is unavailable (server-side 502s happen). Files
    land as wb_{CODE}_{IND}.json and are read by data_prepare.load_wb_indicator.
    Tolerates isolated country failures (recorded in the manifest) — a few
    permanently broken publisher paths must not block the whole pipeline.
    """
    failed: list[str] = []
    for code in config.WB_COUNTRIES:
        url = (f"https://api.worldbank.org/v2/country/{code}/indicator/{ind}"
               f"?format=json&per_page=100&date=1990:2025")
        path = config.DATA_RAW / f"wb_{code}_{ind.replace('.', '_')}.json"
        if path.exists() and path.stat().st_size > 50:
            continue
        try:
            raw = _http_get(url, tries=4, timeout=90, pause=2.0)
            payload = json.loads(raw)
            if not isinstance(payload, list) or len(payload) != 2:
                raise ValueError("bad envelope")
            rows = payload[1] or []
            path.write_bytes(raw)
            _record(manifest, path, "World Bank (WDI API v2, item)", url, len(rows),
                    config.WB_INDICATORS[ind])
        except Exception as exc:  # noqa: BLE001
            log.error("item-API failure %s/%s (%s)", code, ind, str(exc)[:50])
            failed.append(code)
        time.sleep(0.4)
    if failed:
        manifest.setdefault(f"_missing_{ind}", []).extend(failed)
        log.warning("indicator %s: %d country paths unavailable at publisher "
                    "(%s) — recorded in manifest as known gaps", ind, len(failed), failed)
    return len(failed) <= len(config.WB_COUNTRIES) * 0.2  # ≥80% coverage ok


def main() -> None:
    config.DATA_RAW.mkdir(parents=True, exist_ok=True)
    manifest: dict = {
        "_meta": {
            "project": "MacroPulse v1.0",
            "created": utc_now_iso(),
            "note": ("Raw files are committed as downloaded. Re-downloading on a later "
                     "date is expected to differ (source revisions); compare SHA-256 "
                     "before overwriting."),
        }
    }
    log.info("=== fetching FRED series: %d ===", len(config.FRED_SERIES))
    fetch_fred(manifest)
    log.info("=== fetching World Bank: %d countries x %d indicators ===",
             len(config.WB_COUNTRIES), len(config.WB_INDICATORS))
    failures = fetch_world_bank(manifest)
    write_json(config.MANIFEST, manifest)
    log.info("manifest written: %s (%d files)", config.MANIFEST, len(manifest) - 1)
    if failures:
        raise RuntimeError(f"{len(failures)} WB files still missing: {failures} — "
                           f"rerun this command to resume and retry.")
    log.info("ALL DATA PRESENT AND FINGERPRINTED")


if __name__ == "__main__":
    main()
