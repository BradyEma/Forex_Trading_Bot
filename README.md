# 📊 XAUUSD M15 RSI + MACD Trading Bot

This is an automated trading bot built using Python and the MetaTrader 5 (MT5) API. It trades **XAUUSD (Gold)** on the **15-minute (M15)** timeframe using a combination of **RSI** and **MACD** indicators to detect market reversals and execute trades automatically.

---

## ⚙️ Features

- ✅ Automatically places **buy/sell orders** based on RSI + MACD crossover strategy.
- ✅ Closes existing positions before flipping to a new one.
- ✅ Pulls live market data using the MT5 Python API.
- ✅ Sends **Telegram alerts** for each trade.
- ✅ Logs trades into a `trade_log.csv` file.
- ✅ Runs continuously every 15 minutes.

---

## 🧠 Strategy Overview

### Buy Signal
- RSI < 30 (**oversold**)
- MACD crosses above MACD signal line

### Sell Signal
- RSI > 70 (**overbought**)
- MACD crosses below MACD signal line

> Signals must be confirmed on the current and previous candles to avoid false triggers.

---

## 📦 Requirements

- MetaTrader 5 desktop terminal (logged in and configured)
- Python 3.8+
- MT5 Python module
- Telegram Bot API token and chat ID
- `.env` file with the following:
  ```env
  MT5_ACCOUNT=123456
  MT5_PASSWORD=yourpassword
  MT5_SERVER=YourBroker-Server
  TELEGRAM_TOKEN=your_telegram_token
  TELEGRAM_CHAT_ID=your_chat_id
  SYMBOL=XAUUSD
  LOT_SIZE=0.01
