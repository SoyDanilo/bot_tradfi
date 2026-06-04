"""
main.py — Main entry point for the Quant Trading Bot.

Usage:
    python main.py backtest     → run backtest on historical data
    python main.py paper        → run live paper trading (simulated real-time)

Modes:
    - ``backtest``: Downloads historical data and runs the backtesting engine.
    - ``paper``:    Periodically fetches latest data and generates signals
                    (simulated real-time paper trading).
"""

import argparse
import logging
import sys
import time
from datetime import datetime, timedelta

import pandas as pd

import config
from data_fetcher import fetch_historical_data, fetch_multiple_tickers
from indicators import add_indicators
from strategy import generate_signals, latest_signal, Signal
from risk_manager import RiskManager
from broker_sim import BrokerSim
from backtester import run_backtest

# ── Logging setup ─────────────────────────────────────────────────────────


def setup_logging() -> None:
    logging.basicConfig(
        level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(config.LOG_FILE),
            logging.StreamHandler(sys.stdout),
        ],
    )


logger = logging.getLogger("TradingBot")


# ── Backtest mode ─────────────────────────────────────────────────────────


def mode_backtest(tickers: list[str] | None = None) -> None:
    """Run backtesting on historical data for one or more tickers."""
    tickers = tickers or config.TICKERS
    logger.info("=" * 55)
    logger.info("  BACKTEST MODE — Press Ctrl+C to stop")
    logger.info("=" * 55)

    end = datetime.now().strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=730)).strftime("%Y-%m-%d")

    data = fetch_multiple_tickers(tickers, start_date=start, end_date=end)

    if not data:
        logger.error("No data retrieved. Aborting backtest.")
        return

    results = []
    for ticker in tickers:
        df = data.get(ticker)
        if df is None or df.empty:
            logger.warning(f"No data for {ticker}, skipping.")
            continue

        logger.info(f"\nRunning backtest for {ticker}...")
        result = run_backtest(ticker, df, config.INITIAL_CAPITAL, verbose=True)
        results.append(result)

    # ── Summary across all tickers ───────────────────────────────────────
    if results:
        print("\n")
        print("╔══════════════════════════════════════════════════════════╗")
        print("║              MULTI-TICKER SUMMARY                       ║")
        print("╠════════════╦══════════╦══════════╦════════╦═════════════╣")
        print("║  Ticker    ║ Return % ║ Max DD % ║ Win %  ║  Trades     ║")
        print("╠════════════╬══════════╬══════════╬════════╬═════════════╣")
        for r in results:
            print(f"║ {r.ticker:<10} ║ {r.total_return_pct:>8.2f} ║ {r.max_drawdown_pct:>8.2f} ║"
                  f" {r.win_rate:>6.2f} ║ {r.num_trades:>10d}  ║")
        print("╚════════════╩══════════╩══════════╩════════╩═════════════╝")


# ── Paper trading mode ────────────────────────────────────────────────────


