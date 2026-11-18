"""Live fashion trend retrieval, summarization, and caching."""

from __future__ import annotations

import json
import logging
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeoutError
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import httpx

from app.ai.fashion_knowledge.schemas import FashionTrendReport

logger = logging.getLogger(__name__)

TREND_SOURCES_PATH = Path(__file__).resolve().parent / "data" / "trend_sources.json"

_COLOR_KEYWORDS: tuple[str, ...] = (
    "burgundy",
    "chocolate",
    "brown",
    "grey",
    "gray",
    "yellow",
    "coral",
    "cobalt",
    "white",
    "navy",
    "blush",
    "sage",
    "aubergine",
    "camel",
    "cream",
    "black",
    "red",
    "blue",
    "green",
    "pink",
    "orange",
    "purple",
    "taupe",
    "olive",
)

_SILHOUETTE_KEYWORDS: tuple[str, ...] = (
    "coat",
    "tailoring",
    "trouser",
    "skirt",
    "dress",
    "blazer",
    "maxi",
    "wide leg",
    "column",
    "oversized",
    "minimal",
    "sheer",
    "knit",
)

_ITEM_KEYWORDS: tuple[str, ...] = (
    "tote",
    "boot",
    "sandal",
    "knit",
    "trench",
    "blazer",
    "bag",
    "loafer",
    "sneaker",
    "jewelry",
    "scarf",
)


@dataclass(frozen=True)
class TrendSourceConfig:
    """Configuration for one authoritative trend feed."""

    id: str
    name: str
    authority: str
    feed_url: str
    tags: tuple[str, ...] = ()


