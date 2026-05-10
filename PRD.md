# Telegram 群组股票查询 Bot 产品需求文档

版本：v1.0
日期：2026-05-10
产品方向：Telegram 群组美股行情查询 Bot

## 1. 产品目标

### 1.1 解决的问题

Telegram 群组中经常讨论股票价格、盘前盘后波动、当日涨跌幅等信息。用户通常需要离开 Telegram，打开券商 App、财经网站或搜索引擎查询行情。

本 Bot 的目标是在群组聊天场景中，用一条指令快速返回结构化股票行情，减少跳转成本，提高讨论效率。

### 1.2 目标用户

- 美股投资者
- 股票 Telegram 群组成员
- 交易员、财经内容创作者
- 关注盘前盘后行情的短线用户
- 需要轻量级自选股工具的个人用户

### 1.3 使用场景

- 群组成员输入 `/stock NVDA` 查询英伟达实时价格。
- 用户在盘前输入 `/price TSLA` 查看盘前波动。
- 用户通过 `/add AAPL` 添加自选股。
- 用户通过 `/watchlist` 查看自己的关注列表。
- 群组管理员将 Bot 加入投资讨论群，所有成员可查询行情。

## 2. 产品范围

### 2.1 本期支持

- Telegram 群组与私聊查询
- 美股股票代码查询
- 正常盘中、盘前、盘后、休市状态判断
- 自选股添加、删除、查看
- 查询日志与 API 调用日志
- 基础异常处理
- 数据缓存与 API 限流保护

### 2.2 本期不支持

- 自动交易
- 投资建议
- K 线图绘制
- 港股、A 股、加密货币
- 多语言切换
- 用户资产组合管理

## 3. 核心功能

### 3.1 股票代码查询

用户输入股票代码后，Bot 查询行情数据源并返回该股票的最新价格信息。

首期支持美股普通股票与 ETF，例如：

- `NVDA`
- `AAPL`
- `TSLA`
- `AMD`
- `INTC`
- `MSFT`
- `SPY`
- `QQQ`

输入规则：

- 股票代码大小写不敏感。
- 自动去除前后空格。
- 支持 `/stock NVDA`。
- 支持 `/stock nvda`。
- 首期不支持多个代码一次查询，例如 `/stock NVDA AAPL`。

返回字段：

| 字段 | 说明 | 示例 |
|---|---|---|
| symbol | 股票代码 | NVDA |
| company_name | 公司名称 | NVIDIA Corporation |
| latest_price | 最新价格 | 912.34 |
| change_amount | 涨跌额 | +12.45 |
| change_percent | 涨跌幅 | +1.38% |
| volume | 成交量 | 42,310,230 |
| updated_at | 行情更新时间 | 2026-05-08 15:59:58 ET |
| trading_status | 交易状态 | 盘中 / 盘前 / 盘后 / 已休市 |
| session_price | 盘前或盘后价格 | 915.20 |
| previous_close | 最近交易日收盘价 | 899.89 |
| data_source | 数据源 | Polygon.io / Finnhub / Yahoo Finance |

## 4. 交易时段逻辑

美股交易时间以美国东部时间 ET 为准。

| 状态 | 时间范围 ET | 说明 |
|---|---:|---|
| 盘前 | 04:00 - 09:30 | Pre-market |
| 正常盘中 | 09:30 - 16:00 | Regular market |
| 盘后 | 16:00 - 20:00 | After-hours |
| 休市时间 | 20:00 - 次日 04:00 | 非交易时段 |
| 非交易日 | 周末、NYSE/Nasdaq 假期 | 市场关闭 |

判断规则：

1. 判断当前日期是否为美股交易日。
2. 如果不是交易日，状态为 `已休市`。
3. 如果是交易日，按当前 ET 时间判断：
   - `04:00 <= now < 09:30`：盘前
   - `09:30 <= now < 16:00`：盘中
   - `16:00 <= now < 20:00`：盘后
   - 其他时间：已休市
4. 如果遇到美股半日交易日，应以交易所日历的实际开盘、收盘时间为准。
5. 节假日和半日交易日不得硬编码，必须使用交易所日历库或数据源市场状态接口。

行情返回规则：