def mode_paper(tickers: list[str] | None = None) -> None:
    """Simulated real-time paper trading.

    Fetches latest data, computes indicators, and reports signals
    without executing real trades.
    """
    tickers = tickers or config.TICKERS
    logger.info("=" * 55)
    logger.info("  PAPER TRADING MODE — Press Ctrl+C to stop")
    logger.info("=" * 55)

    risk_mgr = RiskManager(config.INITIAL_CAPITAL)
    broker = BrokerSim(config.INITIAL_CAPITAL)

    lookback_days = 400  # enough for SMA-200 + buffer

    try:
        while True:
            print("\n" + "─" * 50)
            print(f"  Market scan: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("─" * 50)

            start = (datetime.now() - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
            end = datetime.now().strftime("%Y-%m-%d")

            for ticker in tickers:
                df = fetch_historical_data(ticker, start_date=start, end_date=end)
                if df.empty:
                    logger.warning(f"No data for {ticker}.")
                    continue

                df = add_indicators(df)
                latest_row = df.iloc[-1]
                current_price = float(latest_row["close"])

                # ── Check open positions for exits ──────────────────────
                if broker.is_position_open(ticker):
                    should_exit, reason = risk_mgr.check_exit_conditions(ticker, current_price)
                    exit_reason = reason
                    if not should_exit:
                        df_signals = generate_signals(df)
                        sig = latest_signal(df_signals)
                        if sig == Signal.SELL:
                            should_exit = True
                            exit_reason = "RSI > 70"

                    if should_exit:
                        broker.sell(ticker, current_price, reason=exit_reason)
                        risk_mgr.close_position(ticker)
                    continue

                # ── Check for new entry ─────────────────────────────────
                df_signals = generate_signals(df)
                sig = latest_signal(df_signals)

                if sig == Signal.BUY:
                    risk_check = risk_mgr.can_open_trade(ticker, current_price, broker.cash)
                    if risk_check.allowed:
                        logger.info(
                            f"📈 SIGNAL: BUY {ticker} @ ${current_price:.2f} "
                            f"| RSI={latest_row['rsi']:.1f} "
                            f"| SMA50={latest_row['sma_50']:.2f} "
                            f"| SMA200={latest_row['sma_200']:.2f}"
                        )
                        broker.buy(
                            ticker=ticker,
                            price=current_price,
                            quantity=risk_check.quantity,
                            stop_loss=risk_check.stop_loss_price,
                            take_profit=risk_check.take_profit_price,
                        )
                        risk_mgr.open_position(ticker, current_price)
                    else:
                        logger.debug(f"BUY signal for {ticker} but risk check failed: {risk_check.reason}")

                elif sig == Signal.SELL:
                    logger.info(
                        f"📉 SIGNAL: SELL {ticker} @ ${current_price:.2f} "
                        f"| RSI={latest_row['rsi']:.1f} (overbought)"
                    )

                else:
                    rsi_val = latest_row.get("rsi", float("nan"))
                    if not pd.isna(rsi_val):
                        logger.debug(
                            f"HOLD {ticker} @ ${current_price:.2f} | RSI={rsi_val:.1f}"
                        )

            # ── Portfolio summary ───────────────────────────────────────
            current_prices = {}
            for t in tickers:
                last_bar = fetch_historical_data(t, start_date=(datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d"))
                if not last_bar.empty:
                    current_prices[t] = float(last_bar["close"].iloc[-1])

            summary = broker.portfolio_summary(current_prices)
            print("\n  Portfolio:")
            for k, v in summary.items():
                label = k.replace("_", " ").title()
                print(f"    {label:<20}: {v}")

            # ── Sleep ───────────────────────────────────────────────────
            print("\n  Waiting 60 seconds for next scan... (Ctrl+C to exit)")
            time.sleep(60)

    except KeyboardInterrupt:
        logger.info("\nPaper trading stopped by user.")
        final_summary = broker.portfolio_summary(current_prices if current_prices else {})
        logger.info(f"Final portfolio: {final_summary}")


# ── CLI entry point ───────────────────────────────────────────────────────


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Quantitative Trading Bot — Paper Trading & Backtesting",
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="backtest",
        choices=["backtest", "paper"],
        help="Operation mode: 'backtest' (default) or 'paper'.",
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        default=None,
        help="Override tickers. Example: --tickers AAPL MSFT TSLA",
    )
    parser.add_argument(
        "--capital",
        type=float,
        default=None,
        help="Override initial capital. Default: 10 000",
    )
    return parser.parse_args()


def main() -> None:
    setup_logging()
    args = parse_args()

    tickers = args.tickers or config.TICKERS
    if args.capital is not None:
        config.INITIAL_CAPITAL = args.capital

    logger.info(f"Starting Quant Trading Bot — Mode: {args.mode}")
    logger.info(f"Tickers: {', '.join(tickers)}")
    logger.info(f"Initial Capital: ${args.capital or config.INITIAL_CAPITAL:,.2f}")

    if args.mode == "backtest":
        mode_backtest(tickers)
    elif args.mode == "paper":
        mode_paper(tickers)


if __name__ == "__main__":
    main()
