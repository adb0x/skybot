"""Pure calculation logic: raw Bazaar payload in, ranked flips out. No I/O."""
import statistics
import config as C

def pretty(pid):
    return pid.replace(":", " ").replace("_", " ").title()

def percentile(values, higher_is_better=True):
    """Rank-based 0..1 normalisation; robust against extreme outliers."""
    n = len(values)
    if n < 2:
        return [0.5] * n
    order = sorted(range(n), key=lambda i: values[i])
    out = [0.0] * n
    pos = 0
    while pos < n:  # tied values share their average rank
        end = pos
        while end + 1 < n and values[order[end + 1]] == values[order[pos]]:
            end += 1
        for k in range(pos, end + 1):
            out[order[k]] = (pos + end) / 2 / (n - 1)
        pos = end + 1
    return out if higher_is_better else [1 - v for v in out]

def history_stats(hist, now_ts, buy):
    """24h risk stats from stored snapshots [ts, bid, ask]. None if there is not enough history."""
    pts = [p for p in hist if p[0] >= now_ts - 86400 and p[1] > 0 and p[2] > 0]
    if len(pts) < 4 or (pts[-1][0] - pts[0][0]) / 3600 < C.MIN_HISTORY_HOURS:
        return None
    mids = [(b + a) / 2 for _, b, a in pts]
    return dict(
        hours=(pts[-1][0] - pts[0][0]) / 3600,
        volatility=(max(mids) - min(mids)) / statistics.mean(mids),
        change=(mids[-1] - mids[0]) / mids[0] * 100,
        dev=(mids[-1] - statistics.median(mids)) / statistics.median(mids) * 100,
        med_bid=statistics.median(b for _, b, _ in pts),
        med_ask=statistics.median(a for _, _, a in pts),
        share=sum(1 for _, b, a in pts if a * (1 - C.TAX) > b) / len(pts),
        min_ask=min(a for _, _, a in pts),
        worst=(min(a for _, _, a in pts) * (1 - C.TAX) - buy) / buy * 100,
    )

def assess_risk(spread_pct, h):
    """Returns (level, reasons). Spread checks work immediately; the rest need 24h history."""
    why = []
    if spread_pct > C.MANIPULATION_SPREAD_PCT:
        why.append(f"{spread_pct:.0f}% spread looks manipulated")
    if h:
        if h["volatility"] * 100 > C.HIGH_VOLATILITY_PCT:
            why.append(f"{h['volatility']*100:.0f}% price swings in 24h")
        if h["change"] < -C.MAX_TREND_DROP_PCT:
            why.append(f"price down {-h['change']:.0f}% in 24h")
        if h["worst"] < -C.MAX_DOWNSIDE_PCT:
            why.append(f"would lose {-h['worst']:.0f}% selling at the 24h low")
        if h["share"] < C.MIN_PROFITABLE_SHARE:
            why.append(f"only profitable {h['share']*100:.0f}% of the time")
        if abs(h["dev"]) > C.MAX_DEVIATION_PCT:
            why.append(f"price {h['dev']:+.0f}% from its 24h median")
    if why:
        return "high", why
    if h is None:
        return "unproven", ["under %dh of history" % C.MIN_HISTORY_HOURS]
    if h["volatility"] * 100 <= C.LOW_VOLATILITY_PCT and abs(h["dev"]) <= 5:
        return "low", []
    return "medium", []

def stability_score(h):
    return 0.5 if h is None else 0.5 * h["share"] + 0.5 * (1 - min(h["volatility"] / C.VOLATILITY_CAP, 1))

def downside_score(h):
    if h is None:
        return 0.5
    worst = 1.0 if h["worst"] >= 0 else max(0.0, 1 + h["worst"] / C.DOWNSIDE_CAP_PCT)
    trend = max(0.0, 1 + min(h["change"], 0) / C.TREND_CAP_PCT)  # a falling price means inventory loses value
    return 0.5 * worst + 0.5 * trend

def track_candidates(products, n):
    """The n most-traded products (profitable or not) whose price history we store."""
    out = []
    for pid, p in products.items():
        bids, asks, qs = p.get("sell_summary") or [], p.get("buy_summary") or [], p.get("quick_status") or {}
        vol = min(qs.get("buyMovingWeek", 0), qs.get("sellMovingWeek", 0))
        if bids and asks and vol >= C.MIN_WEEKLY_VOLUME:
            out.append((vol, pid, bids[0]["pricePerUnit"], asks[0]["pricePerUnit"]))
    out.sort(reverse=True)
    return [(pid, b, a) for _, pid, b, a in out[:n]]

