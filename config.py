from dataclasses import dataclass
from enum import Enum


class TradingMode(str, Enum):
    BACKTEST = "backtest"
    PAPER = "paper"
    REEL = "reel"


@dataclass(frozen=True)
class RiskConfig:
    initial_capital_usdt: float = 1000.0
    risk_per_trade_pct: float = 0.0025      # 0,25 %
    max_daily_loss_pct: float = 0.02        # -2 % / jour
    max_consecutive_losses: int = 3
    max_leverage: int = 3


@dataclass(frozen=True)
class ValidationCriteria:
    min_paper_trades: int = 30
    min_win_rate: float = 0.45
    min_profit_factor: float = 1.2
    max_drawdown_pct: float = 0.05          # 5 %


@dataclass
class ValidationReport:
    paper_trades: int
    win_rate: float
    profit_factor: float
    max_drawdown_pct: float
    audit_passed: bool

    def is_ready_for_reel(self, criteria: ValidationCriteria) -> bool:
        return (
            self.audit_passed
            and self.paper_trades >= criteria.min_paper_trades
            and self.win_rate >= criteria.min_win_rate
            and self.profit_factor >= criteria.min_profit_factor
            and self.max_drawdown_pct <= criteria.max_drawdown_pct
        )
