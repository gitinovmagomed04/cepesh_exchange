import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
import aiohttp
from typing import Dict, Any, Optional
import matplotlib.pyplot as plt
import io
from datetime import datetime, timedelta

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# ТВОЙ ТОКЕН
TOKEN = "8409508754:AAFOgIEb2XXFJIFNDhF0ug8CX2CZay1HyoY"

bot = Bot(token=TOKEN)
dp = Dispatcher()

EXCHANGES = {
    "binance": "Binance",
    "bybit": "Bybit",
    "okx": "OKX",
    "kucoin": "KuCoin",
    "kraken": "Kraken",
    "gate": "Gate.io",
    "huobi": "HTX (Huobi)",
    "coinbase_spot": "Coinbase",
    "mexc": "MEXC"
}

async def fetch_crypto_price(coin_id: str = "bitcoin") -> Optional[Dict[str, Any]]:
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}"
    params = {
        "tickers": "true",
        "market_data": "true",
        "community_data": "false",
        "developer_data": "false",
        "sparkline": "false"
    }
    headers = {"Accept": "application/json"}

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url, params=params, headers=headers, timeout=10) as response:
                if response.status == 200:
                    return await response.json()
                elif response.status == 429:
                    logging.error(f"Rate limit (429)")
                    return {"error": "rate_limit"}
                else:
                    logging.error(f"API error: {response.status}")
                    return None
        except asyncio.TimeoutError:
            logging.error("Request timeout")
            return None
        except Exception as e:
            logging.error(f"Request failed: {e}")
            return None

async def create_price_chart(coin_id: str, days: int = 1):
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart?vs_currency=usd&days={days}"
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    prices = data['prices']
                    dates = [datetime.fromtimestamp(p[0]/1000) for p in prices]
                    price_values = [p[1] for p in prices]

                    plt.figure(figsize=(10, 5))
                    plt.plot(dates, price_values, linewidth=2, color='#0066cc')
                    plt.title(f'{coin_id.upper()} цена за {days} день', fontsize=14, fontweight='bold')
                    plt.xlabel('Время')
                    plt.ylabel('Цена (USD)')
                    plt.grid(True, alpha=0.3)

                    if days == 1:
                        plt.gcf().autofmt_xdate()

                    buf = io.BytesIO()
                    plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
                    buf.seek(0)
                    plt.close()
                    return buf
                else:
                    return None
        except Exception as e:
            print(f"Ошибка графика: {e}")
            return None
    return None

def format_price_message(data: Dict[str, Any], coin_name: str) -> str:
    if not data or "market_data" not in data:
        return "❌ Не удалось получить данные."
    if isinstance(data, dict) and data.get("error") == "rate_limit":
        return "⚠️ Слишком много запросов. Подожди минуту."

    market_data = data["market_data"]
    symbol = data["symbol"].upper()
    name = data["name"]
    current_price = market_data["current_price"].get("usd", 0)
    price_change_24h = market_data.get("price_change_percentage_24h", 0)
    price_change_24h_formatted = f"{price_change_24h:+.2f}%" if price_change_24h else "N/A"
    trend_emoji = "📈" if price_change_24h and price_change_24h > 0 else "📉" if price_change_24h and price_change_24h < 0 else "➡️"

    message = f"💰 *{name} ({symbol})*\n"
    message += f"💵 Текущая цена: `${current_price:,.2f}`\n"
    message += f"{trend_emoji} 24ч: {price_change_24h_formatted}\n\n"
    message += "🏛 *Цены на биржах (USDT пары):*\n"

    tickers = data.get("tickers", [])
    exchange_prices = {}
    for ticker in tickers:
        if ticker["target"] in ["USDT", "USDC"]:
            exchange_id = ticker["market"]["identifier"]
            if exchange_id in EXCHANGES:
                price = ticker.get("converted_last", {}).get("usd", ticker.get("last", 0))
                if price and price > 0:
                    exchange_prices[exchange_id] = {"name": EXCHANGES[exchange_id], "price": price}

    if exchange_prices:
        for exchange_id in sorted(exchange_prices.keys(), key=lambda x: EXCHANGES[x]):
            data = exchange_prices[exchange_id]
            message += f"  • {data['name']}: `${data['price']:,.4f}`\n"
    else:
        message += "  Нет данных по USDT парам\n"

    message += f"\n🔗 [Подробнее на CoinGecko](https://www.coingecko.com/ru/монеты/{coin_name.lower()})"
    return message

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    welcome_text = "🚀 *Крипто-бот запущен!*\n\nПросто напиши название монеты (например: bitcoin)"
    await message.answer(welcome_text, parse_mode="Markdown")

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    help_text = "📖 *Как пользоваться:*\n\n• Отправь название монеты (например: `bitcoin`)"
    await message.answer(help_text, parse_mode="Markdown")

@dp.message(Command("btc"))
async def cmd_btc(message: types.Message):
    await message.answer("🔍 Ищу Bitcoin...")
    data = await fetch_crypto_price("bitcoin")
    response = format_price_message(data, "bitcoin")
    await message.answer(response, parse_mode="Markdown", disable_web_page_preview=True)

