"""
strategy.py — Trading strategy logic.

Combines RSI and SMA indicators to generate buy/sell signals:

    BUY  → RSI < 30 AND SMA50 > SMA200 (uptrend)
    SELL → RSI > 70  OR  stop-loss / take-profit triggered

Signal constants:
    - ``Signal.BUY``  → open a long position
    - ``Signal.SELL`` → close an existing position
    - ``Signal.HOLD`` → no action
"""

from enum import Enum

import pandas as pd


class Signal(Enum):
    """Trading action signal."""
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


def generate_signals(df: pd.DataFrame) -> pd.DataFrame:
    """Generate trading signals for every row in the DataFrame.

    The DataFrame must contain the following columns (added by
    ``indicators.add_indicators()``):
        - ``rsi``
        - ``sma_50``
        - ``sma_200``

    Parameters
    ----------
    df : pd.DataFrame
        OHLCV data with technical indicators.

    Returns
    -------
    pd.DataFrame
        Original DataFrame with a new 'signal' column added.
        Each row contains a ``Signal`` enum value.
    """
    df = df.copy()
    signals: list[Signal] = [Signal.HOLD] * len(df)

    for i in range(len(df)):
        row = df.iloc[i]

        # Need enough data for all indicators
        if pd.isna(row.get("rsi")) or pd.isna(row.get("sma_50")) or pd.isna(row.get("sma_200")):
            continue

        rsi = row["rsi"]
        sma_50 = row["sma_50"]
        sma_200 = row["sma_200"]

        # ── BUY condition: oversold + uptrend ────────────────────────────
        if rsi < 30 and sma_50 > sma_200:
            signals[i] = Signal.BUY

        # ── SELL condition: overbought (exit signal) ─────────────────────
        elif rsi > 70:
            signals[i] = Signal.SELL

    df["signal"] = signals
    return df


def latest_signal(df: pd.DataFrame) -> Signal:
    """Return the signal for the most recent row of data.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame containing the latest indicators, **including** the
        ``signal`` column (from ``generate_signals``).

    Returns
    -------
    Signal
    """
    if df.empty or "signal" not in df.columns:
        return Signal.HOLD
    return df["signal"].iloc[-1]
