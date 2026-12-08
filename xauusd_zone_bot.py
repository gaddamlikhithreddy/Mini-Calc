"""
XAUUSD supply/demand zone bot for MetaTrader 5  -  CAUTIOUS VERSION

Every new 15m bar:
  1. H1 swing structure gives the bias; H4 must not oppose it
  2. M15 swing highs/lows become supply/demand zones (strong move away, not broken, not stale)
  3. Trade WITH the bias only: pending limit order at the nearest zone ahead of price
  4. SL just beyond the zone, TP at the nearest opposite zone, skipped if RR is too low
     or the money risk is above the per-trade cap

Protection layers:
  - News: high-impact USD events block new orders, cancel pending orders and
          close open trades shortly before the release
  - Market: spread, volatility spike, rollover hours, weekend and late-Friday filters
  - Account: demo-only guard, daily loss limit, consecutive-loss stop, one trade at a time
  - Trade management: stop moves to breakeven after +1R
  - Kill switch: create a file named STOP.txt next to the script to pause new orders

Telegram alerts (set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID as environment variables):
  news heads-up, order placed (with upcoming news), position opened, SL moved to breakeven,
  position closed (SL / TP / news / manual, with profit), pending order removed, risk-limit stops.

Requirements: Windows, MetaTrader 5 terminal installed and logged in,
              pip install MetaTrader5 pandas numpy requests tzdata
USE A DEMO ACCOUNT FIRST. This approximates Smart Money Concepts (it is not the LuxAlgo
indicator) and no filter here makes a losing strategy profitable.
"""
import logging
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import MetaTrader5 as mt5
import numpy as np
import pandas as pd
import requests

try:
    from zoneinfo import ZoneInfo
    LOCAL_TZ = ZoneInfo("Europe/London")   # times in alerts are shown in UTC and this zone
except Exception:                          # on Windows: pip install tzdata
    LOCAL_TZ = timezone.utc

# ----------------------------- CONFIG ---------------------------------------
SYMBOL = "XAUUSD"            # check your broker's symbol name (XAUUSD.a, GOLD, ...)
LOT = 0.01
MAGIC = 26112501
DRY_RUN = True               # True = only log orders. Set False once you trust it on demo.
REQUIRE_DEMO = True          # refuse to send real orders on a live account
KILL_FILE = "STOP.txt"       # create this file to pause new orders

# Structure
SWING_N = 5                  # bars each side to confirm a swing
ATR_PERIOD = 14
ZONE_ATR = 0.6               # zone height = 0.6 * ATR
DISPLACEMENT_ATR = 1.5       # price must move this far away from a zone to count it
MAX_ZONE_AGE_BARS = 200      # ignore old zones (200 x 15m = about 2 days)
H4_STRICT = False            # False: H4 must not oppose H1. True: H4 must agree with H1.

# Entry / exit
SL_BUFFER_ATR = 0.25         # extra room beyond the zone for the stop
ENTRY_FRACTION = 0.25        # entry this far into the zone from its near edge
MIN_RR = 2.0
MAX_RISK_PER_TRADE = 8.0     # account currency; skip if SL distance x lot risks more
BREAKEVEN_AT_R = 1.0         # move SL to breakeven after this many R in profit
BREAKEVEN_BUFFER = 0.20      # price units beyond the entry, to cover costs
PENDING_MAX_BARS = 8         # cancel a pending order after this many M15 bars

# Market filters
MAX_SPREAD = 0.40            # price units (USD)
VOL_SPIKE_RATIO = 1.8        # skip if ATR > 1.8x its recent median
SPIKE_BAR_ATR = 2.5          # skip if the last closed bar range > 2.5 x ATR
NO_TRADE_HOURS_UTC = {21, 22}  # daily rollover, spreads widen
FRIDAY_CUTOFF_UTC = 18       # no new orders after this hour on Fridays

# Account limits
MAX_OPEN_TRADES = 1          # open positions + pending orders from this bot
MAX_DAILY_LOSS = 10.0        # account currency
MAX_CONSECUTIVE_LOSSES = 2   # stop for the day after this many losing trades in a row

