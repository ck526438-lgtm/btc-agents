from src.agents.risk import RiskAgent
from src.config import TradingMode, ValidationReport


def test_reel_locked_by_default():
    agent = RiskAgent()
    decision = agent.evaluate_trade(
        mode=TradingMode.REEL,
        equity_usdt=1000.0,
        daily_pnl_pct=0.0,
        consecutive_losses=0,
        entry_price=90000.0,
        stop_loss_price=89500.0,
    )
    assert not decision.allowed
    assert "verrouillé" in decision.reason


def test_veto_daily_loss_limit():
    agent = RiskAgent()
    decision = agent.evaluate_trade(
        mode=TradingMode.PAPER,
        equity_usdt=1000.0,
        daily_pnl_pct=-0.02,
        consecutive_losses=1,
        entry_price=90000.0,
        stop_loss_price=89500.0,
    )
    assert not decision.allowed
    assert agent.kill_switch_active


def test_veto_consecutive_losses():
    agent = RiskAgent()
    decision = agent.evaluate_trade(
        mode=TradingMode.PAPER,
        equity_usdt=1000.0,
        daily_pnl_pct=-0.005,
        consecutive_losses=3,
        entry_price=90000.0,
        stop_loss_price=89500.0,
    )
    assert not decision.allowed
    assert agent.kill_switch_active


def test_position_sizing_and_leverage_cap():
    agent = RiskAgent()
    decision = agent.evaluate_trade(
        mode=TradingMode.PAPER,
        equity_usdt=1000.0,
        daily_pnl_pct=0.0,
        consecutive_losses=0,
        entry_price=90000.0,
        stop_loss_price=89900.0,
    )
    assert decision.allowed
    assert decision.leverage_used <= 3.0


def test_reel_unlocked_only_after_validation():
    agent = RiskAgent()
    report = ValidationReport(
        paper_trades=40,
        win_rate=0.55,
        profit_factor=1.6,
        max_drawdown_pct=0.02,
        audit_passed=True,
    )
    decision = agent.evaluate_trade(
        mode=TradingMode.REEL,
        equity_usdt=1000.0,
        daily_pnl_pct=0.0,
        consecutive_losses=0,
        entry_price=90000.0,
        stop_loss_price=89500.0,
        validation_report=report,
    )
    assert decision.allowed
