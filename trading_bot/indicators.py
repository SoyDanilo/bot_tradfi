"""
indicators.py — Technical analysis indicators.

Provides pure functions to compute:
    - Relative Strength Index (RSI)
    - Simple Moving Average (SMA)

All functions accept and return pandas objects so they compose cleanly
with the rest of the pipeline.
"""

import pandas as pd
import numpy as np


def compute_sma(series: pd.Series, period: int) -> pd.Series:
    """Compute Simple Moving Average over a rolling window.

    Parameters
    ----------
    series : pd.Series
        Price series (typically close prices).
    period : int
        Window length in periods.

    Returns
    -------
    pd.Series
        SMA values, with NaN where insufficient data exists.
    """
    return series.rolling(window=period, min_periods=period).mean()


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Compute the Relative Strength Index (RSI).

    Uses Wilder's smoothing method (the same as the original Welles Wilder
    implementation).

    RSI = 100 - (100 / (1 + RS))
    RS  = average gain / average loss

    Parameters
    ----------
    series : pd.Series
        Price series (typically close prices).
    period : int
        Look-back period (default 14).

    Returns
    -------
    pd.Series
        RSI values in range [0, 100].  NaN where insufficient data.
    """
    delta = series.diff()

    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)

    # Wilder's smoothed average
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))

    return rsi


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add RSI, SMA_50, and SMA_200 columns to a OHLCV DataFrame.

    The DataFrame must contain a 'close' column.

    Parameters
    ----------
    df : pd.DataFrame
        OHLCV data with at least a 'close' column.

    Returns
    -------
    pd.DataFrame
        Original DataFrame with extra columns added:
        - rsi
        - sma_50
        - sma_200
    """
    df = df.copy()
    df["sma_50"] = compute_sma(df["close"], 50)
    df["sma_200"] = compute_sma(df["close"], 200)
    df["rsi"] = compute_rsi(df["close"], 14)
    return df
