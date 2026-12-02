"""Tunable settings. Edit weights here; scores are recomputed on the next run."""
TAX = 0.0125            # Bazaar sell tax: 1.25% base. Lower it if you have the Bazaar Flipper / community upgrades.
TICK = 0.1              # minimum price step when outbidding / undercutting
MAX_ORDER_SIZE = 71_680 # Bazaar per-order item cap
ORDER_SHARE = 0.10      # your order size = this share of one hour's expected trade flow
MIN_WEEKLY_VOLUME = 100 # items below this (min of instant buys/sells per week) are not ranked
HISTORY_TOP_N = 150     # snapshots are kept only for the current top N items (keeps repo small)
HISTORY_POINTS = 144    # ~24h at a 10 minute interval
MIN_HISTORY_FOR_STABILITY = 6

# Weights are relative; they are normalised to sum to 1.
WEIGHTS = {
    "profit_pct": 0.20,
    "profit_abs": 0.15,
    "volume":     0.20,
    "liquidity":  0.15,
    "competition":0.10,   # less queue ahead of you is better
    "stability":  0.10,   # needs history; neutral (0.5) until enough snapshots exist
    "capital":    0.10,   # lower required investment is better
}
