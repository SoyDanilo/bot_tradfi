"""
broker_sim.py — Paper-trading broker simulation.

Simulates order execution, position tracking, portfolio valuation,
and P&L reporting — all without touching real money.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import pandas as pd


@dataclass
class TradeRecord:
    """Record of a single completed trade."""
    ticker: str
    entry_time: datetime
    exit_time: Optional[datetime] = None
    entry_price: float = 0.0
    exit_price: Optional[float] = None
    quantity: float = 0.0
    pnl: float = 0.0  # realised P&L (negative = loss)
    pnl_pct: float = 0.0
    exit_reason: str = ""


@dataclass
class OpenPosition:
    """An active (open) position."""
    ticker: str
    entry_time: datetime
    entry_price: float
    quantity: float
    stop_loss: float
    take_profit: float


class BrokerSim:
    """Simulates a brokerage account for paper trading.

    Maintains cash balance, open positions, and a log of closed trades.
    """

    def __init__(self, initial_capital: float):
        self._initial_capital: float = initial_capital
        self._cash: float = initial_capital
        self._positions: dict[str, OpenPosition] = {}
        self._trades: list[TradeRecord] = []
        self._equity_curve: list[tuple[datetime, float]] = []

    # ── Properties ───────────────────────────────────────────────────────

    @property
    def cash(self) -> float:
        return round(self._cash, 2)

    @property
    def initial_capital(self) -> float:
        return self._initial_capital

    @property
    def trades(self) -> list[TradeRecord]:
        return list(self._trades)

    @property
    def positions(self) -> dict[str, OpenPosition]:
        return dict(self._positions)

    @property
    def num_trades(self) -> int:
        return len(self._trades)

    def is_position_open(self, ticker: str) -> bool:
        return ticker in self._positions

    def get_position(self, ticker: str) -> Optional[OpenPosition]:
        return self._positions.get(ticker)

    # ── Core simulation ──────────────────────────────────────────────────

    def buy(
        self,
        ticker: str,
        price: float,
        quantity: float,
        stop_loss: float,
        take_profit: float,
        timestamp: Optional[datetime] = None,
    ) -> bool:
        """Execute a buy (open) order.

        Returns True if the order was filled.
        """
        cost = price * quantity

        if cost > self._cash:
            print(f"[BROKER] Insufficient funds to buy {quantity:.4f} {ticker} "
                  f"(need ${cost:.2f}, have ${self._cash:.2f})")
            return False

        if ticker in self._positions:
            print(f"[BROKER] Position already open for {ticker}")
            return False

        ts = timestamp or datetime.now()

        self._cash -= cost
        self._positions[ticker] = OpenPosition(
            ticker=ticker,
            entry_time=ts,
            entry_price=price,
            quantity=quantity,
            stop_loss=stop_loss,
            take_profit=take_profit,
        )

        print(f"[BROKER] BUY  {ticker} | {quantity:.4f} @ ${price:.2f} | "
              f"Cost: ${cost:.2f} | Cash: ${self._cash:.2f}")
        return True

    def sell(
        self,
        ticker: str,
        price: float,
        timestamp: Optional[datetime] = None,
        reason: str = "Signal",
    ) -> bool:
        """Execute a sell (close) order.

        Returns True if the position was closed.
        """
        position = self._positions.pop(ticker, None)
        if position is None:
            print(f"[BROKER] No open position for {ticker}")
            return False

        proceeds = price * position.quantity
        self._cash += proceeds

        pnl = proceeds - (position.entry_price * position.quantity)
        pnl_pct = ((price - position.entry_price) / position.entry_price) * 100

        ts = timestamp or datetime.now()

        trade = TradeRecord(
            ticker=ticker,
            entry_time=position.entry_time,
            exit_time=ts,
            entry_price=position.entry_price,
            exit_price=price,
            quantity=position.quantity,
            pnl=round(pnl, 2),
            pnl_pct=round(pnl_pct, 2),
            exit_reason=reason,
        )
        self._trades.append(trade)

        print(f"[BROKER] SELL {ticker} | {position.quantity:.4f} @ ${price:.2f} | "
              f"P&L: ${pnl:.2f} ({pnl_pct:+.2f}%) | Cash: ${self._cash:.2f}")
        return True

    def close_all_positions(self, price: float, timestamp: Optional[datetime] = None) -> None:
        """Force-close every open position (e.g., at end of backtest)."""
        for ticker in list(self._positions.keys()):
            self.sell(ticker, price, timestamp=timestamp, reason="Force close")

    # ── Portfolio / P&L queries ──────────────────────────────────────────

    def total_equity(self, current_prices: dict[str, float]) -> float:
        """Compute total portfolio value (cash + open positions mark-to-market).

        Parameters
        ----------
        current_prices : dict
            Mapping ticker -> current market price.

        Returns
        -------
        float
            Total equity in USD.
        """
        mtm = self._cash
        for ticker, pos in self._positions.items():
            price = current_prices.get(ticker, pos.entry_price)
            mtm += price * pos.quantity
        return round(mtm, 2)

    def total_realised_pnl(self) -> float:
        """Sum of all closed-trade P&Ls."""
        return round(sum(t.pnl for t in self._trades), 2)

    def portfolio_summary(self, current_prices: dict[str, float]) -> dict:
        """Return a human-readable summary dict of the portfolio state."""
        equity = self.total_equity(current_prices)
        return {
            "cash": self.cash,
            "open_positions": len(self._positions),
            "total_equity": equity,
            "total_realised_pnl": self.total_realised_pnl(),
            "unrealised_pnl": round(equity - self._cash, 2),
            "total_return_pct": round(
                ((equity - self._initial_capital) / self._initial_capital) * 100, 2
            ),
            "num_closed_trades": self.num_trades,
        }

    def reset(self) -> None:
        """Reset the broker to its initial state (for backtesting)."""
        self._cash = self._initial_capital
        self._positions.clear()
        self._trades.clear()
        self._equity_curve.clear()