@dp.message(Command("eth"))
async def cmd_eth(message: types.Message):
    await message.answer("🔍 Ищу Ethereum...")
    data = await fetch_crypto_price("ethereum")
    response = format_price_message(data, "ethereum")
    await message.answer(response, parse_mode="Markdown", disable_web_page_preview=True)

@dp.message(Command("sol"))
async def cmd_sol(message: types.Message):
    await message.answer("🔍 Ищу Solana...")
    data = await fetch_crypto_price("solana")
    response = format_price_message(data, "solana")
    await message.answer(response, parse_mode="Markdown", disable_web_page_preview=True)

@dp.message(Command("chart"))
async def cmd_chart(message: types.Message):
    args = message.text.split()
    if len(args) < 2:
        await message.answer("📊 Использование: /chart <монета> [дни]")
        return
    coin_input = args[1].lower()
    days = 1
    if len(args) > 2:
        try:
            days = int(args[2])
            days = max(1, min(days, 30))
        except:
            pass
    status_msg = await message.answer(f"📊 Рисую график...")
    popular_coins = {"btc": "bitcoin", "eth": "ethereum", "sol": "solana"}
    coin_id = popular_coins.get(coin_input, coin_input)
    chart_buf = await create_price_chart(coin_id, days)
    if chart_buf:
        await status_msg.delete()
        await message.answer_photo(photo=types.BufferedInputFile(chart_buf.getvalue(), filename="chart.png"),
                                   caption=f"📈 График {coin_input.upper()} за {days} день")
    else:
        await status_msg.edit_text(f"❌ Не удалось создать график.")

# =====================================================
# ГЛАВНЫЙ ОБРАБОТЧИК СООБЩЕНИЙ
# =====================================================
@dp.message()
async def handle_coin_name(message: types.Message):
    coin_input = message.text.strip().lower().replace('$', '')

    status_msg = await message.answer(f"🔍 Ищу «{coin_input}»...")

    # --- Популярные монеты (для быстрого поиска) ---
    popular_coins = {
        "btc": "bitcoin", "bitcoin": "bitcoin",
        "eth": "ethereum", "ethereum": "ethereum",
        "sol": "solana", "solana": "solana",
        "doge": "dogecoin", "dogecoin": "dogecoin",
        "trx": "tron", "tron": "tron"
    }

    # Проверяем по словарю
    if coin_input in popular_coins:
        coin_id = popular_coins[coin_input]
        await status_msg.edit_text(f"🔍 Нашёл: {coin_input.upper()}, ищу цену...")
        data = await fetch_crypto_price(coin_id)
        if data and "market_data" in data:
            response = format_price_message(data, coin_id)
            await status_msg.edit_text(response, parse_mode="Markdown", disable_web_page_preview=True)
            # Кнопка для графика
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            chart_button = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📊 График", callback_data=f"chart_{coin_id}")]])
            await message.answer("Хочешь увидеть график?", reply_markup=chart_button)
            return

    # --- Если не нашли в популярных, пробуем через поиск API ---
    await status_msg.edit_text(f"🔍 Ищу через поиск...")
    search_url = f"https://api.coingecko.com/api/v3/search?query={coin_input}"

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(search_url) as response:
                if response.status == 200:
                    search_data = await response.json()
                    if search_data.get('coins') and len(search_data['coins']) > 0:
                        found_coin = search_data['coins'][0]
                        found_coin_id = found_coin['id']
                        found_coin_name = found_coin['name']
                        found_coin_symbol = found_coin['symbol'].upper()
                        await status_msg.edit_text(f"🔍 Нашёл: {found_coin_name} ({found_coin_symbol})...")
                        data = await fetch_crypto_price(found_coin_id)
                        if data and "market_data" in data:
                            response = format_price_message(data, found_coin_id)
                            await status_msg.edit_text(response, parse_mode="Markdown", disable_web_page_preview=True)
                            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
                            chart_button = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📊 График", callback_data=f"chart_{found_coin_id}")]])
                            await message.answer("Хочешь увидеть график?", reply_markup=chart_button)
                            return
        except:
            pass

    # --- Если ничего не нашли ---
    await status_msg.edit_text(f"❌ Монета «{coin_input}» не найдена.")

@dp.callback_query(lambda c: c.data.startswith('chart_'))
async def process_chart_callback(callback_query: types.CallbackQuery):
    coin_id = callback_query.data.replace('chart_', '')
    await callback_query.message.answer(f"📊 Рисую график...")
    chart_buf = await create_price_chart(coin_id, 1)
    if chart_buf:
        await callback_query.message.answer_photo(photo=types.BufferedInputFile(chart_buf.getvalue(), filename="chart.png"),
                                                  caption=f"📈 График {coin_id} за 1 день")
    else:
        await callback_query.message.answer(f"❌ Не удалось создать график.")
    await callback_query.answer()

async def main():
    print("🤖 Бот запущен и готов к работе...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
