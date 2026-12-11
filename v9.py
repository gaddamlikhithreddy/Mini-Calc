"""
XAUUSD smart-money style bot for MetaTrader 5  -  BALANCED, MULTI-TIMEFRAME VERSION (v4)

What changed in v5.3
  * Telegram credentials are plain values in the file (no environment variables).
  * Startup Telegram check: the log says exactly whether the token / chat id / channel permission is wrong.
  * Messages go out one at a time in order; long reports are split in parts instead of cut off.
  * If the full hourly report fails, a short report with the error is sent, so an hour is never silent.

What changed in v5.2
  * Scalper skips a trade when a support (sell) / resistance (buy) sits between entry and the take profit.

What changed in v5.1
  * No new trades within +/-15 minutes of a major market open (Sydney, Tokyo, Hong Kong, London, Frankfurt,
    COMEX gold, New York). Applies to every strategy; open trades are not touched. Summer/winter time is automatic.
  * LiqSweep also trades sweeps of recent H1/M15 swing highs and lows (the "Strong Low / Weak High" levels).
  * Scalper no longer sells within 1.5 ATR above support or buys within 1.5 ATR below resistance.

What changed in v5.9
  * 15-minute radar (Telegram, at :15 / :30 / :45): trading allowed or blocked and for how long, the nearest support and
    resistance, what every strategy is waiting for sorted into BUY side / SELL side, open trades and today's result.
    RADAR_ENABLED = False switches it off.

What changed in v5.8
  * LuxAlgo mode for levels: more history (M15 800 / H1 500 / H4 400 / D1 400 bars) and longer zone ages; H4 and D1 zones
    now count as support / resistance for the level filters, and ZoneSweep also trades H1 and H4 zone sweeps.
  * Trailing extremes ("Weak Low" / "Strong High"): the fresh low/high of the current leg is a sweep level for LiqSweep
    even before it becomes a confirmed swing. (Sweeps only: it is a target, not a barrier, so sells are not blocked by it.)

What changed in v5.7
  * Scalper: M1 trigger in addition to M5 (SC_M1_TRIGGER). Trend votes still come from M15/H1/EMA/VWAP/volume; the breakout
    can now be an M1 close beyond the last 5 M1 bars (volume x1.5) OR the old M5 breakout. Whichever fires first trades.
    Each scalp is tagged sc_m1 / sc_m5 and the hourly report shows the last-7-days result per trigger.

What changed in v5.6
  * BBRev: new independent strategy. M15 Bollinger band touch, then an M15 close back inside and an M5 candle turning
    away; target = middle band. No trade while the bands are widening on M5/M15/H1, while price keeps closing outside
    the band, or while H1 is in a one-way move.
  * Scalper: no BUY at/above the M15/H1 upper band, no SELL at/below the lower band (SC_BB_FILTER).

What changed in v5.5
  * FVG: new independent strategy (fair value gap retrace with the H1 trend; Fibonacci 50-79% depth check, level
    filter and room-to-run check inside it). Own magic, switch (FVG_ENABLED), loss cap, stats line.
  * Duplicate guard: a strategy will not open a trade on the same side within DUP_ATR (0.5 ATR) of a trade or pending
    order another strategy already holds. Opposite sides are always allowed. The basket's own legs are not affected.
  * Trend rider: pullback-only entries, level filter, room to run, extension filter. Zone strategy: level filter.

What changed in v5 (three NEW independent strategies, each with its own magic number and on/off switch)
  * ZoneSweep : sweep-and-reject at M15 supply/demand zones (price spikes through the zone, then an M5 candle
                closes back; confirmed by a long wick or a volume surge). Stop beyond the sweep extreme.
  * LiqSweep  : the same trigger at liquidity levels: equal highs/lows, previous-day high/low, Asia range.
  * Retest    : break-and-retest. A swing level that price broke with displacement flips; trade the retest.
  * Each: 0.01 lot, SL beyond the sweep/retest, TP 2R, breakeven at +1R, own daily loss cap, cooldown, news
    close-out. The hourly report shows today AND last-7-days results per strategy.

What changed in v4.1
  * Strategies are fully independent (STRATEGIES_INDEPENDENT = True): no strategy checks what another holds.
    Only the shared safety nets remain (news filter, spread/volatility filters, combined daily loss cap).
  * Trend rider: H1 look-back 12 bars with ER 0.30, M15 filter is "price beyond EMA20 and EMA50" instead of
    M15 structure, new pullback entries (dip to the M15 EMA / demand zone + M5 turn), TP 2R instead of 3R.

What changed in v4
  * Basket strategy switched OFF (MARTINGALE_ENABLED = False) - it faded the top of small ranges while gold
    was grinding up, and risks 50 to make 5 (needs a >90% win rate).
  * New MOMENTUM SCALPER (strategy 4): 5 trend votes (M15 structure, H1 structure, EMA, session VWAP and
    tick-volume pressure) + a volume-backed M5 breakout bar -> 0.01 lot, TP +5 / SL -5 (account currency).
  * Trend rider no longer needs H4 to agree (TR_USE_H4 = False); zone taps count within 0.5 ATR of the zone.

What changed in v3 (compared with the "cautious" version)
  * Looser filters so it places more orders (spread, risk cap, RR, volatility, H4 may disagree with H1,
    more zones qualify, more trades per day). All hard loss limits are kept and scaled up a little.
  * Martingale basket is now an equal-lot basket: 3 legs of 0.01, 10 points apart, closes at a net loss of
    50 (account currency) or a net profit of 5.
  * Hourly Telegram report rebuilt: market, "can I trade right now / why not", structure, USD news,
    gold headlines, what each strategy is waiting for, positions, today's result.
  * Gold headline monitor (Google News RSS) feeds the hourly report.
  * Risk caps are now measured in ACCOUNT currency (GBP etc.) using the broker's own contract value.
  * Telegram token and chat id are pasted straight into TG_TOKEN / TG_CHAT near the top of this file.

Top-down logic
  1. Structure (BOS / CHoCH) on D1, H4, H1, M15 from confirmed swings (close-based breaks).
     H1 trend = bias. H4 may oppose it only when ALLOW_AGAINST_H4 = True.
  2. Supply / demand zones on M15 (entries) and H1 / H4 / D1 (context).
       HTF_MODE "off"        : only M15 zones are used
       HTF_MODE "targets"    : H1/H4/D1 zones also act as targets and obstacles
       HTF_MODE "confluence" : additionally, the M15 entry zone must overlap an HTF zone
  3. Entry
       ENTRY_MODE "confirm"  : watch the M15 zone. After price taps it, wait for a closed M5 candle
                               that breaks structure in the trade direction (BOS/CHoCH), then enter
                               at market. Stop beyond the tap extreme.
       ENTRY_MODE "limit"    : limit order inside the zone.
  4. TP = nearest opposite zone. Skipped if RR, risk cap or broker limits fail.

Second strategy (BASKET, own magic number, hedging accounts only):
  only when M15, H1 and H4 are all NEUTRAL and the last 8 closed M15 bars span 0-30 points, fade the edge
  of that range with 0.01 lots, add another 0.01 every 10 points against the basket (3 legs max), close
  everything at a net loss of 50 or a net profit of 5. Needs a quiet news calendar for the next hours.

Third strategy (TREND RIDER, own magic number, hedging accounts only):
  when H1 and H4 both show a one-way move AND the H1/H4/M15 structure agrees, enter on every new M15
  BOS/CHoCH in the trend direction. Initial SL = 2 x M15 ATR, TP = 3R, breakeven at +1R, then trailing.

Coordination: the strategies never hold opposite directions at the same time. One combined daily loss limit.

Requirements: Windows, MetaTrader 5 terminal installed and logged in,
              pip install MetaTrader5 pandas requests tzdata
USE A DEMO ACCOUNT FIRST. This approximates Smart Money Concepts (it is not the LuxAlgo indicator) and no
filter here makes a losing strategy profitable.
"""
import logging
import queue
import re
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import MetaTrader5 as mt5
import pandas as pd
import requests

try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None
try:
    LOCAL_TZ = ZoneInfo("Europe/London")   # times in alerts are shown in UTC and this zone
except Exception:                          # on Windows: pip install tzdata
    LOCAL_TZ = timezone.utc

# ----------------------------- CONFIG ---------------------------------------
SYMBOL = "XAUUSD"            # check your broker's symbol name (XAUUSD.a, GOLD, ...)
LOT = 0.01
MAGIC = 26112501
DRY_RUN = False              # False = send real orders (demo account). True = only log and alert.
REQUIRE_DEMO = True          # refuse to send real orders on a live account
KILL_FILE = "STOP.txt"       # create this file to pause new orders
STRATEGIES_INDEPENDENT = True   # True: no strategy looks at what the others hold (opposite trades may coexist)

TF = {"M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15, "H1": mt5.TIMEFRAME_H1,
      "H4": mt5.TIMEFRAME_H4, "D1": mt5.TIMEFRAME_D1}
LOOKBACK = {"M1": 200, "M5": 300, "M15": 800, "H1": 500, "H4": 400, "D1": 400}   # v5.8: more history, so zones further back are known
SWING_N_BY_TF = {"M5": 3, "M15": 5, "H1": 5, "H4": 3, "D1": 3}   # bars each side of a swing
ZONE_MAX_AGE_BARS = {"M15": 400, "H1": 300, "H4": 250, "D1": 250}   # v5.8: was 200/150/100/60
ATR_PERIOD = 14
ZONE_ATR = 0.6               # zone height = 0.6 * ATR of that timeframe
DISPLACEMENT_ATR = 1.0       # price must move this far away from a zone to count it (was 1.5)
H4_STRICT = False            # True: H4 must agree with H1
ALLOW_AGAINST_H4 = True      # True: trade the H1 bias even when H4 points the other way (more orders, more risk)

# Entry
ENTRY_MODE = "confirm"       # "confirm" (wait for M5 break of structure in the zone) or "limit"
WATCH_LOOKBACK_BARS = 48     # M5 bars (4 hours) in which a zone tap still counts (was 36)
ZONE_TAP_ATR = 0.5            # a zone counts as tapped when price gets within this many ATR of it
CHASE_ATR = 1.5              # do not enter if price already ran this many ATR away from the zone (was 1.0)
HTF_MODE = "off"             # "off", "targets" or "confluence" (was "targets")
HTF_CONFLUENCE_TFS = {"H1", "H4", "D1"}

# Entry / exit
SL_BUFFER_ATR = 0.25         # extra room beyond the tap extreme / zone for the stop
TP_BUFFER_ATR = 0.10         # take profit this far BEFORE the target zone edge, so it fills
ENTRY_FRACTION = 0.25        # (limit mode) entry this far into the zone from its near edge
MIN_RR = 1.5                 # (was 2.0)
MAX_RISK_PER_TRADE = 30.0    # ACCOUNT currency; skip if the stop would risk more (was 15)
BREAKEVEN_AT_R = 1.0         # move SL to breakeven after this many R in profit
BREAKEVEN_BUFFER = 0.20      # price units beyond the entry, to cover costs
PENDING_MAX_BARS = 8         # (limit mode) cancel a pending order after this many M15 bars

# Market filters
MAX_SPREAD = 0.60            # price units (USD) (was 0.40)
VOL_SPIKE_RATIO = 2.5        # skip if ATR > 2.5x its recent median (was 1.8)
SPIKE_BAR_ATR = 3.5          # skip if the last closed bar range > 3.5 x ATR (was 2.5)
NO_TRADE_HOURS_UTC = {21, 22}  # daily rollover, spreads widen
# No NEW trades within +/- this many minutes of a major market open (open trades are left alone). 0 = off.
MARKET_OPEN_BLACKOUT_MIN = 15
# (name, time zone, local opening time, winter UTC time). The local time is converted with the time-zone database,
# so summer/winter time is handled automatically. The last field is only a fallback if the database is missing
# (Windows: pip install tzdata). Add Singapore ("Asia/Singapore", "09:00") or India ("Asia/Kolkata", "09:15") if wanted.
MARKET_OPENS = [
    ("Sydney", "Australia/Sydney", "10:00", "23:00"),
    ("Tokyo", "Asia/Tokyo", "09:00", "00:00"),
    ("Hong Kong / Shanghai", "Asia/Hong_Kong", "09:30", "01:30"),
    ("London", "Europe/London", "08:00", "08:00"),
    ("Frankfurt", "Europe/Berlin", "09:00", "08:00"),
    ("COMEX gold", "America/New_York", "08:20", "13:20"),
    ("New York", "America/New_York", "09:30", "14:30"),
]
FRIDAY_CUTOFF_UTC = 18       # no new orders after this hour on Fridays

# Account limits (account currency)
MAX_OPEN_TRADES = 2          # open positions + pending orders from the zone strategy (was 1)
MAX_TRADES_PER_DAY = 6       # zone-strategy trades per UK day (was 4)
MAX_DAILY_LOSS = 60.0        # zone strategy (was 30; must be above MAX_RISK_PER_TRADE)
MAX_CONSECUTIVE_LOSSES = 3   # stop for the day after this many losing trades in a row (was 2)

COMBINED_DAILY_LOSS = 100.0  # all strategies together (shared safety net), realized + floating (was 60)

# Basket (strategy 2)
MARTINGALE_ENABLED = False   # TEMPORARILY OFF (v4). Set True to bring the basket back
MG_MAGIC = 26112502
MG_RANGE_BARS = 8            # last N closed M15 bars
MG_RANGE_MIN = 0.0           # price units (USD): high-low of those bars must be in this band
MG_RANGE_MAX = 30.0          # (was 20)
MG_EDGE = 5.0                # start only this close to the top (sell) or bottom (buy) of the range
MG_LOTS = (0.01, 0.01, 0.01)  # three equal legs
MG_GAP = 10.0                # price units between legs
MG_MAX_LOSS = 50.0           # account currency: hard cap for the whole basket (all legs open)
MG_BASKET_TP = 5.0           # account currency: close the basket at this net profit
MG_NEWS_CLEAR_HOURS = 3      # no high-impact USD event in the next N hours to start a basket (was 4)
MG_BLOCK_WHILE_ZONE_TRADE = not STRATEGIES_INDEPENDENT
MG_NEUTRAL_BARS = {"M15": 32, "H1": 24, "H4": 18}   # lookback per timeframe
MG_NEUTRAL_ER = 0.35         # efficiency ratio (net move / path) must be below this (was 0.30)
MG_NEUTRAL_MAX_MOVE_ATR = 4.0   # and the net move must be under this many ATRs (was 3.0)
MG_NEUTRAL_FOR_ADDS = True   # also require H1 and H4 to be neutral before adding leg 2 or 3

# Trend rider (strategy 3)
TREND_ENABLED = True
TR_MAGIC = 26112503
TR_LOT = 0.01
TR_MAX_POSITIONS = 3
TR_SL_ATR = 2.0
TR_TP_R = 2.0                # 0 = no TP, rely on the trailing stop
TR_BE_R = 1.0
TR_BE_BUFFER = 0.20
TR_TRAIL_ATR = 1.5
TR_TRAIL_STEP = 0.50
TR_ALERT_STEP = 3.0
TR_MAX_RISK_PER_TRADE = 30.0  # account currency, risk of the initial stop (was 15)
TR_MAX_LOSS = 60.0           # account currency: strategy loss cap per day (was 50)
TR_TREND_BARS = {"H1": 12, "H4": 18}   # H1 look-back was 24
TR_MIN_ER = 0.30             # efficiency ratio at or above this counts as trending (was 0.45)
TR_MIN_MOVE_ATR = 1.5        # and the net move must be at least this many ATRs (was 2.0)
TR_EXIT_ON_H1_FLIP = True
TR_M15_MODE = "ema"          # "ema": M15 close beyond EMA20 and EMA50 | "structure": M15 BOS/CHoCH trend must agree
TR_EMA_FAST, TR_EMA_SLOW = 20, 50
TR_PULLBACK = True           # also enter on a pullback to the M15 EMA20 / demand-supply zone when M5 turns back
TR_PULLBACK_BARS = 6         # the dip must have happened within the last N M5 bars
TR_PULLBACK_ATR = 0.3        # "touch" tolerance in M15 ATR
TR_PULLBACK_COOLDOWN_MIN = 30   # minutes between trend entries (pullback or breakout)
TR_USE_H4 = False            # False: trend = H1 + M15 only (H4 no longer has to agree)
TR_BREAKOUT_ENTRY = False    # False: no entry on a fresh M15 BOS/CHoCH (that is usually the end of a run); pullbacks only
TR_LEVEL_FILTER = True       # no BUY just below resistance / SELL just above support (supply/demand, PDH/PDL, equal highs/lows, swings)
TR_LEVEL_ATR = 1.5          # "just below/above" = within this many M15 ATR
TR_ROOM_R = 1.0             # ... and the next opposing level must be at least this many R (stop distances) away
TR_MAX_EXT_ATR = 2.5        # no entry when price is more than this many M15 ATR away from the M15 EMA20 (chasing)
ZN_LEVEL_FILTER = True      # zone strategy: no BUY with resistance just ahead / SELL with support just ahead
ZN_LEVEL_ATR = 1.0          # "just ahead" = within this many M15 ATR of the entry

# Momentum scalper (strategy 4): trend votes + tick volume, fixed money TP and SL
SCALP_ENABLED = True
SC_MAGIC = 26112504
SC_LOT = 0.01
SC_TP_MONEY = 5.0            # account currency: take profit (about 6-7 price points on 0.01 lot, GBP account)
SC_SL_MONEY = 5.0            # account currency: stop loss
SC_MIN_SCORE = 3             # at least this many of the 5 trend votes must point the same way
SC_EMA_FAST, SC_EMA_SLOW = 20, 50   # M15 EMAs for the EMA vote
SC_VOL_PRESSURE_BARS = 12    # M5 bars used for the tick-volume pressure vote
SC_VOL_PRESSURE_MIN = 0.10   # pressure (-1..+1) needed for the volume vote
SC_REL_VOL = 1.2             # trigger bar tick volume must be this many times the 20-bar average
SC_BREAK_BARS = 3            # trigger bar must close beyond the high/low of the previous N bars
SC_MAX_EXT_ATR = 3.0         # do not chase: skip if the close is more than this many M5 ATR from the M5 EMA
SC_MAX_SPREAD_FRAC = 0.15    # skip if the spread is more than this share of the TP distance
SC_COOLDOWN_MIN = 10         # minutes to wait after a scalp closes
SC_MAX_POSITIONS = 1
SC_MAX_TRADES_PER_DAY = 12
SC_MAX_LOSS = 25.0           # account currency: scalper stops for the day (realized + floating)
SC_MAX_CONSECUTIVE_LOSSES = 3
SC_LEVEL_FILTER = True       # do not SELL right above support or BUY right below resistance
SC_LEVEL_ATR = 1.5           # "right above/below" = within this many M15 ATR of the level
SC_TP_LEVEL_CHECK = True     # skip if a support (sell) / resistance (buy) sits between entry and the take profit
SC_TP_LEVEL_ATR = 0.3        # ... or within this many M15 ATR beyond the take profit (price turns before it fills)