| 当前状态 | 返回价格 | 附加说明 |
|---|---|---|
| 正常盘中 | 当日实时或准实时价格 | 展示当日涨跌额、涨跌幅、成交量 |
| 盘前 | 盘前价格，如数据源支持 | 同时展示上一交易日收盘价 |
| 盘后 | 盘后价格，如数据源支持 | 同时展示当日收盘价或最新盘后成交 |
| 非交易日 | 最近一个交易日收盘价 | 提示当前市场已休市 |
| 休市时间 | 最近一个交易日收盘价 | 提示当前市场已休市 |
| 数据源无扩展时段数据 | 最近常规交易价格 | 提示暂未获取盘前/盘后数据 |

边界情况：

- 09:30:00 ET 起算为盘中。
- 16:00:00 ET 起算为盘后。
- 20:00:00 ET 起算为休市。
- 夏令时由时区库处理，不允许手写 UTC 偏移。
- 如果数据更新时间超过 15 分钟，消息中必须标注“数据可能延迟”。

## 5. Telegram 指令设计

### 5.1 `/stock SYMBOL`

作用：查询指定美股代码行情。

示例：

```text
/stock NVDA
```

成功返回：

```text
📈 NVDA｜NVIDIA Corporation
当前价格：$912.34
涨跌：+12.45（+1.38%）
成交量：42,310,230
交易状态：盘中
更新时间：2026-05-08 15:59:58 ET
数据源：Polygon.io
```

异常返回：

```text
请输入股票代码，例如：/stock NVDA
```

```text
未找到股票代码：XXXX。请确认这是有效的美股代码。
```

### 5.2 `/price SYMBOL`

作用：`/stock` 的别名。

返回格式与 `/stock` 完全一致。

### 5.3 `/help`

作用：展示 Bot 可用指令。

返回格式：

```text
📌 股票查询 Bot 指令

/stock NVDA - 查询股票行情
/price NVDA - 查询股票行情
/add NVDA - 添加到自选股
/remove NVDA - 从自选股删除
/watchlist - 查看自选股列表
/help - 查看帮助

当前支持：美股股票与 ETF
示例：/stock AAPL
```

### 5.4 `/watchlist`

作用：查看当前用户在当前群组中的自选股列表。

规则：

- 自选股按添加时间排序。
- 群组内每个 Telegram 用户拥有独立自选股。
- 私聊中维护用户私聊自选股。
- 首期仅展示列表，不主动推送行情。

成功返回：

```text
⭐ 你的自选股

1. NVDA｜NVIDIA Corporation
2. AAPL｜Apple Inc.
3. TSLA｜Tesla, Inc.

使用 /stock NVDA 查看实时行情。
```

空列表返回：

```text
你的自选股列表为空。
使用 /add NVDA 添加股票。
```

### 5.5 `/add SYMBOL`

作用：添加股票到自选股。

业务规则：

- 添加前必须校验股票代码是否存在。
- 同一用户、同一聊天环境下不能重复添加同一股票。
- 每个用户默认最多添加 50 个股票。

成功返回：

```text
已添加 NVDA｜NVIDIA Corporation 到自选股。
```

异常返回：

```text
NVDA 已在你的自选股中，无需重复添加。
```

### 5.6 `/remove SYMBOL`

作用：从自选股中删除股票。

成功返回：

```text
已从自选股删除 NVDA。
```

异常返回：

```text
NVDA 不在你的自选股中。
```

## 6. 返回消息格式

盘中格式：

```text
📈 NVDA｜NVIDIA Corporation
当前价格：$912.34
涨跌：+12.45（+1.38%）
成交量：42,310,230
交易状态：盘中
更新时间：2026-05-08 15:59:58 ET
数据源：Polygon.io
```

盘前格式：

```text
🌅 NVDA｜NVIDIA Corporation
盘前价格：$918.20
较昨收：+18.31（+2.03%）
昨收价格：$899.89
交易状态：盘前
更新时间：2026-05-11 08:12:30 ET
数据源：Polygon.io
```

盘后格式：

```text
🌙 NVDA｜NVIDIA Corporation
盘后价格：$905.10
较收盘：+5.21（+0.58%）
收盘价格：$899.89
交易状态：盘后
更新时间：2026-05-08 18:42:10 ET
数据源：Polygon.io
```

休市格式：

```text
🔒 NVDA｜NVIDIA Corporation
最近收盘价：$899.89
涨跌：+8.14（+0.91%）
成交量：38,120,442
交易状态：已休市
提示：当前不是美股交易时段，显示最近一个交易日收盘价。
更新时间：2026-05-08 16:00:00 ET
数据源：Polygon.io
```

