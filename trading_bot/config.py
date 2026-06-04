"""
Configuration module for the Quant Trading Bot.

All configurable parameters are centralized here for easy tuning.
"""
from typing import List

# ─── Market Data ─────────────────────────────────────────────────────────────
TICKERS: List[str] = [
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "META",
]
"""List of ticker symbols to trade."""

DATA_SOURCE: str = "yahoo"
"""Data source for market data. Currently only 'yahoo' is supported."""

# ─── Simulation Parameters ───────────────────────────────────────────────────
INITIAL_CAPITAL: float = 10_000.0
"""Starting capital in USD for paper trading / backtesting."""

# ─── RSI Parameters ──────────────────────────────────────────────────────────
RSI_PERIOD: int = 14
"""Number of periods used to compute the Relative Strength Index."""

RSI_OVERSOLD: float = 30.0
"""RSI value below which an asset is considered oversold (buy signal)."""

RSI_OVERBOUGHT: float = 70.0
"""RSI value above which an asset is considered overbought (sell signal)."""

# ─── Moving Average Parameters ───────────────────────────────────────────────
SMA_FAST_PERIOD: int = 50
"""Period for the fast simple moving average."""

SMA_SLOW_PERIOD: int = 200
"""Period for the slow simple moving average."""

# ─── Risk Management ─────────────────────────────────────────────────────────
RISK_PER_TRADE: float = 0.02
"""Maximum fraction of capital to risk on a single trade (e.g., 0.02 = 2 %)."""

STOP_LOSS_PCT: float = 0.03
"""Stop-loss percentage below entry price (e.g., 0.03 = 3 %)."""

TAKE_PROFIT_PCT: float = 0.06
"""Take-profit percentage above entry price (e.g., 0.06 = 6 %)."""

MAX_OPEN_POSITIONS_PER_ASSET: int = 1
"""Maximum number of concurrent positions allowed per asset."""

# ─── Logging ─────────────────────────────────────────────────────────────────
LOG_LEVEL: str = "INFO"
"""Logging level (DEBUG, INFO, WARNING, ERROR)."""

LOG_FILE: str = "trading_bot.log"
"""Path to the log file."""
