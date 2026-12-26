X-WALLET Telegram Bot update

This package modifies ONLY nexbitsafewalletbot. No X-WALLET V10.3 files are included or modified.

Implemented:
- X-WALLET branded /start welcome (replaces NEXBIT-BOT welcome text in this bot source).
- Channel keeps original six buttons and the separate AUTO TRADING button.
- /start auto opens a private Auto Trading Center with six buttons:
  My Assets, Trade History, Trading Settings, Buy Strategy, Sell Strategy, Auto Trading.
- Personal menu is private-chat inline buttons.
- Working one-time price alerts using Binance public spot ticker:
  /alert BTC above 100000
  /alert ETH below 2500
  /alerts
  /delalert ID
- Alert monitor checks every ALERT_INTERVAL_SECONDS (default 30 seconds).
- /snapshot returns current prices for BTC, ETH, DOGE, SOL, BNB, XRP, TRX, USDC.
- Alert data persists in SQLite. Set DB_PATH=/data/xwallet_bot.sqlite3 and mount Railway Volume at /data for persistence.

Important limitations:
- My Assets and Trade History are menu entries, but show a clear not-yet-connected notice. Secure X-WALLET account binding and authenticated backend APIs are not present in this bot-only update.
- Buy/Sell Strategy buttons explain price alert usage. They do not place orders.
- Auto Trading status is informational only; it does NOT execute real orders. Live trading must not be enabled without secure account binding, verified backend order APIs, idempotency, balance checks and risk controls.
- Price alerts use Binance public spot prices, not necessarily X-WALLET's own displayed prices.

Railway variables:
- Keep BOT_TOKEN.
- BOT_USERNAME=nexbitsafebot (without @), if this is the actual bot username.
- DB_PATH=/data/xwallet_bot.sqlite3 (with a Railway Volume mounted at /data).
- ALERT_INTERVAL_SECONDS=30 (optional; minimum 15 seconds).

BotFather command menu: update /setcommands to:
start - Open X-WALLET
help - Show bot commands
snapshot - Current market snapshot
alert - Create a price alert
alerts - View active price alerts
delalert - Delete a price alert