## 7. 异常处理

| 场景 | 判断条件 | 返回文案 | 是否记录日志 |
|---|---|---|---|
| 股票代码为空 | 命令后无参数 | 请输入股票代码，例如：/stock NVDA | 是 |
| 股票代码不存在 | 数据源返回空结果 | 未找到股票代码：{symbol}。请确认这是有效的美股代码。 | 是 |
| 非美股代码 | 市场不属于 US | 当前仅支持美股代码：{symbol} 不在支持范围内。 | 是 |
| 数据源异常 | API 5xx 或响应格式异常 | 行情数据暂时不可用，请稍后再试。 | 是 |
| API 限流 | API 返回 429 | 查询过于频繁，请稍后再试。 | 是 |
| 网络错误 | 请求超时、DNS、连接失败 | 网络连接异常，请稍后再试。 | 是 |
| 重复添加自选股 | watchlist 已存在 | {symbol} 已在你的自选股中，无需重复添加。 | 是 |
| 删除不存在自选股 | watchlist 不存在 | {symbol} 不在你的自选股中。 | 是 |
| 用户自选股超限 | count >= 50 | 自选股最多支持 50 个，请先删除部分股票。 | 是 |
| Telegram 发送失败 | sendMessage 失败 | 后端重试，不向用户二次发送 | 是 |

## 8. 技术方案

### 8.1 推荐技术栈

首选 Python：

| 模块 | 推荐 |
|---|---|
| Bot 框架 | python-telegram-bot |
| Web 框架 | FastAPI |
| HTTP 客户端 | httpx |
| 数据库 | PostgreSQL |
| 缓存 | Redis |
| 定时任务 | APScheduler / Celery Beat |
| 交易日历 | exchange_calendars 或 pandas_market_calendars |
| 部署 | Docker + Render / Railway / Fly.io / AWS ECS |
| 日志 | structlog / logging + JSON formatter |
| 监控 | Sentry + Prometheus 可选 |

MVP 可先使用标准库长轮询，后续切换到 Webhook。

### 8.2 Telegram 接入方式

生产环境推荐使用 Webhook。

```http
POST /telegram/webhook/{secret}
```

开发环境可以使用 long polling，生产环境使用 Webhook。

### 8.3 后端内部接口设计

查询股票行情：

```http
GET /api/stocks/{symbol}/quote
```

成功响应：

```json
{
  "symbol": "NVDA",
  "company_name": "NVIDIA Corporation",
  "market": "US",
  "currency": "USD",
  "trading_status": "REGULAR",
  "latest_price": 912.34,
  "change_amount": 12.45,
  "change_percent": 1.38,
  "volume": 42310230,
  "previous_close": 899.89,
  "pre_market_price": null,
  "after_hours_price": null,
  "updated_at": "2026-05-08T15:59:58-04:00",
  "data_source": "polygon",
  "is_delayed": false
}
```

错误响应：

```json
{
  "error": {
    "code": "SYMBOL_NOT_FOUND",
    "message": "Symbol not found"
  }
}
```

## 9. 数据源方案比较

结论：首期个人项目建议 Finnhub 或 Alpha Vantage 起步；若需要稳定盘前盘后与商业化，优先 Polygon.io。Yahoo Finance 适合原型，不建议生产长期依赖。IEX Cloud 原开发者 API 已在 2024-08-31 退役，不建议作为新项目方案。

| 数据源 | 是否免费 | 盘前盘后 | 实时性 | 稳定性 | API 限制 | 适合场景 |
|---|---|---|---|---|---|---|
| Yahoo Finance | 无正式公开官方 API，常通过非官方接口使用 | 可能包含 | 不稳定 | 低到中 | 易变、可能失效 | 原型、个人测试 |
| Finnhub | 有免费层 | 需按接口与权限确认 | 适合轻量使用 | 中 | 免费层通常限制较明显 | 个人项目、小型 Bot |
| Polygon.io | 有免费层 | 支持盘前盘后交易数据 | 付费方案更适合实时 | 高 | 免费层调用数较低，实时需较高套餐 | 商业项目、严肃行情 |
| Alpha Vantage | 有免费层 | 部分 intraday / premium 支持扩展时段 | 免费层限制明显 | 中 | 免费层请求数较低 | 个人项目、低频查询 |
| IEX Cloud | 原 Cloud API 已退役 | 不建议新接入 | 不适用 | 不适用 | 不适用 | 仅迁移历史项目时考虑替代 |

