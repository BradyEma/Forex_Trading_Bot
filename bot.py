import MetaTrader5 as mt5
import pandas as pd
import numpy as np
import logging
import os
import sys
from time import sleep
from datetime import datetime
from dotenv import load_dotenv
from telegram import Bot
import warnings
warnings.filterwarnings("ignore", category=UserWarning, module='telegram')

# === Load environment variables ===
load_dotenv()

# === Logging Configuration ===
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# === Configuration ===
account = int(os.getenv("MT5_ACCOUNT", "0"))
password = os.getenv("MT5_PASSWORD")
server = os.getenv("MT5_SERVER")
symbol = os.getenv("SYMBOL", "XAUUSD")
default_lot = float(os.getenv("LOT_SIZE", 0.01))
telegram_token = os.getenv("TELEGRAM_TOKEN")
telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
bot = Bot(token=telegram_token)

# === Initialize MT5 ===
def initialize_mt5():
    if not mt5.initialize():
        logging.error("Failed to initialize MetaTrader 5.")
        sys.exit()
    if not mt5.login(account, password=password, server=server):
        logging.error(f"MT5 login failed. Error: {mt5.last_error()}")
        mt5.shutdown()
        sys.exit()

# === Telegram Alerts ===
def send_telegram_alert(message):
    try:
        bot.send_message(chat_id=telegram_chat_id, text=message)
    except Exception as e:
        logging.error(f"Telegram alert failed: {e}")

# === Market Data (M15) ===
def get_data(symbol):
    try:
        rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, 100)
        if rates is None:
            return pd.DataFrame()
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df
    except Exception as e:
        logging.error(f"Error retrieving data: {e}")
        return pd.DataFrame()

# === Indicator Calculations ===
def calculate_indicators(data, rsi_period=21, macd_fast=14, macd_slow=30, macd_signal=9):
    delta = data['close'].diff()
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, -delta, 0)

    avg_gain = pd.Series(gain).rolling(window=rsi_period).mean()
    avg_loss = pd.Series(loss).rolling(window=rsi_period).mean()
    rs = avg_gain / avg_loss
    data['rsi'] = 100 - (100 / (1 + rs))

    exp1 = data['close'].ewm(span=macd_fast, adjust=False).mean()
    exp2 = data['close'].ewm(span=macd_slow, adjust=False).mean()
    data['macd'] = exp1 - exp2
    data['macd_signal'] = data['macd'].ewm(span=macd_signal, adjust=False).mean()
    return data

# === Signal Logic ===
def check_trade_signal(data):
    if len(data) < 2:
        return None
    latest = data.iloc[-1]
    prev = data.iloc[-2]

    if latest['rsi'] < 30 and latest['macd'] > latest['macd_signal'] and prev['macd'] <= prev['macd_signal']:
        return "buy"
    elif latest['rsi'] > 70 and latest['macd'] < latest['macd_signal'] and prev['macd'] >= prev['macd_signal']:
        return "sell"
    return None

# === Get Current Position Type ===
def get_current_position():
    positions = mt5.positions_get(symbol=symbol)
    if positions and len(positions) > 0:
        return positions[0].type  # 0 = BUY, 1 = SELL
    return None

# === Close Current Position ===
def close_current_position():
    positions = mt5.positions_get(symbol=symbol)
    if not positions:
        return

    for pos in positions:
        order_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
        price = mt5.symbol_info_tick(symbol).bid if order_type == mt5.ORDER_TYPE_BUY else mt5.symbol_info_tick(symbol).ask

        close_request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": pos.volume,
            "type": order_type,
            "position": pos.ticket,
            "price": price,
            "deviation": 20,
            "magic": 123456,
            "comment": "Auto Close",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(close_request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logging.error(f"Failed to close position: {result.retcode}")
        else:
            logging.info(f"Closed position: {pos.ticket}")
            send_telegram_alert(f"✅ Closed {'BUY' if pos.type == 0 else 'SELL'} position.")

# === Place Order ===
def place_order(direction, price):
    order_type = mt5.ORDER_TYPE_BUY if direction == "buy" else mt5.ORDER_TYPE_SELL

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": default_lot,
        "type": order_type,
        "price": price,
        "deviation": 20,
        "magic": 123456,
        "comment": "RSI+MACD Flip Bot (M15)",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    result = mt5.order_send(request)
    if result.retcode != mt5.TRADE_RETCODE_DONE:
        logging.error(f"Trade failed: {result.retcode}")
    else:
        logging.info(f"{direction.upper()} order placed at {price}")
        send_telegram_alert(f"📈 {direction.upper()} order placed @ {price}")
        log_trade_to_csv(direction, price)

# === Log to CSV ===
def log_trade_to_csv(direction, price):
    filename = "trade_log.csv"
    entry = {
        "timestamp": datetime.now(),
        "symbol": symbol,
        "direction": direction,
        "price": price
    }
    df = pd.DataFrame([entry])
    if not os.path.exists(filename):
        df.to_csv(filename, index=False)
    else:
        df.to_csv(filename, mode='a', header=False, index=False)

# === Main Loop ===
def run_trading_bot():
    while True:
        data = get_data(symbol)
        if data.empty or len(data) < 35:
            logging.warning("Not enough data.")
            sleep(60)
            continue

        data = calculate_indicators(data)
        signal = check_trade_signal(data)
        current_pos = get_current_position()

        if signal == "buy" and current_pos != 0:
            logging.info("Flipping to BUY")
            close_current_position()
            sleep(2)
            price = mt5.symbol_info_tick(symbol).ask
            place_order("buy", price)

        elif signal == "sell" and current_pos != 1:
            logging.info("Flipping to SELL")
            close_current_position()
            sleep(2)
            price = mt5.symbol_info_tick(symbol).bid
            place_order("sell", price)

        else:
            logging.info("No flip signal. Holding...")

        # Sleep for 15 minutes
        sleep(900)

# === Run Bot ===
if __name__ == "__main__":
    initialize_mt5()
    run_trading_bot()
