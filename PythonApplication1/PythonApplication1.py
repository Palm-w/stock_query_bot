
import csv
import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:
    ZoneInfo = None
    ZoneInfoNotFoundError = Exception


TELEGRAM_API_BASE = "https://api.telegram.org/bot{token}/{method}"
YAHOO_QUOTE_URL = "https://query1.finance.yahoo.com/v7/finance/quote"
STOOQ_QUOTE_URL = "https://stooq.com/q/l/"
REQUEST_TIMEOUT_SECONDS = 12
TELEGRAM_POLL_TIMEOUT_SECONDS = 30
TELEGRAM_POLL_READ_TIMEOUT_SECONDS = TELEGRAM_POLL_TIMEOUT_SECONDS + 15
US_EXCHANGES = {"NMS", "NGM", "NCM", "NAS", "NYQ", "ASE", "PCX", "BATS", "PNK", "OTC"}
WATCHLIST_MAX_SIZE = int(os.getenv("WATCHLIST_MAX_SIZE", "50"))


class BotError(Exception):
    pass


class StockNotFoundError(BotError):
    pass


class WatchlistDuplicateError(BotError):
    pass


class WatchlistNotFoundError(BotError):
    pass


class WatchlistLimitError(BotError):
    pass


def default_database_path():
    return Path(__file__).resolve().parents[1] / "watchlists.sqlite3"


def database_path():
    configured_path = os.getenv("WATCHLIST_DB_PATH")
    if configured_path:
        return Path(configured_path)
    return default_database_path()


