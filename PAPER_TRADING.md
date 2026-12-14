# Paper-trading prototype

This prototype demonstrates quote-gap math and a simulated cash ledger. It is
not connected to a decentralized exchange, does not fetch live quotes, and
cannot sign or broadcast transactions. The example prices are fixtures, not
market data or a recommendation to trade.

Run the test suite with:

```bash
python3 -m unittest discover -s tests -v
```

The scanner accepts timestamped quotes for the same pair on the same chain. It
rejects stale/future quotes and only reports gaps that remain positive after
the configured per-side fees, slippage allowance, and gas estimates. The
`PaperTrader` changes only an in-memory USD balance.

## What remains before an iOS or live-trading release

- An iOS app and Apple-platform build/test environment (Xcode/macOS is not
  available in this workspace).
- A specified chain, DEXes, token pairs, RPC/quote data source, and measurable
  latency target.
- Real quote depth and executable-price validation; displayed spot prices
  alone do not prove an arbitrage opportunity.
- Testnet and adversarial testing for stale quotes, failed legs, reverts, gas
  spikes, slippage, MEV, RPC failure, and duplicate submissions.
- A separately reviewed custody/signing design and explicit risk limits before
  any real-money execution is considered.

There is deliberately no mainnet transaction code or private-key handling in
this prototype.
