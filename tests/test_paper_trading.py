import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from paper_trading import PaperTrader, Quote, scan_opportunities

NOW = datetime(2026, 12, 14, tzinfo=timezone.utc)


def quote(venue: str, *, bid: str, ask: str, chain: str = "base") -> Quote:
    return Quote(
        chain=chain,
        pair="WETH/USDC",
        venue=venue,
        bid_price=Decimal(bid),
        ask_price=Decimal(ask),
        fee_bps=30,
        gas_cost_usd=Decimal("0.10"),
        observed_at=NOW,
    )


class ScanOpportunitiesTests(unittest.TestCase):
    def test_scans_positive_gap_after_costs_and_sorts_best_first(self) -> None:
        quotes = [
            quote("dex-a", bid="1990", ask="2000"),
            quote("dex-b", bid="2040", ask="2050"),
            quote("dex-c", bid="2020", ask="2030"),
        ]

        opportunities = scan_opportunities(
            quotes, Decimal("1"), now=NOW, slippage_bps=5
        )

        self.assertEqual(
            (opportunities[0].buy.venue, opportunities[0].sell.venue),
            ("dex-a", "dex-b"),
        )
        self.assertGreater(opportunities[0].net_profit_usd, opportunities[1].net_profit_usd)
        self.assertEqual(len(opportunities), 2)

    def test_ignores_stale_and_future_quotes(self) -> None:
        stale = quote("dex-a", bid="1990", ask="2000")
        future = quote("dex-b", bid="2040", ask="2050")
        stale = Quote(**{**stale.__dict__, "observed_at": NOW - timedelta(seconds=4)})
        future = Quote(**{**future.__dict__, "observed_at": NOW + timedelta(seconds=1)})

        self.assertEqual(
            scan_opportunities([stale, future], Decimal("1"), now=NOW), []
        )

    def test_does_not_compare_different_chains_or_pairs(self) -> None:
        base = quote("dex-a", bid="1990", ask="2000")
        other_chain = quote("dex-b", bid="2040", ask="2050", chain="ethereum")

        self.assertEqual(
            scan_opportunities([base, other_chain], Decimal("1"), now=NOW), []
        )

    def test_rejects_non_positive_quantity(self) -> None:
        with self.assertRaises(ValueError):
            scan_opportunities([], Decimal("0"), now=NOW)

    def test_ignores_gap_erased_by_fees_gas_and_slippage(self) -> None:
        quotes = [
            quote("dex-a", bid="1990", ask="2000"),
            quote("dex-b", bid="2000.01", ask="2010"),
        ]

        self.assertEqual(
            scan_opportunities(quotes, Decimal("1"), now=NOW), []
        )


class PaperTraderTests(unittest.TestCase):
    def test_simulates_positive_trade_and_updates_ledger(self) -> None:
        opportunities = scan_opportunities(
            [
                quote("dex-a", bid="1990", ask="2000"),
                quote("dex-b", bid="2040", ask="2050"),
            ],
            Decimal("1"),
            now=NOW,
            slippage_bps=5,
        )
        trader = PaperTrader(Decimal("10000"))

        trade = trader.simulate(opportunities[0], now=NOW)

        self.assertEqual(trade.profit_usd, opportunities[0].net_profit_usd)
        self.assertEqual(trader.cash_usd, Decimal("10000") + trade.profit_usd)
        self.assertEqual(len(trader.trades), 1)

    def test_rejects_insufficient_cash_and_expired_quote(self) -> None:
        opportunity = scan_opportunities(
            [
                quote("dex-a", bid="1990", ask="2000"),
                quote("dex-b", bid="2040", ask="2050"),
            ],
            Decimal("1"),
            now=NOW,
            slippage_bps=5,
        )[0]
        with self.assertRaisesRegex(ValueError, "insufficient"):
            PaperTrader(Decimal("1")).simulate(opportunity, now=NOW)
        with self.assertRaisesRegex(ValueError, "expired"):
            PaperTrader(Decimal("10000")).simulate(
                opportunity, now=opportunity.expires_at + timedelta(seconds=1)
            )

    def test_rejects_naive_simulation_time(self) -> None:
        opportunity = scan_opportunities(
            [
                quote("dex-a", bid="1990", ask="2000"),
                quote("dex-b", bid="2040", ask="2050"),
            ],
            Decimal("1"),
            now=NOW,
        )[0]
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            PaperTrader(Decimal("10000")).simulate(
                opportunity, now=datetime(2026, 12, 14)
            )


if __name__ == "__main__":
    unittest.main()