# News filter
NEWS_FILTER = True
NEWS_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"  # free, unofficial feed
NEWS_CURRENCIES = {"USD"}
NEWS_IMPACTS = {"High"}      # add "Medium" for a stricter filter
NEWS_BLOCK_BEFORE_MIN = 45   # no new orders / cancel pending this long before the event
NEWS_BLOCK_AFTER_MIN = 30    # stay out this long after the event
NEWS_CLOSE_BEFORE_MIN = 10   # close open trades this long before the event
NEWS_REFRESH_MIN = 60
NEWS_FAIL_SAFE = True        # if the calendar can never be loaded, do not trade
NEWS_HEADSUP_MIN = 60        # Telegram heads-up this long before each event

# Telegram (never hard-code the token in this file; use environment variables)
# TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
# TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")   # e.g. -1001234567890 or @yourchannel
    TG_TOKEN = "8863332393:AAGLAHE6cfn3Z9FzTJG8cwFmi-H5Nu-YF3U"
    TG_CHAT = "-1005910167454"

LOOKBACK_M15, LOOKBACK_H1, LOOKBACK_H4 = 500, 300, 200
POLL_SECONDS = 5

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("zonebot")

_cancel_reason = {}   # order ticket -> why the bot cancelled it
_close_reason = {}    # position ticket -> why the bot closed it
_once = {}            # alert key -> UTC date it was last sent
_alerted_news = set()
_track = {"pos": None, "orders": None, "closing": {}}
BIAS = {1: "bullish", -1: "bearish", 0: "neutral"}


# ----------------------------- TELEGRAM -------------------------------------
def tg(text):
    """Send a Telegram message in the background. Never raises, never logs the token."""
    full = ("[DRY RUN] " if DRY_RUN else "") + text
    log.info("TG> %s", full.replace("\n", " | "))
    if not (TG_TOKEN and TG_CHAT):
        return

    def _send():
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                json={"chat_id": TG_CHAT, "text": full, "disable_web_page_preview": True},
                timeout=10,
            )
            if not r.ok:
                log.warning("Telegram error %s: %s", r.status_code, r.text[:200])
        except Exception as ex:  # exception text can contain the URL, so log only the type
            log.warning("Telegram send failed: %s", type(ex).__name__)

    threading.Thread(target=_send, daemon=True).start()


def tg_once(key, text):
    """Send at most once per UTC day for this key."""
    today = datetime.now(timezone.utc).date()
    if _once.get(key) != today:
        _once[key] = today
        tg(text)


def fmt_time(t):
    return f"{t:%a %H:%M} UTC / {t.astimezone(LOCAL_TZ):%H:%M %Z}"


def upcoming_news_lines(hours=24, limit=3):
    now = datetime.now(timezone.utc)
    out = []
    for t, title, fc, prev in _news["events"]:
        if now <= t <= now + timedelta(hours=hours):
            extra = f" (forecast {fc}, previous {prev})" if (fc or prev) else ""
            out.append(f"• {title} - {fmt_time(t)}{extra}")
    return out[:limit] or ["• none in the next 24h"]


# ----------------------------- DATA -----------------------------------------
def get_rates(tf, n):
    raw = mt5.copy_rates_from_pos(SYMBOL, tf, 0, n)
    if raw is None or len(raw) == 0:
        raise RuntimeError(f"No rates for {SYMBOL}: {mt5.last_error()}")
    df = pd.DataFrame(raw)
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    return df.iloc[:-1].reset_index(drop=True)  # drop the still-forming bar