# ---- v5: three new independent strategies ----------------------------------
ZONESWEEP_ENABLED = True     # sweep-and-reject at M15 supply/demand zones
LIQSWEEP_ENABLED = True      # sweep-and-reject at equal highs/lows, previous-day high/low, Asia range
RETEST_ENABLED = True        # break-and-retest of a broken swing level
ZS_MAGIC, LS_MAGIC, RT_MAGIC = 26112505, 26112506, 26112507
FVG_ENABLED = True           # v5.5: fair value gap retracement (independent strategy)
FVG_MAGIC = 26112508
BBREV_ENABLED = True         # v5.6: Bollinger-band reversal (independent strategy)
BBR_MAGIC = 26112509
# duplicate guard (v5.5): another strategy already holds the SAME side near this price -> do not open a second one
DUP_GUARD = True
DUP_ATR = 0.5                # "same level" = within this many M15 ATR of the other trade's entry (opposite side is always allowed)
NS_LOT = 0.01
NS_TP_R = 2.0                # take profit as a multiple of the stop distance
NS_BE_R = 1.0                # stop to breakeven after this many R
NS_MAX_RISK = 30.0           # account currency: skip if the stop would risk more than this
NS_MAX_LOSS = 40.0           # account currency: EACH strategy stops for the day at this loss (realized + floating)
NS_MAX_CONSEC = 3            # losses in a row before that strategy stops for the day
NS_MAX_TRADES = 6            # per strategy per day
NS_MAX_POSITIONS = 1         # open trades per strategy
NS_COOLDOWN_MIN = 15         # minutes between trades of the same strategy
# sweep-and-reject (ZoneSweep and LiqSweep)
SW_WINDOW_BARS = 12          # M5 bars (1 hour) in which the sweep must have happened
SW_MAX_AGE_BARS = 9          # the first push past the level must be within the last N M5 bars
SW_STALE_BARS = 60           # if price already pushed past the level in the 60 bars before, it is not fresh
SW_MIN_DEPTH_ATR = 0.05      # sweep must go at least this far past the level (M15 ATR)
SW_MAX_DEPTH_ATR = 1.0       # ... but not further: a deep push is a breakout, not a sweep
SW_CHASE_ATR = 0.8           # do not enter if price already ran this far back from the level
SW_CONFIRM = "wick_or_volume"   # "none", "wick", "volume", "wick_or_volume" or "wick_and_volume"
SW_WICK_FRAC = 0.4           # rejection wick must be this share of the sweep candle's range
SW_REL_VOL = 1.3             # or tick volume this many times the 20-bar average
# liquidity levels
EQ_LOOKBACK_BARS = 200       # M15 bars searched for equal highs / lows
EQ_SWING_N = 3
EQ_TOL_ATR = 0.15            # two swings this close count as equal
SWL_H1_BARS, SWL_H1_COUNT = 200, 5      # swing highs/lows: last 5 H1 swings of each kind within 200 H1 bars (8 days)
SWL_M15_BARS, SWL_M15_COUNT = 300, 4    # ... and the last 4 M15 swings of each kind within 300 M15 bars
EQ_MIN_GAP_BARS = 6          # ... and must be at least this many M15 bars apart (adjacent tied candles are one peak)
ASIA_START_UTC, ASIA_END_UTC, ASIA_ACTIVE_UNTIL_UTC = 0, 7, 13   # Asia range is traded 07:00-13:00 UTC
# break-and-retest
RT_SWING_N = 5               # swing size on M15
RT_MAX_AGE_BARS = 60         # the break must be within the last 60 M15 bars (15 hours)
RT_DISP_ATR = 1.5            # price must have travelled this far beyond the level after breaking it
RT_HOLD_ATR = 0.5            # a close back through the level by more than this cancels it
RT_TOL_ATR = 0.3             # how close price must come back to the level to count as a retest
RT_PULLBACK_BARS = 8         # the retest must have happened within the last N M5 bars
RT_CHASE_ATR = 1.0           # do not enter if price is already this far from the level
RT_REQUIRE_EMA = True        # M15 EMA20 must be on the trade's side of EMA50
# fair value gap (FVG): a 3-candle imbalance left by a strong move; trade the first retrace into it, with the trend
FVG_MIN_ATR, FVG_MAX_ATR = 0.3, 2.5   # gap height in M15 ATR (smaller = noise, larger = too wide to trade)
FVG_IMPULSE_ATR = 1.0        # the middle candle's body must be at least this many ATR
FVG_REL_VOL = 1.2            # ... and its tick volume this many times the 20-bar average
FVG_MAX_AGE_BARS = 40        # the gap must have formed within the last 40 M15 bars (10 hours)
FVG_PULLBACK_BARS = 6        # the retrace into the gap must have happened within the last N M5 bars
FVG_TOL_ATR = 0.1            # price pushing through the far edge of the gap by more than this cancels it
FVG_REQUIRE_H1 = True        # the H1 structure must agree with the gap direction
FVG_FIB_FILTER = True        # Fibonacci depth: the retrace must be 50%-79% of the impulse leg (discount for buys, premium for sells)
FVG_FIB_MIN, FVG_FIB_MAX = 0.50, 0.79
FVG_LEVEL_ATR = 1.5          # no BUY with resistance / SELL with support within this many ATR (and at least FVG_ROOM_R of room)
FVG_ROOM_R = 1.0
# Bollinger bands (BBRev strategy + scalper filter)
BB_PERIOD, BB_STD = 20, 2.0
BB_WIDEN_BARS = 5            # bands are "widening" when the band width now is BB_WIDEN_RATIO x the width N bars ago
BB_WIDEN_RATIO = 1.25        # (a single touch candle widens the bands by ~5-15%; a real breakout by 2x or more)
BBR_WIDEN_TFS = ("M5", "M15", "H1")   # no BBRev trade while the bands are widening on ANY of these (market is expanding / trending)
BBR_TOUCH_BARS = 3           # the M15 band touch must be within the last N M15 bars
BBR_MAX_OUTSIDE = 2          # that many M15 closes outside the band = price is riding the band, not reversing: skip
BBR_BLOCK_H1_TREND = True    # skip while H1 is in a clear one-way move
BBR_MIN_TARGET_ATR = 0.8     # target (the middle band) must be at least this far away (M15 ATR)
BBR_MIN_RR = 1.0             # and at least this many times the stop distance
TRAIL_LEVELS = True          # v5.8: "Weak Low / Strong High" - the fresh extreme of the current leg counts as a sweep level before it is confirmed
TRAIL_BARS = {"M15": 24, "H1": 24}   # look-back for the trailing extreme (not counting the newest closed bar)
ZONES_BARRIER_TFS = ("M15", "H1", "H4", "D1")   # zones that count as support / resistance for the level filters
ZONESWEEP_TFS = ("M15", "H1", "H4")             # zones whose sweeps ZoneSweep trades
SC_M1_TRIGGER = True         # v5.7: the scalper also looks for its breakout on M1 bars (whichever of M1 / M5 fires first trades)
SC_M1_BREAK_BARS = 5         # M1 close beyond the last 5 M1 bars
SC_M1_REL_VOL = 1.5          # ... with M1 tick volume this many times the 20-bar average
SC_BB_FILTER = True          # scalper: no BUY at/above the upper band, no SELL at/below the lower band
SC_BB_TFS = ("M15", "H1")    # M5 is left out on purpose: momentum breakouts routinely print at the M5 band
SC_BB_TOUCH_ATR = 0.1        # "at the band" = within this many M15 ATR of it

# News filter (economic calendar)
NEWS_FILTER = True
NEWS_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"  # free, unofficial feed
NEWS_CURRENCIES = {"USD"}
NEWS_IMPACTS = {"High"}      # events that BLOCK trading. Add "Medium" for a stricter filter
NEWS_REPORT_IMPACTS = {"High", "Medium"}   # events SHOWN in the hourly report
NEWS_BLOCK_BEFORE_MIN = 45
NEWS_BLOCK_AFTER_MIN = 30
NEWS_CLOSE_BEFORE_MIN = 10
NEWS_REFRESH_MIN = 60
NEWS_FAIL_SAFE = True        # if the calendar can never be loaded, do not trade
NEWS_HEADSUP_MIN = 60

# Gold headline monitor (shown in the hourly report; does NOT block trading)
GOLD_NEWS = True
GOLD_NEWS_URL = ("https://news.google.com/rss/search?q=gold+price+OR+XAUUSD+OR+%22gold+futures%22+when%3A1d"
                 "&hl=en-GB&gl=GB&ceid=GB%3Aen")
GOLD_NEWS_MAX_AGE_H = 4      # only headlines this fresh
GOLD_NEWS_MAX_ITEMS = 4
GOLD_NEWS_REFRESH_MIN = 15
GOLD_NEWS_SKIP = ("10 gram", "per gram", "jewel", "tola", "gold rate", "medal", "olympic", "gold coast",
                  "golden", "goldman")   # filters out jewellery / sport / bank-name noise

# Telegram: paste your bot token and chat id between the quotes (keep this file private; never post it anywhere).
#   token   : from @BotFather, looks like "123456789:AAExxxxxxxxxxxxxxxxxxxxxxxx"
#   chat id : for a channel it looks like "-1001234567890" (keep the minus sign); the bot must be an admin that can post
TG_TOKEN = "PASTE_BOT_TOKEN_HERE"
TG_CHAT = "PASTE_CHAT_ID_HERE"

STRUCT_ALERT_TFS = ("D1", "H4", "H1")
REPORT_HOURS = range(24)     # hourly Telegram report, every hour of the day, UK time
RADAR_ENABLED = True         # v5.9: a short "what are we waiting for" message at :15, :30 and :45 (the full report is at :00)
RADAR_MINUTES = (15, 30, 45)
RADAR_REASON_CHARS = 110     # how much of each strategy's reason to show
REPORT_WEEKENDS = False      # False = no hourly reports while the gold market is closed

POLL_SECONDS = 5

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("zonebot")

_cancel_reason = {}
_close_reason = {}
_once = {}
_alerted_news = set()
_seen_struct = set()
_used_zones = set()
_track = {"pos": None, "orders": None, "closing": {}}
_state = {"watch": None}
_mg = {"active": False, "armed": None, "tickets": set(), "tries": 0, "close_reason": None, "why": ""}
CTX = {"data": {}}
BIAS = {1: "bullish", -1: "bearish", 0: "neutral"}
ALL_MAGICS = (MAGIC, MG_MAGIC, TR_MAGIC, SC_MAGIC, ZS_MAGIC, LS_MAGIC, RT_MAGIC, FVG_MAGIC, BBR_MAGIC)
STRATEGY_NAME = {MAGIC: "Zone", MG_MAGIC: "Basket", TR_MAGIC: "Trend", SC_MAGIC: "Scalp",
                 ZS_MAGIC: "ZoneSweep", LS_MAGIC: "LiqSweep", RT_MAGIC: "Retest", FVG_MAGIC: "FVG", BBR_MAGIC: "BBRev"}
_tr = {"active": False, "last_pullback": 0.0, "last_event": None, "prev": {}, "closing": {}, "dir": 0, "why": "", "alert_sl": {}}
_why = {"zone": "starting up", "trend": "starting up", "mg": "starting up", "scalp": "starting up",
       "zonesweep": "starting up", "liqsweep": "starting up", "retest": "starting up", "fvg": "starting up", "bbrev": "starting up"}   # last reason each strategy did nothing
_why_time = {}


def note(key, text):
    """Log a decision and remember it, so the hourly report can say WHY nothing is happening."""
    if _why.get(key) != text:
        log.info("[%s] %s", key, text)
    _why[key] = text
    _why_time[key] = datetime.now(LOCAL_TZ)


def short(s, n=110):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def ago(t):
    m = max(0, int((datetime.now(timezone.utc) - t).total_seconds() / 60))
    return f"{m} min ago" if m < 90 else f"{m // 60}h ago"


# ----------------------------- TELEGRAM -------------------------------------
def tg_configured():
    return bool(TG_TOKEN and TG_CHAT) and "PASTE_" not in f"{TG_TOKEN}{TG_CHAT}"


_tg_q = queue.Queue()
_tg_worker_started = []


def _tg_worker():
    """Sends queued messages one at a time, in order. Never raises, never logs the token."""
    while True:
        text = _tg_q.get()
        try:
            for attempt in range(2):
                r = requests.post(
                    f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                    json={"chat_id": TG_CHAT, "text": text, "disable_web_page_preview": True},
                    timeout=10,
                )
                if r.status_code == 429 and attempt == 0:      # rate limited: wait as asked, try once more
                    try:
                        wait = float(r.json().get("parameters", {}).get("retry_after", 3))
                    except Exception:
                        wait = 3.0
                    time.sleep(min(wait, 30.0))
                    continue
                if not r.ok:
                    log.warning("Telegram error %s: %s", r.status_code, r.text[:200])
                break
        except Exception as ex:  # exception text can contain the URL, so log only the type
            log.warning("Telegram send failed: %s", type(ex).__name__)
        finally:
            _tg_q.task_done()


def tg(text):
    """Queue a Telegram message (sent in the background, in order). Never raises."""
    full = (("[DRY RUN] " if DRY_RUN else "") + text)[:4000]
    log.info("TG> %s", full.replace("\n", " | "))
    if not tg_configured():
        return
    if not _tg_worker_started:
        _tg_worker_started.append(True)
        threading.Thread(target=_tg_worker, daemon=True).start()
    _tg_q.put(full)


def tg_split(text, limit=3600):
    """Cut a long text into parts at line breaks, each part at most `limit` characters."""
    parts, cur = [], ""
    for line in text.split("\n"):
        while len(line) > limit:                         # a single huge line: hard cut
            if cur:
                parts.append(cur)
                cur = ""
            parts.append(line[:limit])
            line = line[limit:]
        if cur and len(cur) + len(line) + 1 > limit:
            parts.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        parts.append(cur)
    return parts


def tg_long(text):
    """Send a long message as several parts instead of cutting it off at the Telegram limit."""
    parts = tg_split(text)
    for i, part in enumerate(parts, 1):
        tg(part if len(parts) == 1 else f"({i}/{len(parts)})\n{part}")


def tg_selftest():
    """Check the token and chat id once at startup and say plainly in the log what is wrong. Returns True if OK."""
    if not tg_configured():
        log.error("TELEGRAM IS NOT CONFIGURED: paste your bot token and chat id into TG_TOKEN and TG_CHAT near the top "
                  "of the file. No Telegram messages (including the hourly report) will be sent until you do.")
        return False

    def reason(r):
        try:
            return r.json().get("description", r.text[:120])
        except Exception:
            return r.text[:120]
    try:
        r = requests.get(f"https://api.telegram.org/bot{TG_TOKEN}/getMe", timeout=10)
        if not r.ok:
            log.error("TELEGRAM TOKEN REJECTED (HTTP %s: %s). Check TG_TOKEN: copy it again from @BotFather, "
                      "including the part after the colon.", r.status_code, reason(r))
            return False
        name = r.json().get("result", {}).get("username", "?")
        r2 = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                           json={"chat_id": TG_CHAT, "text": f"✅ Telegram check OK (bot @{name})"}, timeout=10)
        if not r2.ok:
            log.error("TELEGRAM CANNOT POST TO THE CHAT (HTTP %s: %s). Check TG_CHAT (channel ids start with -100) and "
                      "that bot @%s is an ADMIN of the channel with 'Post messages' switched on.",
                      r2.status_code, reason(r2), name)
            return False
        log.info("Telegram OK: bot @%s can post to the chat", name)
        return True
    except Exception as ex:
        log.error("Telegram check failed (%s): is the internet reachable from this computer?", type(ex).__name__)
        return False


def tg_once(key, text):
    """Send at most once per UTC day for this key."""
    today = datetime.now(timezone.utc).date()
    if _once.get(key) != today:
        _once[key] = today
        tg(text)


def day_start_utc():
    """Midnight of the current UK day, as a UTC datetime."""
    local = datetime.now(LOCAL_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    return local.astimezone(timezone.utc)


def day_end_utc():
    # broker server time can run ahead of UTC, so look a day ahead to catch fresh deals
    return datetime.now(timezone.utc) + timedelta(days=1)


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
def get_rates(name):
    raw = mt5.copy_rates_from_pos(SYMBOL, TF[name], 0, LOOKBACK[name])
    if raw is None or len(raw) == 0:
        raise RuntimeError(f"No {name} rates for {SYMBOL}: {mt5.last_error()}")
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


@dataclass
class StructEvent:
    idx: int
    kind: str        # "BOS" (continuation) or "CHoCH" (change of character)
    direction: int   # +1 broke a high, -1 broke a low
    level: float


def find_swings(df, n):
    highs, lows = df["high"].values, df["low"].values
    out = []
    for i in range(n, len(df) - n):
        if highs[i] == highs[i - n : i + n + 1].max():
            out.append(Swing(i, float(highs[i]), "H"))
        if lows[i] == lows[i - n : i + n + 1].min():
            out.append(Swing(i, float(lows[i]), "L"))
    return sorted(out, key=lambda s: s.idx)


def structure(df, swings, n):
    """A swing is usable only n bars after it formed (no look-ahead). A close beyond the last swing
    high/low is a break: BOS if it continues the trend, CHoCH if it goes against it."""
    closes = df["close"].values
    confirm = {}
    for s in swings:
        confirm.setdefault(s.idx + n, []).append(s)
    hi = lo = None
    trend = 0
    events = []
    for i in range(len(df)):
        for s in confirm.get(i, []):
            if s.kind == "H":
                hi = s
            else:
                lo = s
        c = closes[i]
        if hi is not None and c > hi.price:
            events.append(StructEvent(i, "CHoCH" if trend == -1 else "BOS", 1, hi.price))
            trend, hi = 1, None
        elif lo is not None and c < lo.price:
            events.append(StructEvent(i, "CHoCH" if trend == 1 else "BOS", -1, lo.price))
            trend, lo = -1, None
    return events, trend


@dataclass
class Zone:
    kind: str      # "supply" or "demand"
    top: float
    bottom: float
    idx: int
    tf: str

    @property
    def height(self):
        return self.top - self.bottom

    @property
    def key(self):
        return (self.tf, self.kind, round(self.top, 1))


def find_zones(df, swings, atr_value, tf):
    closes = df["close"].values
    highs, lows = df["high"].values, df["low"].values
    min_idx = len(df) - ZONE_MAX_AGE_BARS.get(tf, 200)
    zones = []
    for s in swings:
        if s.idx < min_idx:
            continue
        after = slice(s.idx + 1, len(df))
        if s.kind == "H":
            top, bottom = s.price, s.price - ZONE_ATR * atr_value
            moved_away = (top - lows[after].min()) >= DISPLACEMENT_ATR * atr_value
            broken = closes[after].max() > top
            if moved_away and not broken:
                zones.append(Zone("supply", top, bottom, s.idx, tf))
        else:
            bottom, top = s.price, s.price + ZONE_ATR * atr_value
            moved_away = (highs[after].max() - bottom) >= DISPLACEMENT_ATR * atr_value
            broken = closes[after].min() < bottom
            if moved_away and not broken:
                zones.append(Zone("demand", top, bottom, s.idx, tf))
    return zones


@dataclass
class TFData:
    name: str
    df: pd.DataFrame
    atr: float
    events: list
    trend: int
    zones: list


def analyze(name):
    df = get_rates(name)
    n = SWING_N_BY_TF[name]
    sw = find_swings(df, n)
    a = atr(df)
    events, trend = structure(df, sw, n)
    zones = find_zones(df, sw, a, name) if name in ZONE_MAX_AGE_BARS else []
    return TFData(name, df, a, events, trend, zones)


def refresh_context():
    CTX["data"] = {name: analyze(name) for name in ("M15", "H1", "H4", "D1")}


def struct_line(tf):
    d = CTX["data"].get(tf)
    if d is None:
        return f"{tf}: n/a"
    txt = f"{tf} {BIAS[d.trend]}"
    if d.events:
        e = d.events[-1]
        when = d.df["time"].iloc[e.idx].strftime("%d %b %H:%M")
        txt += f" (last {e.kind} {'up' if e.direction > 0 else 'down'} through {e.level:.2f}, {when} UTC)"
    return txt


def struct_short(tf):
    """Compact structure line for the hourly report."""
    d = CTX["data"].get(tf)
    if d is None:
        return f"{tf}: n/a"
    icon = {1: "🟢", -1: "🔴", 0: "⚪"}[d.trend]
    txt = f"{icon} {tf} {BIAS[d.trend]}"
    if d.events:
        e = d.events[-1]
        when = d.df["time"].iloc[e.idx].astimezone(LOCAL_TZ).strftime("%d %b %H:%M")
        txt += f" - last {e.kind} {'up' if e.direction > 0 else 'down'} @ {e.level:.1f} ({when})"
    return txt


def structure_alerts():
    """Telegram alert for each NEW BOS/CHoCH on the higher timeframes (not for old history)."""
    for tf in STRUCT_ALERT_TFS:
        d = CTX["data"].get(tf)
        if not d or not d.events:
            continue
        e = d.events[-1]
        key = (tf, int(d.df["time"].iloc[e.idx].timestamp()), e.kind, e.direction)
        if key in _seen_struct:
            continue
        _seen_struct.add(key)
        if e.idx >= len(d.df) - 2:
            word = "bullish" if e.direction > 0 else "bearish"
            tg(f"🧭 {tf} {e.kind} ({word}): closed {'above' if e.direction > 0 else 'below'} {e.level:.2f}\n"
               f"{struct_line(tf)}")


# ----------------------------- SETUPS ---------------------------------------
@dataclass
class Setup:
    side: str        # "BUY" or "SELL"
    zone: Zone       # M15 entry zone
    b1: int
    b4: int
    htf: list


@dataclass
class Watch:
    setup: Setup
    attempted: set = field(default_factory=set)
    entered_alerted: bool = False


@dataclass
class Plan:
    side: str
    entry: float
    sl: float
    tp: float
    rr: float
    zone: Zone
    b1: int = 0
    b4: int = 0
    htf: list = field(default_factory=list)
    trigger: str = ""
    tp_label: str = ""


def overlaps(a, b):
    return a.bottom <= b.top and a.top >= b.bottom


def htf_labels(zone):
    out = []
    for tf in ("H1", "H4", "D1"):
        d = CTX["data"].get(tf)
        if d:
            out += [f"{tf} {z.kind}" for z in d.zones if z.kind == zone.kind and overlaps(zone, z)]
    return out


def select_setup(tick, strict_ahead):
    """Pick the M15 zone to trade in the direction of the H1 structure."""
    d = CTX["data"]
    b1, b4 = d["H1"].trend, d["H4"].trend
    if b1 == 0:
        note("zone", "no setup: H1 structure has no trend yet")
        return None
    if (H4_STRICT and b4 != b1) or (b4 == -b1 and not ALLOW_AGAINST_H4):
        note("zone", f"no setup: H4 is {BIAS[b4]} but H1 is {BIAS[b1]}")
        return None
    kind = "supply" if b1 == -1 else "demand"
    zones = [z for z in d["M15"].zones if z.kind == kind and z.key not in _used_zones]
    if kind == "supply":
        zones = [z for z in zones if (z.bottom > tick.ask if strict_ahead else z.top > tick.bid)]
    else:
        zones = [z for z in zones if (z.top < tick.bid if strict_ahead else z.bottom < tick.ask)]
    labelled = [(z, htf_labels(z)) for z in zones]
    if HTF_MODE == "confluence":
        labelled = [(z, l) for z, l in labelled if any(x.split()[0] in HTF_CONFLUENCE_TFS for x in l)]
    if not labelled:
        note("zone", f"no setup: no fresh M15 {kind} zone {'above' if kind == 'supply' else 'below'} price "
                     f"(H1 {BIAS[b1]}, H4 {BIAS[b4]})")
        return None
    z, labels = min(labelled, key=lambda zl: zl[0].bottom) if kind == "supply" else max(labelled, key=lambda zl: zl[0].top)
    return Setup("SELL" if b1 == -1 else "BUY", z, b1, b4, labels)


def targets_for(side, entry):
    """Nearest opposite zone on any allowed timeframe. HTF zones double as obstacles."""
    zones = list(CTX["data"]["M15"].zones)
    if HTF_MODE != "off":
        for tf in ("H1", "H4", "D1"):
            zones += CTX["data"][tf].zones
    buf = TP_BUFFER_ATR * CTX["data"]["M15"].atr
    if side == "SELL":
        c = [(z.top + buf, z) for z in zones if z.kind == "demand" and z.top + buf < entry]
        return max(c, key=lambda x: x[0]) if c else None
    c = [(z.bottom - buf, z) for z in zones if z.kind == "supply" and z.bottom - buf > entry]
    return min(c, key=lambda x: x[0]) if c else None


def finish_plan(s, side, entry, sl, trigger):
    tgt = targets_for(side, entry)
    if not tgt:
        note("zone", f"{side} skipped: no target zone beyond {entry:.2f}")
        return None
    tp, tz = tgt
    risk = (sl - entry) if side == "SELL" else (entry - sl)
    reward = (entry - tp) if side == "SELL" else (tp - entry)
    if risk <= 0 or reward <= 0:
        return None
    rr = reward / risk
    if rr < MIN_RR:
        note("zone", f"{side} skipped: reward/risk {rr:.2f} is below {MIN_RR} "
                     f"(target {tz.tf} zone {tz.bottom:.1f}-{tz.top:.1f}, stop {risk:.1f} pts)")
        return None
    label = f"{tz.tf} {tz.kind} {tz.bottom:.1f}-{tz.top:.1f}"
    return Plan(side, entry, sl, tp, rr, s.zone, s.b1, s.b4, s.htf, trigger, label)


def build_limit_plan(s, tick):
    a, spread, z = CTX["data"]["M15"].atr, tick.ask - tick.bid, s.zone
    if s.side == "SELL":
        entry = z.bottom + ENTRY_FRACTION * z.height
        sl = z.top + SL_BUFFER_ATR * a + spread
    else:
        entry = z.top - ENTRY_FRACTION * z.height
        sl = z.bottom - SL_BUFFER_ATR * a - spread
    return finish_plan(s, s.side, entry, sl, "")


def build_confirm_plan(s, tick, extreme, trigger):
    a, spread = CTX["data"]["M15"].atr, tick.ask - tick.bid
    if s.side == "SELL":
        entry, sl = tick.bid, extreme + SL_BUFFER_ATR * a + spread
    else:
        entry, sl = tick.ask, extreme - SL_BUFFER_ATR * a - spread
    return finish_plan(s, s.side, entry, sl, trigger)


# ----------------------------- FILTERS --------------------------------------
def market_closed(now=None):
    """Weekend closure of the gold market: Friday 22:00 UTC to Sunday 22:00 UTC (brokers differ by an hour)."""
    now = now or datetime.now(timezone.utc)
    wd, h = now.weekday(), now.hour
    return wd == 5 or (wd == 6 and h < 22) or (wd == 4 and h >= 22)


def market_open_window(now=None):
    """Description of a major market whose opening time is within +/- MARKET_OPEN_BLACKOUT_MIN minutes of now,
    else None. Only weekdays in that market's own time zone count."""
    if not MARKET_OPEN_BLACKOUT_MIN:
        return None
    now = now or datetime.now(timezone.utc)
    window = timedelta(minutes=MARKET_OPEN_BLACKOUT_MIN)
    for name, tzname, local_hm, utc_hm in MARKET_OPENS:
        try:
            tz = ZoneInfo(tzname) if ZoneInfo else None
        except Exception:
            tz = None
        hh, mm = (int(x) for x in (local_hm if tz else utc_hm).split(":"))
        base = now.astimezone(tz).date() if tz else now.date()
        for k in (-1, 0, 1):
            day = base + timedelta(days=k)
            if day.weekday() >= 5:
                continue
            opened = datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz or timezone.utc).astimezone(timezone.utc)
            if abs(opened - now) <= window:
                return f"{name} open ({opened:%H:%M} UTC)"
    return None


