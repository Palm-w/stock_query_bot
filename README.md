# Telegram 群组股票查询 Bot（最简版）

这个版本实现了最小可用功能：在 Telegram 中发送 `/stock NVDA` 或 `/price AAPL`，Bot 查询美股行情并回复价格、涨跌、成交量和交易状态。也支持用本地 SQLite 保存每个用户在每个聊天中的自选股。

## 项目文档

- [PRD.md](PRD.md)：完整产品需求文档。
- [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md)：当前已完成工作与后续开发交接说明。

## 运行方式

1. 在 Telegram 找 `@BotFather` 创建 Bot，拿到 Bot Token。
2. 在 PowerShell 中设置环境变量：

```powershell
$env:TELEGRAM_BOT_TOKEN="你的 Bot Token"
```

3. 运行程序：

```powershell
python .\PythonApplication1\PythonApplication1.py
```

4. 将 Bot 拉入群组，或直接私聊 Bot：

```text
/stock NVDA
/price AAPL
/add NVDA
/watchlist
/remove NVDA
/help
```

## 当前能力

- 支持 `/stock SYMBOL`
- 支持 `/price SYMBOL`
- 支持 `/add SYMBOL`
- 支持 `/remove SYMBOL`
- 支持 `/watchlist`
- 支持 `/help`
- 支持美股股票和 ETF
- 根据 Yahoo Finance 的 `marketState` 展示盘中、盘前、盘后、已休市
- 自选股按 Telegram 用户和聊天隔离，默认最多 50 个
- 无需安装第三方 Python 依赖

## 本地数据

自选股默认保存到项目根目录的 `watchlists.sqlite3`。如需指定路径，可以设置：

```powershell
$env:WATCHLIST_DB_PATH="C:\path\to\watchlists.sqlite3"
```

自选股数量上限默认是 50，可通过 `WATCHLIST_MAX_SIZE` 调整。

## 后续可扩展

- 切换到 Finnhub 或 Polygon.io
- 增加 Redis 缓存和 PostgreSQL 日志
- 改成长连接 Webhook 部署
