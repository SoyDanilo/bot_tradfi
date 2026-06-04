"""
data_fetcher.py — Download OHLCV market data.

Uses the `yfinance` library (free, no API key required) to fetch
historical daily price data from Yahoo Finance.
"""

from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
import yfinance as yf

from config import DATA_SOURCE


def fetch_historical_data(
    ticker: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    interval: str = "1d",
) -> pd.DataFrame:
    """Download historical OHLCV data for a given ticker.

    Parameters
    ----------
    ticker : str
        Stock ticker symbol (e.g., "AAPL").
    start_date : str, optional
        Start date in 'YYYY-MM-DD' format. Defaults to 2 years ago.
    end_date : str, optional
        End date in 'YYYY-MM-DD' format. Defaults to today.
    interval : str
        Data interval ('1d', '1h', '15m', etc.). Default '1d'.

    Returns
    -------
    pd.DataFrame
        DataFrame with columns: Open, High, Low, Close, Volume.
        Index is a DatetimeIndex. Returns empty DataFrame on error.
    """
    if start_date is None:
        start_date = (datetime.now() - timedelta(days=730)).strftime("%Y-%m-%d")
    if end_date is None:
        end_date = datetime.now().strftime("%Y-%m-%d")

    print(f"[DATA] Fetching {ticker} from {start_date} to {end_date}...")

    try:
        df = yf.download(
            tickers=ticker,
            start=start_date,
            end=end_date,
            interval=interval,
            progress=False,
            auto_adjust=True,
        )
    except Exception as e:
        print(f"[DATA] Error fetching {ticker}: {e}")
        return pd.DataFrame()

    if df.empty:
        print(f"[DATA] No data returned for {ticker}.")
        return pd.DataFrame()

    # Standardise column names to lowercase
    df.columns = [col[0].lower() if isinstance(col, tuple) else col.lower()
                  for col in df.columns]

    # Ensure we have the columns we need
    required = {"open", "high", "low", "close", "volume"}
    if not required.issubset(df.columns):
        print(f"[DATA] Missing required columns for {ticker}. Got: {list(df.columns)}")
        return pd.DataFrame()

    print(f"[DATA] Retrieved {len(df)} rows for {ticker}.")
    return df


def get_latest_price(ticker: str) -> Optional[float]:
    """Get the latest available close price for a ticker.

    Parameters
    ----------
    ticker : str
        Stock ticker symbol.

    Returns
    -------
    float or None
        Latest close price, or None on failure.
    """
    try:
        df = fetch_historical_data(ticker, start_date=(datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d"))
        if df.empty:
            return None
        return float(df["close"].iloc[-1])
    except Exception as e:
        print(f"[DATA] Error getting latest price for {ticker}: {e}")
        return None


def fetch_multiple_tickers(
    tickers: list,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    interval: str = "1d",
) -> dict:
    """Download historical data for multiple tickers at once.

    Returns a dict mapping ticker -> DataFrame.
    """
    result = {}
    for ticker in tickers:
        df = fetch_historical_data(ticker, start_date, end_date, interval)
        if not df.empty:
            result[ticker] = df
    return result