def market_ok(m15, tick):
    """Time-of-week, spread and volatility checks. Returns (ok, reason)."""
    now = datetime.now(timezone.utc)
    if now.weekday() >= 5:
        return False, "weekend"
    if now.weekday() == 4 and now.hour >= FRIDAY_CUTOFF_UTC:
        return False, "late Friday"
    if now.hour in NO_TRADE_HOURS_UTC:
        return False, f"rollover hours ({sorted(NO_TRADE_HOURS_UTC)} UTC)"
    hit = market_open_window(now)
    if hit:
        return False, f"{hit}: no new trades within {MARKET_OPEN_BLACKOUT_MIN} min of a major market open"
    spread = tick.ask - tick.bid
    if spread > MAX_SPREAD:
        return False, f"spread {spread:.2f} is above the {MAX_SPREAD:.2f} limit"
    series = atr_series(m15).dropna()
    a_now, a_med = float(series.iloc[-1]), float(series.iloc[-100:].median())
    if a_now > VOL_SPIKE_RATIO * a_med:
        return False, f"volatility spike (ATR {a_now:.2f} vs median {a_med:.2f})"
    last_range = float(m15["high"].iloc[-1] - m15["low"].iloc[-1])
    if last_range > SPIKE_BAR_ATR * a_now:
        return False, f"spike candle (range {last_range:.2f})"
    return True, ""


# ----------------------------- NEWS -----------------------------------------
_news = {"fetched": 0.0, "attempt": 0.0, "events": [], "shown": []}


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
        events, shown = [], []
        for e in r.json():
            if e.get("country") not in NEWS_CURRENCIES:
                continue
            impact = e.get("impact")
            if impact not in NEWS_IMPACTS and impact not in NEWS_REPORT_IMPACTS:
                continue
            t = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
            row = (t, e.get("title", "?"), e.get("forecast") or "", e.get("previous") or "")
            if impact in NEWS_IMPACTS:
                events.append(row)
            if impact in NEWS_REPORT_IMPACTS:
                shown.append(row + (impact,))
        _news.update(fetched=now, events=sorted(events), shown=sorted(shown))
        log.info("News calendar refreshed: %d blocking events this week", len(events))
        for t, title, fc, prev in _news["events"]:
            log.info("  event: %s | %s | forecast %s | previous %s", title, fmt_time(t), fc or "-", prev or "-")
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


# ----------------------------- GOLD HEADLINES -------------------------------
_gnews = {"fetched": 0.0, "items": [], "ok": False, "seen": set()}
_UP_WORDS = ("rise", "rises", "rising", "gain", "gains", "jump", "jumps", "rally", "rallies", "surge", "surges",
             "climb", "climbs", "rebound", "rebounds", "higher", "recover", "recovers", "soar", "soars")
_DOWN_WORDS = ("fall", "falls", "falling", "drop", "drops", "slide", "slides", "slump", "slumps", "tumble",
               "tumbles", "plunge", "plunges", "lower", "dip", "dips", "sink", "sinks", "retreat", "retreats",
               "slip", "slips", "decline", "declines", "weaken", "weakens")


def headline_tone(title):
    """Crude keyword guess of whether the headline says gold went up or down."""
    words = set(title.lower().replace(",", " ").replace(":", " ").split())
    up, down = any(w in words for w in _UP_WORDS), any(w in words for w in _DOWN_WORDS)
    return "▲" if up and not down else "▼" if down and not up else "•"


def parse_gold_feed(xml_bytes):
    """Google News RSS -> list of (utc time, title, source), newest first."""
    root = ET.fromstring(xml_bytes)
    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        pub = it.findtext("pubDate")
        if not title or not pub:
            continue
        t = parsedate_to_datetime(pub).astimezone(timezone.utc)
        source = (it.findtext("source") or "").strip()
        if " - " in title:
            head, tail = title.rsplit(" - ", 1)
            title, source = head.strip(), source or tail.strip()
        items.append((t, title, source))
    return sorted(items, reverse=True)


