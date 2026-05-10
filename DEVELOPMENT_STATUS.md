# 开发交接说明

日期：2026-05-10
工程路径：`C:\Users\15199\source\repos\PythonApplication1`

## 当前目标

按照 `PRD.md` 的方向，先完成一个最简易 Telegram 群组股票查询 Bot：用户在 Telegram 中发送 `/stock NVDA` 或 `/price AAPL`，Bot 返回对应美股行情。

## 2026-05-10 继续开发更新

本轮已继续推进 P1 自选股 MVP，仍保持零第三方依赖：

- 新增 SQLite 本地持久化，默认数据库文件为项目根目录 `watchlists.sqlite3`。
- 新增环境变量 `WATCHLIST_DB_PATH`，可自定义 SQLite 文件路径。
- 新增环境变量 `WATCHLIST_MAX_SIZE`，默认每个用户每个聊天最多 50 个自选股。
- 新增 `/add SYMBOL`，添加前会复用 Yahoo Finance 查询校验股票或 ETF 是否有效、是否属于支持的美股范围。
- 新增 `/remove SYMBOL`。
- 新增 `/watchlist`，按添加顺序展示当前 Telegram 用户在当前聊天里的自选股。
- 自选股唯一性按 `telegram_user_id + telegram_chat_id + symbol` 隔离，支持同一用户在不同群组维护不同列表。
- `/help` 和 `README.md` 已同步新增命令。
- 新增根目录 `.gitignore`，忽略运行时生成的 `watchlists.sqlite3`。
- 修复 Windows 本地环境缺少 IANA `tzdata` 时 `/stock` 时间格式化可能崩溃的问题：无法加载 `America/New_York` 时降级显示 UTC。
- 修复 Telegram long polling 空闲时反复 `The read operation timed out` 的问题：`getUpdates` 服务器等待 30 秒，本地读取超时调整为 45 秒。
- 修复 Yahoo Finance quote 接口返回 HTTP 401 时用户无法查价的问题：新增 Stooq CSV fallback。Yahoo 失败时自动使用 Stooq 返回基础行情，消息中会显示实际 `数据源：Stooq`。

验证结果：

- 已使用 `.venv\Scripts\python.exe -m py_compile .\PythonApplication1\PythonApplication1.py` 通过语法检查。
- 已用离线 monkey patch 的行情数据完成命令冒烟测试，覆盖 `/watchlist` 空列表、`/add nvda`、重复 `/add NVDA`、`/watchlist` 展示、`/remove NVDA`、重复删除、`/stock NVDA`。
- 已用真实网络请求验证 `/price NVDA` 在 Yahoo 401 场景下可通过 Stooq fallback 返回行情。

尚未完成：

- 未接入 PostgreSQL，当前自选股是 SQLite MVP。
- 未接入 Redis 缓存和限流。
- 未接入正式行情源 Finnhub / Polygon.io。
- 未用真实 Telegram Bot Token 做端到端群组验证。

## 已完成内容

### 1. 最小可运行 Bot 主程序

文件：

```text
PythonApplication1/PythonApplication1.py
```

当前实现：

- 使用 Telegram Bot API 的 `getUpdates` 长轮询接收消息。
- 使用 Telegram Bot API 的 `sendMessage` 回复消息。
- 读取环境变量 `TELEGRAM_BOT_TOKEN` 作为 Bot Token。
- 支持 `/start`、`/help`、`/stock SYMBOL`、`/price SYMBOL`。
- 支持群组和私聊，只要 Bot 能收到消息即可。
- 未使用第三方 Python 包，全部基于标准库。

### 2. 股票行情查询

当前使用 Yahoo Finance 查询端点：

```text
https://query1.finance.yahoo.com/v7/finance/quote
```

已处理字段：

- 股票代码
- 公司名称
- 当前常规交易价格
- 涨跌额
- 涨跌幅
- 成交量
- 盘前价格
- 盘前涨跌
- 盘后价格
- 盘后涨跌
- marketState
- 更新时间
- 币种
- 交易所

### 3. 交易状态展示

当前版本直接依赖 Yahoo Finance 返回的 `marketState`：

- `REGULAR`：盘中
- `PRE` / `PREPRE`：盘前
- `POST` / `POSTPOST`：盘后
- 其他：已休市

注意：这只是 MVP 实现。后续应按 PRD 引入美股交易所日历，例如 `exchange_calendars` 或 `pandas_market_calendars`，用真实 NYSE/Nasdaq 日历判断交易日、节假日和半日交易。

### 4. 返回消息格式

示例：

```text
📈 NVDA｜NVIDIA Corporation
当前价格：$912.34
涨跌：+12.45（+1.38%）
成交量：42,310,230
交易状态：盘中
更新时间：2026-05-08 15:59:58 ET
数据源：Yahoo Finance
```

盘前、盘后、休市会替换对应价格标签和状态。

### 5. 异常处理

已覆盖：

- 空股票代码
- 股票代码不存在
- 非股票/ETF 类型
- 非美股交易所
- Yahoo Finance HTTP 429
- Yahoo Finance HTTP 异常
- 网络异常
- JSON 解析异常
- 主循环异常不退出，等待 3 秒后继续

