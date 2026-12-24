from dataclasses import dataclass
from src.config import RiskConfig, TradingMode, ValidationCriteria, ValidationReport


@dataclass
class RiskDecision:
    allowed: bool
    reason: str
    position_size_btc: float = 0.0
    notional_usdt: float = 0.0
    leverage_used: float = 0.0


class RiskAgent:
    def __init__(
        self,
        config: RiskConfig | None = None,
        criteria: ValidationCriteria | None = None,
    ) -> None:
        self.config = config or RiskConfig()
        self.criteria = criteria or ValidationCriteria()
        self.kill_switch_active = False

    def validate_mode(
        self,
        mode: TradingMode,
        report: ValidationReport | None = None,
    ) -> tuple[bool, str]:
        if mode != TradingMode.REEL:
            return True, f"Mode {mode.value} autorisé."
        if report is None or not report.is_ready_for_reel(self.criteria):
            return False, "VETO : mode réel verrouillé tant que la validation n'est pas atteinte."
        return True, "Validation atteinte : mode réel déverrouillé."

    def evaluate_trade(
        self,
        mode: TradingMode,
        equity_usdt: float,
        daily_pnl_pct: float,
        consecutive_losses: int,
        entry_price: float,
        stop_loss_price: float,
        manual_stop: bool = False,
        validation_report: ValidationReport | None = None,
    ) -> RiskDecision:
        if manual_stop:
            self.kill_switch_active = True
            return RiskDecision(False, "VETO : bouton STOP activé.")

        mode_ok, mode_reason = self.validate_mode(mode, validation_report)
        if not mode_ok:
            return RiskDecision(False, mode_reason)

        if daily_pnl_pct <= -self.config.max_daily_loss_pct:
            self.kill_switch_active = True
            return RiskDecision(False, f"VETO : perte journalière ({daily_pnl_pct:.2%}) sous le seuil.")

        if consecutive_losses >= self.config.max_consecutive_losses:
            self.kill_switch_active = True
            return RiskDecision(False, f"VETO : {consecutive_losses} pertes consécutives atteintes.")

        stop_distance = abs(entry_price - stop_loss_price)
        if entry_price <= 0 or stop_distance <= 0:
            return RiskDecision(False, "VETO : prix d'entrée ou stop-loss invalide.")

        risk_budget_usdt = equity_usdt * self.config.risk_per_trade_pct
        qty_btc = risk_budget_usdt / stop_distance
        notional_usdt = qty_btc * entry_price
        max_notional_usdt = equity_usdt * self.config.max_leverage

        if notional_usdt > max_notional_usdt:
            scale = max_notional_usdt / notional_usdt
            qty_btc *= scale
            notional_usdt = max_notional_usdt

        leverage_used = notional_usdt / equity_usdt if equity_usdt > 0 else 0.0
        return RiskDecision(
            allowed=True,
            reason="Approuvé par l'agent Risque.",
            position_size_btc=round(qty_btc, 6),
            notional_usdt=round(notional_usdt, 2),
            leverage_used=round(leverage_used, 2),
        )
