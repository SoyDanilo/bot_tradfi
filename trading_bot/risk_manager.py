"""
risk_manager.py — Risk management module.

Responsible for:
    - Position sizing (max risk per trade: 2 % of capital)
    - Stop-loss / take-profit level calculation
    - Enforcing the max-1-open-position-per-asset rule
"""

from dataclasses import dataclass
from typing import Optional

import config


@dataclass(frozen=True)
class RiskCheckResult:
    """Result of validating whether a new trade is allowed."""
    allowed: bool
    reason: str
    position_size_usd: float = 0.0
    quantity: float = 0.0
    stop_loss_price: float = 0.0
    take_profit_price: float = 0.0


class RiskManager:
    """Enforces risk rules for every potential trade."""

    def __init__(self, initial_capital: float):
        self._initial_capital = initial_capital
        # Track open positions: {ticker: entry_price}
        self._open_positions: dict[str, float] = {}

    # ── Public API ────────────────────────────────────────────────────────

    @property
    def open_positions(self) -> dict[str, float]:
        """Return a read-only view of currently open positions."""
        return dict(self._open_positions)

    @property
    def has_open_positions(self) -> bool:
        """Whether any positions are currently open."""
        return len(self._open_positions) > 0

    def open_position(self, ticker: str, entry_price: float) -> None:
        """Register a newly opened position."""
        self._open_positions[ticker] = entry_price

    def close_position(self, ticker: str) -> None:
        """Remove a position once closed."""
        self._open_positions.pop(ticker, None)

    def is_position_open(self, ticker: str) -> bool:
        """Check if a position is already open for the given ticker."""
        return ticker in self._open_positions

    def get_entry_price(self, ticker: str) -> Optional[float]:
        """Return the entry price for an open position, or None."""
        return self._open_positions.get(ticker)

    def can_open_trade(
        self,
        ticker: str,
        current_price: float,
        portfolio_cash: float,
    ) -> RiskCheckResult:
        """Check whether a new trade can be opened.

        Rules enforced:
            1. Max 1 open position per asset.
            2. Position size limited to ``RISK_PER_TRADE`` of ``portfolio_cash``.
            3. Stop-loss and take-profit levels are calculated.

        Parameters
        ----------
        ticker : str
            Asset symbol.
        current_price : float
            Latest market price.
        portfolio_cash : float
            Available cash in the portfolio.

        Returns
        -------
        RiskCheckResult
            Decision with sizing information.
        """
        # ── Rule 1: one position per asset ───────────────────────────────
        if self.is_position_open(ticker):
            return RiskCheckResult(
                allowed=False,
                reason=f"Position already open for {ticker}",
            )

        # ── Rule 2: position sizing ──────────────────────────────────────
        risk_amount = portfolio_cash * config.RISK_PER_TRADE
        stop_loss_distance = current_price * config.STOP_LOSS_PCT

        if stop_loss_distance <= 0:
            return RiskCheckResult(
                allowed=False,
                reason="Invalid price data (stop-loss distance is zero)",
            )

        # Quantity based on risk amount / distance to stop
        raw_quantity = risk_amount / stop_loss_distance

        # Dollar position size for reporting
        position_size_usd = raw_quantity * current_price

        if position_size_usd <= 0:
            return RiskCheckResult(
                allowed=False,
                reason="Calculated position size is zero or negative",
            )

        # ── Rule 3: stop-loss & take-profit levels ───────────────────────
        stop_loss_price = current_price * (1 - config.STOP_LOSS_PCT)
        take_profit_price = current_price * (1 + config.TAKE_PROFIT_PCT)

        return RiskCheckResult(
            allowed=True,
            reason="All risk checks passed",
            position_size_usd=round(position_size_usd, 2),
            quantity=round(raw_quantity, 4),
            stop_loss_price=round(stop_loss_price, 2),
            take_profit_price=round(take_profit_price, 2),
        )

    def check_exit_conditions(
        self,
        ticker: str,
        current_price: float,
    ) -> tuple[bool, str]:
        """Check whether an open position should be closed.

        Returns (should_exit, reason).

        Checks:
            - Stop-loss hit (price <= entry * (1 - SL %))
            - Take-profit hit (price >= entry * (1 + TP %))
        """
        entry_price = self.get_entry_price(ticker)
        if entry_price is None:
            return False, "No open position"

        stop_loss = entry_price * (1 - config.STOP_LOSS_PCT)
        take_profit = entry_price * (1 + config.TAKE_PROFIT_PCT)

        if current_price <= stop_loss:
            return True, "Stop-loss triggered"
        if current_price >= take_profit:
            return True, "Take-profit triggered"

        return False, "No exit condition met"

    def reset(self) -> None:
        """Clear all open positions (useful between backtest runs)."""
        self._open_positions.clear()