### 6. 文档

已新增：

```text
README.md
PRD.md
DEVELOPMENT_STATUS.md
```

用途：

- `README.md`：快速运行说明。
- `PRD.md`：完整产品需求文档。
- `DEVELOPMENT_STATUS.md`：当前代码实现和后续开发交接。

## 运行方式

在 PowerShell 中：

```powershell
$env:TELEGRAM_BOT_TOKEN="你的 Bot Token"
python .\PythonApplication1\PythonApplication1.py
```

然后在 Telegram 群组或私聊中发送：

```text
/stock NVDA
/price AAPL
/help
```

## 当前限制

1. 未引入正式 Bot 框架。

当前直接调用 Telegram HTTP API。后续如果功能变复杂，建议换成 `python-telegram-bot`。

2. 未使用正式行情 API。

当前 Yahoo Finance 端点适合原型验证，但不是正式官方 API。后续建议接入：

- Finnhub：适合个人项目或低频 MVP。
- Polygon.io：适合更稳定的商业化版本。

3. 未实现数据库。

当前没有用户表、群组表、自选股表、查询日志表、API 调用日志表。

4. 未实现 Redis 缓存和限流。

当前每次查询都会请求 Yahoo Finance。群组高频使用时容易触发限制。

5. 未实现 `/add`、`/remove`、`/watchlist`。

这些命令在 PRD 中已设计，但当前代码还没有开发。

6. 未做真实运行验证。

当前 Codex 运行环境的 PATH 中没有 `python` 或 `py` 命令，因此未能执行 `py_compile` 或真实运行测试。工程目录中已经出现 `.venv`，你在 PyCharm 中应该可以直接使用虚拟环境运行。

## 建议下一步开发顺序

### 第一步：确认 PyCharm 可运行

1. 在 PyCharm 打开工程目录。
2. 配置 Python Interpreter，优先使用 `.venv`。
3. 设置环境变量 `TELEGRAM_BOT_TOKEN`。
4. 运行 `PythonApplication1/PythonApplication1.py`。
5. 私聊 Bot 测试 `/stock NVDA`。

### 第二步：拆分模块

建议从单文件拆成：

```text
PythonApplication1/
  bot.py
  config.py
  telegram_client.py
  command_parser.py
  quote_provider.py
  formatter.py
  errors.py
  PythonApplication1.py
```

其中 `PythonApplication1.py` 只保留启动入口。

### 第三步：增加 requirements.txt

如果引入第三方库，建议添加：

```text
python-telegram-bot
httpx
python-dotenv
```

后续数据库和缓存阶段再加入：

```text
sqlalchemy
alembic
psycopg[binary]
redis
pydantic-settings
```

### 第四步：增加 `.env`

建议使用 `.env` 管理本地配置：

```env
TELEGRAM_BOT_TOKEN=
PRIMARY_QUOTE_PROVIDER=yahoo
```

注意不要提交真实 Token。

### 第五步：实现自选股

先用 SQLite 做本地 MVP，完成：

- `/add NVDA`
- `/remove NVDA`
- `/watchlist`

之后再迁移到 PostgreSQL。

### 第六步：切换正式行情源

建议新增 provider 抽象：

```python
class QuoteProvider:
    def get_quote(self, symbol: str) -> Quote:
        raise NotImplementedError
```

然后实现：

- `YahooQuoteProvider`
- `FinnhubQuoteProvider`
- `PolygonQuoteProvider`

## 关键代码入口说明

### `run_bot()`

主循环：

- 读取 token。
- 调用 `get_updates()`。
- 遍历 update。
- 调用 `handle_message()`。
- 如果有回复，则调用 `send_message()`。

### `handle_message(text)`

命令分发：

- `/help` 和 `/start` 返回帮助。
- `/stock` 和 `/price` 查询行情。
- 其他消息不回复。

### `fetch_stock_quote(symbol)`

行情查询：

- 调用 Yahoo Finance。
- 校验是否存在结果。
- 校验 `quoteType` 是否为 `EQUITY` 或 `ETF`。
- 校验交易所是否在美股交易所白名单中。

### `pick_session_values(quote)`

根据 Yahoo `marketState` 选择展示价格：

- 盘前优先 `preMarketPrice`。
- 盘后优先 `postMarketPrice`。
- 盘中使用 `regularMarketPrice`。
- 休市使用 `regularMarketPrice` 并提示休市。

### `format_quote_message(quote)`

生成 Telegram 消息文本。

## 注意事项

- `TELEGRAM_BOT_TOKEN` 必须保密，不要写入代码或提交到仓库。
- Yahoo Finance 端点可能不稳定，适合 MVP，不适合作为长期商业数据源。
- Telegram 群组中，如果 Bot 收不到普通消息，可能需要在 BotFather 关闭 privacy mode，或只使用 `/stock` 这类命令消息。
- 如果一个 Bot 同时配置 Webhook 和 long polling，`getUpdates` 可能会失败。开发阶段使用 long polling 时，应先删除 webhook。
