"""Tunable settings. Edit weights here; scores are recomputed on the next run."""
TAX = 0.0125            # Bazaar sell tax: 1.25% base. Lower it if you have the Bazaar Flipper / community upgrades.
TICK = 0.1              # minimum price step when outbidding / undercutting
MAX_ORDER_SIZE = 71_680 # Bazaar per-order item cap
ORDER_SHARE = 0.10      # your order size = this share of one hour's expected trade flow
MIN_WEEKLY_VOLUME = 100 # items below this (min of instant buys/sells per week) are not ranked
HISTORY_TOP_N = 300     # snapshots are kept for the N most-traded items (keeps repo small)
HISTORY_POINTS = 96     # max points kept per item
HISTORY_INTERVAL_S = 1080  # store a point at most every 18 min (about 20 min with a 10 min cron)
MIN_HISTORY_HOURS = 6   # need at least this much history before an item can count as "proven"

# Guards against thin / manipulated books (e.g. a 1.2 bid next to a 36k ask)
MAX_SPREAD_RATIO = 3.0      # skip only absurd books (ask > 3x bid), e.g. a 1.2 bid next to a 36k ask
CONSERVATIVE_PRICING = False  # True = price flips at 24h median bid/ask once history exists (lower, safer profits)

# 24h risk rules
VOLATILITY_CAP = 0.15       # mid-price range of 15% over 24h = maximum instability
DOWNSIDE_CAP_PCT = 10.0     # selling at the 24h lowest ask would lose this % = worst downside score
MIN_PROFITABLE_SHARE = 0.8  # flip must be profitable in >=80% of the last 24h snapshots
TREND_CAP_PCT = 20.0        # a 20% fall in mid price over 24h = worst trend score
MAX_TREND_DROP_PCT = 10.0   # "safe" needs the mid price not down more than this % over 24h
MAX_DOWNSIDE_PCT = 5.0      # "safe" needs worst-case loss no worse than this %

# Weights are relative; they are normalised to sum to 1.
WEIGHTS = {              # original balance: profit and volume matter most
    "profit_pct": 0.20,
    "profit_abs": 0.15,
    "volume":     0.20,
    "liquidity":  0.15,
    "competition":0.10,
    "stability":  0.10,
    "capital":    0.10,
    "downside":   0.00,   # set above 0 to penalise items that fell/crashed over 24h
}

# Risk tiers. Any "high" trigger marks the item high-risk; thresholds follow common community rules of thumb
# (spreads over ~15% and 20%+ daily swings usually mean manipulation or an event, not a real margin).
MANIPULATION_SPREAD_PCT = 60.0  # raw bid/ask spread above this looks manipulated
HIGH_VOLATILITY_PCT = 20.0      # 24h mid-price range above this
MAX_DEVIATION_PCT = 15.0        # current mid price this far from its own 24h median
LOW_VOLATILITY_PCT = 8.0        # at or below this (with no other trigger) = low risk
PROFIT_PCT_CAP = 100.0          # profit % above this earns no extra score (huge margins are suspicious)
RISK_MULTIPLIER = {"low": 1.0, "medium": 1.0, "unproven": 1.0, "high": 0.6}  # applied to the final score
