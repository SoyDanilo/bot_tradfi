"""
backtester.py — Historical backtesting engine.

Simulates the strategy over historical OHLCV data and computes
performance metrics:
    - Total return (%)
    - Maximum drawdown (%)
    - Win rate (%)
    - Number of trades
    - Profit factor
"""

from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd
import numpy as np

from indicators import add_indicators
from strategy import generate_signals, Signal
from risk_manager import RiskManager
from broker_sim import BrokerSim

import config


@dataclass
class BacktestResult:
    """Aggregated performance results from a backtest run."""
    ticker: str
    start_date: str
    end_date: str
    initial_capital: float
    final_equity: float
    total_return_pct: float
    max_drawdown_pct: float
    win_rate: float
    num_trades: int
    winning_trades: int
    losing_trades: int
    total_pnl: float
    profit_factor: float
    avg_win_pct: float = 0.0
    avg_loss_pct: float = 0.0

    def summary(self) -> str:
        """Return a formatted multi-line summary string."""
        lines = [
            "═══════════════════════════════════════════════════",
            f"  BACKTEST RESULTS — {self.ticker}",
            f"  Period : {self.start_date} → {self.end_date}",
            "───────────────────────────────────────────────────",
            f"  Initial Capital  : ${self.initial_capital:>10,.2f}",
            f"  Final Equity     : ${self.final_equity:>10,.2f}",
            f"  Total Return     : {self.total_return_pct:>10.2f}%",
            f"  Max Drawdown     : {self.max_drawdown_pct:>10.2f}%",
            f"  Profit Factor    : {self.profit_factor:>10.2f}",
            "───────────────────────────────────────────────────",
            f"  Total Trades     : {self.num_trades:>10d}",
            f"  Winning Trades   : {self.winning_trades:>10d}",
            f"  Losing Trades    : {self.losing_trades:>10d}",
            f"  Win Rate         : {self.win_rate:>10.2f}%",
            f"  Avg Win          : {self.avg_win_pct:>10.2f}%",
            f"  Avg Loss         : {self.avg_loss_pct:>10.2f}%",
            "═══════════════════════════════════════════════════",
        ]
        return "\n".join(lines)


def compute_max_drawdown(equity_series: pd.Series) -> float:
    """Compute the maximum percentage drawdown from a series of equity values."""
    rolling_max = equity_series.cummax()
    drawdown = (equity_series - rolling_max) / rolling_max
    return round(abs(drawdown.min()) * 100, 2)


