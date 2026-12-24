from dataclasses import dataclass
from typing import Any
from src.config import TradingMode, ValidationCriteria, ValidationReport

try:
    import MetaTrader5 as mt5  # type: ignore
except ImportError:
    mt5 = None


@dataclass
class Candle:
    timestamp: int
    open: float
    high: float
    low: float
    close: float


class MT5Client:
    def __init__(self, symbol: str = "BTCUSD", default_mode: TradingMode = TradingMode.PAPER) -> None:
        self.symbol = symbol
        self.mode = default_mode
        self.connected = False

    def connect(
        self,
        login: int | None = None,
        password: str | None = None,
        server: str | None = None,
        path: str | None = None,
    ) -> tuple[bool, str]:
        if mt5 is None:
            return False, "Module MetaTrader5 non installé (environnement de test/hors MT5)."

        kwargs: dict[str, Any] = {}
        if path:
            kwargs["path"] = path

        if not mt5.initialize(**kwargs):
            return False, f"Échec initialisation MT5 : {mt5.last_error()}"

        if login and password and server:
            if not mt5.login(login=login, password=password, server=server):
                self.connected = False
                return False, f"Échec connexion compte MT5 : {mt5.last_error()}"

        mt5.symbol_select(self.symbol, True)
        self.connected = True
        return True, f"Connecté à MT5 sur {self.symbol} (mode {self.mode.value})."

    def disconnect(self) -> None:
        if mt5 is not None and self.connected:
            mt5.shutdown()
        self.connected = False

    def fetch_candles(self, timeframe: str, count: int = 120) -> list[Candle]:
        if mt5 is None or not self.connected:
            return []

        tf_map = {
            "M5": mt5.TIMEFRAME_M5,
            "M15": mt5.TIMEFRAME_M15,
        }
        tf = tf_map.get(timeframe)
        if tf is None:
            raise ValueError(f"Timeframe non supporté : {timeframe}")

        rates = mt5.copy_rates_from_pos(self.symbol, tf, 0, count)
        if rates is None:
            return []

        return [
            Candle(
                timestamp=int(r["time"]),
                open=float(r["open"]),
                high=float(r["high"]),
                low=float(r["low"]),
                close=float(r["close"]),
            )
            for r in rates
        ]

    def send_order(
        self,
        side: str,
        volume_lots: float,
        sl: float,
        tp: float,
        report: ValidationReport | None,
        criteria: ValidationCriteria,
    ) -> tuple[bool, str]:
        if self.mode == TradingMode.REEL:
            if report is None or not report.is_ready_for_reel(criteria):
                return False, "BLOQUÉ : ordre réel interdit (validation non atteinte)."

        if self.mode != TradingMode.REEL:
            return True, f"[{self.mode.value.upper()}] Ordre simulé {side} {volume_lots:.2f} lots SL={sl} TP={tp}."

        if mt5 is None or not self.connected:
            return False, "MT5 non connecté."

        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return False, "Tick MT5 indisponible."

        order_type = mt5.ORDER_TYPE_BUY if side == "BUY" else mt5.ORDER_TYPE_SELL
        price = float(tick.ask if side == "BUY" else tick.bid)
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.symbol,
            "volume": volume_lots,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 20,
            "magic": 202612,
            "comment": "btc-agents-reel",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            return False, f"Rejet MT5 : {result.retcode if result else mt5.last_error()}"
        return True, f"Ordre réel exécuté (#{result.order})."