推荐：

- MVP 阶段：Yahoo Finance 或 Finnhub。
- 正式阶段：Polygon.io paid plan + Finnhub fallback。
- 商业化前：增加 API 熔断、缓存、监控和延迟行情提示。

## 10. 系统架构

### 10.1 模块划分

| 模块 | 职责 |
|---|---|
| Telegram Adapter | 接收 Telegram Update，发送消息 |
| Command Parser | 解析 `/stock NVDA` 等命令 |
| Quote Service | 查询股票行情，统一数据结构 |
| Market Session Service | 判断盘中、盘前、盘后、休市 |
| Data Provider Layer | 对接 Finnhub、Polygon、Alpha Vantage |
| Watchlist Service | 自选股增删查 |
| Cache Service | Redis 缓存行情、公司资料 |
| Database Layer | 用户、群组、自选股、日志持久化 |
| Formatter | 格式化 Telegram 返回消息 |
| Rate Limiter | 控制用户、群组、API 请求频率 |
| Scheduler | 定时刷新热门股票缓存，可选 |
| Logger / Monitor | 记录查询、异常、API 调用 |

### 10.2 请求流程

```text
用户发送 /stock NVDA
        ↓
Telegram Webhook 或 Long Polling
        ↓
Telegram Adapter
        ↓
Command Parser
        ↓
校验 symbol
        ↓
Market Session Service 判断当前交易状态
        ↓
Quote Service 查询缓存
        ↓
缓存命中 → 返回
        ↓
缓存未命中 → Data Provider 查询 API
        ↓
标准化行情数据
        ↓
写入查询日志、API 调用日志
        ↓
Formatter 生成 Telegram 消息
        ↓
Bot sendMessage 返回群组
```

### 10.3 标准行情对象

```json
{
  "symbol": "NVDA",
  "company_name": "NVIDIA Corporation",
  "currency": "USD",
  "market": "US",
  "trading_status": "REGULAR",
  "latest_price": 912.34,
  "regular_price": 912.34,
  "pre_market_price": null,
  "after_hours_price": null,
  "previous_close": 899.89,
  "change_amount": 12.45,
  "change_percent": 1.38,
  "volume": 42310230,
  "updated_at": "2026-05-08T15:59:58-04:00",
  "source": "polygon",
  "is_delayed": false
}
```

## 11. 缓存与限流规则

Redis Key 设计：

| Key | TTL | 说明 |
|---|---:|---|
| `quote:{symbol}:regular` | 15 秒 | 盘中行情 |
| `quote:{symbol}:extended` | 15 秒 | 盘前盘后行情 |
| `quote:{symbol}:closed` | 10 分钟 | 休市行情 |
| `profile:{symbol}` | 24 小时 | 公司名称、市场信息 |
| `symbol_exists:{symbol}` | 24 小时 | 股票代码校验结果 |
| `rate:user:{user_id}` | 60 秒 | 用户限流 |
| `rate:chat:{chat_id}` | 60 秒 | 群组限流 |

Bot 限流：

| 对象 | 限制 |
|---|---:|
| 单用户 | 20 次 / 分钟 |
| 单群组 | 120 次 / 分钟 |
| 单股票缓存未命中 API 请求 | 1 次 / 15 秒 |
| `/watchlist` | 10 次 / 分钟 |

## 12. 数据库设计

数据库：PostgreSQL。

### 12.1 users 用户表

