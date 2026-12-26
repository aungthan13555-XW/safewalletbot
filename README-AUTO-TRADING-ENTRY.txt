X-WALLET Channel AUTO TRADING entry update

What changed:
- Kept the existing six Channel buttons unchanged:
  DEPOSIT, MARKET, PLAN, AI BOT, TRADE, SUPPORT.
- Added a separate full-width seventh button: 🤖 AUTO TRADING.
- Button opens the bot private chat using Telegram deep link:
  https://t.me/nexbitsafebot?start=auto
- The /start auto handler displays an honest account-linking notice.

Railway:
- Keep existing BOT_TOKEN.
- Optional: set BOT_USERNAME=nexbitsafebot (without @) if username differs.
- No X-WALLET V10.3 files were changed.

Important:
This update adds the Channel entry and deep-link landing message only.
Secure X-WALLET account binding, My Assets, Trade History, personal strategies,
and live automated order execution are not implemented by this button-only patch.
They require authenticated X-WALLET backend endpoints and must be added separately.