def connect_database():
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def init_database():
    with connect_database() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS watchlists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_user_id INTEGER NOT NULL,
                telegram_chat_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                company_name TEXT,
                market TEXT NOT NULL DEFAULT 'US',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (telegram_user_id, telegram_chat_id, symbol)
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_watchlists_user_chat
            ON watchlists (telegram_user_id, telegram_chat_id, created_at)
            """
        )


def http_get_json(url, params=None, timeout=REQUEST_TIMEOUT_SECONDS):
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 TelegramStockBot/1.0",
            "Accept": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            return json.loads(body)
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise BotError("行情接口请求过于频繁，请稍后再试。") from exc
        raise BotError(f"行情接口异常：HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise BotError("网络连接异常，请稍后再试。") from exc
    except json.JSONDecodeError as exc:
        raise BotError("行情接口返回格式异常，请稍后再试。") from exc


def http_get_text(url, params=None, timeout=REQUEST_TIMEOUT_SECONDS):
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 TelegramStockBot/1.0",
            "Accept": "text/csv,text/plain,*/*",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise BotError("行情接口请求过于频繁，请稍后再试。") from exc
        raise BotError(f"行情接口异常：HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise BotError("网络连接异常，请稍后再试。") from exc


def http_post_json(url, payload):
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        body = response.read().decode("utf-8")
        return json.loads(body)


def telegram_url(token, method):
    return TELEGRAM_API_BASE.format(token=token, method=method)


def get_updates(token, offset=None):
    params = {
        "timeout": TELEGRAM_POLL_TIMEOUT_SECONDS,
        "allowed_updates": json.dumps(["message"]),
    }
    if offset is not None:
        params["offset"] = offset
    return http_get_json(
        telegram_url(token, "getUpdates"),
        params,
        timeout=TELEGRAM_POLL_READ_TIMEOUT_SECONDS,
    )


def send_message(token, chat_id, text):
    return http_post_json(
        telegram_url(token, "sendMessage"),
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
        },
    )


def normalize_symbol(symbol):
    return symbol.strip().upper()


def company_name_from_quote(quote):
    symbol = quote.get("symbol", "").upper()
    return quote.get("longName") or quote.get("shortName") or symbol


def fetch_stock_quote(symbol):
    symbol = normalize_symbol(symbol)
    try:
        return fetch_yahoo_stock_quote(symbol)
    except BotError:
        return fetch_stooq_stock_quote(symbol)


def fetch_yahoo_stock_quote(symbol):
    symbol = normalize_symbol(symbol)
    if not symbol:
        raise StockNotFoundError("股票代码为空")

    payload = http_get_json(
        YAHOO_QUOTE_URL,
        {
            "symbols": symbol,
            "fields": ",".join(
                [
                    "symbol",
                    "shortName",
                    "longName",
                    "regularMarketPrice",
                    "regularMarketChange",
                    "regularMarketChangePercent",
                    "regularMarketVolume",
                    "regularMarketTime",
                    "regularMarketPreviousClose",
                    "preMarketPrice",
                    "preMarketChange",
                    "preMarketChangePercent",
                    "preMarketTime",
                    "postMarketPrice",
                    "postMarketChange",
                    "postMarketChangePercent",
                    "postMarketTime",
                    "marketState",
                    "quoteType",
                    "currency",
                    "exchange",
                ]
            ),
        },
    )

    results = payload.get("quoteResponse", {}).get("result", [])
    if not results:
        raise StockNotFoundError(f"未找到股票代码：{symbol}")

    quote = results[0]
    if quote.get("quoteType") not in {"EQUITY", "ETF"}:
        raise StockNotFoundError(f"当前仅支持美股股票或 ETF：{symbol}")

    if quote.get("exchange") not in US_EXCHANGES:
        raise StockNotFoundError(f"当前仅支持美股代码：{symbol}")

    return quote


def fetch_stooq_stock_quote(symbol):
    symbol = normalize_symbol(symbol)
    if not symbol:
        raise StockNotFoundError("股票代码为空")

    text = http_get_text(
        STOOQ_QUOTE_URL,
        {
            "s": f"{symbol.lower()}.us",
            "f": "sd2t2ohlcvn",
            "h": "",
            "e": "csv",
        },
    )
    rows = list(csv.DictReader(text.splitlines()))
    if not rows:
        raise StockNotFoundError(f"未找到股票代码：{symbol}")

    row = rows[0]
    close = parse_float(row.get("Close"))
    if close is None:
        raise StockNotFoundError(f"未找到股票代码：{symbol}")

    return {
        "symbol": symbol,
        "longName": clean_stooq_name(row.get("Name")) or symbol,
        "regularMarketPrice": close,
        "regularMarketChange": None,
        "regularMarketChangePercent": None,
        "regularMarketVolume": parse_int(row.get("Volume")),
        "regularMarketTime": None,
        "regularMarketPreviousClose": None,
        "marketState": "CLOSED",
        "quoteType": "EQUITY",
        "currency": "USD",
        "exchange": "US",
        "dataSource": "Stooq",
        "updatedAtText": format_stooq_time(row.get("Date"), row.get("Time")),
    }


def parse_float(value):
    if value in {None, "", "N/D"}:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def parse_int(value):
    if value in {None, "", "N/D"}:
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def clean_stooq_name(value):
    if not value or value == "N/D":
        return None
    return value.title()


def format_stooq_time(date_value, time_value):
    if not date_value or date_value == "N/D":
        return "暂无"
    if not time_value or time_value == "N/D":
        return date_value
    return f"{date_value} {time_value}"


def pick_session_values(quote):
    market_state = quote.get("marketState") or "UNKNOWN"

    if market_state in {"PRE", "PREPRE"} and quote.get("preMarketPrice") is not None:
        return {
            "label": "盘前",
            "price_label": "盘前价格",
            "price": quote.get("preMarketPrice"),
            "change": quote.get("preMarketChange"),
            "change_percent": quote.get("preMarketChangePercent"),
            "time": quote.get("preMarketTime"),
            "extra": f"昨收价格：{format_money(quote.get('regularMarketPreviousClose'), quote.get('currency'))}",
        }

    if market_state in {"POST", "POSTPOST"} and quote.get("postMarketPrice") is not None:
        return {
            "label": "盘后",
            "price_label": "盘后价格",
            "price": quote.get("postMarketPrice"),
            "change": quote.get("postMarketChange"),
            "change_percent": quote.get("postMarketChangePercent"),
            "time": quote.get("postMarketTime"),
            "extra": f"收盘价格：{format_money(quote.get('regularMarketPrice'), quote.get('currency'))}",
        }

    if market_state == "REGULAR":
        return {
            "label": "盘中",
            "price_label": "当前价格",
            "price": quote.get("regularMarketPrice"),
            "change": quote.get("regularMarketChange"),
            "change_percent": quote.get("regularMarketChangePercent"),
            "time": quote.get("regularMarketTime"),
            "extra": None,
        }

    return {
        "label": "已休市",
        "price_label": "最近价格",
        "price": quote.get("regularMarketPrice"),
        "change": quote.get("regularMarketChange"),
        "change_percent": quote.get("regularMarketChangePercent"),
        "time": quote.get("regularMarketTime"),
        "extra": "提示：当前不是美股正常交易时段，显示最近常规交易价格。",
    }


def format_money(value, currency):
    if value is None:
        return "暂无"
    prefix = "$" if currency == "USD" or not currency else f"{currency} "
    return f"{prefix}{value:,.2f}"


def format_change(change, change_percent):
    if change is None or change_percent is None:
        return "暂无"
    sign = "+" if change >= 0 else ""
    return f"{sign}{change:.2f}（{sign}{change_percent:.2f}%）"


def format_volume(value):
    if value is None:
        return "暂无"
    return f"{int(value):,}"


def format_time(timestamp):
    if not timestamp:
        return "暂无"
    utc_time = datetime.fromtimestamp(int(timestamp), tz=timezone.utc)
    if ZoneInfo is None:
        return utc_time.strftime("%Y-%m-%d %H:%M:%S UTC")

    try:
        eastern_time = utc_time.astimezone(ZoneInfo("America/New_York"))
        return eastern_time.strftime("%Y-%m-%d %H:%M:%S ET")
    except ZoneInfoNotFoundError:
        return utc_time.strftime("%Y-%m-%d %H:%M:%S UTC")


def icon_for_status(status):
    return {
        "盘中": "📈",
        "盘前": "🌅",
        "盘后": "🌙",
        "已休市": "🔒",
    }.get(status, "📌")


def format_quote_message(quote):
    session = pick_session_values(quote)
    symbol = quote.get("symbol", "").upper()
    company_name = company_name_from_quote(quote)
    currency = quote.get("currency") or "USD"

    lines = [
        f"{icon_for_status(session['label'])} {symbol}｜{company_name}",
        f"{session['price_label']}：{format_money(session['price'], currency)}",
        f"涨跌：{format_change(session['change'], session['change_percent'])}",
        f"成交量：{format_volume(quote.get('regularMarketVolume'))}",
        f"交易状态：{session['label']}",
    ]

    if session["extra"]:
        lines.append(session["extra"])

    lines.extend(
        [
            f"更新时间：{quote.get('updatedAtText') or format_time(session['time'])}",
            f"数据源：{quote.get('dataSource') or 'Yahoo Finance'}",
        ]
    )
    return "\n".join(lines)


def help_message():
    return "\n".join(
        [
            "📌 股票查询 Bot 指令",
            "",
            "例子:",
            "/stock NVDA - 查询股票行情",
            "/price NVDA - 查询股票行情",
            "/add NVDA - 添加到自选股",
            "/remove NVDA - 从自选股删除",
            "/watchlist - 查看自选股列表",
            "/help - 查看帮助",
            "",
            "当前最简版支持美股股票与 ETF。",
        ]
    )


def add_to_watchlist(user_id, chat_id, quote):
    symbol = normalize_symbol(quote.get("symbol", ""))
    company_name = company_name_from_quote(quote)

    with connect_database() as connection:
        count = connection.execute(
            """
            SELECT COUNT(*) AS count
            FROM watchlists
            WHERE telegram_user_id = ? AND telegram_chat_id = ?
            """,
            (user_id, chat_id),
        ).fetchone()["count"]
        if count >= WATCHLIST_MAX_SIZE:
            raise WatchlistLimitError(
                f"自选股最多支持 {WATCHLIST_MAX_SIZE} 个，请先删除部分股票。"
            )

        try:
            connection.execute(
                """
                INSERT INTO watchlists (
                    telegram_user_id,
                    telegram_chat_id,
                    symbol,
                    company_name,
                    market
                )
                VALUES (?, ?, ?, ?, 'US')
                """,
                (user_id, chat_id, symbol, company_name),
            )
        except sqlite3.IntegrityError as exc:
            raise WatchlistDuplicateError(
                f"{symbol} 已在你的自选股中，无需重复添加。"
            ) from exc

    return f"已添加 {symbol}｜{company_name} 到自选股。"


def remove_from_watchlist(user_id, chat_id, symbol):
    symbol = normalize_symbol(symbol)
    with connect_database() as connection:
        cursor = connection.execute(
            """
            DELETE FROM watchlists
            WHERE telegram_user_id = ? AND telegram_chat_id = ? AND symbol = ?
            """,
            (user_id, chat_id, symbol),
        )
        if cursor.rowcount == 0:
            raise WatchlistNotFoundError(f"{symbol} 不在你的自选股中。")

    return f"已从自选股删除 {symbol}。"


def list_watchlist(user_id, chat_id):
    with connect_database() as connection:
        rows = connection.execute(
            """
            SELECT symbol, company_name
            FROM watchlists
            WHERE telegram_user_id = ? AND telegram_chat_id = ?
            ORDER BY created_at ASC, id ASC
            """,
            (user_id, chat_id),
        ).fetchall()

    if not rows:
        return "你的自选股列表为空。\n使用 /add NVDA 添加股票。"

    lines = ["⭐ 你的自选股", ""]
    for index, row in enumerate(rows, start=1):
        company_name = row["company_name"] or row["symbol"]
        lines.append(f"{index}. {row['symbol']}｜{company_name}")

    lines.extend(["", "使用 /stock NVDA 查看实时行情。"])
    return "\n".join(lines)


def parse_command(text):
    if not text:
        return None, None

    parts = text.strip().split()
    if not parts:
        return None, None

    command = parts[0].split("@", 1)[0].lower()
    argument = parts[1] if len(parts) > 1 else ""
    return command, argument


def handle_message(message):
    text = message.get("text") or ""
    chat = message.get("chat") or {}
    user = message.get("from") or {}
    chat_id = chat.get("id")
    user_id = user.get("id")
    command, argument = parse_command(text)

    if command in {"/help", "/start"}:
        return help_message()

    if command == "/watchlist":
        if user_id is None or chat_id is None:
            return "无法识别当前 Telegram 用户或聊天。"
        return list_watchlist(user_id, chat_id)

    if command in {"/add", "/remove"} and (user_id is None or chat_id is None):
        return "无法识别当前 Telegram 用户或聊天。"

    if command not in {"/stock", "/price", "/add", "/remove"}:
        return None

    symbol = normalize_symbol(argument)
    if not symbol:
        if command == "/add":
            return "请输入股票代码，例如：/add NVDA"
        if command == "/remove":
            return "请输入股票代码，例如：/remove NVDA"
        return "请输入股票代码，例如：/stock NVDA"

    try:
        if command == "/add":
            quote = fetch_stock_quote(symbol)
            return add_to_watchlist(user_id, chat_id, quote)
        if command == "/remove":
            return remove_from_watchlist(user_id, chat_id, symbol)

        quote = fetch_stock_quote(symbol)
        return format_quote_message(quote)
    except (
        StockNotFoundError,
        WatchlistDuplicateError,
        WatchlistNotFoundError,
        WatchlistLimitError,
    ) as exc:
        return str(exc)
    except BotError as exc:
        return str(exc)


def run_bot():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        print("请先设置环境变量 TELEGRAM_BOT_TOKEN。")
        print("PowerShell 示例：$env:TELEGRAM_BOT_TOKEN='你的 Bot Token'")
        return 1

    print("Telegram 股票查询 Bot 已启动。按 Ctrl+C 停止。")
    init_database()
    offset = None

    while True:
        try:
            response = get_updates(token, offset)
            if not response.get("ok"):
                print(f"Telegram getUpdates 返回异常：{response}")
                time.sleep(3)
                continue

            for update in response.get("result", []):
                offset = update["update_id"] + 1
                message = update.get("message") or {}
                chat = message.get("chat") or {}
                chat_id = chat.get("id")
                reply = handle_message(message)
                if reply and chat_id is not None:
                    send_message(token, chat_id, reply)

        except KeyboardInterrupt:
            print("\nBot 已停止。")
            return 0
        except Exception as exc:
            print(f"运行异常：{exc}")
            time.sleep(3)


if __name__ == "__main__":
    sys.exit(run_bot())
