"""Polite HTTP client for corpus acquisition.

Governed by AGENTS.md rule 5 (first-hand sources only) and the sourcing note in
`docs/roadmap.md` §8. This class is deliberately conservative: it is much harder to
un-scrape an angry stock exchange than it is to wait two seconds.

Design notes
------------
* Per-host rate limiting, not global — SEBI and BSE are different guests to be.
* robots.txt is fetched once per host and cached in memory. A disallowed path is a
  hard error, not a warning.
* Responses are cached on disk keyed by URL, so re-running a pipeline step is free and
  the corpus snapshot is stable even if a page later changes.
* SHA-256 is computed on the raw body and is the canonical identity of a document.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.robotparser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx

USER_AGENT = (
    "munim-research-bot/0.1 (open research corpus of Indian corporate filings; "
    "contact via the repository's takedown policy)"
)

DEFAULT_DELAY_S = 2.0
DEFAULT_TIMEOUT_S = 60.0
MAX_RETRIES = 3


class RobotsDisallowed(RuntimeError):
    """Raised when robots.txt forbids a path. Never caught silently."""


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    body: bytes
    sha256: str
    content_type: str
    from_cache: bool

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300

    @property
    def size_kb(self) -> float:
        return round(len(self.body) / 1024, 1)


class PoliteFetcher:
    def __init__(
        self,
        cache_dir: Path | str = "data/cache",
        delay_s: float = DEFAULT_DELAY_S,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        respect_robots: bool = True,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.delay_s = delay_s
        self.timeout_s = timeout_s
        self.respect_robots = respect_robots
        self._last_hit: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=timeout_s,
            follow_redirects=True,
        )

    # -- robots ------------------------------------------------------------

    def _robots_for(self, url: str) -> urllib.robotparser.RobotFileParser:
        host = urlparse(url).netloc
        if host not in self._robots:
            parser = urllib.robotparser.RobotFileParser()
            robots_url = f"{urlparse(url).scheme}://{host}/robots.txt"
            try:
                resp = self._client.get(robots_url)
                parser.parse(resp.text.splitlines() if resp.status_code == 200 else [])
            except httpx.HTTPError:
                # Unreachable robots.txt is treated as "no rules" — but we still
                # rate-limit below, so we cannot be mistaken for a scraper.
                parser.parse([])
            self._robots[host] = parser
        return self._robots[host]

    def allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        return self._robots_for(url).can_fetch(USER_AGENT, url)

    # -- rate limiting -----------------------------------------------------

    def _throttle(self, url: str) -> None:
        host = urlparse(url).netloc
        last = self._last_hit.get(host)
        if last is not None:
            wait = self.delay_s - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
        self._last_hit[host] = time.monotonic()

    # -- cache -------------------------------------------------------------

    def _cache_paths(self, url: str) -> tuple[Path, Path]:
        key = hashlib.sha256(url.encode()).hexdigest()[:32]
        return self.cache_dir / f"{key}.body", self.cache_dir / f"{key}.json"

    def _read_cache(self, url: str) -> FetchResult | None:
        body_path, meta_path = self._cache_paths(url)
        if not (body_path.exists() and meta_path.exists()):
            return None
        meta = json.loads(meta_path.read_text())
        body = body_path.read_bytes()
        return FetchResult(
            url=url,
            status=meta["status"],
            body=body,
            sha256=hashlib.sha256(body).hexdigest(),
            content_type=meta.get("content_type", ""),
            from_cache=True,
        )

    def _write_cache(self, result: FetchResult) -> None:
        body_path, meta_path = self._cache_paths(result.url)
        body_path.write_bytes(result.body)
        meta_path.write_text(
            json.dumps({"status": result.status, "content_type": result.content_type})
        )

    # -- public ------------------------------------------------------------

    def fetch(self, url: str, force: bool = False) -> FetchResult:
        if not force:
            cached = self._read_cache(url)
            if cached is not None:
                return cached

        if not self.allowed(url):
            raise RobotsDisallowed(f"robots.txt forbids fetching {url}")

        last_error: Exception | None = None
        for attempt in range(MAX_RETRIES):
            self._throttle(url)
            try:
                resp = self._client.get(url)
            except httpx.HTTPError as exc:  # network-level; worth retrying
                last_error = exc
                time.sleep(self.delay_s * (2**attempt))
                continue

            if resp.status_code >= 500:  # transient server error; retry
                last_error = httpx.HTTPStatusError(
                    f"{resp.status_code}", request=resp.request, response=resp
                )
                time.sleep(self.delay_s * (2**attempt))
                continue

            result = FetchResult(
                url=url,
                status=resp.status_code,
                body=resp.content,
                sha256=hashlib.sha256(resp.content).hexdigest(),
                content_type=resp.headers.get("content-type", ""),
                from_cache=False,
            )
            # Cache 4xx too: a 404 is a fact worth remembering, not worth re-asking.
            self._write_cache(result)
            return result

        raise RuntimeError(f"fetch failed after {MAX_RETRIES} attempts: {url}") from last_error

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> PoliteFetcher:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
