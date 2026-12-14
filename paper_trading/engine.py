"""Deterministic quote-gap scanning and paper-only trade simulation."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Iterable

BPS = Decimal("10000")


@dataclass(frozen=True)
class Quote:
    chain: str
    pair: str
    venue: str
    bid_price: Decimal
    ask_price: Decimal
    fee_bps: int
    gas_cost_usd: Decimal
    observed_at: datetime

    def __post_init__(self) -> None:
        if not self.chain or not self.pair or not self.venue:
            raise ValueError("chain, pair, and venue are required")
        if self.bid_price <= 0 or self.ask_price <= 0:
            raise ValueError("bid and ask prices must be positive")
        if not 0 <= self.fee_bps < 10_000:
            raise ValueError("fee_bps must be between 0 and 9999")
        if self.gas_cost_usd < 0:
            raise ValueError("gas_cost_usd cannot be negative")
        if self.observed_at.tzinfo is None:
            raise ValueError("observed_at must be timezone-aware")


@dataclass(frozen=True)
class Opportunity:
    buy: Quote
    sell: Quote
    quantity: Decimal
    buy_cost_usd: Decimal
    sell_proceeds_usd: Decimal
    net_profit_usd: Decimal
    expires_at: datetime


@dataclass(frozen=True)
class PaperTrade:
    buy_venue: str
    sell_venue: str
    pair: str
    quantity: Decimal
    buy_cost_usd: Decimal
    sell_proceeds_usd: Decimal
    profit_usd: Decimal
    simulated_at: datetime


def scan_opportunities(
    quotes: Iterable[Quote],
    quantity: Decimal,
    *,
    now: datetime | None = None,
    max_quote_age_seconds: int = 3,
    slippage_bps: int = 20,
) -> list[Opportunity]:
    """Return fresh, positive-net quote gaps after fees, slippage, and gas."""
    if quantity <= 0:
        raise ValueError("quantity must be positive")
    if max_quote_age_seconds <= 0:
        raise ValueError("max_quote_age_seconds must be positive")
    if not 0 <= slippage_bps < 10_000:
        raise ValueError("slippage_bps must be between 0 and 9999")

    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    current_time = current_time.astimezone(timezone.utc)
    max_age = timedelta(seconds=max_quote_age_seconds)
    fresh_quotes = [
        quote
        for quote in quotes
        if timedelta(0) <= current_time - quote.observed_at.astimezone(timezone.utc) <= max_age
    ]

    opportunities: list[Opportunity] = []
    slippage = Decimal(slippage_bps) / BPS
    for buy in fresh_quotes:
        for sell in fresh_quotes:
            if (
                buy is sell
                or buy.venue == sell.venue
                or buy.chain != sell.chain
                or buy.pair != sell.pair
            ):
                continue

            buy_cost = (
                quantity
                * buy.ask_price
                * (Decimal(1) + Decimal(buy.fee_bps) / BPS + slippage)
                + buy.gas_cost_usd
            )
            sell_proceeds = (
                quantity
                * sell.bid_price
                * (Decimal(1) - Decimal(sell.fee_bps) / BPS - slippage)
                - sell.gas_cost_usd
            )
            net_profit = sell_proceeds - buy_cost
            if net_profit <= 0:
                continue

            opportunities.append(
                Opportunity(
                    buy=buy,
                    sell=sell,
                    quantity=quantity,
                    buy_cost_usd=buy_cost,
                    sell_proceeds_usd=sell_proceeds,
                    net_profit_usd=net_profit,
                    expires_at=min(buy.observed_at, sell.observed_at) + max_age,
                )
            )

    return sorted(
        opportunities,
        key=lambda opportunity: opportunity.net_profit_usd,
        reverse=True,
    )


class PaperTrader:
    """A local ledger simulator. It never signs or broadcasts transactions."""

    def __init__(self, starting_cash_usd: Decimal) -> None:
        if starting_cash_usd < 0:
            raise ValueError("starting cash cannot be negative")
        self.cash_usd = starting_cash_usd
        self.trades: list[PaperTrade] = []

    def simulate(self, opportunity: Opportunity, *, now: datetime | None = None) -> PaperTrade:
        simulated_at = now or datetime.now(timezone.utc)
        if simulated_at.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        simulated_at = simulated_at.astimezone(timezone.utc)
        if simulated_at > opportunity.expires_at:
            raise ValueError("opportunity has expired")
        if opportunity.net_profit_usd <= 0:
            raise ValueError("only positive-net opportunities can be simulated")
        if opportunity.buy_cost_usd > self.cash_usd:
            raise ValueError("insufficient paper cash")

        trade = PaperTrade(
            buy_venue=opportunity.buy.venue,
            sell_venue=opportunity.sell.venue,
            pair=opportunity.buy.pair,
            quantity=opportunity.quantity,
            buy_cost_usd=opportunity.buy_cost_usd,
            sell_proceeds_usd=opportunity.sell_proceeds_usd,
            profit_usd=opportunity.net_profit_usd,
            simulated_at=simulated_at,
        )
        self.cash_usd += opportunity.net_profit_usd
        self.trades.append(trade)
        return trade