def refresh_gold_news():
    if not GOLD_NEWS:
        return
    now = time.time()
    if now - _gnews["fetched"] < GOLD_NEWS_REFRESH_MIN * 60:
        return
    _gnews["fetched"] = now                    # also after a failure, so we retry only every refresh interval
    try:
        r = requests.get(GOLD_NEWS_URL, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        _gnews["items"] = parse_gold_feed(r.content)
        _gnews["ok"] = True
    except Exception as ex:
        _gnews["ok"] = False
        log.warning("Gold news fetch failed: %s", type(ex).__name__)


def gold_headlines(now=None):
    """Fresh, de-duplicated gold headlines: list of (time, title, source)."""
    now = now or datetime.now(timezone.utc)
    out, seen = [], set()
    for t, title, source in _gnews["items"]:
        age_h = (now - t).total_seconds() / 3600
        low = title.lower()
        if age_h > GOLD_NEWS_MAX_AGE_H or age_h < -0.2:
            continue
        if not any(k in low for k in ("gold", "xau", "bullion")) or any(b in low for b in GOLD_NEWS_SKIP):
            continue
        key = low[:40]
        if key in seen:
            continue
        seen.add(key)
        out.append((t, title, source))
    return out[:GOLD_NEWS_MAX_ITEMS]


# ----------------------------- BROKER ---------------------------------------
def my_orders():
    return [o for o in (mt5.orders_get(symbol=SYMBOL) or []) if o.magic == MAGIC]


def my_positions():
    return [p for p in (mt5.positions_get(symbol=SYMBOL) or []) if p.magic == MAGIC]


def all_positions():
    return sorted([p for p in (mt5.positions_get(symbol=SYMBOL) or []) if p.magic in ALL_MAGICS],
                  key=lambda p: p.time)


def daily_stats(magic=MAGIC):
    """(net pnl today, consecutive losing trades at the end of today's closed trades)."""
    deals = [d for d in (mt5.history_deals_get(day_start_utc(), day_end_utc()) or []) if d.magic == magic]
    pnl = sum(d.profit + d.commission + d.swap for d in deals)
    closed = sorted((d for d in deals if d.entry == mt5.DEAL_ENTRY_OUT), key=lambda d: d.time)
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
        "magic": p.magic, "comment": "zonebot close", "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    })
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("Close failed: %s", res if res else mt5.last_error())


def manage_positions():
    """Runs every few seconds: close before news, move SL to breakeven (zone strategy)."""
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


def value_per_point(price, info):
    """Account-currency value of a 1.00 price move on 1 lot."""
    v = mt5.order_calc_profit(mt5.ORDER_TYPE_BUY, SYMBOL, 1.0, price, price + 1.0)
    if v is None or v <= 0:
        log.warning("order_calc_profit unavailable, assuming account currency = USD")
        v = float(info.trade_contract_size)
    return float(v)


def risk_money(dist, lot, price, info):
    """Money at risk, in ACCOUNT currency, for a stop `dist` price units away."""
    return dist * value_per_point(price, info) * lot


def plan_message(plan, title, money_risk):
    d = mt5.symbol_info(SYMBOL).digits
    z = plan.zone
    htf = ("inside " + ", ".join(plan.htf)) if plan.htf else "no higher-timeframe overlap"
    lines = [
        f"📌 {title}: {plan.side} {SYMBOL} {LOT} lots",
        f"Entry {plan.entry:.{d}f} | SL {plan.sl:.{d}f} | TP {plan.tp:.{d}f}",
        f"RR {plan.rr:.2f} | risk ~ {money_risk:.2f} {mt5.account_info().currency}",
    ]
    if plan.trigger:
        lines.append(f"Trigger: {plan.trigger}")
    lines += [
        f"Zone: M15 {z.kind} {z.bottom:.{d}f}-{z.top:.{d}f} ({htf})",
        f"Target: {plan.tp_label}",
        "Structure: " + "; ".join(struct_line(tf) for tf in ("H4", "H1")),
        "Upcoming high-impact news:",
    ] + upcoming_news_lines()
    return "\n".join(lines)


def stops_ok(info, price, sl, tp):
    min_dist = info.trade_stops_level * info.point
    if abs(price - sl) < min_dist or abs(price - tp) < min_dist:
        note("zone", f"skipped: SL/TP closer than the broker minimum ({min_dist:.2f})")
        return False
    money = risk_money(abs(price - sl), LOT, price, info)
    if money > MAX_RISK_PER_TRADE:
        note("zone", f"skipped: stop {abs(price - sl):.1f} pts away would risk {money:.2f} "
                     f"(cap {MAX_RISK_PER_TRADE:.0f})")
        return False
    return True


def send_deal(side, volume, price, sl, tp, magic, comment):
    """Market order with filling-mode fallback. Returns the MT5 result (or None)."""
    otype = mt5.ORDER_TYPE_SELL if side == "SELL" else mt5.ORDER_TYPE_BUY
    invalid_fill = getattr(mt5, "TRADE_RETCODE_INVALID_FILL", 10030)
    res = None
    for fill in (mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_RETURN):
        res = mt5.order_send({
            "action": mt5.TRADE_ACTION_DEAL, "symbol": SYMBOL, "volume": volume, "type": otype,
            "price": price, "sl": sl, "tp": tp, "deviation": 20, "magic": magic,
            "comment": comment, "type_time": mt5.ORDER_TIME_GTC, "type_filling": fill,
        })
        if res is not None and res.retcode == invalid_fill:
            continue
        break
    return res


def place_limit(plan, info, tick):
    digits = info.digits
    min_dist = info.trade_stops_level * info.point
    entry, sl, tp = (round(x, digits) for x in (plan.entry, plan.sl, plan.tp))
    if plan.side == "SELL":
        otype, ok = mt5.ORDER_TYPE_SELL_LIMIT, entry - tick.bid >= min_dist
    else:
        otype, ok = mt5.ORDER_TYPE_BUY_LIMIT, tick.ask - entry >= min_dist
    if not ok or abs(entry - sl) < min_dist or abs(entry - tp) < min_dist:
        note("zone", f"skipped: entry/SL/TP closer than the broker minimum ({min_dist:.2f})")
        return False
    if not stops_ok(info, entry, sl, tp):
        return False
    money = risk_money(abs(entry - sl), LOT, entry, info)
    plan.entry, plan.sl, plan.tp = entry, sl, tp
    msg = plan_message(plan, "LIMIT ORDER PLACED", money)
    req = {
        "action": mt5.TRADE_ACTION_PENDING, "symbol": SYMBOL, "volume": LOT,
        "type": otype, "price": entry, "sl": sl, "tp": tp, "deviation": 20,
        "magic": MAGIC, "comment": "zonebot", "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_RETURN,
    }
    if DRY_RUN:
        log.info("[DRY] would send: %s", req)
        tg(msg)
        return True
    res = mt5.order_send(req)
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("order_send failed: %s", res if res else mt5.last_error())
        tg(f"⚠️ ORDER FAILED: {plan.side} LIMIT @ {entry:.{digits}f} (see bot log)")
        return False
    log.info("Order placed, ticket %s", res.order)
    tg(msg + f"\nTicket {res.order}")
    return True


def place_market(plan, info, tick):
    digits = info.digits
    price = tick.bid if plan.side == "SELL" else tick.ask
    sl, tp = round(plan.sl, digits), round(plan.tp, digits)
    if not stops_ok(info, price, sl, tp):
        return False
    money = risk_money(abs(price - sl), LOT, price, info)
    plan.entry, plan.sl, plan.tp = price, sl, tp
    msg = plan_message(plan, "MARKET ORDER" if not DRY_RUN else "MARKET ORDER (would be sent)", money)
    if DRY_RUN:
        log.info("[DRY] would send market %s @ %.*f SL %.*f TP %.*f", plan.side, digits, price, digits, sl, digits, tp)
        tg(msg)
        return True
    res = send_deal(plan.side, LOT, price, sl, tp, MAGIC, "zonebot")
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("market order failed: %s", res if res else mt5.last_error())
        tg(f"⚠️ MARKET ORDER FAILED: {plan.side} @ {price:.{digits}f} (see bot log)")
        return False
    log.info("Market order filled, ticket %s", res.order)
    tg(msg + f"\nTicket {res.order}")
    return True


# ----------------------------- ENTRY LOGIC ----------------------------------
def trade_checks(tick):
    """All the gates that apply before any zone order. Returns (ok, reason)."""
    pnl, streak = daily_stats()
    if pnl <= -MAX_DAILY_LOSS:
        tg_once("dailyloss", f"⛔ Daily loss limit hit ({pnl:.2f}). No new zone orders today.")
        return False, f"daily loss limit hit ({pnl:.2f})"
    if streak >= MAX_CONSECUTIVE_LOSSES:
        tg_once("streak", f"⛔ {streak} losing trades in a row. No new zone orders today.")
        return False, f"{streak} losses in a row"
    if combined_pnl() <= -COMBINED_DAILY_LOSS:
        tg_once("combined", f"⛔ Combined daily loss limit ({COMBINED_DAILY_LOSS:.0f}) reached. No new orders today.")
        return False, "combined daily loss limit"
    if _mg["active"] and MG_BLOCK_WHILE_ZONE_TRADE and mg_positions():
        return False, "basket is open"
    buys, sells, *_ = today_summary()
    if buys + sells >= MAX_TRADES_PER_DAY:
        tg_once("maxtrades", f"⛔ {buys + sells} trades today (limit {MAX_TRADES_PER_DAY}). No new zone orders today.")
        return False, f"max {MAX_TRADES_PER_DAY} trades per day reached"
    if len(my_orders()) + len(my_positions()) >= MAX_OPEN_TRADES:
        return False, "max open trades/orders reached"
    return market_ok(CTX["data"]["M15"].df, tick)


def update_watch(tick):
    """Confirm mode: choose the M15 zone to watch and tell Telegram about it."""
    setup = select_setup(tick, strict_ahead=False)
    w = _state["watch"]
    if setup is None:
        if w:
            log.info("Watch dropped (no valid setup any more)")
        _state["watch"] = None
        return
    if w and w.setup.zone.key == setup.zone.key:
        w.setup = setup
        return
    _state["watch"] = Watch(setup)
    z, d = setup.zone, mt5.symbol_info(SYMBOL).digits
    htf = ("inside " + ", ".join(setup.htf)) if setup.htf else "no HTF overlap"
    note("zone", f"watching {setup.side} zone {z.bottom:.{d}f}-{z.top:.{d}f}, waiting for price to reach it")
    tg_once(("watch", z.key),
            f"👀 WATCHING {setup.side}: M15 {z.kind} {z.bottom:.{d}f}-{z.top:.{d}f} ({htf})\n"
            f"Waiting for price to enter the zone and an M5 break of structure "
            f"{'down' if setup.side == 'SELL' else 'up'}.\n"
            + "; ".join(struct_line(tf) for tf in ("H4", "H1")))


def on_new_m15_bar(blocked):
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    if info is None or tick is None:
        log.error("No symbol info/tick")
        return
    refresh_context()
    structure_alerts()
    log.info("Structure | %s", " | ".join(struct_line(tf) for tf in ("D1", "H4", "H1", "M15")))
    mg_arm()
    tr_on_new_bar()

    if ENTRY_MODE == "confirm":
        update_watch(tick)
        return

    now = time.time()
    for o in my_orders():
        if now - o.time_setup > PENDING_MAX_BARS * 900:
            cancel_pending(o, f"expired after {PENDING_MAX_BARS} bars")
    if blocked:
        note("zone", f"blocked: {blocked}")
        return
    ok, why = trade_checks(tick)
    if not ok:
        note("zone", f"blocked: {why}")
        return
    setup = select_setup(tick, strict_ahead=True)
    plan = build_limit_plan(setup, tick) if setup else None
    dup = dup_guard(plan.side, plan.entry, MAGIC) if plan else None
    if dup:
        note("zone", f"{plan.side} skipped (duplicate): {dup}")
        plan = None
    if plan and conflicts(plan.side, MAGIC):
        note("zone", f"{plan.side} skipped: another strategy holds the opposite direction")
        plan = None
    if plan and place_limit(plan, info, tick):
        _used_zones.add(setup.zone.key)


def on_new_m1_bar(blocked):
    try:
        sc_on_new_m1_bar(blocked)
    except Exception:
        log.exception("Scalper (M1) error")


def on_new_m5_bar(blocked):
    try:
        sc_on_new_m5_bar(blocked)
    except Exception:
        log.exception("Scalper error")
    try:
        tr_on_new_m5_bar()
    except Exception:
        log.exception("Trend pullback error")
    try:
        ns_on_new_m5_bar(blocked)
    except Exception:
        log.exception("New-strategy error")
    w = _state["watch"]
    if ENTRY_MODE != "confirm" or w is None:
        return
    if blocked:
        note("zone", f"blocked: {blocked}")
        return
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    if info is None or tick is None:
        return
    ok, why = trade_checks(tick)
    if not ok:
        note("zone", f"blocked: {why}")
        return

    m5 = get_rates("M5")
    n = SWING_N_BY_TF["M5"]
    events, _ = structure(m5, find_swings(m5, n), n)
    s = w.setup
    z, sell = s.zone, s.side == "SELL"
    a = CTX["data"]["M15"].atr
    highs, lows, closes = m5["high"].values, m5["low"].values, m5["close"].values

    start = max(0, len(m5) - WATCH_LOOKBACK_BARS)
    tap = ZONE_TAP_ATR * a
    touched = [i for i in range(start, len(m5)) if (highs[i] >= z.bottom - tap if sell else lows[i] <= z.top + tap)]
    if not touched:
        note("zone", f"watching {s.side} zone {z.bottom:.2f}-{z.top:.2f}: price {tick.bid:.2f} has not reached it yet")
        return
    entered = touched[0]
    after = slice(entered, len(m5))
    failed = closes[after].max() > z.top if sell else closes[after].min() < z.bottom
    if failed:
        tg(f"❌ ZONE FAILED: M5 closed {'above' if sell else 'below'} the M15 {z.kind} "
           f"{z.bottom:.2f}-{z.top:.2f}. No {s.side.lower()} from this zone.")
        note("zone", f"zone {z.bottom:.1f}-{z.top:.1f} failed (price closed through it)")
        _used_zones.add(z.key)
        _state["watch"] = None
        return
    extreme = float(highs[after].max() if sell else lows[after].min())
    price = tick.bid if sell else tick.ask
    if (sell and price < z.bottom - CHASE_ATR * a) or (not sell and price > z.top + CHASE_ATR * a):
        note("zone", "price already ran too far from the zone, not chasing")
        return
    if not w.entered_alerted:
        w.entered_alerted = True
        tg(f"📍 PRICE IN ZONE ({s.side} setup): M15 {z.kind} {z.bottom:.2f}-{z.top:.2f}. "
           f"Waiting for an M5 break of structure {'down' if sell else 'up'}.")

    want = -1 if sell else 1
    trig = [e for e in events if e.direction == want and e.idx > entered
            and e.idx >= len(m5) - 2 and e.idx not in w.attempted]
    if not trig:
        note("zone", f"price is in the {s.side} zone, waiting for an M5 break of structure "
                     f"{'down' if sell else 'up'}")
        return
    e = trig[-1]
    w.attempted.add(e.idx)
    text = f"M5 {e.kind} {'down' if sell else 'up'} (closed beyond {e.level:.2f})"
    plan = build_confirm_plan(s, tick, extreme, text)
    if plan and ZN_LEVEL_FILTER:
        label, gap = level_ahead(plan.side, plan.entry, ZN_LEVEL_ATR * a)
        if label:
            note("zone", f"{plan.side} skipped: {label} is only {gap:.1f} pts ahead")
            plan = None
    dup = dup_guard(plan.side, plan.entry, MAGIC) if plan else None
    if dup:
        note("zone", f"{plan.side} skipped (duplicate): {dup}")
        plan = None
    if plan and conflicts(plan.side, MAGIC):
        note("zone", f"{plan.side} skipped: another strategy holds the opposite direction")
        plan = None
    if plan and place_market(plan, info, tick):
        note("zone", f"{s.side} order sent")
        _used_zones.add(z.key)
        _state["watch"] = None


# ----------------------------- COORDINATION ---------------------------------
def exposure_sides(magics):
    """Directions currently held (positions or pending orders) by the given strategies."""
    sides = set()
    for p in (mt5.positions_get(symbol=SYMBOL) or []):
        if p.magic in magics:
            sides.add("BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL")
    for o in (mt5.orders_get(symbol=SYMBOL) or []):
        if o.magic in magics:
            sides.add("BUY" if o.type == mt5.ORDER_TYPE_BUY_LIMIT else "SELL")
    return sides


def conflicts(side, own_magic):
    """True if another strategy holds the opposite direction (never, when strategies are independent)."""
    if STRATEGIES_INDEPENDENT:
        return False
    others = tuple(m for m in ALL_MAGICS if m != own_magic)
    return ("SELL" if side == "BUY" else "BUY") in exposure_sides(others)


# ----------------------------- TREND RIDER ----------------------------------
def tr_positions():
    return [p for p in (mt5.positions_get(symbol=SYMBOL) or []) if p.magic == TR_MAGIC]


def tr_net_today():
    """Realized result today of the trend rider plus the floating result of its open trades."""
    deals = [d for d in (mt5.history_deals_get(day_start_utc(), day_end_utc()) or []) if d.magic == TR_MAGIC]
    realized = sum(d.profit + d.commission + d.swap for d in deals)
    return realized + sum(p.profit + p.swap for p in tr_positions())


def tf_trend_dir(tf):
    """(direction, text): +1/-1 when price made a clear one-way move over the lookback, else 0."""
    d = CTX["data"].get(tf)
    if d is None:
        return 0, f"{tf}: no data"
    n = TR_TREND_BARS[tf]
    closes = d.df["close"].iloc[-(n + 1):]
    if len(closes) < n + 1:
        return 0, f"{tf}: not enough data"
    change = float(closes.iloc[-1] - closes.iloc[0])
    path = float(closes.diff().abs().sum())
    er = abs(change) / path if path > 0 else 0.0
    move_atr = abs(change) / d.atr if d.atr > 0 else 0.0
    direction = (1 if change > 0 else -1) if (er >= TR_MIN_ER and move_atr >= TR_MIN_MOVE_ATR) else 0
    word = {1: "UP", -1: "DOWN", 0: "no clear one-way move"}[direction]
    return direction, f"{tf} ER {er:.2f}, move {change:+.1f} ({move_atr:.1f} ATR) {word}"


def bollinger(close):
    """(mid, upper, lower) Series of Bollinger bands."""
    mid = close.rolling(BB_PERIOD).mean()
    sd = close.rolling(BB_PERIOD).std(ddof=0)
    return mid, mid + BB_STD * sd, mid - BB_STD * sd


def bands_widening(df):
    """(bool, text): is the band width now clearly larger than BB_WIDEN_BARS bars ago?"""
    _, up, lo = bollinger(df["close"])
    w = (up - lo).dropna()
    if len(w) <= BB_WIDEN_BARS:
        return False, "not enough data"
    now, before = float(w.iloc[-1]), float(w.iloc[-1 - BB_WIDEN_BARS])
    return (before > 0 and now >= BB_WIDEN_RATIO * before), f"width {now:.1f} vs {before:.1f} {BB_WIDEN_BARS} bars ago"


def dup_guard(side, price, own_magic):
    """Text if ANOTHER strategy already holds the same side (open trade or pending order) within DUP_ATR of price."""
    if not DUP_GUARD or "M15" not in CTX["data"]:
        return None
    tol = DUP_ATR * CTX["data"]["M15"].atr
    for p in (mt5.positions_get(symbol=SYMBOL) or []):
        if p.magic in ALL_MAGICS and p.magic != own_magic:
            if (side == "BUY") == (p.type == mt5.POSITION_TYPE_BUY) and abs(p.price_open - price) <= tol:
                return f"{STRATEGY_NAME.get(p.magic, '?')} already holds a {side} @ {p.price_open:.2f}"
    for o in (mt5.orders_get(symbol=SYMBOL) or []):
        if o.magic in ALL_MAGICS and o.magic != own_magic:
            o_side = "BUY" if o.type == mt5.ORDER_TYPE_BUY_LIMIT else "SELL" if o.type == mt5.ORDER_TYPE_SELL_LIMIT else None
            if o_side == side and abs(o.price_open - price) <= tol:
                return f"{STRATEGY_NAME.get(o.magic, '?')} already has a {side} order @ {o.price_open:.2f}"
    return None


def level_ahead(side, price, reach, now=None):
    """Nearest opposing barrier between price and price +/- reach: resistance above a BUY, support below a SELL.
    Returns (label, gap) or (None, None)."""
    ns_refresh_cache()
    best = (None, None)
    for kind, lvl, label in barrier_levels(now or datetime.now(timezone.utc)):
        if side == "BUY" and kind == "resistance" and price <= lvl <= price + reach:
            gap = lvl - price
        elif side == "SELL" and kind == "support" and price - reach <= lvl <= price:
            gap = price - lvl
        else:
            continue
        if best[1] is None or gap < best[1]:
            best = (label, gap)
    return best


def tr_m15_agrees(direction):
    """(ok, text): does the M15 chart support the trend direction?"""
    d = CTX["data"]["M15"]
    if TR_M15_MODE == "structure":
        return d.trend == direction, f"M15 structure is {BIAS[d.trend]}"
    close = d.df["close"]
    f = float(close.ewm(span=TR_EMA_FAST, adjust=False).mean().iloc[-1])
    sl = float(close.ewm(span=TR_EMA_SLOW, adjust=False).mean().iloc[-1])
    px = float(close.iloc[-1])
    ok = px > max(f, sl) if direction > 0 else px < min(f, sl)
    return ok, f"M15 close {px:.1f} vs EMA{TR_EMA_FAST} {f:.1f} / EMA{TR_EMA_SLOW} {sl:.1f}"


def tr_direction():
    """Clear one-way market: H1 made a one-way move, H1 structure agrees and the M15 chart agrees."""
    d1, t1 = tf_trend_dir("H1")
    text = t1
    if TR_USE_H4:
        d4, t4 = tf_trend_dir("H4")
        text = f"{t1}; {t4}"
        if d1 == 0 or d1 != d4:
            return 0, text
    if d1 == 0:
        return 0, text
    for tf in (("H1", "H4") if TR_USE_H4 else ("H1",)):
        if CTX["data"][tf].trend != d1:
            return 0, f"{text}; {tf} structure is {BIAS[CTX['data'][tf].trend]}"
    ok, mtxt = tr_m15_agrees(d1)
    if not ok:
        return 0, f"{text}; {mtxt}"
    return d1, text


def tr_risk_of(p, atr):
    c = getattr(p, "comment", "") or ""
    if c.startswith("tr"):
        try:
            return float(c[2:])
        except ValueError:
            pass
    return abs(p.price_open - p.sl) if p.sl else TR_SL_ATR * atr


def tr_risk_free(p):
    return p.sl >= p.price_open if p.type == mt5.POSITION_TYPE_BUY else (p.sl != 0 and p.sl <= p.price_open)


def tr_on_new_bar():
    """Every new M15 bar: judge the trend; on a fresh M15 BOS/CHoCH in the trend direction, try to enter."""
    if not _tr["active"] or "M15" not in CTX["data"]:
        return
    direction, text = tr_direction()
    _tr["dir"], _tr["why"] = direction, text
    log.info("Trend rider | %s | %s", {1: "UP", -1: "DOWN", 0: "no clear trend"}[direction], text)
    if direction == 0:
        note("trend", f"no clear one-way market ({text})")
        return
    word = "UP" if direction > 0 else "DOWN"
    tg_once(("tr_trend", direction), f"🚀 CLEAR ONE-WAY MARKET ({word}): trend rider is active.\n{text}")
    m15 = CTX["data"]["M15"]
    if not TR_BREAKOUT_ENTRY:
        note("trend", f"market is trending {word}: waiting for a pullback entry (breakout entries are off)")
        return
    fresh = [e for e in m15.events if e.direction == direction and e.idx >= len(m15.df) - 1]
    if not fresh:
        note("trend", f"market is trending {word}, waiting for the next M15 BOS/CHoCH {word.lower()}")
        return
    e = fresh[-1]
    key = (int(m15.df["time"].iloc[e.idx].timestamp()), e.kind, e.direction)
    if key == _tr["last_event"]:
        return
    _tr["last_event"] = key
    if tr_try_enter(direction, f"M15 {e.kind} {'up' if direction > 0 else 'down'} (closed beyond {e.level:.2f})"):
        _tr["last_pullback"] = time.time()


def tr_try_enter(direction, trigger):
    side = "BUY" if direction > 0 else "SELL"
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    if info is None or tick is None:
        return
    pos = tr_positions()
    if pos:
        if any((p.type == mt5.POSITION_TYPE_BUY) != (direction > 0) for p in pos):
            return
        if len(pos) >= TR_MAX_POSITIONS:
            note("trend", f"already {len(pos)} trend positions (max {TR_MAX_POSITIONS})")
            return
        if not all(tr_risk_free(p) for p in pos):
            note("trend", "not adding yet: open trend trades are not at breakeven")
            return

    if Path(KILL_FILE).exists():
        return
    if combined_pnl() <= -COMBINED_DAILY_LOSS:
        tg_once("combined", f"⛔ Combined daily loss limit ({COMBINED_DAILY_LOSS:.0f}) reached. No new orders today.")
        note("trend", "blocked: combined daily loss limit")
        return
    if tr_net_today() <= -TR_MAX_LOSS:
        tg_once("tr_halt", f"⛔ Trend rider hit its daily loss cap ({TR_MAX_LOSS:.0f}). Stopped for today.")
        note("trend", "blocked: trend daily loss cap reached")
        return
    blocked, why = news_blocked()
    if blocked:
        note("trend", f"blocked by news: {why}")
        return
    ok, why = market_ok(CTX["data"]["M15"].df, tick)
    if not ok:
        note("trend", f"blocked: {why}")
        return
    if not STRATEGIES_INDEPENDENT and mg_positions():
        note("trend", "blocked: basket is open")
        return
    if conflicts(side, TR_MAGIC):
        note("trend", f"{side} skipped: another strategy holds the opposite direction")
        return

    atr = CTX["data"]["M15"].atr
    price = tick.ask if side == "BUY" else tick.bid
    dist = TR_SL_ATR * atr
    sign = 1 if side == "BUY" else -1
    d = info.digits
    sl = round(price - sign * dist, d)
    tp = round(price + sign * TR_TP_R * dist, d) if TR_TP_R > 0 else 0.0
    min_dist = info.trade_stops_level * info.point
    if dist < min_dist or (tp and abs(tp - price) < min_dist):
        note("trend", "skipped: stop/target closer than the broker minimum")
        return
    if TR_MAX_EXT_ATR:
        close15 = CTX["data"]["M15"].df["close"]
        ema20 = float(close15.ewm(span=TR_EMA_FAST, adjust=False).mean().iloc[-1])
        ext = (price - ema20) / atr if side == "BUY" else (ema20 - price) / atr
        if ext > TR_MAX_EXT_ATR:
            note("trend", f"{side} skipped: price is {ext:.1f} ATR from the EMA{TR_EMA_FAST} (max {TR_MAX_EXT_ATR}), "
                          f"too extended, would be chasing")
            return
    if TR_LEVEL_FILTER:
        reach = max(TR_LEVEL_ATR * atr, TR_ROOM_R * dist)
        label, gap = level_ahead(side, price, reach)
        if label:
            note("trend", f"{side} skipped: {label} is only {gap:.1f} pts ahead (need {reach:.1f} of room)")
            return
    dup = dup_guard(side, price, TR_MAGIC)
    if dup:
        note("trend", f"{side} skipped (duplicate): {dup}")
        return
    ppu = value_per_point(price, info)
    risk_amt = dist * ppu * TR_LOT
    if risk_amt > TR_MAX_RISK_PER_TRADE:
        note("trend", f"skipped: stop {dist:.1f} pts would risk {risk_amt:.2f} (cap {TR_MAX_RISK_PER_TRADE:.0f})")
        return
    open_risk = sum(max(0.0, (p.price_open - p.sl) if p.type == mt5.POSITION_TYPE_BUY else (p.sl - p.price_open))
                    * p.volume * ppu for p in pos if p.sl)
    if open_risk + risk_amt > TR_MAX_LOSS:
        note("trend", f"skipped: total open risk would exceed {TR_MAX_LOSS:.0f}")
        return

    cur = mt5.account_info().currency
    n = len(pos) + 1
    msg = (
        f"{'🚀 TREND ENTRY' if n == 1 else f'➕ TREND ADD #{n}'}: {side} {SYMBOL} {TR_LOT} lots @ {price:.{d}f}\n"
        f"SL {sl:.{d}f} ({dist:.1f} pts, risk ~ {risk_amt:.2f} {cur}) | TP {tp:.{d}f}"
        + (f" ({TR_TP_R:.0f}R)" if tp else " (none)") + "\n"
        f"Trigger: {trigger}\n"
        f"Then: SL to breakeven at +{TR_BE_R:.0f}R, trailing {TR_TRAIL_ATR} ATR behind. "
        f"Positions: {n}/{TR_MAX_POSITIONS}\n{_tr['why']}"
    )
    if DRY_RUN:
        log.info("[DRY] would send trend %s", side)
        tg(msg)
        return True
    res = send_deal(side, TR_LOT, price, sl, tp, TR_MAGIC, f"tr{dist:.2f}")
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("Trend order failed: %s", res if res else mt5.last_error())
        tg(f"⚠️ TREND ORDER FAILED: {side} @ {price:.{d}f} (see bot log)")
        return
    note("trend", f"{side} trend order sent")
    tg(msg + f"\nTicket {res.order}")
    return True


def tr_on_new_m5_bar():
    """Pullback entry: in a clear trend, buy a dip to the M15 EMA20 / a demand zone (sell a rally to the EMA20 /
    a supply zone) once the M5 candle turns back in the trend direction."""
    direction = _tr["dir"]
    if not (_tr["active"] and TR_PULLBACK and direction and "M15" in CTX["data"]):
        return
    if time.time() - _tr["last_pullback"] < TR_PULLBACK_COOLDOWN_MIN * 60:
        return
    m5 = get_rates("M5")
    m15 = CTX["data"]["M15"]
    close15 = m15.df["close"]
    ema20 = float(close15.ewm(span=TR_EMA_FAST, adjust=False).mean().iloc[-1])
    ema50 = float(close15.ewm(span=TR_EMA_SLOW, adjust=False).mean().iloc[-1])
    tol = TR_PULLBACK_ATR * m15.atr
    recent, bar, prev = m5.iloc[-TR_PULLBACK_BARS:], m5.iloc[-1], m5.iloc[-2]
    buy = direction > 0
    word = "UP" if buy else "DOWN"
    if buy:
        extreme = float(recent["low"].min())
        touched_ema = extreme <= ema20 + tol
        touched_zone = any(z.kind == "demand" and extreme <= z.top + tol and float(bar["close"]) > z.bottom
                           for z in m15.zones)
        holding = float(bar["close"]) > ema50
        turned = float(bar["close"]) > float(bar["open"]) and float(bar["close"]) > float(prev["high"])
    else:
        extreme = float(recent["high"].max())
        touched_ema = extreme >= ema20 - tol
        touched_zone = any(z.kind == "supply" and extreme >= z.bottom - tol and float(bar["close"]) < z.top
                           for z in m15.zones)
        holding = float(bar["close"]) < ema50
        turned = float(bar["close"]) < float(bar["open"]) and float(bar["close"]) < float(prev["low"])
    if not (touched_ema or touched_zone):
        note("trend", f"market is trending {word}: waiting for a new M15 BOS, or a pullback to the "
                      f"EMA{TR_EMA_FAST} ({ema20:.1f}) or a {'demand' if buy else 'supply'} zone")
        return
    if not holding:
        note("trend", f"pullback went through the EMA{TR_EMA_SLOW} ({ema50:.1f}), trend {word} may be over")
        return
    if not turned:
        note("trend", f"pullback to the {'EMA/zone' if touched_ema else 'zone'} seen, waiting for the M5 candle "
                      f"to turn {'up' if buy else 'down'}")
        return
    what = f"EMA{TR_EMA_FAST} {ema20:.1f}" if touched_ema else "M15 zone"
    if tr_try_enter(direction, f"pullback to {what}, M5 turned {'up' if buy else 'down'} "
                               f"(closed {float(bar['close']):.2f})"):
        _tr["last_pullback"] = time.time()


def tr_track(pos):
    """Report each trend position when it closes (SL / TP / bot)."""
    cur = {p.ticket: p for p in pos}
    for t, p in _tr["prev"].items():
        if t not in cur:
            _tr["closing"][t] = [p, 0]
    for t in list(_tr["closing"]):
        p, tries = _tr["closing"][t]
        deals = mt5.history_deals_get(position=t) or []
        out = [d for d in deals if d.entry == mt5.DEAL_ENTRY_OUT]
        if out or tries >= 6:
            side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
            if out:
                net = sum(d.profit + d.commission + d.swap for d in deals)
                why = _close_reason.pop(t, None) or deal_reason(out[-1])
                tg(f"{'💰' if net >= 0 else '🔻'} TREND POSITION CLOSED: {side} {SYMBOL} @ {out[-1].price:.2f}\n"
                   f"Reason: {why} | Result: {net:+.2f} {mt5.account_info().currency}")
            else:
                tg(f"TREND POSITION CLOSED: {side} {SYMBOL} ticket {t} (details not available yet)")
            _tr["alert_sl"].pop(t, None)
            del _tr["closing"][t]
        else:
            _tr["closing"][t][1] += 1
    _tr["prev"] = cur


def tr_manage():
    """Every poll: loss cap, news / H1-flip exits, breakeven and trailing stop."""
    if not _tr["active"]:
        return
    pos = sorted(tr_positions(), key=lambda p: p.time)
    tr_track(pos)
    if not pos or "M15" not in CTX["data"]:
        return
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    if info is None or tick is None:
        return
    long_side = pos[0].type == mt5.POSITION_TYPE_BUY

    def close_all(why):
        tg(f"🏁 Closing trend positions ({len(pos)}): {why}")
        for p in pos:
            close_position(p, why)

    net = tr_net_today()
    if net <= -TR_MAX_LOSS:
        tg_once("tr_halt", f"⛔ Trend rider hit its daily loss cap ({TR_MAX_LOSS:.0f}). Stopped for today.")
        close_all(f"strategy loss cap ({net:+.2f})")
        return
    if NEWS_FILTER and refresh_news():
        hit = news_near(NEWS_CLOSE_BEFORE_MIN, 0)
        if hit:
            close_all(f"news: {hit}")
            return
    if TR_EXIT_ON_H1_FLIP and "H1" in CTX["data"] and CTX["data"]["H1"].trend == (-1 if long_side else 1):
        close_all("H1 structure turned against the trade")
        return

    atr = CTX["data"]["M15"].atr
    min_dist = info.trade_stops_level * info.point
    d = info.digits
    for p in pos:
        buy = p.type == mt5.POSITION_TYPE_BUY
        price = tick.bid if buy else tick.ask
        risk = tr_risk_of(p, atr)
        gained = (price - p.price_open) if buy else (p.price_open - price)
        floor = p.price_open + (TR_BE_BUFFER if buy else -TR_BE_BUFFER)
        if not tr_risk_free(p):
            if gained < TR_BE_R * risk:
                continue
            new_sl, label = floor, "BREAKEVEN"
        else:
            trail = price - TR_TRAIL_ATR * atr if buy else price + TR_TRAIL_ATR * atr
            new_sl = max(trail, floor) if buy else min(trail, floor)
            label = "TRAILING STOP"
            if (buy and new_sl <= p.sl + TR_TRAIL_STEP) or (not buy and new_sl >= p.sl - TR_TRAIL_STEP):
                continue
        new_sl = round(new_sl, d)
        if ((price - new_sl) if buy else (new_sl - price)) < min_dist:
            continue
        if DRY_RUN:
            continue
        res = mt5.order_send({"action": mt5.TRADE_ACTION_SLTP, "symbol": SYMBOL, "position": p.ticket,
                              "sl": new_sl, "tp": p.tp, "magic": TR_MAGIC})
        if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
            log.error("Trend SL update failed: %s", res if res else mt5.last_error())
            continue
        last = _tr["alert_sl"].get(p.ticket)
        if label == "BREAKEVEN" or last is None or abs(new_sl - last) >= TR_ALERT_STEP:
            _tr["alert_sl"][p.ticket] = new_sl
            tg(f"🔒 TREND {label}: {'BUY' if buy else 'SELL'} {p.volume} @ {p.price_open:.{d}f} -> SL {new_sl:.{d}f} "
               f"(profit so far {p.profit:+.2f} {mt5.account_info().currency})")


def tr_status():
    if not TREND_ENABLED:
        return "off"
    if not _tr["active"]:
        return "off (account is not a hedging account)"
    pos = tr_positions()
    if pos:
        side = "BUY" if pos[0].type == mt5.POSITION_TYPE_BUY else "SELL"
        return f"{side} {len(pos)}/{TR_MAX_POSITIONS} positions, net {sum(p.profit + p.swap for p in pos):+.2f}"
    if _tr["dir"]:
        return f"trend {'UP' if _tr['dir'] > 0 else 'DOWN'} is clear, waiting for the next M15 BOS"
    return "idle"


# ----------------------------- MOMENTUM SCALPER (strategy 4) ----------------
_sc = {"active": False, "score": 0, "text": "", "prev": {}, "closing": {}, "last_close": 0.0}
_ARROW = {1: "▲", -1: "▼", 0: "–"}


def sc_positions():
    return [p for p in (mt5.positions_get(symbol=SYMBOL) or []) if p.magic == SC_MAGIC]


def sc_trades_today():
    deals = [d for d in (mt5.history_deals_get(day_start_utc(), day_end_utc()) or []) if d.magic == SC_MAGIC]
    return sum(1 for d in deals if d.entry == mt5.DEAL_ENTRY_IN)


def sc_net_today():
    """Realized result today of the scalper plus the floating result of its open trade."""
    pnl, _ = daily_stats(SC_MAGIC)
    return pnl + sum(p.profit + p.swap for p in sc_positions())


def session_vwap(df):
    """Volume-weighted average price since 00:00 UTC, using tick volume (broker tick count, not real volume)."""
    day = df["time"].iloc[-1].normalize()
    part = df[df["time"] >= day]
    vol = part["tick_volume"].astype(float)
    if len(part) < 3 or float(vol.sum()) <= 0:
        return None
    typical = (part["high"] + part["low"] + part["close"]) / 3
    return float((typical * vol).sum() / vol.sum())


def rel_volume(df):
    """Tick volume of the last closed bar divided by the average of the 20 bars before it."""
    vol = df["tick_volume"].astype(float)
    base = float(vol.iloc[-21:-1].mean())
    return float(vol.iloc[-1]) / base if base > 0 else 0.0


def volume_pressure(df, bars):
    """-1..+1: share of recent tick volume that traded in up-candles minus down-candles."""
    last = df.iloc[-bars:]
    up = (last["close"] > last["open"]).astype(int)
    down = (last["close"] < last["open"]).astype(int)
    vol = last["tick_volume"].astype(float)
    total = float(vol.sum())
    return float(((up - down) * vol).sum()) / total if total > 0 else 0.0


def sc_votes(m5):
    """Five trend votes, each +1 (up), -1 (down) or 0. Returns (list of (label, vote), score)."""
    d = CTX["data"]
    m15 = d["M15"].df
    ema_f = m15["close"].ewm(span=SC_EMA_FAST, adjust=False).mean()
    ema_s = m15["close"].ewm(span=SC_EMA_SLOW, adjust=False).mean()
    f, s = float(ema_f.iloc[-1]), float(ema_s.iloc[-1])
    slope, last = f - float(ema_f.iloc[-4]), float(m15["close"].iloc[-1])
    ema_vote = 1 if (f > s and slope > 0 and last > f) else -1 if (f < s and slope < 0 and last < f) else 0
    vw = session_vwap(m5)
    px = float(m5["close"].iloc[-1])
    vwap_vote = 0 if vw is None else (1 if px > vw else -1 if px < vw else 0)
    press = volume_pressure(m5, SC_VOL_PRESSURE_BARS)
    vol_vote = 1 if press >= SC_VOL_PRESSURE_MIN else -1 if press <= -SC_VOL_PRESSURE_MIN else 0
    votes = [("M15 structure", d["M15"].trend), ("H1 structure", d["H1"].trend), ("EMA", ema_vote),
             ("VWAP", vwap_vote), ("Volume", vol_vote)]
    return votes, sum(v for _, v in votes)


def sc_status():
    if not SCALP_ENABLED:
        return "off"
    if not _sc["active"]:
        return "off (account is not a hedging account)"
    pos = sc_positions()
    if pos:
        side = "BUY" if pos[0].type == mt5.POSITION_TYPE_BUY else "SELL"
        return f"{side} open, net {sum(p.profit + p.swap for p in pos):+.2f}"
    return f"watching, trend votes {_sc['text'] or 'n/a'}"


def sc_on_new_m5_bar(blocked):
    sc_scan(blocked, "M5")


def sc_on_new_m1_bar(blocked):
    if SC_M1_TRIGGER:
        sc_scan(blocked, "M1")


def sc_scan(blocked, trig="M5"):
    """On a new M5 or M1 bar: read the trend votes (M15/H1/EMA/VWAP/volume); when the trigger bar (M5 or M1) is a
    volume-backed breakout in that direction, scalp. Whichever trigger fires first trades; one scalp at a time."""
    if not _sc["active"] or "M15" not in CTX["data"]:
        return
    m5 = get_rates("M5")
    votes, score = sc_votes(m5)
    _sc["score"] = score
    _sc["text"] = f"{score:+d}/5 [" + " ".join(f"{k} {_ARROW[v]}" for k, v in votes) + "]"

    if blocked:
        note("scalp", f"blocked: {blocked}")
        return
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    if info is None or tick is None:
        return
    ok, why = market_ok(CTX["data"]["M15"].df, tick)
    if not ok:
        note("scalp", f"blocked: {why}")
        return
    net = sc_net_today()
    _, streak = daily_stats(SC_MAGIC)
    if net <= -SC_MAX_LOSS:
        tg_once("sc_halt", f"⛔ Scalper hit its daily loss cap ({SC_MAX_LOSS:.0f}). Stopped for today.")
        note("scalp", f"blocked: scalper daily loss cap reached ({net:+.2f})")
        return
    if streak >= SC_MAX_CONSECUTIVE_LOSSES:
        note("scalp", f"blocked: {streak} scalp losses in a row, done for today")
        return
    if combined_pnl() <= -COMBINED_DAILY_LOSS:
        note("scalp", "blocked: combined daily loss limit")
        return
    if sc_trades_today() >= SC_MAX_TRADES_PER_DAY:
        note("scalp", f"blocked: {SC_MAX_TRADES_PER_DAY} scalps already today")
        return
    if len(sc_positions()) >= SC_MAX_POSITIONS:
        note("scalp", "a scalp is open, waiting for its TP/SL")
        return
    wait = SC_COOLDOWN_MIN * 60 - (time.time() - _sc["last_close"])
    if wait > 0:
        note("scalp", f"cooling down after the last scalp ({wait / 60:.0f} min left)")
        return
    if not STRATEGIES_INDEPENDENT and mg_positions():
        note("scalp", "blocked: basket is open")
        return

    direction = 1 if score >= SC_MIN_SCORE else -1 if score <= -SC_MIN_SCORE else 0
    if direction == 0:
        note("scalp", f"no clear trend: votes {_sc['text']} (needs {SC_MIN_SCORE} the same way)")
        return
    side, word = ("BUY", "UP") if direction > 0 else ("SELL", "DOWN")

    trg = m5 if trig == "M5" else get_rates("M1")
    nb = SC_BREAK_BARS if trig == "M5" else SC_M1_BREAK_BARS
    need_rv = SC_REL_VOL if trig == "M5" else SC_M1_REL_VOL
    bar, prev = trg.iloc[-1], trg.iloc[-1 - nb:-1]
    rv = rel_volume(trg)
    broke = (float(bar["close"]) > float(prev["high"].max()) and float(bar["close"]) > float(bar["open"])) if direction > 0 \
        else (float(bar["close"]) < float(prev["low"].min()) and float(bar["close"]) < float(bar["open"]))
    ema5 = float(trg["close"].ewm(span=20, adjust=False).mean().iloc[-1])
    ext = abs(float(bar["close"]) - ema5) / max(atr(trg), 1e-9)
    if not broke or rv < need_rv:
        note("scalp", f"trend {word} {_sc['text']}, waiting for a {trig} breakout bar "
                      f"(broke last {nb} bars: {'yes' if broke else 'no'}, "
                      f"volume x{rv:.1f}, needs x{need_rv:.1f})")
        return
    if ext > SC_MAX_EXT_ATR:
        note("scalp", f"trend {word} but price is stretched ({ext:.1f} ATR from the {trig} EMA), not chasing")
        return
    if SC_LEVEL_FILTER:
        ns_refresh_cache()
        px = tick.bid if side == "SELL" else tick.ask
        limit, near = SC_LEVEL_ATR * CTX["data"]["M15"].atr, None
        for kind, lvl, label in barrier_levels(datetime.now(timezone.utc)):
            gap = (px - lvl) if (side == "SELL" and kind == "support") else (lvl - px) if (side == "BUY" and kind == "resistance") else -1
            if 0 <= gap < limit and (near is None or gap < near[0]):
                near = (gap, label)
        if near:
            note("scalp", f"{side} skipped: only {near[0]:.1f} pts from {near[1]} "
                          f"({'support' if side == 'SELL' else 'resistance'}), not {'selling into support' if side == 'SELL' else 'buying into resistance'}")
            return
    if SC_BB_FILTER:
        tol = SC_BB_TOUCH_ATR * CTX["data"]["M15"].atr
        px = tick.ask if side == "BUY" else tick.bid
        for tf in SC_BB_TFS:
            _, up, lo = bollinger(CTX["data"][tf].df["close"])
            u, lw = float(up.iloc[-1]), float(lo.iloc[-1])
            if side == "BUY" and px >= u - tol:
                note("scalp", f"BUY skipped: price {px:.2f} is at/above the {tf} upper Bollinger band ({u:.2f}), not buying the top")
                return
            if side == "SELL" and px <= lw + tol:
                note("scalp", f"SELL skipped: price {px:.2f} is at/below the {tf} lower Bollinger band ({lw:.2f}), not selling the bottom")
                return
    if conflicts(side, SC_MAGIC):
        note("scalp", f"{side} skipped: another strategy holds the opposite direction")
        return

    price = tick.ask if side == "BUY" else tick.bid
    dup = dup_guard(side, price, SC_MAGIC)
    if dup:
        note("scalp", f"{side} skipped (duplicate): {dup}")
        return
    ppu = value_per_point(price, info)
    tp_dist = SC_TP_MONEY / (ppu * SC_LOT)
    sl_dist = SC_SL_MONEY / (ppu * SC_LOT)
    min_dist = info.trade_stops_level * info.point
    spread = tick.ask - tick.bid
    if tp_dist < min_dist or sl_dist < min_dist:
        note("scalp", f"skipped: TP/SL distance {min(tp_dist, sl_dist):.2f} is below the broker minimum {min_dist:.2f}")
        return
    if spread > SC_MAX_SPREAD_FRAC * tp_dist:
        note("scalp", f"skipped: spread {spread:.2f} is more than {SC_MAX_SPREAD_FRAC:.0%} of the {tp_dist:.1f}-pt target")
        return
    sign = 1 if side == "BUY" else -1
    d = info.digits
    sl, tp = round(price - sign * sl_dist, d), round(price + sign * tp_dist, d)
    if SC_TP_LEVEL_CHECK:
        ns_refresh_cache()
        buf, hit = SC_TP_LEVEL_ATR * CTX["data"]["M15"].atr, None
        for kind, lvl, label in barrier_levels(datetime.now(timezone.utc)):
            if side == "SELL" and kind == "support" and tp - buf <= lvl <= price:
                gap = price - lvl
            elif side == "BUY" and kind == "resistance" and price <= lvl <= tp + buf:
                gap = lvl - price
            else:
                continue
            if hit is None or gap < hit[0]:
                hit = (gap, label)
        if hit:
            note("scalp", f"{side} skipped: {hit[1]} is {hit[0]:.1f} pts away, inside the {tp_dist:.1f}-pt target "
                          f"(TP {tp:.2f}); price would likely turn there before the target fills")
            return
    cur = mt5.account_info().currency
    msg = (f"⚡ SCALP {side} {SYMBOL} {SC_LOT} lots @ {price:.{d}f}\n"
           f"TP {tp:.{d}f} (+{SC_TP_MONEY:.0f} {cur}, {tp_dist:.1f} pts) | SL {sl:.{d}f} (-{SC_SL_MONEY:.0f} {cur}, {sl_dist:.1f} pts)\n"
           f"Trend {word}: votes {_sc['text']}\n"
           f"Trigger ({trig}): {trig} close beyond the last {nb} bars with volume x{rv:.1f} of average")
    if DRY_RUN:
        log.info("[DRY] would send scalp %s", side)
        tg(msg)
        note("scalp", f"{side} scalp (dry run)")
        _sc["last_close"] = time.time()           # so a dry run does not alert on every bar
        return
    res = send_deal(side, SC_LOT, price, sl, tp, SC_MAGIC, f"sc_{trig.lower()}")
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("Scalp order failed: %s", res if res else mt5.last_error())
        tg(f"⚠️ SCALP ORDER FAILED: {side} @ {price:.{d}f} (see bot log)")
        return
    note("scalp", f"{side} scalp sent")
    tg(msg + f"\nTicket {res.order}")


def sc_track(pos):
    """Report each scalp when it closes (TP / SL / bot) and start the cooldown."""
    cur = {p.ticket: p for p in pos}
    for t, p in _sc["prev"].items():
        if t not in cur:
            _sc["closing"][t] = [p, 0]
    for t in list(_sc["closing"]):
        p, tries = _sc["closing"][t]
        deals = mt5.history_deals_get(position=t) or []
        out = [d for d in deals if d.entry == mt5.DEAL_ENTRY_OUT]
        if out or tries >= 6:
            side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
            if out:
                net = sum(d.profit + d.commission + d.swap for d in deals)
                why = _close_reason.pop(t, None) or deal_reason(out[-1])
                tg(f"{'💰' if net >= 0 else '🔻'} SCALP CLOSED: {side} {SYMBOL} @ {out[-1].price:.2f}\n"
                   f"Reason: {why} | Result: {net:+.2f} {mt5.account_info().currency}")
            else:
                tg(f"SCALP CLOSED: {side} {SYMBOL} ticket {t} (details not available yet)")
            _sc["last_close"] = time.time()
            del _sc["closing"][t]
        else:
            _sc["closing"][t][1] += 1
    _sc["prev"] = cur


def sc_manage():
    """Every poll: report closes; close early before news or when the daily loss cap is hit."""
    if not _sc["active"]:
        return
    pos = sc_positions()
    sc_track(pos)
    if not pos:
        return
    if NEWS_FILTER and refresh_news():
        hit = news_near(NEWS_CLOSE_BEFORE_MIN, 0)
        if hit:
            tg(f"🏁 Closing scalp before news: {hit}")
            for p in pos:
                close_position(p, f"news: {hit}")
            return
    if sc_net_today() <= -SC_MAX_LOSS:
        tg_once("sc_halt", f"⛔ Scalper hit its daily loss cap ({SC_MAX_LOSS:.0f}). Stopped for today.")
        for p in pos:
            close_position(p, "scalper daily loss cap")


# ----------------------------- NEW INDEPENDENT STRATEGIES (v5) --------------
#   ZoneSweep : sweep-and-reject at M15 supply/demand zones
#   LiqSweep  : sweep-and-reject at liquidity levels (equal highs/lows, previous-day high/low, Asia range)
#   Retest    : break-and-retest of a broken swing level
# Each has its own magic number, on/off switch, loss limits, cooldown and report line. They never look at
# what any other strategy holds.
NS_INFO = {
    "ZoneSweep": {"magic": ZS_MAGIC, "code": "zs", "key": "zonesweep", "enabled": ZONESWEEP_ENABLED},
    "LiqSweep": {"magic": LS_MAGIC, "code": "ls", "key": "liqsweep", "enabled": LIQSWEEP_ENABLED},
    "Retest": {"magic": RT_MAGIC, "code": "rt", "key": "retest", "enabled": RETEST_ENABLED},
    "FVG": {"magic": FVG_MAGIC, "code": "fv", "key": "fvg", "enabled": FVG_ENABLED},
    "BBRev": {"magic": BBR_MAGIC, "code": "bb", "key": "bbrev", "enabled": BBREV_ENABLED},
}
_ns = {n: {"active": False, "prev": {}, "closing": {}, "last_close": 0.0, "used": set()} for n in NS_INFO}
_ns_cache = {"stamp": None, "broken": [], "eq": [], "swing": [], "trail": []}


def ns_positions(name):
    magic = NS_INFO[name]["magic"]
    return [p for p in (mt5.positions_get(symbol=SYMBOL) or []) if p.magic == magic]


def ns_trades_today(name):
    magic = NS_INFO[name]["magic"]
    deals = [d for d in (mt5.history_deals_get(day_start_utc(), day_end_utc()) or []) if d.magic == magic]
    return sum(1 for d in deals if d.entry == mt5.DEAL_ENTRY_IN)


def ns_net_today(name):
    """Realized result today plus the floating result of the strategy's open trade."""
    pnl, _ = daily_stats(NS_INFO[name]["magic"])
    return pnl + sum(p.profit + p.swap for p in ns_positions(name))


def ns_status(name):
    if not NS_INFO[name]["enabled"]:
        return "off"
    if not _ns[name]["active"]:
        return "off (account is not a hedging account)"
    pos = ns_positions(name)
    if pos:
        side = "BUY" if pos[0].type == mt5.POSITION_TYPE_BUY else "SELL"
        return f"{side} open, net {sum(p.profit + p.swap for p in pos):+.2f}"
    return "watching"


def ns_gates(name, tick):
    """(ok, reason): may this strategy open a new trade right now?"""
    if Path(KILL_FILE).exists():
        return False, f"kill switch file {KILL_FILE} exists"
    blocked, why = news_blocked()
    if blocked:
        return False, f"news: {why}"
    ok, why = market_ok(CTX["data"]["M15"].df, tick)
    if not ok:
        return False, why
    net = ns_net_today(name)
    if net <= -NS_MAX_LOSS:
        tg_once(("ns_halt", name), f"⛔ {name} hit its daily loss cap ({NS_MAX_LOSS:.0f}). Stopped for today.")
        return False, f"daily loss cap reached ({net:+.2f})"
    _, streak = daily_stats(NS_INFO[name]["magic"])
    if streak >= NS_MAX_CONSEC:
        return False, f"{streak} losses in a row, done for today"
    if combined_pnl() <= -COMBINED_DAILY_LOSS:
        return False, "combined daily loss limit"
    if ns_trades_today(name) >= NS_MAX_TRADES:
        return False, f"{NS_MAX_TRADES} trades already today"
    if len(ns_positions(name)) >= NS_MAX_POSITIONS:
        return False, "a trade is open, waiting for its TP/SL"
    wait = NS_COOLDOWN_MIN * 60 - (time.time() - _ns[name]["last_close"])
    if wait > 0:
        return False, f"cooling down after the last trade ({wait / 60:.0f} min left)"
    return True, ""


# ---- liquidity levels -------------------------------------------------------
def zone_levels():
    """Sweep levels from the M15 supply/demand zones: above a supply top, below a demand bottom."""
    out = []
    for tf in ZONESWEEP_TFS:
        d = CTX["data"].get(tf)
        for z in (d.zones if d else []):
            if z.kind == "supply":
                out.append(("high", z.top, f"{tf} supply {z.bottom:.1f}-{z.top:.1f}"))
            else:
                out.append(("low", z.bottom, f"{tf} demand {z.bottom:.1f}-{z.top:.1f}"))
    return out


def equal_levels(df, atr_value):
    """Equal highs / equal lows: two consecutive M15 swings within EQ_TOL_ATR of each other (resting stops)."""
    part = df.iloc[-EQ_LOOKBACK_BARS:].reset_index(drop=True)
    sw = find_swings(part, EQ_SWING_N)
    tol = EQ_TOL_ATR * atr_value
    out = []
    for kind, tag, side in (("H", "EQH", "high"), ("L", "EQL", "low")):
        pts = [sp for sp in sw if sp.kind == kind]
        found = []
        for a, b in zip(pts, pts[1:]):
            if b.idx - a.idx < EQ_MIN_GAP_BARS:
                continue
            if abs(a.price - b.price) <= tol:
                lvl = max(a.price, b.price) if kind == "H" else min(a.price, b.price)
                if not any(abs(lvl - f) <= tol for f in found):
                    found.append(lvl)
        out += [(side, lvl, f"{tag} {lvl:.1f}") for lvl in found]
    return out


def session_levels(now):
    """Previous-day high/low and, after the Asian session, the Asian range high/low."""
    out = []
    d1 = CTX["data"]["D1"].df
    if len(d1):
        out += [("high", float(d1["high"].iloc[-1]), "PDH"), ("low", float(d1["low"].iloc[-1]), "PDL")]
    if ASIA_END_UTC <= now.hour < ASIA_ACTIVE_UNTIL_UTC:
        df = CTX["data"]["M15"].df
        t = df["time"]
        part = df[(t.dt.date == now.date()) & (t.dt.hour >= ASIA_START_UTC) & (t.dt.hour < ASIA_END_UTC)]
        if len(part) >= 8:
            out += [("high", float(part["high"].max()), "Asia high"), ("low", float(part["low"].min()), "Asia low")]
    return out


def broken_levels(df, atr_value):
    """Swing highs/lows that price broke with displacement and has since held beyond (flipped levels).
    A broken swing high is support now (BUY on retest); a broken swing low is resistance (SELL on retest)."""
    sw = find_swings(df, RT_SWING_N)
    closes, highs, lows = df["close"].tolist(), df["high"].tolist(), df["low"].tolist()
    n = len(df)
    found = []
    for s in sw:
        lvl = s.price
        if s.kind == "H":
            j = next((k for k in range(s.idx + 1, n) if closes[k] > lvl), None)
            if j is None or n - j > RT_MAX_AGE_BARS or max(highs[j:]) - lvl < RT_DISP_ATR * atr_value:
                continue
            if min(closes[j + 1:], default=lvl + 1) < lvl - RT_HOLD_ATR * atr_value:
                continue
            found.append(("BUY", lvl, f"broken resistance {lvl:.1f}"))
        else:
            j = next((k for k in range(s.idx + 1, n) if closes[k] < lvl), None)
            if j is None or n - j > RT_MAX_AGE_BARS or lvl - min(lows[j:]) < RT_DISP_ATR * atr_value:
                continue
            if max(closes[j + 1:], default=lvl - 1) > lvl + RT_HOLD_ATR * atr_value:
                continue
            found.append(("SELL", lvl, f"broken support {lvl:.1f}"))
    out, tol = [], RT_TOL_ATR * atr_value
    for side, lvl, label in found:
        if not any(sd == side and abs(lvl - l2) <= tol for sd, l2, _ in out):
            out.append((side, lvl, label))
    return out


def swing_levels():
    """Recent significant swing highs/lows (stops rest just beyond them): H1 first, then M15, near-duplicates merged.
    Returns (side, price, label) with side 'high' (resistance-type) or 'low' (support-type)."""
    out, tol = [], 0.3 * CTX["data"]["M15"].atr
    for tf, count, bars in (("H1", SWL_H1_COUNT, SWL_H1_BARS), ("M15", SWL_M15_COUNT, SWL_M15_BARS)):
        d = CTX["data"].get(tf)
        if d is None:
            continue
        df = d.df.iloc[-bars:].reset_index(drop=True)
        sw = find_swings(df, SWING_N_BY_TF[tf])
        for kind, side in (("H", "high"), ("L", "low")):
            for sp in [x for x in sw if x.kind == kind][-count:]:
                if not any(sd == side and abs(sp.price - p) <= tol for sd, p, _ in out):
                    out.append((side, sp.price, f"{tf} swing {side} {sp.price:.1f}"))
    return out


def trailing_levels():
    """LuxAlgo-style Weak Low / Strong High: while price is still making a new low (high) the extreme is not yet a
    confirmed swing, so swing_levels() cannot see it. Take the lowest low / highest high of the last TRAIL_BARS closed
    bars (leaving out the newest bar so a wick through it is a sweep) when it is that fresh. Used for sweeps only."""
    if not TRAIL_LEVELS:
        return []
    out, tol = [], 0.3 * CTX["data"]["M15"].atr
    for tf in ("H1", "M15"):
        d = CTX["data"].get(tf)
        if d is None:
            continue
        df = d.df.iloc[-(TRAIL_BARS[tf] + 1):-1].reset_index(drop=True)
        n = SWING_N_BY_TF[tf]
        for side, col, fn in (("low", "low", "argmin"), ("high", "high", "argmax")):
            i = int(getattr(df[col].values, fn)())
            if len(df) - 1 - i > n:          # older than n bars: already a confirmed swing level
                continue
            price = float(df[col].iloc[i])
            if not any(abs(price - p) <= tol for sd, p, _ in out if sd == side):
                out.append((side, price, f"{tf} trailing {side} {price:.1f} ({'Weak Low' if side == 'low' else 'Strong High'})"))
    return out


def barrier_levels(now):
    """(kind, price, label) with kind 'support' or 'resistance': the nearest edge of M15/H1 zones plus swing, previous-day,
    Asia-range and equal highs/lows. Used to avoid selling into support and buying into resistance."""
    out = []
    for tf in ZONES_BARRIER_TFS:
        d = CTX["data"].get(tf)
        for z in (d.zones if d else []):
            if z.kind == "demand":
                out.append(("support", z.top, f"{tf} demand {z.bottom:.1f}-{z.top:.1f}"))
            else:
                out.append(("resistance", z.bottom, f"{tf} supply {z.bottom:.1f}-{z.top:.1f}"))
    for side, price, label in _ns_cache["swing"] + session_levels(now) + _ns_cache["eq"]:
        out.append(("resistance" if side == "high" else "support", price, label))
    return out


def ns_refresh_cache():
    """Recompute the heavier level lists once per new M15 bar."""
    m15 = CTX["data"]["M15"]
    stamp = m15.df["time"].iloc[-1]
    if _ns_cache["stamp"] == stamp:
        return
    _ns_cache["stamp"] = stamp
    _ns_cache["broken"] = broken_levels(m15.df, m15.atr)
    _ns_cache["eq"] = equal_levels(m15.df, m15.atr)
    _ns_cache["swing"] = swing_levels()
    _ns_cache["trail"] = trailing_levels()


# ---- signals ----------------------------------------------------------------
def sweep_signal(levels, m5, atr_value, used, spread):
    """Best fresh sweep-and-reject on the latest closed M5 bar: price pushes past a level (stop run), then an
    M5 candle closes back on the right side. Returns (signal dict or None, reason text)."""
    if not levels:
        return None, "no levels available right now"
    n = SW_WINDOW_BARS
    win = m5.iloc[-n:]
    highs, lows = win["high"].values, win["low"].values
    opens, closes = win["open"].values, win["close"].values
    vols = win["tick_volume"].astype(float).values
    base = float(m5["tick_volume"].astype(float).iloc[-21:-1].mean())
    prior = m5.iloc[-(SW_STALE_BARS + n):-n]
    close = float(closes[-1])
    best, notes = None, []
    for kind, lvl, label in levels:
        if (kind, round(lvl, 1)) in used:
            continue
        high_side = kind == "high"
        ext = float(highs.max()) if high_side else float(lows.min())
        depth = ext - lvl if high_side else lvl - ext
        first = next((k for k in range(n) if (highs[k] > lvl if high_side else lows[k] < lvl)), None)
        if first is None or depth <= 0:
            continue
        if not (SW_MIN_DEPTH_ATR * atr_value <= depth <= SW_MAX_DEPTH_ATR * atr_value):
            notes.append(f"{label}: sweep depth {depth:.1f} pts is outside the allowed range")
            continue
        if n - 1 - first >= SW_MAX_AGE_BARS:
            continue
        if (float(prior["high"].max()) > lvl) if high_side else (float(prior["low"].min()) < lvl):
            continue                                   # level was already swept earlier
        if not (close < lvl if high_side else close > lvl):
            notes.append(f"{label}: swept, but no M5 close back {'below' if high_side else 'above'} it yet")
            continue
        away = (lvl - close) if high_side else (close - lvl)
        if away > SW_CHASE_ATR * atr_value:
            continue
        k = int(highs.argmax()) if high_side else int(lows.argmin())
        rng = float(highs[k] - lows[k])
        wick_len = (highs[k] - max(opens[k], closes[k])) if high_side else (min(opens[k], closes[k]) - lows[k])
        wick = float(wick_len) / rng if rng > 0 else 0.0
        vol_x = float(vols.max()) / base if base > 0 else 0.0
        w_ok, v_ok = wick >= SW_WICK_FRAC, vol_x >= SW_REL_VOL
        ok = {"none": True, "wick": w_ok, "volume": v_ok, "wick_or_volume": w_ok or v_ok,
              "wick_and_volume": w_ok and v_ok}[SW_CONFIRM]
        if not ok:
            notes.append(f"{label}: swept and rejected, but no confirmation (wick {wick:.0%}, volume x{vol_x:.1f})")
            continue
        if best is None or away < best["away"]:
            buf = SL_BUFFER_ATR * atr_value + spread
            best = {"side": "SELL" if high_side else "BUY", "away": away, "used_key": (kind, round(lvl, 1)),
                    "stop": ext + buf if high_side else ext - buf,
                    "trigger": f"Trigger: price swept {label} by {depth:.1f} pts, then an M5 candle closed back "
                               f"{'below' if high_side else 'above'} it",
                    "detail": f"Confirmation: wick {wick:.0%} of the sweep candle, volume x{vol_x:.1f}"}
    if best:
        return best, ""
    if notes:
        return None, notes[0]
    nearest = min((lv for lv in levels if (lv[0], round(lv[1], 1)) not in used),
                  key=lambda lv: abs(close - lv[1]), default=None)
    if nearest is None:
        return None, "all levels were already traded today"
    return None, (f"watching {len(levels)} levels, nearest {nearest[2]} at {nearest[1]:.1f} "
                  f"({abs(close - nearest[1]):.1f} pts away), no sweep yet")


def retest_signal(broken, m5, atr_value, used, spread, ema_up, ema_down):
    """Price broke a swing level, held beyond it, and is now retesting it from the other side; enter when the
    M5 candle turns back in the direction of the break."""
    if not broken:
        return None, "no broken levels to retest right now"
    recent = m5.iloc[-RT_PULLBACK_BARS:]
    bar, prev = m5.iloc[-1], m5.iloc[-2]
    close, tol = float(bar["close"]), RT_TOL_ATR * atr_value
    best, notes = None, []
    for side, lvl, label in broken:
        if (side, round(lvl, 1)) in used:
            continue
        buy = side == "BUY"
        extreme = float(recent["low"].min()) if buy else float(recent["high"].max())
        if (extreme > lvl + tol) if buy else (extreme < lvl - tol):
            continue                                   # not retested yet
        if (extreme < lvl - RT_HOLD_ATR * atr_value) if buy else (extreme > lvl + RT_HOLD_ATR * atr_value):
            notes.append(f"{label}: price went through it on the retest, level lost")
            continue
        if (close <= lvl) if buy else (close >= lvl):
            continue
        dist = abs(close - lvl)
        if dist > RT_CHASE_ATR * atr_value:
            continue
        turned = (close > float(bar["open"]) and close > float(prev["high"])) if buy \
            else (close < float(bar["open"]) and close < float(prev["low"]))
        if not turned:
            notes.append(f"{label}: retesting, waiting for the M5 candle to turn {'up' if buy else 'down'}")
            continue
        if RT_REQUIRE_EMA and not (ema_up if buy else ema_down):
            notes.append(f"{label}: retest turned, but the M15 EMAs point the other way")
            continue
        if best is None or dist < best["away"]:
            buf = SL_BUFFER_ATR * atr_value + spread
            stop = (min(extreme, lvl) - buf) if buy else (max(extreme, lvl) + buf)
            best = {"side": side, "away": dist, "used_key": (side, round(lvl, 1)), "stop": stop,
                    "trigger": f"Trigger: retest of the {label}, M5 candle turned {'up' if buy else 'down'}",
                    "detail": f"Retest extreme {extreme:.2f}, close {close:.2f}"}
    if best:
        return best, ""
    if notes:
        return None, notes[0]
    nearest = min((b for b in broken if (b[0], round(b[1], 1)) not in used), key=lambda b: abs(close - b[1]),
                  default=None)
    if nearest is None:
        return None, "all broken levels were already traded"
    return None, (f"watching {len(broken)} broken levels, nearest {nearest[2]} "
                  f"({abs(close - nearest[1]):.1f} pts away), no retest turn yet")


def fvg_signal(m15, m5, atr_value, used, spread, h1_trend):
    """Fair value gap retrace. A strong candle leaves a 3-candle imbalance (the 1st candle's high is below the 3rd
    candle's low for a bullish gap, the reverse for a bearish one). Price later returns into the gap; enter when
    the M5 candle turns back in the gap's direction. Stop beyond the far edge of the gap."""
    n = len(m15)
    o, h, l, c = (m15[k].values for k in ("open", "high", "low", "close"))
    v = m15["tick_volume"].values
    recent = m5.iloc[-FVG_PULLBACK_BARS:]
    bar, prev = m5.iloc[-1], m5.iloc[-2]
    close, tol = float(bar["close"]), FVG_TOL_ATR * atr_value
    best, notes, fresh = None, [], 0
    for i in range(n - 3, max(1, n - 2 - FVG_MAX_AGE_BARS) - 1, -1):      # newest gap first
        for buy in (True, False):
            if buy:
                if not (l[i + 1] > h[i - 1] and c[i] > o[i]):
                    continue
                bottom, top = float(h[i - 1]), float(l[i + 1])
            else:
                if not (h[i + 1] < l[i - 1] and c[i] < o[i]):
                    continue
                bottom, top = float(h[i + 1]), float(l[i - 1])
            side, size = ("BUY" if buy else "SELL"), top - bottom
            if not (FVG_MIN_ATR * atr_value <= size <= FVG_MAX_ATR * atr_value):
                continue
            if abs(c[i] - o[i]) < FVG_IMPULSE_ATR * atr_value:
                continue
            base = v[max(0, i - 20):i].mean() if i > 0 else 0
            if base and v[i] < FVG_REL_VOL * base:
                continue
            label = f"{'bullish' if buy else 'bearish'} FVG {bottom:.1f}-{top:.1f}"
            if (side, round(bottom, 1)) in used:
                continue
            after_close = c[i + 2:]
            if len(after_close) and ((after_close.min() < bottom) if buy else (after_close.max() > top)):
                continue                                             # closed through the gap: it failed
            earlier = slice(i + 2, n - 2)
            if len(l[earlier]) and ((l[earlier].min() <= top) if buy else (h[earlier].max() >= bottom)):
                continue                                             # price already came back once: not a first retrace
            if FVG_REQUIRE_H1 and h1_trend != (1 if buy else -1):
                notes.append(f"{label}: H1 structure does not agree")
                continue
            fresh += 1
            extreme = float(recent["low"].min()) if buy else float(recent["high"].max())
            if (extreme > top) if buy else (extreme < bottom):
                notes.append(f"{label}: waiting for price to retrace into it")
                continue
            if (extreme < bottom - tol) if buy else (extreme > top + tol):
                notes.append(f"{label}: price went through the gap, level lost")
                continue
            if (close <= bottom) if buy else (close >= top):
                continue
            retr = None
            if FVG_FIB_FILTER:
                if buy:
                    start, end = float(l[max(0, i - 10):i + 1].min()), float(h[i:].max())
                    retr = (end - extreme) / (end - start) if end > start else 0
                else:
                    start, end = float(h[max(0, i - 10):i + 1].max()), float(l[i:].min())
                    retr = (extreme - end) / (start - end) if start > end else 0
                if not (FVG_FIB_MIN <= retr <= FVG_FIB_MAX):
                    notes.append(f"{label}: retrace {retr:.0%} of the move is outside "
                                 f"{FVG_FIB_MIN:.0%}-{FVG_FIB_MAX:.0%}")
                    continue
            turned = (close > float(bar["open"]) and close > float(prev["high"])) if buy \
                else (close < float(bar["open"]) and close < float(prev["low"]))
            if not turned:
                notes.append(f"{label}: price is in the gap, waiting for the M5 candle to turn {'up' if buy else 'down'}")
                continue
            if best is None:
                buf = SL_BUFFER_ATR * atr_value + spread
                stop = (min(extreme, bottom) - buf) if buy else (max(extreme, top) + buf)
                fib = f", retrace {retr:.0%} of the move" if retr is not None else ""
                best = {"side": side, "used_key": (side, round(bottom, 1)), "stop": stop, "level_check": True,
                        "trigger": f"Trigger: retrace into the {label}, M5 candle turned {'up' if buy else 'down'}",
                        "detail": f"Gap formed {n - 1 - i} M15 bars ago, retrace extreme {extreme:.2f}, close {close:.2f}{fib}"}
    if best:
        return best, ""
    if notes:
        return None, notes[0]
    return None, ("no fresh fair value gap to trade right now" if not fresh else f"watching {fresh} fair value gaps")


def bbr_signal(m5, m15, h1, atr_value, used, spread):
    """Bollinger reversal. Price touches the M15 upper (lower) band and then starts falling (rising) clearly: an M15
    close back inside the band and an M5 candle breaking the previous candle's low (high). No trade while the bands are
    widening on M5/M15/H1, while price keeps closing outside the band, or while H1 is in a one-way move.
    Target: the M15 middle band. Stop: beyond the touch extreme."""
    frames = {"M5": m5, "M15": m15, "H1": h1}
    for tf in BBR_WIDEN_TFS:
        wide, txt = bands_widening(frames[tf])
        if wide:
            return None, f"{tf} Bollinger bands are widening ({txt}): market is expanding, no reversal trades"
    if BBR_BLOCK_H1_TREND:
        d1, txt = tf_trend_dir("H1")
        if d1 != 0:
            return None, f"H1 is in a one-way move ({txt}), no reversal trades"
    mid, up, lo = bollinger(m15["close"])
    k = BBR_TOUCH_BARS
    hi_k, lo_k, cl_k = m15["high"].iloc[-k:].values, m15["low"].iloc[-k:].values, m15["close"].iloc[-k:].values
    up_k, lo_b, mid_now = up.iloc[-k:].values, lo.iloc[-k:].values, float(mid.iloc[-1])
    bar, prev = m5.iloc[-1], m5.iloc[-2]
    close5 = float(bar["close"])
    close15 = float(m15["close"].iloc[-1])
    notes = []
    for sell in (True, False):
        side = "SELL" if sell else "BUY"
        touch_idx = [j for j in range(k) if (hi_k[j] >= up_k[j] if sell else lo_k[j] <= lo_b[j])]
        if not touch_idx:
            continue
        band = "upper" if sell else "lower"
        outside = sum(1 for j in range(k) if (cl_k[j] > up_k[j] if sell else cl_k[j] < lo_b[j]))
        if outside >= BBR_MAX_OUTSIDE:
            notes.append(f"price touched the {band} band and kept closing outside it ({outside} closes): riding the band, not a reversal")
            continue
        if (close15 >= float(up.iloc[-1])) if sell else (close15 <= float(lo.iloc[-1])):
            notes.append(f"touched the {band} band, waiting for an M15 close back inside it")
            continue
        turned = (close5 < float(bar["open"]) and close5 < float(prev["low"])) if sell \
            else (close5 > float(bar["open"]) and close5 > float(prev["high"]))
        if not turned:
            notes.append(f"touched the {band} band, waiting for the M5 candle to turn {'down' if sell else 'up'}")
            continue
        touch_time = str(m15["time"].iloc[-k + touch_idx[-1]])
        if (side, touch_time) in used:
            continue
        away = (close5 - mid_now) if sell else (mid_now - close5)
        if away < BBR_MIN_TARGET_ATR * atr_value:
            notes.append(f"{band} band reversal, but the middle band ({mid_now:.2f}) is only {away:.1f} pts away")
            continue
        extreme = float(hi_k.max()) if sell else float(lo_k.min())
        buf = SL_BUFFER_ATR * atr_value + spread
        stop = (extreme + buf) if sell else (extreme - buf)
        risk = abs(stop - close5)
        if risk <= 0 or away / risk < BBR_MIN_RR:
            notes.append(f"{band} band reversal, but the stop ({risk:.1f} pts) is too wide for the {away:.1f}-pt target")
            continue
        return {"side": side, "used_key": (side, touch_time), "stop": stop, "tp": mid_now, "level_check": False,
                "trigger": f"Trigger: M15 touched the {band} Bollinger band then closed back inside; M5 candle turned {'down' if sell else 'up'}",
                "detail": f"Band touch extreme {extreme:.2f}, target = M15 middle band {mid_now:.2f}, bands not widening"}, ""
    if notes:
        return None, notes[0]
    return None, "price is inside the Bollinger bands, no band touch"


# ---- orders -----------------------------------------------------------------
def _r_text(r):
    return f"{r:.0f}R" if abs(r - round(r)) < 0.05 else f"{r:.1f}R"


def ns_open(name, sig):
    """Open a market trade for the strategy: stop from the signal, TP at NS_TP_R, risk capped."""
    cfg, key = NS_INFO[name], NS_INFO[name]["key"]
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    if info is None or tick is None:
        return False
    side, d = sig["side"], info.digits
    price = tick.ask if side == "BUY" else tick.bid
    sl = round(sig["stop"], d)
    dist = (price - sl) if side == "BUY" else (sl - price)
    min_dist = info.trade_stops_level * info.point
    if dist <= 0 or dist < min_dist:
        note(key, f"{side} skipped: the stop is too close or on the wrong side ({dist:.2f} pts)")
        return False
    dup = dup_guard(side, price, cfg["magic"])
    if dup:
        note(key, f"{side} skipped (duplicate): {dup}")
        return False
    if sig.get("level_check"):
        atr = CTX["data"]["M15"].atr
        reach = max(FVG_LEVEL_ATR * atr, FVG_ROOM_R * dist)
        label, gap = level_ahead(side, price, reach)
        if label:
            note(key, f"{side} skipped: {label} is only {gap:.1f} pts ahead (need {reach:.1f} of room)")
            return False
    money = risk_money(dist, NS_LOT, price, info)
    if money > NS_MAX_RISK:
        note(key, f"{side} skipped: stop {dist:.1f} pts away would risk {money:.2f} (cap {NS_MAX_RISK:.0f})")
        return False
    sign = 1 if side == "BUY" else -1
    tp = round(sig["tp"], d) if sig.get("tp") is not None else round(price + sign * NS_TP_R * dist, d)
    if (tp - price) * sign < max(min_dist, dist * 0.5):
        note(key, f"{side} skipped: the target {tp:.2f} is too close to the entry")
        return False
    h1, m15 = BIAS[CTX["data"]["H1"].trend], BIAS[CTX["data"]["M15"].trend]
    msg = (f"🎯 {name.upper()} {side} {SYMBOL} {NS_LOT} lots @ {price:.{d}f}\n"
           f"SL {sl:.{d}f} ({dist:.1f} pts, risk ~ {money:.2f} {mt5.account_info().currency}) | "
           f"TP {tp:.{d}f} ({_r_text(abs(tp - price) / dist)})\n{sig['trigger']}\n{sig['detail']}\nContext: H1 {h1}, M15 {m15}")
    if DRY_RUN:
        log.info("[DRY] would send %s %s", name, side)
        tg(msg)
        _ns[name]["used"].add(sig["used_key"])
        _ns[name]["last_close"] = time.time()          # so a dry run does not alert on every bar
        note(key, f"{side} trade (dry run)")
        return True
    res = send_deal(side, NS_LOT, price, sl, tp, cfg["magic"], f"{cfg['code']}{dist:.2f}")
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("%s order failed: %s", name, res if res else mt5.last_error())
        tg(f"⚠️ {name.upper()} ORDER FAILED: {side} @ {price:.{d}f} (see bot log)")
        return False
    _ns[name]["used"].add(sig["used_key"])
    note(key, f"{side} trade sent")
    tg(msg + f"\nTicket {res.order}")
    return True


def ns_scan(name, m5, tick, atr_value, blocked, now):
    key = NS_INFO[name]["key"]
    if blocked:
        note(key, f"blocked: {blocked}")
        return
    ok, why = ns_gates(name, tick)
    if not ok:
        note(key, f"blocked: {why}")
        return
    spread = tick.ask - tick.bid
    used = _ns[name]["used"]
    if name == "BBRev":
        sig, why = bbr_signal(m5, CTX["data"]["M15"].df, CTX["data"]["H1"].df, atr_value, used, spread)
    elif name == "FVG":
        sig, why = fvg_signal(CTX["data"]["M15"].df, m5, atr_value, used, spread, CTX["data"]["H1"].trend)
    elif name == "Retest":
        close15 = CTX["data"]["M15"].df["close"]
        f = float(close15.ewm(span=20, adjust=False).mean().iloc[-1])
        s = float(close15.ewm(span=50, adjust=False).mean().iloc[-1])
        sig, why = retest_signal(_ns_cache["broken"], m5, atr_value, used, spread, f >= s, f <= s)
    else:
        levels = zone_levels() if name == "ZoneSweep" else session_levels(now) + _ns_cache["eq"] + _ns_cache["swing"] + _ns_cache.get("trail", [])
        sig, why = sweep_signal(levels, m5, atr_value, used, spread)
    if sig is None:
        note(key, why)
        return
    ns_open(name, sig)


def ns_on_new_m5_bar(blocked):
    """Every new M5 bar: scan each enabled new strategy independently."""
    active = [n for n in NS_INFO if _ns[n]["active"]]
    if not active or "M15" not in CTX["data"]:
        return
    tick = mt5.symbol_info_tick(SYMBOL)
    if tick is None:
        return
    m5 = get_rates("M5")
    ns_refresh_cache()
    atr_value, now = CTX["data"]["M15"].atr, datetime.now(timezone.utc)
    for name in active:
        try:
            ns_scan(name, m5, tick, atr_value, blocked, now)
        except Exception:
            log.exception("%s error", name)


# ---- management -------------------------------------------------------------
def ns_risk_of(p, code):
    c = getattr(p, "comment", "") or ""
    if c.startswith(code):
        try:
            return float(c[len(code):])
        except ValueError:
            pass
    return abs(p.price_open - p.sl) if p.sl else 0.0


def ns_track(name, pos):
    """Report each trade when it closes (TP / SL / bot) and start the cooldown."""
    st = _ns[name]
    cur = {p.ticket: p for p in pos}
    for t, p in st["prev"].items():
        if t not in cur:
            st["closing"][t] = [p, 0]
    for t in list(st["closing"]):
        p, tries = st["closing"][t]
        deals = mt5.history_deals_get(position=t) or []
        out = [dl for dl in deals if dl.entry == mt5.DEAL_ENTRY_OUT]
        if out or tries >= 6:
            side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
            if out:
                net = sum(dl.profit + dl.commission + dl.swap for dl in deals)
                why = _close_reason.pop(t, None) or deal_reason(out[-1])
                tg(f"{'💰' if net >= 0 else '🔻'} {name.upper()} CLOSED: {side} {SYMBOL} @ {out[-1].price:.2f}\n"
                   f"Reason: {why} | Result: {net:+.2f} {mt5.account_info().currency}")
            else:
                tg(f"{name.upper()} CLOSED: {side} {SYMBOL} ticket {t} (details not available yet)")
            st["last_close"] = time.time()
            del st["closing"][t]
        else:
            st["closing"][t][1] += 1
    st["prev"] = cur


def ns_manage():
    """Every poll: report closes; close before news or at the daily loss cap; move the stop to breakeven."""
    for name, cfg in NS_INFO.items():
        if not _ns[name]["active"]:
            continue
        pos = ns_positions(name)
        ns_track(name, pos)
        if not pos:
            continue
        if NEWS_FILTER and refresh_news():
            hit = news_near(NEWS_CLOSE_BEFORE_MIN, 0)
            if hit:
                tg(f"🏁 Closing {name} before news: {hit}")
                for p in pos:
                    close_position(p, f"news: {hit}")
                continue
        if ns_net_today(name) <= -NS_MAX_LOSS:
            tg_once(("ns_halt", name), f"⛔ {name} hit its daily loss cap ({NS_MAX_LOSS:.0f}). Stopped for today.")
            for p in pos:
                close_position(p, f"{name} daily loss cap")
            continue
        info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
        if info is None or tick is None:
            continue
        min_dist = info.trade_stops_level * info.point
        for p in pos:
            buy = p.type == mt5.POSITION_TYPE_BUY
            if p.sl == 0 or tr_risk_free(p):
                continue
            risk = ns_risk_of(p, cfg["code"])
            price = tick.bid if buy else tick.ask
            gained = (price - p.price_open) if buy else (p.price_open - price)
            if risk <= 0 or gained < NS_BE_R * risk:
                continue
            new_sl = round(p.price_open + (BREAKEVEN_BUFFER if buy else -BREAKEVEN_BUFFER), info.digits)
            if ((price - new_sl) if buy else (new_sl - price)) < min_dist or DRY_RUN:
                continue
            res = mt5.order_send({"action": mt5.TRADE_ACTION_SLTP, "symbol": SYMBOL, "position": p.ticket,
                                  "sl": new_sl, "tp": p.tp, "magic": cfg["magic"]})
            if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
                log.error("%s breakeven failed: %s", name, res if res else mt5.last_error())
                continue
            tg(f"🛡 {name.upper()} BREAKEVEN: {'BUY' if buy else 'SELL'} @ {p.price_open:.{info.digits}f} "
               f"-> SL {new_sl:.{info.digits}f}")


def sc_trigger_stats(days=7):
    """{'M1': [closed, wins, losses, net], 'M5': [...]} for the scalper, from the order comment (sc_m1 / sc_m5)."""
    now = datetime.now(timezone.utc)
    deals = [d for d in (mt5.history_deals_get(now - timedelta(days=days), day_end_utc()) or []) if d.magic == SC_MAGIC]
    tag, per, closed = {}, {}, set()
    for d in deals:
        per[d.position_id] = per.get(d.position_id, 0.0) + d.profit + d.commission + d.swap
        c = str(getattr(d, "comment", "") or "")
        if d.entry == mt5.DEAL_ENTRY_IN and c.startswith("sc_"):
            tag[d.position_id] = c[3:].upper()
        if d.entry == mt5.DEAL_ENTRY_OUT:
            closed.add(d.position_id)
    out = {}
    for pid in closed:
        r = out.setdefault(tag.get(pid, "M5"), [0, 0, 0, 0.0])
        r[0] += 1; r[1] += per[pid] > 0; r[2] += per[pid] < 0; r[3] += per[pid]
    return out


def week_stats(days=7):
    """{magic: [closed trades, wins, losses, net]} over the last N days, for every strategy."""
    now = datetime.now(timezone.utc)
    deals = [d for d in (mt5.history_deals_get(now - timedelta(days=days), day_end_utc()) or [])
             if d.magic in ALL_MAGICS]
    per, owner, closed = {}, {}, set()
    for d in deals:
        per[d.position_id] = per.get(d.position_id, 0.0) + d.profit + d.commission + d.swap
        owner[d.position_id] = d.magic
        if d.entry == mt5.DEAL_ENTRY_OUT:
            closed.add(d.position_id)
    out = {m: [0, 0, 0, 0.0] for m in ALL_MAGICS}
    for pid in closed:
        r, v = out[owner[pid]], per[pid]
        r[0] += 1
        r[1] += 1 if v > 0 else 0
        r[2] += 1 if v < 0 else 0
        r[3] += v
    return out


# ----------------------------- BASKET (strategy 2) --------------------------
def mg_positions():
    return [p for p in (mt5.positions_get(symbol=SYMBOL) or []) if p.magic == MG_MAGIC]


def mg_today_pnl():
    deals = [d for d in (mt5.history_deals_get(day_start_utc(), day_end_utc()) or []) if d.magic == MG_MAGIC]
    return sum(d.profit + d.commission + d.swap for d in deals)


def combined_pnl():
    """Today's realized result of all strategies plus the floating result of their open trades."""
    magics = ALL_MAGICS
    deals = [d for d in (mt5.history_deals_get(day_start_utc(), day_end_utc()) or []) if d.magic in magics]
    realized = sum(d.profit + d.commission + d.swap for d in deals)
    floating = sum(p.profit + p.swap for p in (mt5.positions_get(symbol=SYMBOL) or []) if p.magic in magics)
    return realized + floating


def mg_levels(side, e1, ppu, filled):
    """(sl, tp) prices shared by all legs.
    SL: price where the FULL ladder (all legs open) loses MG_MAX_LOSS.
    TP: price where the legs filled so far make MG_BASKET_TP net."""
    sign = 1 if side == "BUY" else -1
    ladder = [(lot, e1 - sign * MG_GAP * k) for k, lot in enumerate(MG_LOTS)]
    lots_all = sum(l for l, _ in ladder)
    le_all = sum(l * e for l, e in ladder)
    sl = (le_all - sign * MG_MAX_LOSS / ppu) / lots_all
    lots_f = sum(l for l, _ in filled)
    le_f = sum(l * e for l, e in filled)
    tp = (le_f + sign * MG_BASKET_TP / ppu) / lots_f
    return sl, tp


def tf_neutral(tf):
    """(is_neutral, text). Neutral = low efficiency ratio and a small net move over the lookback."""
    d = CTX["data"].get(tf)
    if d is None:
        return False, f"{tf}: no data"
    n = MG_NEUTRAL_BARS[tf]
    closes = d.df["close"].iloc[-(n + 1):]
    if len(closes) < n + 1:
        return False, f"{tf}: not enough data"
    net = abs(float(closes.iloc[-1] - closes.iloc[0]))
    path = float(closes.diff().abs().sum())
    er = net / path if path > 0 else 0.0
    move_atr = net / d.atr if d.atr > 0 else 99.0
    ok = er < MG_NEUTRAL_ER and move_atr <= MG_NEUTRAL_MAX_MOVE_ATR
    return ok, f"{tf} ER {er:.2f}, move {net:.1f} ({move_atr:.1f} ATR) {'neutral' if ok else 'TRENDING'}"


def mg_neutral(tfs):
    results = [tf_neutral(tf) for tf in tfs]
    return all(ok for ok, _ in results), "; ".join(t for _, t in results)


def mg_arm():
    """Run on every new M15 bar: is the recent range small enough, and are all timeframes neutral?"""
    d = CTX["data"].get("M15")
    if not _mg["active"] or d is None:
        return
    last = d.df.iloc[-MG_RANGE_BARS:]
    hi, lo = float(last["high"].max()), float(last["low"].min())
    rng = hi - lo
    _mg["armed"] = None
    if not (MG_RANGE_MIN <= rng <= MG_RANGE_MAX):
        _mg["why"] = f"last {MG_RANGE_BARS} M15 bars span {rng:.1f} pts (needs {MG_RANGE_MIN:.0f}-{MG_RANGE_MAX:.0f})"
        note("mg", _mg["why"])
        return
    ok, txt = mg_neutral(("M15", "H1", "H4"))
    if not ok:
        _mg["why"] = f"market is trending ({txt})"
        note("mg", _mg["why"])
        return
    _mg["armed"], _mg["why"] = (hi, lo), ""
    note("mg", f"armed: range {rng:.1f} pts ({lo:.2f}-{hi:.2f}), waiting for price at an edge")


def news_clear_hours(hours):
    if not refresh_news():
        return False                                   # calendar unavailable: not clear
    return news_near(hours * 60, NEWS_BLOCK_AFTER_MIN) is None


def mg_margin_ok(side, price):
    otype = mt5.ORDER_TYPE_BUY if side == "BUY" else mt5.ORDER_TYPE_SELL
    total = 0.0
    for lot in MG_LOTS:
        m = mt5.order_calc_margin(otype, SYMBOL, lot, price)
        if m is None:
            return False
        total += m
    return mt5.account_info().margin_free >= 3 * total


def mg_try_start():
    armed = _mg["armed"]
    if not armed or Path(KILL_FILE).exists():
        return
    if mg_today_pnl() <= -0.9 * MG_MAX_LOSS:
        tg_once("mg_halt", "⛔ Basket stopped for today after a full-size basket loss.")
        note("mg", "stopped for today after a full-size basket loss")
        return
    if combined_pnl() <= -COMBINED_DAILY_LOSS:
        tg_once("combined", f"⛔ Combined daily loss limit ({COMBINED_DAILY_LOSS:.0f}) reached. No new orders today.")
        note("mg", "blocked: combined daily loss limit")
        return
    if MG_BLOCK_WHILE_ZONE_TRADE and (my_positions() or my_orders() or tr_positions()):
        note("mg", "armed, but another strategy has a trade open")
        return
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    if info is None or tick is None:
        return
    hi, lo = armed
    edge = min(MG_EDGE, (hi - lo) / 3)                 # in a very tight range keep the two edges apart
    if hi - edge <= tick.bid <= hi:
        side = "SELL"
    elif lo <= tick.ask <= lo + edge:
        side = "BUY"
    else:
        note("mg", f"armed (range {hi - lo:.1f} pts), waiting for price to reach {lo:.2f} or {hi:.2f}")
        return
    ok, why = market_ok(CTX["data"]["M15"].df, tick)
    if not ok:
        note("mg", f"not started: {why}")
        return
    if not news_clear_hours(MG_NEWS_CLEAR_HOURS):
        note("mg", f"not started: high-impact news within {MG_NEWS_CLEAR_HOURS}h (or calendar unavailable)")
        return
    price = tick.bid if side == "SELL" else tick.ask
    if not mg_margin_ok(side, price):
        note("mg", "not started: free margin too low")
        return
    ppu = value_per_point(price, info)
    sl, tp = mg_levels(side, price, ppu, [(MG_LOTS[0], price)])
    d = info.digits
    sl, tp = round(sl, d), round(tp, d)
    if abs(price - tp) < info.trade_stops_level * info.point:
        tp = 0.0                                      # the sync step sets the TP once the stops level allows
    sign = 1 if side == "BUY" else -1
    plan = " | ".join(f"{lot} @ {price - sign * MG_GAP * k:.{d}f}" for k, lot in enumerate(MG_LOTS))
    msg = (
        f"🎲 BASKET START: {side} {SYMBOL} {MG_LOTS[0]} lots @ {price:.{d}f}\n"
        f"Range: {hi - lo:.1f} points ({lo:.{d}f} - {hi:.{d}f}), started at the {'top' if side == 'SELL' else 'bottom'} edge\n"
        f"Ladder: {plan}\n"
        f"Hard stop on all legs: {sl:.{d}f} (basket loss about {MG_MAX_LOSS:.0f} {mt5.account_info().currency})\n"
        f"Basket target: +{MG_BASKET_TP:.0f} {mt5.account_info().currency}\n"
        f"Next high-impact news (clear for {MG_NEWS_CLEAR_HOURS}h):\n" + "\n".join(upcoming_news_lines(24, 2))
    )
    _mg["armed"] = None                               # one attempt per armed range
    if DRY_RUN:
        log.info("[DRY] would start basket %s", side)
        tg(msg)
        return
    res = send_deal(side, MG_LOTS[0], price, sl, tp, MG_MAGIC, "mg1")
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("Basket first order failed: %s", res if res else mt5.last_error())
        tg(f"⚠️ BASKET START FAILED: {side} @ {price:.{d}f} (see bot log)")
        return
    tg(msg + f"\nTicket {res.order}")


def mg_close(pos, why):
    tg(f"🎲 Closing basket ({len(pos)} legs): {why}")
    _mg["close_reason"] = why
    for p in pos:
        close_position(p, why)


def mg_sync(pos, info, tick, side):
    """Keep one shared SL (full-ladder cap) and TP (basket target) on every open leg."""
    ppu = value_per_point(tick.bid, info)
    sl, tp = mg_levels(side, pos[0].price_open, ppu, [(p.volume, p.price_open) for p in pos])
    d = info.digits
    sl, tp = round(sl, d), round(tp, d)
    min_dist = info.trade_stops_level * info.point
    tp_ok = (tp - tick.bid >= min_dist) if side == "BUY" else (tick.ask - tp >= min_dist)
    for p in pos:
        new_tp = tp if tp_ok else p.tp
        if abs(p.sl - sl) < info.point * 2 and abs(p.tp - new_tp) < info.point * 2:
            continue
        if DRY_RUN:
            continue
        res = mt5.order_send({"action": mt5.TRADE_ACTION_SLTP, "symbol": SYMBOL, "position": p.ticket,
                              "sl": sl, "tp": new_tp, "magic": MG_MAGIC})
        if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
            log.error("Basket SL/TP sync failed: %s", res if res else mt5.last_error())


def mg_manage(pos):
    info, tick = mt5.symbol_info(SYMBOL), mt5.symbol_info_tick(SYMBOL)
    if info is None or tick is None:
        return
    side = "BUY" if pos[0].type == mt5.POSITION_TYPE_BUY else "SELL"
    net = sum(p.profit + p.swap for p in pos)
    cur = mt5.account_info().currency

    if net <= -MG_MAX_LOSS:
        mg_close(pos, f"loss cap reached ({net:+.2f} {cur})")
        return
    if net >= MG_BASKET_TP:
        mg_close(pos, f"basket take-profit ({net:+.2f} {cur})")
        return
    if combined_pnl() <= -COMBINED_DAILY_LOSS:
        mg_close(pos, "combined daily loss limit")
        return
    if NEWS_FILTER and refresh_news():
        hit = news_near(NEWS_CLOSE_BEFORE_MIN, 0)
        if hit:
            mg_close(pos, f"news: {hit}")
            return

    mg_sync(pos, info, tick, side)

    n = len(pos)
    if n >= len(MG_LOTS):
        return
    sign = 1 if side == "BUY" else -1
    trigger = pos[0].price_open - sign * MG_GAP * n
    price = tick.ask if side == "BUY" else tick.bid
    hit = price <= trigger if side == "BUY" else price >= trigger
    if not hit:
        return
    if MG_NEUTRAL_FOR_ADDS:
        ok_n, txt = mg_neutral(("H1", "H4"))
        if not ok_n:
            log.info("Basket add skipped, higher timeframes are trending: %s", txt)
            tg_once(("mg_noadd", pos[0].ticket),
                    f"⚠️ Basket leg {n + 1} NOT added: higher timeframes are trending.\n{txt}\n"
                    f"The basket keeps its hard stop and target.")
            return
    blocked, why = news_blocked()
    if blocked:
        log.info("Basket add skipped: %s", why)
        return
    ok, why = market_ok(CTX["data"]["M15"].df, tick) if "M15" in CTX["data"] else (True, "")
    if not ok:
        log.info("Basket add skipped: %s", why)
        return
    lot = MG_LOTS[n]
    ppu = value_per_point(price, info)
    filled = [(p.volume, p.price_open) for p in pos] + [(lot, price)]
    sl, tp = mg_levels(side, pos[0].price_open, ppu, filled)
    d = info.digits
    sl, tp = round(sl, d), round(tp, d)
    if DRY_RUN:
        return
    res = send_deal(side, lot, price, sl, tp, MG_MAGIC, f"mg{n + 1}")
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        log.error("Basket add failed: %s", res if res else mt5.last_error())
        tg(f"⚠️ BASKET ADD FAILED: leg {n + 1} @ {price:.{d}f} (see bot log)")
        return
    tg(f"➕ BASKET ADD #{n + 1}: {side} {lot} lots @ {price:.{d}f}\n"
       f"Basket net so far {net:+.2f} {cur} | hard stop {sl:.{d}f} | new target price {tp:.{d}f}")


def mg_track(pos):
    """Remember the basket's tickets and report once it is closed (by us, SL or TP)."""
    for p in pos:
        _mg["tickets"].add(p.ticket)
    if pos or not _mg["tickets"]:
        return
    deals = {t: (mt5.history_deals_get(position=t) or []) for t in _mg["tickets"]}
    done = all(any(d.entry == mt5.DEAL_ENTRY_OUT for d in ds) for ds in deals.values())
    _mg["tries"] += 1
    if not done and _mg["tries"] < 6:                  # history can lag a few polls
        return
    net = sum(d.profit + d.commission + d.swap for ds in deals.values() for d in ds)
    outs = [d for ds in deals.values() for d in ds if d.entry == mt5.DEAL_ENTRY_OUT]
    why = _mg["close_reason"] or (deal_reason(max(outs, key=lambda d: d.time)) if outs else "closed")
    tg(f"{'💰' if net >= 0 else '🔻'} BASKET CLOSED: {why}\n"
       f"Legs: {len(_mg['tickets'])} | Result: {net:+.2f} {mt5.account_info().currency}")
    _mg.update(tickets=set(), tries=0, close_reason=None)


def mg_poll():
    if not _mg["active"]:
        return
    pos = sorted(mg_positions(), key=lambda p: p.time)
    mg_track(pos)
    if pos:
        mg_manage(pos)
    else:
        mg_try_start()


def mg_status():
    if not MARTINGALE_ENABLED:
        return "off"
    if not _mg["active"]:
        return "off (account is not a hedging account)"
    pos = mg_positions()
    if pos:
        side = "BUY" if pos[0].type == mt5.POSITION_TYPE_BUY else "SELL"
        return f"{side} basket, {len(pos)}/{len(MG_LOTS)} legs, net {sum(p.profit + p.swap for p in pos):+.2f}"
    if _mg["armed"]:
        hi, lo = _mg["armed"]
        return f"armed (range {hi - lo:.1f} pts), waiting for an edge"
    return "idle"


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


# ----------------------------- HOURLY REPORT --------------------------------
_report_sent = set()
_report_tries = {}


def today_summary(magics=(MAGIC,)):
    """(buys, sells, profit, loss, closed trades, wins, losses) for the given strategies' trades today."""
    deals = [d for d in (mt5.history_deals_get(day_start_utc(), day_end_utc()) or []) if d.magic in magics]
    buys = sum(1 for d in deals if d.entry == mt5.DEAL_ENTRY_IN and d.type == mt5.DEAL_TYPE_BUY)
    sells = sum(1 for d in deals if d.entry == mt5.DEAL_ENTRY_IN and d.type == mt5.DEAL_TYPE_SELL)
    per_position = {}
    for d in deals:
        per_position[d.position_id] = per_position.get(d.position_id, 0.0) + d.profit + d.commission + d.swap
    closed_ids = {d.position_id for d in deals if d.entry == mt5.DEAL_ENTRY_OUT}
    results = [v for k, v in per_position.items() if k in closed_ids]
    return (buys, sells, sum(v for v in results if v > 0), sum(v for v in results if v < 0), len(results),
            sum(1 for v in results if v > 0), sum(1 for v in results if v < 0))


def strategy_line(name, magic):
    deals = [d for d in (mt5.history_deals_get(day_start_utc(), day_end_utc()) or []) if d.magic == magic]
    trades = sum(1 for d in deals if d.entry == mt5.DEAL_ENTRY_IN)
    per = {}
    for d in deals:
        per[d.position_id] = per.get(d.position_id, 0.0) + d.profit + d.commission + d.swap
    closed_ids = {d.position_id for d in deals if d.entry == mt5.DEAL_ENTRY_OUT}
    res = [v for k, v in per.items() if k in closed_ids]
    floating = sum(p.profit + p.swap for p in (mt5.positions_get(symbol=SYMBOL) or []) if p.magic == magic)
    return (f"• {name}: {trades} orders | closed {sum(res):+.2f} "
            f"({sum(1 for v in res if v > 0)}W/{sum(1 for v in res if v < 0)}L) | open {floating:+.2f}")


def global_gate():
    """(ok, reason): may ANY strategy open a new trade right now? Used by the hourly report."""
    if Path(KILL_FILE).exists():
        return False, f"kill switch file {KILL_FILE} exists"
    if market_closed():
        return False, "gold market is closed"
    blocked, why = news_blocked()
    if blocked:
        return False, f"news: {why}"
    tick = mt5.symbol_info_tick(SYMBOL)
    m15 = CTX["data"].get("M15")
    if tick is None or m15 is None:
        return False, "waiting for the first market data"
    ok, why = market_ok(m15.df, tick)
    if not ok:
        return False, why
    if combined_pnl() <= -COMBINED_DAILY_LOSS:
        return False, f"combined daily loss limit ({COMBINED_DAILY_LOSS:.0f}) reached"
    return True, ""


def why_line(key):
    t = _why_time.get(key)
    stamp = f" [{t:%H:%M}]" if t else ""
    return f"   ↳ {short(_why.get(key, 'n/a'), 150)}{stamp}"


# ----------------------------- 15-MINUTE RADAR ------------------------------
_gate = {"key": None, "text": "", "since": None, "segments": [], "checked": 0.0}
_radar_sent = set()


def track_gate(now=None, force=False):
    """Remember when trading became blocked / allowed and why, so the radar can say for how long."""
    now = now or datetime.now(timezone.utc)
    if not force and time.monotonic() - _gate["checked"] < 20:
        return
    _gate["checked"] = time.monotonic()
    if market_closed(now):
        ok, why = True, ""                       # weekend closure is not counted as a "block"
    else:
        ok, why = global_gate()
    key = None if ok else re.sub(r"[\d:.,]+", "#", why)[:60]
    if key == _gate["key"]:
        _gate["text"] = why if not ok else ""
        return
    if _gate["key"] is not None and _gate["since"] is not None:      # close the previous blocked segment
        _gate["segments"].append((_gate["since"], now, _gate["text"]))
        _gate["segments"] = _gate["segments"][-400:]
    _gate["key"], _gate["text"], _gate["since"] = key, (why if not ok else ""), now


def blocked_minutes(since, now=None):
    """{reason text: minutes blocked} between `since` and now (the current block included)."""
    now = now or datetime.now(timezone.utc)
    segs = list(_gate["segments"])
    if _gate["key"] is not None and _gate["since"] is not None:
        segs.append((_gate["since"], now, _gate["text"]))
    out = {}
    for a, b_, text in segs:
        lo, hi = max(a, since), min(b_, now)
        if hi > lo:
            name = short(text, 60)
            out[name] = out.get(name, 0.0) + (hi - lo).total_seconds() / 60
    return out


def side_of(text):
    """'BUY', 'SELL' or None: which side a strategy's status text is about."""
    t = " " + str(text).lower() + " "
    first = t.split()[0] if t.split() else ""
    if first in ("buy", "sell"):                 # "SELL skipped: ..." is about the sell side whatever the reason mentions
        return first.upper()
    buy = len(re.findall(r"\bbuy\b|bullish|demand|lower (?:bollinger )?band|\bup\b|\bsupport\b|weak low|\blow\b", t))
    sell = len(re.findall(r"\bsell\b|bearish|supply|upper (?:bollinger )?band|\bdown\b|resistance|strong high|\bhigh\b", t))
    return "BUY" if buy > sell else "SELL" if sell > buy else None


def _dur(minutes):
    m = int(round(minutes))
    return f"{m // 60}h {m % 60:02d}m" if m >= 60 else f"{m} min"


def radar_report(now_local=None):
    now_local = now_local or datetime.now(LOCAL_TZ)
    now = now_local.astimezone(timezone.utc)
    d = mt5.symbol_info(SYMBOL).digits
    tick = mt5.symbol_info_tick(SYMBOL)
    m15 = CTX["data"].get("M15")
    if tick is None or m15 is None:
        tg(f"🔭 RADAR · {now_local:%H:%M %Z}: waiting for market data")
        return
    price = (tick.bid + tick.ask) / 2
    atr_v = max(m15.atr, 1e-9)
    track_gate(now, force=True)
    L = [f"🔭 RADAR · {now_local:%H:%M %Z} · {SYMBOL} {price:.{d}f} (spread {tick.ask - tick.bid:.2f})",
         " ".join(struct_short(tf).split(" - ")[0] for tf in ("D1", "H4", "H1", "M15") if tf in CTX["data"])]
    # trading status and block history
    if _gate["key"] is None:
        L.append("🚦 Trading: 🟢 ALLOWED")
    else:
        mins = (now - _gate["since"]).total_seconds() / 60
        L.append(f"🚦 Trading: 🔴 BLOCKED - {short(_gate['text'], 110)}")
        L.append(f"   blocked since {_gate['since'].astimezone(LOCAL_TZ):%H:%M} ({_dur(mins)})")
    last15 = blocked_minutes(now - timedelta(minutes=15), now)
    today = blocked_minutes(day_start_utc(), now)
    if last15 and _gate["key"] is None:
        L.append("⏱ Blocked in the last 15 min: " + ", ".join(f"{_dur(v)} ({k})" for k, v in last15.items()))
    if today:
        L.append("📅 Blocked today: " + "; ".join(f"{_dur(v)} {short(k, 45)}" for k, v in
                                                 sorted(today.items(), key=lambda kv: -kv[1])[:3]))
    # levels around price
    ns_refresh_cache()
    below, above = [], []
    for kind, lvl, label in barrier_levels(now) + [("support" if sd == "low" else "resistance", p, lab)
                                                   for sd, p, lab in _ns_cache.get("trail", [])]:
        if kind == "support" and lvl <= price:
            below.append((price - lvl, label))
        elif kind == "resistance" and lvl >= price:
            above.append((lvl - price, label))
    below.sort(), above.sort()
    fmt = lambda lst: "; ".join(f"{short(lab, 38)} {gap:.1f} pts ({gap / atr_v:.1f} ATR)" for gap, lab in lst[:2]) or "none known"
    # what each strategy is waiting for, by side
    items = []
    w = _state["watch"]
    zone_txt = _why.get("zone", "")
    if w:
        z = w.setup.zone
        zone_txt = f"watching {w.setup.side} at M15 {z.kind} {z.bottom:.{d}f}-{z.top:.{d}f}. {zone_txt}"
    if not any(p.magic == MAGIC for p in (mt5.positions_get(symbol=SYMBOL) or [])):
        items.append(("Zone", zone_txt))
    for nm, key, active, busy in (("Trend", "trend", _tr["active"], bool(tr_positions())),
                                  ("Scalp", "scalp", _sc["active"], bool(sc_positions()))):
        if active and not busy:
            items.append((nm, _why.get(key, "")))
    for nm, cfg in NS_INFO.items():
        if _ns[nm]["active"] and not ns_positions(nm):
            items.append((nm, _why.get(cfg["key"], "")))
    buckets = {"BUY": [], "SELL": [], None: []}
    for nm, txt in items:
        buckets[side_of(txt)].append(f"• {nm}: {short(txt, RADAR_REASON_CHARS)}")
    L.append("")
    L.append(f"🟢 BUY SIDE - support below: {fmt(below)}")
    L += buckets["BUY"] or ["• nothing close to a buy setup"]
    L.append("")
    L.append(f"🔴 SELL SIDE - resistance above: {fmt(above)}")
    L += buckets["SELL"] or ["• nothing close to a sell setup"]
    if buckets[None]:
        L.append("")
        L.append("⚪ NO SIDE YET")
        L += buckets[None]
    # positions and result
    pos = all_positions()
    acct = mt5.account_info()
    L.append("")
    L.append(f"💼 Open: {len(pos)}" + "".join(
        f" | {STRATEGY_NAME.get(p.magic, '?')} {'BUY' if p.type == mt5.POSITION_TYPE_BUY else 'SELL'} {p.profit:+.2f}" for p in pos)
        + f" | today {combined_pnl():+.2f} {acct.currency}")
    tg_long("\n".join(L))


def safe_radar():
    """15-minute radar at :15 / :30 / :45. Never raises, never repeats a slot."""
    if not RADAR_ENABLED:
        return
    now = datetime.now(LOCAL_TZ)
    slot_min = max((m for m in RADAR_MINUTES if m <= now.minute), default=None)
    if slot_min is None:
        return
    key = (now.date(), now.hour, slot_min)
    if key in _radar_sent:
        return
    if not REPORT_WEEKENDS and market_closed():
        return
    _radar_sent.add(key)
    if len(_radar_sent) > 400:
        _radar_sent.clear(); _radar_sent.add(key)
    try:
        radar_report(now)
    except Exception:
        log.exception("Radar report failed")


def light_report(err):
    """Short report used when the full one fails, so an hour is never silent. Every part is optional."""
    now = datetime.now(LOCAL_TZ)
    L = [f"📊 HOURLY REPORT (short) · {now:%H:%M %Z} · {now:%a %d %b}",
         f"⚠️ The full report failed: {type(err).__name__}: {short(err, 160)}",
         "Trading is not affected. The full error is in the bot log (search for 'Hourly report failed')."]
    try:
        tick = mt5.symbol_info_tick(SYMBOL)
        L.append(f"{SYMBOL} {(tick.bid + tick.ask) / 2:.2f} | spread {tick.ask - tick.bid:.2f}")
    except Exception:
        pass
    try:
        a = mt5.account_info()
        L.append(f"Balance {a.balance:,.2f} | Equity {a.equity:,.2f} | Floating {a.profit:+.2f} {a.currency}")
    except Exception:
        pass
    try:
        pos = all_positions()
        L.append(f"Open positions: {len(pos)}" + "".join(
            f"\n• {STRATEGY_NAME.get(p.magic, '?')} {'BUY' if p.type == mt5.POSITION_TYPE_BUY else 'SELL'} "
            f"{p.volume} @ {p.price_open:.2f} | {p.profit:+.2f}" for p in pos))
    except Exception:
        pass
    try:
        L.append(f"Result today incl. open trades: {combined_pnl():+.2f}")
    except Exception:
        pass
    return "\n".join(L)


def safe_hourly_report():
    """Never lets a reporting problem stop trading. One quiet retry; if it fails again, a short report with the error
    is sent instead, so the hour is never silent."""
    now = datetime.now(LOCAL_TZ)
    key = (now.date(), now.hour)
    if key in _report_sent:
        return                                           # this hour is already done
    try:
        hourly_report()
    except Exception as ex:
        log.exception("Hourly report failed")
        _report_tries[key] = _report_tries.get(key, 0) + 1
        if _report_tries[key] < 2:
            _report_sent.discard(key)                    # try once more on the next poll
        else:
            _report_sent.add(key)
            try:
                tg(light_report(ex))
            except Exception:
                log.exception("Short hourly report failed too")


def hourly_report():
    now = datetime.now(LOCAL_TZ)
    key = (now.date(), now.hour)
    if now.hour not in REPORT_HOURS or key in _report_sent:
        return
    if not REPORT_WEEKENDS and market_closed():
        return
    _report_sent.add(key)

    refresh_news()
    refresh_gold_news()
    utc_now = datetime.now(timezone.utc)
    acct = mt5.account_info()
    cur = acct.currency
    d = mt5.symbol_info(SYMBOL).digits
    tick = mt5.symbol_info_tick(SYMBOL)
    sep = "━━━━━━━━━━━━━━━━━━"
    L = [f"📊 HOURLY REPORT · {now:%H:%M %Z} · {now:%a %d %b}", sep]

    # 1. market and trading status
    L.append("💹 GOLD NOW")
    if tick:
        line = f"{SYMBOL} {(tick.bid + tick.ask) / 2:.{d}f} | spread {tick.ask - tick.bid:.2f}"
        d1 = mt5.copy_rates_from_pos(SYMBOL, mt5.TIMEFRAME_D1, 0, 1)
        if d1 is not None and len(d1):
            line += f" | today {d1[0]['low']:.2f} - {d1[0]['high']:.2f}"
        L.append(line)
    ok, why = global_gate()
    L.append("🚦 New trades: " + ("🟢 ALLOWED" if ok else f"🔴 BLOCKED - {short(why, 120)}"))
    L.append("")

    # 2. structure
    L.append("🧭 MARKET STRUCTURE")
    if CTX["data"]:
        L += [struct_short(tf) for tf in ("D1", "H4", "H1", "M15")]
    else:
        L.append("n/a")
    L.append("")

    # 3. economic calendar
    L.append("📰 USD ECONOMIC NEWS")
    if not _news["fetched"]:
        L.append("• calendar unavailable")
    else:
        rows = [r for r in _news["shown"] if r[0].astimezone(LOCAL_TZ).date() == now.date()]
        for t, title, fc, prev, impact in rows:
            lt = t.astimezone(LOCAL_TZ)
            state = "✅ released" if t < utc_now else "⏳ upcoming"
            tag = "🔴 HIGH" if impact == "High" else "🟠 med"
            L.append(f"• {lt:%H:%M} {tag} {short(title, 45)} {state} (fc {fc or '-'}, prev {prev or '-'})")
        if not rows:
            L.append("• nothing scheduled today")
        nxt = next(((t, title) for t, title, *_ in _news["events"] if t > utc_now), None)
        if nxt:
            mins = int((nxt[0] - utc_now).total_seconds() / 60)
            L.append(f"⏭ Next HIGH impact: {short(nxt[1], 45)} in {mins // 60}h {mins % 60:02d}m "
                     f"({nxt[0].astimezone(LOCAL_TZ):%a %H:%M})")
    L.append("")

    # 4. gold headlines
    if GOLD_NEWS:
        L.append(f"🗞 GOLD HEADLINES (last {GOLD_NEWS_MAX_AGE_H}h)")
        heads = gold_headlines()
        if heads:
            for t, title, source in heads:
                is_new = "🆕 " if title not in _gnews["seen"] else ""
                _gnews["seen"].add(title)
                L.append(f"{headline_tone(title)} {is_new}{short(title, 95)} - {source or '?'}, {ago(t)}")
        elif _gnews["ok"]:
            L.append("• no fresh gold headlines")
        else:
            L.append("• headline feed unavailable")
        L.append("")

    # 5. strategies
    L.append("🤖 STRATEGIES")
    w = _state["watch"]
    if w:
        z = w.setup.zone
        L.append(f"• Zone: watching {w.setup.side} at M15 {z.kind} {z.bottom:.{d}f}-{z.top:.{d}f}")
    else:
        L.append("• Zone: no setup")
    L.append(why_line("zone"))
    L.append(f"• Basket: {mg_status()}")
    if _mg["active"] and not mg_positions():
        L.append(why_line("mg"))
    L.append(f"• Trend rider: {tr_status()}")
    if not tr_positions():
        L.append(why_line("trend"))
    L.append(f"• Scalper: {sc_status()}")
    if _sc["active"] and not sc_positions():
        L.append(why_line("scalp"))
    for _n, _cfg in NS_INFO.items():
        L.append(f"• {_n}: {ns_status(_n)}")
        if _ns[_n]["active"] and not ns_positions(_n):
            L.append(why_line(_cfg["key"]))
    L.append("")

    # 6. account and positions
    L.append("💼 ACCOUNT")
    L.append(f"Balance {acct.balance:,.2f} | Equity {acct.equity:,.2f} | Floating {acct.profit:+.2f} {cur}")
    positions = all_positions()
    if positions:
        L.append(f"Open positions ({len(positions)}):")
        for p in positions:
            side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
            L.append(f"• {STRATEGY_NAME.get(p.magic, '?')} {side} {p.volume} @ {p.price_open:.{d}f} | "
                     f"SL {p.sl:.{d}f} TP {p.tp:.{d}f} | {p.profit:+.2f}")
    else:
        L.append("Open positions: none")
    orders = my_orders()
    if orders:
        L.append(f"Pending orders: {len(orders)}")
    L.append("")

    # 7. today
    buys, sells, profit, loss, closed, wins, losses = today_summary(ALL_MAGICS)
    L.append("📈 TODAY")
    L.append(f"Orders opened: {buys} buy / {sells} sell")
    L.append(f"Closed trades: {closed} ({wins}W / {losses}L)")
    L.append(f"Profit {profit:+.2f} | Loss {loss:+.2f} | NET {profit + loss:+.2f} {cur}")
    L.append(f"Result incl. open trades: {combined_pnl():+.2f} {cur} (bot stops at -{COMBINED_DAILY_LOSS:.0f})")
    L.append(strategy_line("Zone", MAGIC))
    L.append(strategy_line("Basket", MG_MAGIC))
    L.append(strategy_line("Trend", TR_MAGIC))
    L.append(strategy_line("Scalp", SC_MAGIC))
    for _n, _cfg in NS_INFO.items():
        L.append(strategy_line(_n, _cfg["magic"]))
    L.append("")
    L.append("📅 LAST 7 DAYS (closed trades)")
    active_by_magic = {MAGIC: True, MG_MAGIC: _mg["active"], TR_MAGIC: _tr["active"], SC_MAGIC: _sc["active"]}
    active_by_magic.update({c["magic"]: _ns[n]["active"] for n, c in NS_INFO.items()})
    for magic, (cnt, w, lo, net) in week_stats(7).items():
        if not (cnt or active_by_magic.get(magic)):
            continue
        flag = "  ⚠️ losing - consider switching off" if cnt >= 5 and net < 0 else ""
        rate = f" ({w / cnt:.0%} wins)" if cnt else ""
        L.append(f"• {STRATEGY_NAME[magic]}: {cnt} trades, {w}W/{lo}L{rate}, net {net:+.2f} {cur}{flag}")
        if magic == SC_MAGIC and cnt:
            for trig_name, (c2, w2, l2, n2) in sorted(sc_trigger_stats(7).items()):
                L.append(f"   ↳ {trig_name} trigger: {c2} trades, {w2}W/{l2}L, net {n2:+.2f} {cur}")
    text = "\n".join(L)
    log.info("Hourly report built (%d chars)", len(text))
    tg_long(text)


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
    tg_selftest()

    hedging = acct.margin_mode == getattr(mt5, "ACCOUNT_MARGIN_MODE_RETAIL_HEDGING", 2)
    _mg["active"] = MARTINGALE_ENABLED and hedging
    _tr["active"] = TREND_ENABLED and hedging
    _sc["active"] = SCALP_ENABLED and hedging
    for _n in NS_INFO:
        _ns[_n]["active"] = NS_INFO[_n]["enabled"] and hedging
    if MARTINGALE_ENABLED and not hedging:
        tg("⚠️ This is not a hedging account, so the basket strategy is switched off. "
           "Mixing two strategies on a netting account would merge their positions.")
    if TREND_ENABLED and not hedging:
        tg("⚠️ This is not a hedging account, so the trend rider is switched off (its positions would merge with the zone strategy's).")
    refresh_gold_news()
    tg(f"🤖 Bot started: {SYMBOL}, demo={is_demo}, DRY_RUN={DRY_RUN}, entry={ENTRY_MODE}, HTF={HTF_MODE}, "
       f"basket={'on' if _mg['active'] else 'off'}, trend={'on' if _tr['active'] else 'off'}, "
       f"scalper={'on' if _sc['active'] else 'off'}, "
       + ", ".join(f"{n}={'on' if _ns[n]['active'] else 'off'}" for n in NS_INFO) + ". Alerts are on.")
    last = {"M15": None, "M1": None, "M5": None}
    try:
        while True:
            try:
                manage_positions()
                blocked = guard_pending()
                news_headsup()
                refresh_gold_news()
                track_changes()
                mg_poll()
                tr_manage()
                sc_manage()
                ns_manage()
                safe_hourly_report()
                if RADAR_ENABLED:
                    track_gate()
                    safe_radar()
                for name, handler in (("M15", on_new_m15_bar), ("M1", on_new_m1_bar), ("M5", on_new_m5_bar)):
                    if name == "M1" and not (SC_M1_TRIGGER and _sc["active"]):
                        continue
                    bars = mt5.copy_rates_from_pos(SYMBOL, TF[name], 0, 1)
                    if bars is not None and len(bars) and bars[0]["time"] != last[name]:
                        last[name] = bars[0]["time"]
                        if blocked:
                            log.info("Standing aside: %s", blocked)
                        try:
                            handler(blocked)
                        except Exception:
                            log.exception("Error in %s handler", name)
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