```sql
CREATE TABLE users (
  id BIGSERIAL PRIMARY KEY,
  telegram_user_id BIGINT NOT NULL UNIQUE,
  username VARCHAR(255),
  first_name VARCHAR(255),
  last_name VARCHAR(255),
  language_code VARCHAR(32),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

### 12.2 chats 群组表

```sql
CREATE TABLE chats (
  id BIGSERIAL PRIMARY KEY,
  telegram_chat_id BIGINT NOT NULL UNIQUE,
  chat_type VARCHAR(32) NOT NULL,
  title VARCHAR(255),
  username VARCHAR(255),
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

### 12.3 watchlists 自选股表

```sql
CREATE TABLE watchlists (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id),
  chat_id BIGINT NOT NULL REFERENCES chats(id),
  symbol VARCHAR(16) NOT NULL,
  company_name VARCHAR(255),
  market VARCHAR(32) NOT NULL DEFAULT 'US',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (user_id, chat_id, symbol)
);

CREATE INDEX idx_watchlists_user_chat ON watchlists(user_id, chat_id);
CREATE INDEX idx_watchlists_symbol ON watchlists(symbol);
```

### 12.4 query_logs 查询日志表

```sql
CREATE TABLE query_logs (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT REFERENCES users(id),
  chat_id BIGINT REFERENCES chats(id),
  command VARCHAR(32) NOT NULL,
  symbol VARCHAR(16),
  status VARCHAR(32) NOT NULL,
  error_code VARCHAR(64),
  response_time_ms INTEGER,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

### 12.5 api_call_logs API 调用日志表

```sql
CREATE TABLE api_call_logs (
  id BIGSERIAL PRIMARY KEY,
  provider VARCHAR(64) NOT NULL,
  endpoint VARCHAR(255) NOT NULL,
  symbol VARCHAR(16),
  http_status INTEGER,
  success BOOLEAN NOT NULL,
  error_code VARCHAR(64),
  latency_ms INTEGER,
  request_id VARCHAR(128),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

## 13. 配置项

```env
TELEGRAM_BOT_TOKEN=
TELEGRAM_WEBHOOK_SECRET=
APP_BASE_URL=

PRIMARY_QUOTE_PROVIDER=finnhub
FALLBACK_QUOTE_PROVIDER=alpha_vantage

FINNHUB_API_KEY=
POLYGON_API_KEY=
ALPHA_VANTAGE_API_KEY=

DATABASE_URL=
REDIS_URL=

USER_RATE_LIMIT_PER_MINUTE=20
CHAT_RATE_LIMIT_PER_MINUTE=120
WATCHLIST_MAX_SIZE=50
QUOTE_CACHE_TTL_REGULAR_SECONDS=15
QUOTE_CACHE_TTL_CLOSED_SECONDS=600
```

## 14. 验收标准

股票查询：

- 输入 `/stock NVDA` 能返回公司名称、价格、涨跌额、涨跌幅、成交量、更新时间、交易状态。
- 输入 `/price AAPL` 返回与 `/stock AAPL` 一致。
- 小写代码 `/stock nvda` 能正常查询。
- 空参数返回明确提示。
- 无效代码返回明确错误。

交易状态：

- 盘中返回盘中价格。
- 盘前优先返回盘前价格。
- 盘后优先返回盘后价格。
- 周末返回最近交易日收盘价，并提示休市。
- 美股假期返回休市。
- 半日交易日按照交易所日历判断。

自选股：

- `/add NVDA` 可添加。
- 重复 `/add NVDA` 返回重复提示。
- `/watchlist` 可展示已添加股票。
- `/remove NVDA` 可删除。
- 删除不存在股票返回明确提示。
- 超过 50 个自选股返回限制提示。

稳定性：

- 数据源超时不导致 Bot 崩溃。
- API 限流时返回友好提示。
- Telegram 重复投递 Update 时，不应重复写入关键业务数据。
- Redis 不可用时，系统可降级为直接查询 API，但需受限流保护。

## 15. 开发优先级

P0：

- Telegram Webhook 或 Long Polling 接入
- `/stock`、`/price`
- 行情数据源接入
- 交易时段判断
- Telegram 消息格式化
- 基础异常处理

P1：

- `/add`
- `/remove`
- `/watchlist`
- Redis 缓存
- 用户与群组表
- API 调用日志
- 限流

P2：

- 多数据源 fallback
- 数据延迟提示
- 管理后台
- 热门股票缓存预热
- 价格提醒功能

## 16. 推荐 MVP 实现路径

1. 使用标准库或 `python-telegram-bot` 搭建 long polling。
2. 使用 Yahoo Finance 或 Finnhub 作为临时数据源。
3. 先完成 `/stock`、`/price`、`/help`。
4. 再引入 PostgreSQL 存储用户、群组、自选股、日志。
5. 再引入 Redis 缓存股票行情和限流计数。
6. 使用交易所日历库判断美股交易状态。
7. 商业化前切换或增加 Polygon.io 作为高稳定性行情源。