def analyze(products, names, history, now_ts):
    rows = []
    for pid, p in products.items():
        # The API names summaries from the maker's side: sell_summary = open BUY orders (bids),
        # buy_summary = open SELL offers (asks). Index 0 is the best price on each side.
        bids, asks = p.get("sell_summary") or [], p.get("buy_summary") or []
        qs = p.get("quick_status") or {}
        if not bids or not asks:
            continue
        bid, ask = bids[0]["pricePerUnit"], asks[0]["pricePerUnit"]
        if ask <= bid:
            continue
        if ask / bid > C.MAX_SPREAD_RATIO:
            continue  # e.g. a 1.2 bid next to a 36k ask: the book is too thin to trust
        buy, sell = bid + C.TICK, ask - C.TICK
        if sell <= buy:
            buy, sell = bid, ask
        hs = history_stats(history.get(pid, []) + [[now_ts, bid, ask]], now_ts, buy)
        if hs:  # price conservatively: typical 24h prices, not a momentary gap in the book
            buy, sell = max(buy, hs["med_bid"]), min(sell, hs["med_ask"] - C.TICK)
            hs["worst"] = (hs["min_ask"] * (1 - C.TAX) - buy) / buy * 100
        profit = sell * (1 - C.TAX) - buy
        if profit <= 0:
            continue
        buy_wk, sell_wk = qs.get("buyMovingWeek", 0), qs.get("sellMovingWeek", 0)
        volume = min(buy_wk, sell_wk)
        if volume < C.MIN_WEEKLY_VOLUME:
            continue
        flow_h = volume / 168
        size = int(max(1, min(C.MAX_ORDER_SIZE, flow_h * C.ORDER_SHARE)))
        queue = (sum(l["amount"] for l in bids[:3]) + sum(l["amount"] for l in asks[:3])) / 2
        risk, why = assess_risk((ask - bid) / bid * 100, hs)
        rows.append(dict(
            id=pid, name=names.get(pid) or pretty(pid),
            buy_price=round(buy, 2), sell_price=round(sell, 2),
            bid=bid, ask=ask, tax_paid=round(sell * C.TAX, 2),
            profit=round(profit, 2), profit_pct=round(profit / buy * 100, 2),
            volume=int(volume), buy_moving_week=int(buy_wk), sell_moving_week=int(sell_wk),
            flow_per_hour=round(flow_h, 1), order_size=size,
            investment=round(size * buy), est_profit_per_cycle=round(size * profit),
            queue_hours=round(queue / max(flow_h, 1), 2),
            buy_orders=sum(l["orders"] for l in bids[:3]), sell_orders=sum(l["orders"] for l in asks[:3]),
            has_history=hs is not None, hist_hours=round(hs["hours"], 1) if hs else 0,
            change_24h=round(hs["change"], 1) if hs else None,
            volatility_24h=round(hs["volatility"] * 100, 1) if hs else None,
            profitable_share=round(hs["share"] * 100) if hs else None,
            worst_case_pct=round(hs["worst"], 1) if hs else None,
            spread_pct=round((ask - bid) / bid * 100, 1), risk=risk, risk_reasons=why,
            _hs=hs,
        ))
    comps = {
        "profit_pct": percentile([min(r["profit_pct"], C.PROFIT_PCT_CAP) for r in rows]),
        "profit_abs": percentile([r["profit"] for r in rows]),
        "volume": percentile([r["volume"] for r in rows]),
        "liquidity": percentile([r["flow_per_hour"] * r["sell_price"] for r in rows]),
        "competition": percentile([r["queue_hours"] for r in rows], False),
        "stability": [stability_score(r["_hs"]) for r in rows],
        "downside": [downside_score(r["_hs"]) for r in rows],
        "capital": percentile([r["investment"] for r in rows], False),
    }
    total_w = sum(C.WEIGHTS.values())
    for i, r in enumerate(rows):
        base = 100 * sum(C.WEIGHTS[k] * comps[k][i] for k in C.WEIGHTS) / total_w
        r["score"] = round(base * C.RISK_MULTIPLIER[r["risk"]], 1)
    rows.sort(key=lambda r: r["score"], reverse=True)
    for n, r in enumerate(rows, 1):
        r["rank"] = n
        del r["_hs"]
    return rows

def summarize(total, rows):
    rows = [r for r in rows if r["risk"] != "high"]  # headline stats exclude high-risk items
    return dict(
        total_products=total, ranked_products=len(rows),
        best=({k: rows[0][k] for k in ("id", "name", "profit_pct", "profit", "score")} if rows else None),
        avg_profit_pct=round(statistics.mean(r["profit_pct"] for r in rows), 2) if rows else 0,
    )
