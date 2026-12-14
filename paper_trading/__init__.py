"""Paper-only DEX quote gap scanner."""

from .engine import (
    Opportunity,
    PaperTrade,
    PaperTrader,
    Quote,
    scan_opportunities,
)

__all__ = [
    "Opportunity",
    "PaperTrade",
    "PaperTrader",
    "Quote",
    "scan_opportunities",
]