def atr_series(df, period=ATR_PERIOD):
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [df["high"] - df["low"], (df["high"] - prev_close).abs(), (df["low"] - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    return tr.rolling(period).mean()


def atr(df, period=ATR_PERIOD):
    return float(atr_series(df, period).iloc[-1])


# ----------------------------- STRUCTURE ------------------------------------
@dataclass
class Swing:
    idx: int
    price: float
    kind: str  # "H" or "L"


def find_swings(df, n=SWING_N):
    highs, lows = df["high"].values, df["low"].values
    out = []
    for i in range(n, len(df) - n):
        if highs[i] == highs[i - n : i + n + 1].max():
            out.append(Swing(i, float(highs[i]), "H"))
        if lows[i] == lows[i - n : i + n + 1].min():
            out.append(Swing(i, float(lows[i]), "L"))
    return sorted(out, key=lambda s: s.idx)


def bias_from_swings(swings):
    """+1 = HH & HL, -1 = LH & LL, 0 = mixed."""
    h = [s for s in swings if s.kind == "H"][-2:]
    l = [s for s in swings if s.kind == "L"][-2:]
    if len(h) < 2 or len(l) < 2:
        return 0
    if h[1].price > h[0].price and l[1].price > l[0].price:
        return 1
    if h[1].price < h[0].price and l[1].price < l[0].price:
        return -1
    return 0


@dataclass
class Zone:
    kind: str      # "supply" or "demand"
    top: float
    bottom: float
    idx: int

    @property
    def height(self):
        return self.top - self.bottom


def find_zones(df, swings, atr_value):
    closes = df["close"].values
    highs, lows = df["high"].values, df["low"].values
    zones = []
    for s in swings:
        after = slice(s.idx + 1, len(df))
        if s.kind == "H":
            top, bottom = s.price, s.price - ZONE_ATR * atr_value
            moved_away = (top - lows[after].min()) >= DISPLACEMENT_ATR * atr_value
            broken = closes[after].max() > top
            if moved_away and not broken:
                zones.append(Zone("supply", top, bottom, s.idx))
        else:
            bottom, top = s.price, s.price + ZONE_ATR * atr_value
            moved_away = (highs[after].max() - bottom) >= DISPLACEMENT_ATR * atr_value
            broken = closes[after].min() < bottom
            if moved_away and not broken:
                zones.append(Zone("demand", top, bottom, s.idx))
    return zones


# ----------------------------- FILTERS --------------------------------------
def market_ok(m15, tick):
    """Time-of-week, spread and volatility checks. Returns (ok, reason)."""
    now = datetime.now(timezone.utc)
    if now.weekday() >= 5:
        return False, "weekend"
    if now.weekday() == 4 and now.hour >= FRIDAY_CUTOFF_UTC:
        return False, "late Friday"
    if now.hour in NO_TRADE_HOURS_UTC:
        return False, "rollover hours"
    spread = tick.ask - tick.bid
    if spread > MAX_SPREAD:
        return False, f"spread {spread:.2f} too wide"
    series = atr_series(m15).dropna()
    a_now, a_med = float(series.iloc[-1]), float(series.iloc[-100:].median())
    if a_now > VOL_SPIKE_RATIO * a_med:
        return False, f"volatility spike (ATR {a_now:.2f} vs median {a_med:.2f})"
    last_range = float(m15["high"].iloc[-1] - m15["low"].iloc[-1])
    if last_range > SPIKE_BAR_ATR * a_now:
        return False, f"spike candle (range {last_range:.2f})"
    return True, ""


# ----------------------------- PLAN -----------------------------------------
@dataclass
class Plan:
    side: str          # "BUY" or "SELL"
    entry: float
    sl: float
    tp: float
    rr: float
    zone: Zone
    b1: int = 0
    b4: int = 0


def build_plan(m15, h1, h4, tick):
    b1 = bias_from_swings(find_swings(h1))
    b4 = bias_from_swings(find_swings(h4))
    if b1 == 0:
        log.info("H1 bias: none -> no trade")
        return None
    if (H4_STRICT and b4 != b1) or b4 == -b1:
        log.info("H4 bias (%d) does not support H1 bias (%d) -> no trade", b4, b1)
        return None

    a = atr(m15)
    zones = find_zones(m15, find_swings(m15), a)
    fresh = [z for z in zones if z.idx >= len(m15) - MAX_ZONE_AGE_BARS]
    spread = tick.ask - tick.bid
    ask, bid = tick.ask, tick.bid

    if b1 == -1:
        ahead = [z for z in fresh if z.kind == "supply" and z.bottom > ask]
        if not ahead:
            log.info("Bearish bias but no fresh untouched supply above price")
            return None
        z = min(ahead, key=lambda x: x.bottom)
        entry = z.bottom + ENTRY_FRACTION * z.height
        sl = z.top + SL_BUFFER_ATR * a + spread
        targets = [d.top for d in zones if d.kind == "demand" and d.top < entry]
        if not targets:
            return None
        tp = max(targets)
        risk, reward, side = sl - entry, entry - tp, "SELL"
    else:
        ahead = [z for z in fresh if z.kind == "demand" and z.top < bid]
        if not ahead:
            log.info("Bullish bias but no fresh untouched demand below price")
            return None
        z = max(ahead, key=lambda x: x.top)
        entry = z.top - ENTRY_FRACTION * z.height
        sl = z.bottom - SL_BUFFER_ATR * a - spread
        targets = [s.bottom for s in zones if s.kind == "supply" and s.bottom > entry]
        if not targets:
            return None
        tp = min(targets)
        risk, reward, side = entry - sl, tp - entry, "BUY"

    if risk <= 0 or reward <= 0:
        return None
    rr = reward / risk
    if rr < MIN_RR:
        log.info("Plan %s rejected: RR %.2f < %.2f", side, rr, MIN_RR)
        return None
    return Plan(side, entry, sl, tp, rr, z, b1, b4)


# ----------------------------- NEWS -----------------------------------------
_news = {"fetched": 0.0, "attempt": 0.0, "events": []}


def refresh_news():
    now = time.time()
    if now - _news["fetched"] < NEWS_REFRESH_MIN * 60:
        return True
    if now - _news["attempt"] < 300:          # after a failure retry at most every 5 min
        return bool(_news["events"])
    _news["attempt"] = now
    try:
        r = requests.get(NEWS_URL, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        events = []
        for e in r.json():
            if e.get("country") in NEWS_CURRENCIES and e.get("impact") in NEWS_IMPACTS:
                t = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
                events.append((t, e.get("title", "?"), e.get("forecast") or "", e.get("previous") or ""))
        _news.update(fetched=now, events=sorted(events))
        log.info("News calendar refreshed: %d relevant events this week", len(events))
        return True
    except Exception as ex:
        log.warning("News fetch failed: %s", ex)
        return bool(_news["events"])


def news_near(before_min, after_min):
    """First relevant event within [-after_min, +before_min] minutes of now, else None."""
    now = datetime.now(timezone.utc)
    for t, title, *_ in _news["events"]:
        mins = (t - now).total_seconds() / 60
        if -after_min <= mins <= before_min:
            return f"{title} at {t:%H:%M} UTC ({mins:+.0f} min)"
    return None


def news_blocked():
    if not NEWS_FILTER:
        return False, ""
    if not refresh_news() and NEWS_FAIL_SAFE:
        return True, "news calendar unavailable (fail-safe)"
    hit = news_near(NEWS_BLOCK_BEFORE_MIN, NEWS_BLOCK_AFTER_MIN)
    return (True, hit) if hit else (False, "")


# ----------------------------- BROKER ---------------------------------------
def my_orders():
    return [o for o in (mt5.orders_get(symbol=SYMBOL) or []) if o.magic == MAGIC]


def my_positions():
    return [p for p in (mt5.positions_get(symbol=SYMBOL) or []) if p.magic == MAGIC]


def daily_stats():
    """(net pnl today, consecutive losing trades at the end of today's closed trades)."""
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    deals = [d for d in (mt5.history_deals_get(start, now) or []) if d.magic == MAGIC]
    pnl = sum(d.profit + d.commission + d.swap for d in deals)
    closed = sorted(
        (d for d in deals if d.entry == mt5.DEAL_ENTRY_OUT), key=lambda d: d.time
    )
    streak = 0
    for d in reversed(closed):
        if d.profit + d.commission + d.swap < 0:
            streak += 1
        else:
            break
    return pnl, streak


def cancel_pending(order, reason="cancelled"):
    _cancel_reason[order.ticket] = reason
    if DRY_RUN:
        log.info("[DRY] cancel order %s", order.ticket)
        return
    res = mt5.order_send({"action": mt5.TRADE_ACTION_REMOVE, "order": order.ticket})
    log.info("Cancel %s -> %s", order.ticket, res.retcode if res else mt5.last_error())


def close_position(p, why):
    tick = mt5.symbol_info_tick(SYMBOL)
    if p.type == mt5.POSITION_TYPE_BUY:
        otype, price = mt5.ORDER_TYPE_SELL, tick.bid
    else:
        otype, price = mt5.ORDER_TYPE_BUY, tick.ask
    log.warning("Closing position %s (%s)", p.ticket, why)
    _close_reason[p.ticket] = why
    if DRY_RUN:
        return
    res = mt5.order_send({
        "action": mt5.TRADE_ACTION_DEAL, "symbol": SYMBOL, "volume": p.volume,
        "type": otype, "position": p.ticket, "price": price, "deviation": 20,
        "magic": MAGIC, "comment": "zonebot close", "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    })
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("Close failed: %s", res if res else mt5.last_error())


def manage_positions():
    """Runs every few seconds: close before news, move SL to breakeven."""
    positions = my_positions()
    if not positions:
        return
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    min_dist = info.trade_stops_level * info.point

    if NEWS_FILTER and refresh_news():
        hit = news_near(NEWS_CLOSE_BEFORE_MIN, 0)
        if hit:
            for p in positions:
                close_position(p, f"news: {hit}")
            return

    for p in positions:
        if p.sl == 0:
            continue
        risk = abs(p.price_open - p.sl)
        if p.type == mt5.POSITION_TYPE_BUY:
            already = p.sl >= p.price_open
            reached = (tick.bid - p.price_open) >= BREAKEVEN_AT_R * risk
            new_sl = round(p.price_open + BREAKEVEN_BUFFER, info.digits)
            valid = tick.bid - new_sl >= min_dist
        else:
            already = p.sl <= p.price_open
            reached = (p.price_open - tick.ask) >= BREAKEVEN_AT_R * risk
            new_sl = round(p.price_open - BREAKEVEN_BUFFER, info.digits)
            valid = new_sl - tick.ask >= min_dist
        if already or not reached or not valid:
            continue
        log.info("Breakeven: position %s SL -> %.*f", p.ticket, info.digits, new_sl)
        tg(f"🛡 BREAKEVEN: {SYMBOL} position {p.ticket} stop moved to {new_sl:.{info.digits}f}")
        if DRY_RUN:
            continue
        res = mt5.order_send({
            "action": mt5.TRADE_ACTION_SLTP, "symbol": SYMBOL, "position": p.ticket,
            "sl": new_sl, "tp": p.tp, "magic": MAGIC,
        })
        if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
            log.error("Breakeven modify failed: %s", res if res else mt5.last_error())


def place(plan, info, tick):
    digits = info.digits
    min_dist = info.trade_stops_level * info.point
    entry, sl, tp = (round(x, digits) for x in (plan.entry, plan.sl, plan.tp))

    if plan.side == "SELL":
        otype, ok = mt5.ORDER_TYPE_SELL_LIMIT, entry - tick.bid >= min_dist
    else:
        otype, ok = mt5.ORDER_TYPE_BUY_LIMIT, tick.ask - entry >= min_dist
    if not ok or abs(entry - sl) < min_dist or abs(entry - tp) < min_dist:
        log.info("Skipped: entry/SL/TP closer than broker minimum (%.3f)", min_dist)
        return

    money_risk = abs(entry - sl) * info.trade_contract_size * LOT
    if money_risk > MAX_RISK_PER_TRADE:
        log.info("Skipped: risk %.2f above cap %.2f", money_risk, MAX_RISK_PER_TRADE)
        return

    log.info(
        "%s LIMIT %.2f lots @ %.*f SL %.*f TP %.*f | RR %.2f | risk ~ %.2f %s",
        plan.side, LOT, digits, entry, digits, sl, digits, tp, plan.rr,
        money_risk, mt5.account_info().currency,
    )
    req = {
        "action": mt5.TRADE_ACTION_PENDING, "symbol": SYMBOL, "volume": LOT,
        "type": otype, "price": entry, "sl": sl, "tp": tp, "deviation": 20,
        "magic": MAGIC, "comment": "zonebot", "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_RETURN,
    }
    msg = (
        f"📌 ORDER PLACED: {plan.side} LIMIT {SYMBOL} {LOT} lots\n"
        f"Entry {entry:.{digits}f} | SL {sl:.{digits}f} | TP {tp:.{digits}f}\n"
        f"RR {plan.rr:.2f} | risk ~ {money_risk:.2f} {mt5.account_info().currency}\n"
        f"Bias: H1 {BIAS[plan.b1]}, H4 {BIAS[plan.b4]}\n"
        f"Zone: {plan.zone.kind} {plan.zone.bottom:.{digits}f}-{plan.zone.top:.{digits}f}\n"
        f"Upcoming high-impact news:\n" + "\n".join(upcoming_news_lines())
    )
    if DRY_RUN:
        log.info("[DRY] would send: %s", req)
        tg(msg)
        return
    res = mt5.order_send(req)
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("order_send failed: %s", res if res else mt5.last_error())
        tg(f"⚠️ ORDER FAILED: {plan.side} LIMIT @ {entry:.{digits}f} (see bot log)")
    else:
        log.info("Order placed, ticket %s", res.order)
        tg(msg + f"\nTicket {res.order}")


# ----------------------------- ALERT TRACKING -------------------------------
REASONS = {
    "SL": "stop-loss hit", "TP": "take-profit hit", "SO": "margin stop-out",
    "EXPERT": "closed by bot", "CLIENT": "closed manually",
    "MOBILE": "closed manually (mobile)", "WEB": "closed manually (web)",
}


def deal_reason(deal):
    for key, text in REASONS.items():
        if deal.reason == getattr(mt5, f"DEAL_REASON_{key}", object()):
            return text
    return "closed"


def news_headsup():
    """One Telegram heads-up per high-impact event, NEWS_HEADSUP_MIN before it."""
    if not NEWS_FILTER:
        return
    now = datetime.now(timezone.utc)
    for t, title, fc, prev in _news["events"]:
        mins = (t - now).total_seconds() / 60
        if 0 < mins <= NEWS_HEADSUP_MIN and (t, title) not in _alerted_news:
            _alerted_news.add((t, title))
            extra = f"\nForecast: {fc or '-'} | Previous: {prev or '-'}"
            tg(
                f"⚠️ HIGH-IMPACT NEWS in {mins:.0f} min: {title} (USD)\n{fmt_time(t)}{extra}\n"
                f"Bot stops new orders {NEWS_BLOCK_BEFORE_MIN} min before, cancels pending orders "
                f"and closes open trades {NEWS_CLOSE_BEFORE_MIN} min before. "
                f"Trading resumes {NEWS_BLOCK_AFTER_MIN} min after."
            )


def track_changes():
    """Compare positions/orders with the previous poll and alert on opens, closes and removals."""
    pos = {p.ticket: p for p in my_positions()}
    orders = {o.ticket: o for o in my_orders()}
    if _track["pos"] is None:                      # first poll: just remember the state
        _track["pos"], _track["orders"] = pos, orders
        return
    old_pos, old_orders = _track["pos"], _track["orders"]
    digits = mt5.symbol_info(SYMBOL).digits

    new_positions = [p for t, p in pos.items() if t not in old_pos]
    for p in new_positions:
        side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
        tg(f"✅ POSITION OPENED: {side} {SYMBOL} {p.volume} lots @ {p.price_open:.{digits}f}\n"
           f"SL {p.sl:.{digits}f} | TP {p.tp:.{digits}f} | ticket {p.ticket}")

    for t, o in old_orders.items():
        if t in orders or t in pos:
            continue
        if any(abs(p.price_open - o.price_open) < 0.5 for p in new_positions):
            continue                                # it filled, the position alert covers it
        tg(f"🚫 PENDING ORDER REMOVED: {SYMBOL} @ {o.price_open:.{digits}f} "
           f"({_cancel_reason.pop(t, 'cancelled or expired')})")

    for t, p in old_pos.items():
        if t not in pos:
            _track["closing"][t] = [p, 0]

    for t in list(_track["closing"]):
        p, tries = _track["closing"][t]
        deals = mt5.history_deals_get(position=t) or []
        out = [d for d in deals if d.entry == mt5.DEAL_ENTRY_OUT]
        if out or tries >= 6:                       # history can lag a few polls
            side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
            if out:
                net = sum(d.profit + d.commission + d.swap for d in deals)
                why = _close_reason.pop(t, None) or deal_reason(out[-1])
                tg(f"{'💰' if net >= 0 else '🔻'} POSITION CLOSED: {side} {SYMBOL} @ {out[-1].price:.{digits}f}\n"
                   f"Reason: {why} | Result: {net:+.2f} {mt5.account_info().currency}")
            else:
                tg(f"POSITION CLOSED: {side} {SYMBOL} ticket {t} (details not available yet)")
            del _track["closing"][t]
        else:
            _track["closing"][t][1] += 1
    _track["pos"], _track["orders"] = pos, orders


# ----------------------------- MAIN LOOP ------------------------------------
def guard_pending():
    """Runs every poll: cancel pending orders if news or the kill switch says stand aside."""
    reason = None
    blocked, why = news_blocked()
    if blocked:
        reason = f"NEWS BLOCK: {why}"
        if "unavailable" in why:
            tg_once("newsfail", "⚠️ News calendar unavailable. Trading paused (fail-safe).")
    elif Path(KILL_FILE).exists():
        reason = f"kill switch ({KILL_FILE})"
    if reason:
        orders = my_orders()
        if orders:
            log.warning("%s -> cancelling %d pending order(s)", reason, len(orders))
            for o in orders:
                cancel_pending(o, reason)
        return reason
    return None


def on_new_bar():
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    if info is None or tick is None:
        log.error("No symbol info/tick")
        return

    now = time.time()
    for o in my_orders():
        if now - o.time_setup > PENDING_MAX_BARS * 900:
            cancel_pending(o, f"expired after {PENDING_MAX_BARS} bars")

    pnl, streak = daily_stats()
    if pnl <= -MAX_DAILY_LOSS:
        log.warning("Daily loss limit hit (%.2f), no new orders today", pnl)
        tg_once("dailyloss", f"⛔ Daily loss limit hit ({pnl:.2f}). No new orders today.")
        return
    if streak >= MAX_CONSECUTIVE_LOSSES:
        log.warning("%d losses in a row today, no new orders today", streak)
        tg_once("streak", f"⛔ {streak} losing trades in a row. No new orders today.")
        return
    if len(my_orders()) + len(my_positions()) >= MAX_OPEN_TRADES:
        log.info("Max open trades/orders reached")
        return

    m15 = get_rates(mt5.TIMEFRAME_M15, LOOKBACK_M15)
    ok, why = market_ok(m15, tick)
    if not ok:
        log.info("Market filter: %s", why)
        return

    h1 = get_rates(mt5.TIMEFRAME_H1, LOOKBACK_H1)
    h4 = get_rates(mt5.TIMEFRAME_H4, LOOKBACK_H4)
    plan = build_plan(m15, h1, h4, tick)
    if plan:
        place(plan, info, tick)


def main():
    if not mt5.initialize():
        raise SystemExit(f"MT5 init failed: {mt5.last_error()}")
    if not mt5.symbol_select(SYMBOL, True):
        raise SystemExit(f"Cannot select {SYMBOL}")
    acct = mt5.account_info()
    is_demo = acct.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO
    log.info("Connected: account %s, %s, demo=%s, DRY_RUN=%s", acct.login, acct.server, is_demo, DRY_RUN)
    if not DRY_RUN and REQUIRE_DEMO and not is_demo:
        raise SystemExit("Live account detected and REQUIRE_DEMO is True. Refusing to trade.")

    tg(f"🤖 Bot started: {SYMBOL}, {LOT} lots, demo={is_demo}. Alerts are on.")
    last_bar = None
    try:
        while True:
            try:
                manage_positions()
                blocked = guard_pending()
                news_headsup()
                track_changes()
                bars = mt5.copy_rates_from_pos(SYMBOL, mt5.TIMEFRAME_M15, 0, 1)
                if bars is not None and len(bars) and bars[0]["time"] != last_bar:
                    last_bar = bars[0]["time"]
                    if blocked:
                        log.info("Standing aside: %s", blocked)
                    else:
                        on_new_bar()
            except Exception:
                log.exception("Loop error")
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        log.info("Stopped")
        tg("🛑 Bot stopped.")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