class TrendRetrievalService:
    """Fetch, summarize, and cache real-time fashion trend intelligence."""

    def __init__(
        self,
        *,
        sources_path: Path | None = None,
        cache_ttl_seconds: int | None = None,
        http_timeout: float = 3.0,
        fetch_deadline_seconds: float = 4.0,
    ) -> None:
        self._sources_path = sources_path or TREND_SOURCES_PATH
        self._cache_ttl_seconds = cache_ttl_seconds
        self._http_timeout = http_timeout
        self._fetch_deadline_seconds = fetch_deadline_seconds
        self._cache: list[FashionTrendReport] = []
        self._cache_expires_at: float = 0.0
        self._config_loaded = False
        self._sources: list[TrendSourceConfig] = []
        self._fallback_reports: list[FashionTrendReport] = []

    def _ensure_config(self) -> None:
        if self._config_loaded:
            return
        with self._sources_path.open(encoding="utf-8") as handle:
            payload = json.load(handle)
        if self._cache_ttl_seconds is None:
            self._cache_ttl_seconds = int(payload.get("cache_ttl_seconds", 21600))
        self._sources = [
            TrendSourceConfig(
                id=entry["id"],
                name=entry["name"],
                authority=entry["authority"],
                feed_url=entry["feed_url"],
                tags=tuple(entry.get("tags", [])),
            )
            for entry in payload.get("sources", [])
        ]
        self._fallback_reports = [
            FashionTrendReport.model_validate(entry)
            for entry in payload.get("fallback_reports", [])
        ]
        self._config_loaded = True

    def get_current_trends(
        self,
        *,
        season: str | None = None,
        force_refresh: bool = False,
    ) -> list[FashionTrendReport]:
        """Return cached or freshly fetched trend reports."""
        self._ensure_config()
        now = time.monotonic()
        if not force_refresh and self._cache and now < self._cache_expires_at:
            return self._filter_by_season(self._cache, season)

        try:
            fetched = self._fetch_live_reports()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Live trend fetch failed; using cache or static fallback. error=%s", exc)
            fetched = []
        reports = fetched if fetched else list(self._fallback_reports)
        if not reports and self._cache:
            return self._filter_by_season(self._cache, season)
        if reports:
            self._cache = reports
            self._cache_expires_at = now + float(self._cache_ttl_seconds or 21600)
        return self._filter_by_season(reports, season)

    def summarize_for_prompt(
        self,
        reports: list[FashionTrendReport],
        *,
        max_reports: int = 2,
    ) -> str:
        """Format trend intelligence for system prompt injection."""
        if not reports:
            return ""
        lines = ["Current trend intelligence (seasonal; cite when relevant):"]
        for report in reports[:max_reports]:
            lines.append(f"- Season: {report.season} | Mood: {report.mood}")
            if report.color_trends:
                lines.append(f"  Colors: {', '.join(report.color_trends[:5])}")
            if report.key_silhouettes:
                lines.append(f"  Silhouettes: {', '.join(report.key_silhouettes[:4])}")
            if report.must_have_items:
                lines.append(f"  Key items: {', '.join(report.must_have_items[:4])}")
            if report.summary:
                lines.append(f"  Summary: {report.summary}")
            if report.source:
                lines.append(f"  Source: {report.source}")
        return "\n".join(lines)

    def _filter_by_season(
        self,
        reports: list[FashionTrendReport],
        season: str | None,
    ) -> list[FashionTrendReport]:
        if not season:
            return list(reports)
        season_norm = season.strip().lower()
        matched = [
            report
            for report in reports
            if season_norm in report.season.lower()
            or season_norm in report.summary.lower()
        ]
        return matched if matched else list(reports)

    def _fetch_live_reports(self) -> list[FashionTrendReport]:
        reports: list[FashionTrendReport] = []
        if not self._sources:
            return reports
        executor = ThreadPoolExecutor(max_workers=min(3, len(self._sources)))
        try:
            futures = {
                executor.submit(self._fetch_source_report, source): source
                for source in self._sources
            }
            try:
                for future in as_completed(futures, timeout=self._fetch_deadline_seconds):
                    try:
                        report = future.result(timeout=0)
                    except Exception as exc:  # noqa: BLE001
                        logger.debug("Trend source parse failed: %s", exc)
                        continue
                    if report is not None:
                        reports.append(report)
            except (TimeoutError, FuturesTimeoutError):
                logger.warning(
                    "Trend fetch deadline exceeded after %.1fs; using %d live report(s) or fallback",
                    self._fetch_deadline_seconds,
                    len(reports),
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Trend fetch aborted; using partial or fallback data. error=%s", exc)
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        return reports

    def _fetch_source_report(self, source: TrendSourceConfig) -> FashionTrendReport | None:
        try:
            response = httpx.get(source.feed_url, timeout=self._http_timeout, follow_redirects=True)
            response.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            logger.debug("Trend source request failed source=%s error=%s", source.id, exc)
            return None
        return self._parse_rss_feed(source, response.text)

    def _parse_rss_feed(self, source: TrendSourceConfig, xml_text: str) -> FashionTrendReport | None:
        root = ET.fromstring(xml_text)
        items = root.findall(".//item") or root.findall(".//{*}item")
        if not items:
            return None

        titles: list[str] = []
        descriptions: list[str] = []
        for item in items[:12]:
            title = self._xml_text(item, "title")
            description = self._xml_text(item, "description")
            if title:
                titles.append(title)
            if description:
                descriptions.append(self._strip_html(description))

        combined = " ".join(titles + descriptions).lower()
        if not combined.strip():
            return None

        season = self._infer_season(combined)
        return FashionTrendReport(
            season=season,
            color_trends=self._extract_keywords(combined, _COLOR_KEYWORDS),
            key_silhouettes=self._extract_keywords(combined, _SILHOUETTE_KEYWORDS),
            must_have_items=self._extract_keywords(combined, _ITEM_KEYWORDS),
            mood=self._infer_mood(combined),
            source=f"{source.name} ({source.authority})",
            summary=self._build_summary(titles, descriptions),
            fetched_at=datetime.now(timezone.utc).isoformat(),
        )

    @staticmethod
    def _xml_text(parent: ET.Element, tag: str) -> str:
        node = parent.find(tag)
        if node is None:
            node = parent.find(f"{{*}}{tag}")
        if node is None or node.text is None:
            return ""
        return node.text.strip()

    @staticmethod
    def _strip_html(value: str) -> str:
        return re.sub(r"<[^>]+>", " ", value)

    @staticmethod
    def _extract_keywords(blob: str, keywords: tuple[str, ...]) -> list[str]:
        found: list[str] = []
        for keyword in keywords:
            if keyword in blob and keyword not in found:
                found.append(keyword)
        return found[:6]

    @staticmethod
    def _infer_season(blob: str) -> str:
        if any(token in blob for token in ("fall", "autumn", "fw", "winter")):
            return "FW current season"
        if any(token in blob for token in ("spring", "summer", "ss", "resort")):
            return "SS current season"
        return "Current season"

    @staticmethod
    def _infer_mood(blob: str) -> str:
        mood_map = {
            "minimal": "understated clarity",
            "romantic": "soft femininity",
            "bold": "high-impact expression",
            "tailoring": "structured polish",
            "street": "urban energy",
            "luxury": "refined investment",
        }
        for keyword, mood in mood_map.items():
            if keyword in blob:
                return mood
        return "contemporary direction"

    @staticmethod
    def _build_summary(titles: list[str], descriptions: list[str]) -> str:
        headline = titles[0] if titles else ""
        detail = descriptions[0] if descriptions else ""
        combined = f"{headline}. {detail}".strip()
        combined = re.sub(r"\s+", " ", combined)
        if len(combined) <= 280:
            return combined
        return combined[:277].rstrip() + "..."


@lru_cache(maxsize=1)
def get_trend_retrieval_service() -> TrendRetrievalService:
    """Return the cached trend retrieval service."""
    return TrendRetrievalService()