def run_backtest(
    ticker: str,
    df: pd.DataFrame,
    initial_capital: float = 10_000.0,
    verbose: bool = True,
) -> BacktestResult:
    """Run a full backtest for a single ticker over historical data.

    Parameters
    ----------
    ticker : str
        Asset symbol.
    df : pd.DataFrame
        OHLCV data (must contain 'open', 'high', 'low', 'close', 'volume').
    initial_capital : float
        Starting portfolio cash.
    verbose : bool
        If True, prints progress to console.

    Returns
    -------
    BacktestResult
        Aggregated performance metrics.
    """
    # ── Prepare data ─────────────────────────────────────────────────────
    df = add_indicators(df)
    df = generate_signals(df)

    # Initialise simulation components
    risk_mgr = RiskManager(initial_capital)
    broker = BrokerSim(initial_capital)
    equity_curve: list[float] = []

    # ── Walk through each period ─────────────────────────────────────────
    for i in range(len(df)):
        row = df.iloc[i]
        timestamp = row.name
        close_price = float(row["close"])
        signal = row["signal"] if "signal" in df.columns else Signal.HOLD

        # Record equity at this point
        # (For single-asset backtest, use close price for mark-to-market)
        current_prices = {ticker: close_price}
        equity = broker.total_equity(current_prices)
        equity_curve.append(equity)

        # ── Check existing positions ─────────────────────────────────────
        if broker.is_position_open(ticker):
            # Check stop-loss / take-profit
            should_exit, exit_reason = risk_mgr.check_exit_conditions(ticker, close_price)
            if should_exit:
                broker.sell(ticker, close_price, timestamp=timestamp, reason=exit_reason)
                risk_mgr.close_position(ticker)
                continue

            # Check sell signal
            if signal == Signal.SELL:
                broker.sell(ticker, close_price, timestamp=timestamp, reason="RSI > 70")
                risk_mgr.close_position(ticker)
                continue

        # ── Check for new entry ──────────────────────────────────────────
        else:
            if signal == Signal.BUY:
                risk_check = risk_mgr.can_open_trade(ticker, close_price, broker.cash)
                if risk_check.allowed:
                    success = broker.buy(
                        ticker=ticker,
                        price=close_price,
                        quantity=risk_check.quantity,
                        stop_loss=risk_check.stop_loss_price,
                        take_profit=risk_check.take_profit_price,
                        timestamp=timestamp,
                    )
                    if success:
                        risk_mgr.open_position(ticker, close_price)

    # ── Force-close any remaining positions at last price ────────────────
    broker.close_all_positions(float(df["close"].iloc[-1]), timestamp=df.index[-1])
    for t in list(risk_mgr.open_positions.keys()):
        risk_mgr.close_position(t)

    # ── Compute metrics ──────────────────────────────────────────────────
    final_equity = equity_curve[-1] if equity_curve else initial_capital
    total_pnl = final_equity - initial_capital
    total_return_pct = round((total_pnl / initial_capital) * 100, 2)

    # Max drawdown
    eq_series = pd.Series(equity_curve)
    max_dd = compute_max_drawdown(eq_series)

    # Trade statistics
    all_trades = broker.trades
    num_trades = len(all_trades)
    winning_trades = [t for t in all_trades if t.pnl > 0]
    losing_trades = [t for t in all_trades if t.pnl <= 0]
    win_rate = (len(winning_trades) / num_trades * 100) if num_trades > 0 else 0.0

    # Profit factor
    gross_profit = sum(t.pnl for t in winning_trades)
    gross_loss = abs(sum(t.pnl for t in losing_trades))
    profit_factor = gross_profit / gross_loss if gross_loss != 0 else float("inf")

    # Averages
    avg_win = (sum(t.pnl_pct for t in winning_trades) / len(winning_trades)) if winning_trades else 0.0
    avg_loss = (sum(t.pnl_pct for t in losing_trades) / len(losing_trades)) if losing_trades else 0.0

    result = BacktestResult(
        ticker=ticker,
        start_date=str(df.index[0].date()),
        end_date=str(df.index[-1].date()),
        initial_capital=initial_capital,
        final_equity=round(final_equity, 2),
        total_return_pct=total_return_pct,
        max_drawdown_pct=max_dd,
        win_rate=round(win_rate, 2),
        num_trades=num_trades,
        winning_trades=len(winning_trades),
        losing_trades=len(losing_trades),
        total_pnl=round(total_pnl, 2),
        profit_factor=round(profit_factor, 2),
        avg_win_pct=round(avg_win, 2),
        avg_loss_pct=round(avg_loss, 2),
    )

    if verbose:
        print(result.summary())

    return result


def run_backtest_multiple(
    tickers: list[str],
    data_dict: dict[str, pd.DataFrame],
    initial_capital: float = 10_000.0,
) -> list[BacktestResult]:
    """Run backtests for multiple tickers and return all results."""
    results = []
    for ticker in tickers:
        if ticker not in data_dict:
            print(f"[BACKTEST] No data for {ticker}, skipping.")
            continue
        df = data_dict[ticker]
        if df.empty:
            print(f"[BACKTEST] Empty data for {ticker}, skipping.")
            continue
        result = run_backtest(ticker, df, initial_capital)
        results.append(result)
    return results
