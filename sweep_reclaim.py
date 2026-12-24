from dataclasses import dataclass
from src.exchange.mt5_client import Candle


@dataclass
class TradeSetup:
    side: str          # "BUY" ou "SELL"
    entry: float
    stop_loss: float
    take_profit: float
    reason: str


def infer_m15_bias(candles_m15: list[Candle]) -> str | None:
    if len(candles_m15) < 4:
        return None
    recent = candles_m15[-4:]
    if recent[-1].close > recent[0].low and recent[-1].high >= recent[-2].high:
        return "BUY"
    if recent[-1].close < recent[0].high and recent[-1].low <= recent[-2].low:
        return "SELL"
    return None


def detect_sweep_reclaim_m5(candles_m15: list[Candle], candles_m5: list[Candle]) -> TradeSetup | None:
    bias = infer_m15_bias(candles_m15)
    if bias is None or len(candles_m5) < 8:
        return None

    lookback = candles_m5[-7:-1]
    last = candles_m5[-1]

    if bias == "BUY":
        swing_low = min(c.low for c in lookback)
        swept = last.low < swing_low
        reclaimed = last.close > swing_low and last.close > last.open
        if swept and reclaimed:
            sl = last.low
            risk = max(last.close - sl, 1e-6)
            return TradeSetup(
                side="BUY",
                entry=last.close,
                stop_loss=sl,
                take_profit=last.close + 2.0 * risk,
                reason=f"Balayage bas M5 ({swing_low:.2f}) + reprise M15 haussière.",
            )

    if bias == "SELL":
        swing_high = max(c.high for c in lookback)
        swept = last.high > swing_high
        reclaimed = last.close < swing_high and last.close < last.open
        if swept and reclaimed:
            sl = last.high
            risk = max(sl - last.close, 1e-6)
            return TradeSetup(
                side="SELL",
                entry=last.close,
                stop_loss=sl,
                take_profit=last.close - 2.0 * risk,
                reason=f"Balayage haut M5 ({swing_high:.2f}) + reprise M15 baissière.",
            )

    return None
