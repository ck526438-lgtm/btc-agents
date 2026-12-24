from dataclasses import dataclass, field
from datetime import datetime, timezone
from src.agents.risk import RiskAgent
from src.config import TradingMode, ValidationCriteria, ValidationReport
from src.exchange.mt5_client import Candle, MT5Client
from src.strategy.sweep_reclaim import TradeSetup, detect_sweep_reclaim_m5


@dataclass
class AgentLogEntry:
    timestamp: str
    agent: str
    decision: str
    reason: str


@dataclass
class SessionState:
    equity_usdt: float = 1000.0
    daily_pnl_pct: float = 0.0
    consecutive_losses: int = 0
    open_position: str = "Aucune"
    stopped: bool = False
    logs: list[AgentLogEntry] = field(default_factory=list)


class AgentsPipeline:
    def __init__(
        self,
        client: MT5Client,
        risk_agent: RiskAgent | None = None,
        criteria: ValidationCriteria | None = None,
    ) -> None:
        self.client = client
        self.risk_agent = risk_agent or RiskAgent()
        self.criteria = criteria or ValidationCriteria()
        self.state = SessionState(equity_usdt=self.risk_agent.config.initial_capital_usdt)

    def _log(self, agent: str, decision: str, reason: str) -> None:
        now = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self.state.logs.append(AgentLogEntry(now, agent, decision, reason))

    def trigger_stop(self) -> None:
        self.state.stopped = True
        self.risk_agent.kill_switch_active = True
        self._log("STOP", "ARRÊT", "Bouton STOP activé par l'utilisateur.")

    def run_cycle(
        self,
        candles_m15: list[Candle],
        candles_m5: list[Candle],
        report: ValidationReport | None = None,
    ) -> TradeSetup | None:
        if self.state.stopped:
            self._log("Exécuteur", "BLOQUÉ", "Arrêt d'urgence actif.")
            return None

        if not candles_m15 or not candles_m5:
            self._log("Data", "REJET", "Données M15/M5 absentes.")
            return None
        self._log("Data", "OK", f"{len(candles_m15)} M15 / {len(candles_m5)} M5 chargées.")

        setup = detect_sweep_reclaim_m5(candles_m15, candles_m5)
        if setup is None:
            self._log("Analyste/Stratège", "ATTENTE", "Aucun balayage + reprise valide.")
            return None
        self._log("Stratège", "SETUP", setup.reason)

        risk_decision = self.risk_agent.evaluate_trade(
            mode=self.client.mode,
            equity_usdt=self.state.equity_usdt,
            daily_pnl_pct=self.state.daily_pnl_pct,
            consecutive_losses=self.state.consecutive_losses,
            entry_price=setup.entry,
            stop_loss_price=setup.stop_loss,
            manual_stop=self.state.stopped,
            validation_report=report,
        )
        if not risk_decision.allowed:
            self._log("Risque", "VETO", risk_decision.reason)
            return None
        self._log(
            "Risque",
            "APPROUVÉ",
            f"{risk_decision.position_size_btc} BTC (levier {risk_decision.leverage_used}x).",
        )

        volume_lots = max(0.01, round(risk_decision.position_size_btc, 2))
        ok, msg = self.client.send_order(
            side=setup.side,
            volume_lots=volume_lots,
            sl=setup.stop_loss,
            tp=setup.take_profit,
            report=report,
            criteria=self.criteria,
        )
        if not ok:
            self._log("Exécuteur", "ÉCHEC", msg)
            return None

        self.state.open_position = f"{setup.side} {volume_lots} @ {setup.entry:.2f}"
        self._log("Exécuteur", "EXÉCUTÉ", msg)
        self._log("Auditeur", "ENREGISTRÉ", "Décision consignée pour audit de validation.")
        return setup
