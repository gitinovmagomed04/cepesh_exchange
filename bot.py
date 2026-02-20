import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
import aiohttp
from typing import Dict, Any, Optional
import matplotlib.pyplot as plt
import io
from datetime import datetime, timedelta

# Настройка логирования (чтобы видеть ошибки)
logging.basicConfig(level=logging.INFO)

# ТВОЙ ТОКЕН (уже вставлен)
TOKEN = "8409508754:AAFOgIEb2XXFJIFNDhF0ug8CX2CZay1HyoY"

# Создаем объекты бота
bot = Bot(token=TOKEN)
dp = Dispatcher()

# Словарь для сопоставления ID бирж (как их называет CoinGecko) с человеческими названиями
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
    """
    Получает данные о монете с CoinGecko API
    """
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}"
    params = {
        "tickers": "true",
        "market_data": "true",
        "community_data": "false",
        "developer_data": "false",
        "sparkline": "false"
    }
    
    headers = {
        "Accept": "application/json"
    }
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url, params=params, headers=headers, timeout=10) as response:
                if response.status == 200:
                    return await response.json()
                elif response.status == 429:
                    logging.error("Rate limit exceeded (429)")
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
    """
    Создаёт график цены монеты за указанный период
    """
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
            print(f"Ошибка создания графика: {e}")
            return None
    return None

def format_price_message(data: Dict[str, Any], coin_name: str) -> str:
    """
    Форматирует полученные данные в красивое сообщение
    """
    if not data or "market_data" not in data:
        return "❌ Не удалось получить данные. Проверь название монеты или попробуй позже."
    
    if isinstance(data, dict) and data.get("error") == "rate_limit":
        return "⚠️ Слишком много запросов. Подожди минуту и попробуй снова."
    
    market_data = data["market_data"]
    symbol = data["symbol"].upper()
    name = data["name"]
    
    current_price = market_data["current_price"].get("usd", 0)
    
    price_change_24h = market_data.get("price_change_percentage_24h", 0)
    price_change_24h_formatted = f"{price_change_24h:+.2f}%" if price_change_24h else "N/A"
    
    if price_change_24h and price_change_24h > 0:
        trend_emoji = "📈"
    elif price_change_24h and price_change_24h < 0:
        trend_emoji = "📉"
    else:
        trend_emoji = "➡️"
    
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
                    exchange_prices[exchange_id] = {
                        "name": EXCHANGES[exchange_id],
                        "price": price,
                        "volume": ticker.get("converted_volume", {}).get("usd", 0)
                    }
    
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
    welcome_text = (
        "🚀 *Крипто-бот запущен!*\n\n"
        "Просто напиши название монеты (например: bitcoin, ethereum, solana)\n"
        "и я покажу её цену на всех популярных биржах.\n\n"
        "Поддерживаемые биржи:\n"
        "• Binance • Bybit • OKX • KuCoin • Kraken\n"
        "• Gate.io • HTX • Coinbase • MEXC\n\n"
        "⚡ Данные предоставлены CoinGecko"
    )
    await message.answer(welcome_text, parse_mode="Markdown")

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    help_text = (
        "📖 *Как пользоваться:*\n\n"
        "• Отправь название монеты (например: `bitcoin`)\n"
        "• Или используй тикер (например: `BTC`, `ETH`, `SOL`)\n\n"
        "Команды:\n"
        "/start - Запустить бота\n"
        "/help - Показать это сообщение\n"
        "/btc - Цена Bitcoin (быстрая команда)\n"
        "/eth - Цена Ethereum\n"
        "/sol - Цена Solana"
    )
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
        await message.answer("📊 Использование: /chart <монета> [дни]\n\nНапример: /chart bitcoin 7\n/chart eth 1\n/chart sol")
        return
    
    coin_input = args[1].lower()
    days = 1
    
    if len(args) > 2:
        try:
            days = int(args[2])
            if days > 30:
                days = 30
            if days < 1:
                days = 1
        except:
            pass
    
    status_msg = await message.answer(f"📊 Рисую график для {coin_input.upper()} за {days} день...")
    
    popular_coins = {
        "btc": "bitcoin", "bitcoin": "bitcoin",
        "eth": "ethereum", "ethereum": "ethereum",
        "sol": "solana", "solana": "solana",
        "doge": "dogecoin", "dogecoin": "dogecoin",
        "xrp": "ripple", "ripple": "ripple",
        "ada": "cardano", "cardano": "cardano",
        "trx": "tron", "tron": "tron"
    }
    
    coin_id = popular_coins.get(coin_input, coin_input)
    
    chart_buf = await create_price_chart(coin_id, days)
    
    if chart_buf:
        await status_msg.delete()
        await message.answer_photo(
            photo=types.BufferedInputFile(chart_buf.getvalue(), filename="chart.png"),
            caption=f"📈 График {coin_input.upper()} за {days} день"
        )
    else:
        await status_msg.edit_text(f"❌ Не удалось создать график для {coin_input}. Попробуй другую монету.")

