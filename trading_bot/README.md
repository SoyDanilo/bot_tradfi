# Quant Trading Bot

> **⚠️ DISCLAIMER:** This software is for **educational purposes only**.  
> It does **NOT** execute real-money trades by default (paper trading only).  
> Use at your own risk. The authors assume no liability for financial losses.

## Overview

A modular quantitative trading bot written in Python that:

- 📊 Fetches **real market data** from Yahoo Finance (free, no API key needed)
- 🔍 Computes **RSI (14)** and **SMA (50 / 200)** technical indicators
- 🚦 Generates **buy/sell signals** based on RSI + trend confirmation
- 🛡️ Enforces **risk management** (2 % risk per trade, 3 % SL, 6 % TP)
- 📈 **Backtests** strategies on historical data with full metrics
- 🧾 **Paper trades** in simulated real-time (no real money)
- 📝 **Logs** every signal and trade to file and console

## Project Structure

```
trading_bot/
├── config.py          # Configuration settings (tickers, thresholds, risk)
├── data_fetcher.py    # Yahoo Finance OHLCV data download
├── indicators.py      # RSI and SMA calculations
├── strategy.py        # Signal generation (buy/sell/hold)
├── risk_manager.py    # Position sizing, stop-loss, take-profit
├── broker_sim.py      # Paper-trading broker simulation
├── backtester.py      # Historical backtesting engine
├── main.py            # CLI entry point
├── requirements.txt   # Python dependencies
└── README.md          # This file
```

## Setup

### 1. Install Python 3.10+

Download from [python.org](https://www.python.org/downloads/).

### 2. Install dependencies

```bash
cd trading_bot
pip install -r requirements.txt
```

### 3. Run the bot

#### Backtest mode (default)

```bash
python main.py backtest
```

This downloads 2 years of historical data for the configured tickers and runs the strategy. Results include total return, max drawdown, win rate, etc.

#### Custom tickers / capital

```bash
python main.py backtest --tickers AAPL TSLA NVDA --capital 50000
```

#### Paper trading (simulated real-time)

```bash
python main.py paper
```

Scans the market every 60 seconds, computes signals, and reports potential trades.

## Strategy

| Condition                                          | Action      |
|----------------------------------------------------|-------------|
| RSI < 30 **AND** SMA50 > SMA200 (uptrend)         | **BUY**     |
| RSI > 70  **OR** stop-loss / take-profit triggered | **SELL**    |

## Risk Management

| Parameter              | Value   |
|------------------------|---------|
| Max risk per trade     | 2 %     |
| Stop loss              | 3 %     |
| Take profit            | 6 %     |
| Max positions/asset    | 1       |

## Configuring

All knobs are in `config.py`:

- `TICKERS` — list of symbols to trade
- `INITIAL_CAPITAL` — starting cash
- `RSI_OVERSOLD` / `RSI_OVERBOUGHT` — threshold tuning
- `STOP_LOSS_PCT` / `TAKE_PROFIT_PCT` — risk levels

## License

MIT — For educational use only.
