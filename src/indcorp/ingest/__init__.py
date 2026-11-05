"""Corpus acquisition (P1)."""

from .fetch import FetchResult, PoliteFetcher, RobotsDisallowed
from .manifest import DocumentRecord, DocType, Manifest, SourceSite

__all__ = [
    "DocumentRecord",
    "DocType",
    "FetchResult",
    "Manifest",
    "PoliteFetcher",
    "RobotsDisallowed",
    "SourceSite",
]