@dp.message()
async def handle_coin_name(message: types.Message):
    coin_input = message.text.strip().lower()
    coin_input = coin_input.replace('$', '').replace('/', '').replace('  ', ' ').strip()
    
    status_msg = await message.answer(f"🔍 Ищу «{coin_input}»... (это может занять несколько секунд)")
    
    popular_coins = {
        "btc": "bitcoin", "bitcoin": "bitcoin", "₿": "bitcoin",
        "eth": "ethereum", "ethereum": "ethereum", "Ξ": "ethereum",
        "sol": "solana", "solana": "solana", "◎": "solana",
        "xrp": "ripple", "ripple": "ripple",
        "doge": "dogecoin", "dogecoin": "dogecoin", "dog": "dogecoin", "🐕": "dogecoin",
        "trx": "tron", "tron": "tron",
        "ton": "the-open-network", "toncoin": "the-open-network",
        "ada": "cardano", "cardano": "cardano",
        "matic": "matic-network", "polygon": "matic-network",
        "dot": "polkadot", "polkadot": "polkadot",
        "shib": "shiba-inu", "shiba": "shiba-inu", "shibainu": "shiba-inu",
        "pepe": "pepe", "pepecoin": "pepe", "🐸": "pepe",
        "wif": "dogwifhat", "dogwifhat": "dogwifhat",
        "bonk": "bonk", "bonkcoin": "bonk",
        "floki": "floki", "flokicoin": "floki",
        "uni": "uniswap", "uniswap": "uniswap",
        "link": "chainlink", "chainlink": "chainlink",
        "avax": "avalanche-2", "avalanche": "avalanche-2",
        "near": "near", "nearprotocol": "near",
        "apt": "aptos", "aptos": "aptos",
        "sui": "sui", "sui coin": "sui",
        "arb": "arbitrum", "arbitrum": "arbitrum",
        "op": "optimism", "optimism": "optimism",
        "ltc": "litecoin", "litecoin": "litecoin",
        "bch": "bitcoin-cash", "bitcoincash": "bitcoin-cash",
        "etc": "ethereum-classic", "ethereumclassic": "ethereum-classic",
        "xlm": "stellar", "stellar": "stellar",
        "vet": "vechain", "vechain": "vechain",
        "atom": "cosmos", "cosmos": "cosmos",
        "algo": "algorand", "algorand": "algorand",
        "icp": "internet-computer", "internetcomputer": "internet-computer"
    }
    
    if coin_input in popular_coins:
        coin_id = popular_coins[coin_input]
        await status_msg.edit_text(f"🔍 Нашёл в популярных: ищу цену {coin_input.upper()}...")
        data = await fetch_crypto_price(coin_id)
        if data and "market_data" in data:
            response = format_price_message(data, coin_id)
            await status_msg.edit_text(response, parse_mode="Markdown", disable_web_page_preview=True)
            
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            chart_button = InlineKeyboardMarkup(
                inline_keyboard=[[
                    InlineKeyboardButton(text="📊 Показать график", callback_data=f"chart_{coin_id}")
                ]]
            )
            await message.answer("Хочешь увидеть график?", reply_markup=chart_button)
            return
    
    await status_msg.edit_text(f"🔍 Ищу «{coin_input}» через поиск CoinGecko...")
    
    search_queries = [coin_input]
    
    if len(coin_input) <= 6 and coin_input.isalpha():
        common_names = {
            "btc": ["bitcoin"], "eth": ["ethereum"], "sol": ["solana"],
            "xrp": ["ripple"], "doge": ["dogecoin"], "ada": ["cardano"],
            "trx": ["tron"], "ton": ["toncoin"], "shib": ["shiba"],
            "pepe": ["pepe"], "wif": ["dogwifhat"], "apt": ["aptos"],
            "arb": ["arbitrum"], "op": ["optimism"], "sui": ["sui"]
        }
        if coin_input in common_names:
            search_queries.extend(common_names[coin_input])
    
    if " " in coin_input:
        search_queries.append(coin_input.replace(" ", "-"))
    
    found_coin = None
    found_coin_name = None
    found_coin_id = None
    
    async with aiohttp.ClientSession() as session:
        for query in search_queries:
            try:
                search_url = f"https://api.coingecko.com/api/v3/search?query={query}"
                async with session.get(search_url) as response:
                    if response.status == 200:
                        search_data = await response.json()
                        
                        if search_data.get('coins') and len(search_data['coins']) > 0:
                            found_coin = search_data['coins'][0]
                            found_coin_id = found_coin['id']
                            found_coin_name = found_coin['name']
                            found_coin_symbol = found_coin['symbol'].upper()
                            
                            await status_msg.edit_text(f"🔍 Нашёл: {found_coin_name} ({found_coin_symbol}), ищу цену...")
                            
                            data = await fetch_crypto_price(found_coin_id)
                            if data and "market_data" in data:
                                response = format_price_message(data, found_coin_id)
                                await status_msg.edit_text(response, parse_mode="Markdown", disable_web_page_preview=True)
                                
                                from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
                                chart_button = InlineKeyboardMarkup(
                                    inline_keyboard=[[
                                        InlineKeyboardButton(text="📊 Показать график", callback_data=f"chart_{found_coin_id}")
                                    ]]
                                )
                                await message.answer("Хочешь увидеть график?", reply_markup=chart_button)
                                return
            except:
                continue
    
    await status_msg.edit_text(f"🔍 Пробую прямой запрос для «{coin_input}»...")
    data = await fetch_crypto_price(coin_input)
    
    if data and "market_data" in data:
        response = format_price_message(data, coin_input)
        await status_msg.edit_text(response, parse_mode="Markdown", disable_web_page_preview=True)
        
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        chart_button = InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(text="📊 Показать график", callback_data=f"chart_{coin_input}")
            ]]
        )
        await message.answer("Хочешь увидеть график?", reply_markup=chart_button)
        return
    
    error_message = f"❌ Монета «{coin_input}» не найдена.\n\n"
    
    ticker_hints = {
        "btc": "Bitcoin (используй 'bitcoin')",
        "eth": "Ethereum (используй 'ethereum')", 
        "sol": "Solana (используй 'solana')",
        "xrp": "Ripple (используй 'ripple' или 'xrp')",
        "doge": "Dogecoin (используй 'dogecoin')",
        "ada": "Cardano (используй 'cardano')",
        "trx": "TRON (используй 'tron')",
        "ton": "Toncoin (используй 'ton' или 'toncoin')",
        "shib": "Shiba Inu (используй 'shiba' или 'shib')",
        "pepe": "Pepe (используй 'pepe')",
        "apt": "Aptos (используй 'aptos')",
        "arb": "Arbitrum (используй 'arbitrum')",
        "op": "Optimism (используй 'optimism')",
        "sui": "Sui (используй 'sui')",
        "wif": "Dogwifhat (используй 'dogwifhat' или 'wif')",
        "bonk": "Bonk (используй 'bonk')",
        "floki": "Floki (используй 'floki')"
    }
    
    if coin_input in ticker_hints:
        error_message += f"💡 Подсказка: {ticker_hints[coin_input]}"
    elif len(coin_input) <= 5 and coin_input.isalpha():
        error_message += f"💡 Попробуй написать полное название монеты (например, 'bitcoin' вместо 'btc')"
    else:
        error_message += f"💡 Проверь название на CoinGecko: https://www.coingecko.com/ru/search?query={coin_input}"
    
    await status_msg.edit_text(error_message)

@dp.callback_query(lambda c: c.data.startswith('chart_'))
async def process_chart_callback(callback_query: types.CallbackQuery):
    coin_id = callback_query.data.replace('chart_', '')
    
    await callback_query.message.answer(f"📊 Рисую график для {coin_id}...")
    
    chart_buf = await create_price_chart(coin_id, 1)
    
    if chart_buf:
        await callback_query.message.answer_photo(
            photo=types.BufferedInputFile(chart_buf.getvalue(), filename="chart.png"),
            caption=f"📈 График {coin_id} за 1 день"
        )
    else:
        await callback_query.message.answer(f"❌ Не удалось создать график для {coin_id}")
    
    await callback_query.answer()

async def main():
    print("🤖 Бот запущен и готов к работе...")
    print(f"Токен: {TOKEN[:10]}... (первые 10 символов)")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())