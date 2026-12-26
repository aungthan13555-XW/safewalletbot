import os
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
import random
import glob
import os.path
import datetime
import sqlite3
import time
import asyncio
from urllib.request import Request, urlopen
import json
import logging

# 从 Railway / 环境变量读取 Token（不要写死）
BOT_TOKEN = os.getenv("BOT_TOKEN")

# 你的真实交易 / WebApp 地址
TRADE_URL = "https://www.appyourplatform.info/trade"

# 客服账号（或群）
SUPPORT_CONTACT = "@xwallettonlineservice"

# Dedicated Channel entry for personal Auto Trading.
# Set BOT_USERNAME in Railway if the bot username changes (without @).
BOT_USERNAME = os.getenv("BOT_USERNAME", "nexbitsafebot").lstrip("@")
AUTO_TRADING_URL = f"https://t.me/{BOT_USERNAME}?start=auto"
# ===== Ad Content Config (Editable) =====
AD_TEXT = os.getenv(
    "AD_TEXT",
    "🚀 *X-WALLET*\n\n"
    "🔐 Secure, non-custodial crypto wallet\n"
    "📊 Real-time market data & analytics\n"
    "⚡ Fast, reliable infrastructure\n\n"
    "👇 Tap below to continue"
)

# ===== Channel Ads Config =====
CHANNEL_ID = -1003521365611  # ⚠️ 换成你的频道ID
IMAGE_DIR = "images"  # 本地图片文件夹，每次随机选一张

BOT_USERNAME = os.getenv("BOT_USERNAME", "nexbitsafebot").lstrip("@")
AUTO_TRADING_URL = f"https://t.me/{BOT_USERNAME}?start=auto"
DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "xwallet_bot.sqlite3"))
MARKET_API_BASE = os.getenv("MARKET_API_BASE", "https://api.binance.com")
ALERT_INTERVAL_SECONDS = max(15, int(os.getenv("ALERT_INTERVAL_SECONDS", "30")))
ALERT_SYMBOLS = {
    "BTC": "BTCUSDT", "ETH": "ETHUSDT", "DOGE": "DOGEUSDT",
    "SOL": "SOLUSDT", "BNB": "BNBUSDT", "XRP": "XRPUSDT",
    "TRX": "TRXUSDT", "USDC": "USDCUSDT"
}

def init_storage():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS price_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            symbol TEXT NOT NULL,
            direction TEXT NOT NULL,
            target REAL NOT NULL,
            created_at INTEGER NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS user_auto_settings (
            user_id INTEGER PRIMARY KEY,
            auto_enabled INTEGER NOT NULL DEFAULT 0,
            buy_symbol TEXT,
            buy_price REAL,
            buy_amount REAL,
            sell_symbol TEXT,
            sell_price REAL,
            sell_amount REAL
        )""")

async def fetch_market_price(symbol):
    pair = ALERT_SYMBOLS[symbol]
    url = f"{MARKET_API_BASE}/api/v3/ticker/price?symbol={pair}"
    def _get():
        req = Request(url, headers={"User-Agent": "XWalletTelegramBot/1.0"})
        with urlopen(req, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))
    data = await asyncio.to_thread(_get)
    return float(data["price"])

def personal_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 My Assets", callback_data="personal:assets"),
         InlineKeyboardButton("📜 Trade History", callback_data="personal:history")],
        [InlineKeyboardButton("⚙️ Trading Settings", callback_data="personal:settings")],
        [InlineKeyboardButton("📈 Buy Strategy", callback_data="personal:buy"),
         InlineKeyboardButton("📉 Sell Strategy", callback_data="personal:sell")],
        [InlineKeyboardButton("🤖 Auto Trading", callback_data="personal:auto")]
    ])

async def personal_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    action = query.data.split(":", 1)[1]
    if action == "assets":
        msg = ("💰 *My Assets*\n\n"
               "This section will display your live X-WALLET balances and portfolio after secure account binding is connected.\n"
               "Account binding/API connection is not yet configured. No account data is being guessed.")
    elif action == "history":
        msg = ("📜 *Trade History*\n\n"
               "This section will display your X-WALLET buy/sell orders after secure account binding and authenticated history API are connected.")
    elif action == "settings":
        msg = ("⚙️ *Trading Settings*\n\n"
               "Available controls: alert commands /alert, /alerts, /delalert.\n"
               "Live strategy execution remains disabled until the X-WALLET backend provides authenticated trading endpoints.")
    elif action == "buy":
        msg = ("📈 *Buy Strategy*\n\n"
               "Price alerts are available now: `/alert BTC below 90000`.\n"
               "Automated order execution is not enabled in this build.")
    elif action == "sell":
        msg = ("📉 *Sell Strategy*\n\n"
               "Price alerts are available now: `/alert BTC above 100000`.\n"
               "Automated order execution is not enabled in this build.")
    else:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("INSERT OR IGNORE INTO user_auto_settings(user_id,auto_enabled) VALUES(?,0)", (uid,))
            row = conn.execute("SELECT auto_enabled FROM user_auto_settings WHERE user_id=?", (uid,)).fetchone()
            current = int(row[0]) if row else 0
        msg = ("🤖 *Auto Trading Status*\n\n"
               f"Preference switch: {'ON' if current else 'OFF'}\n"
               "⚠️ This switch records your preference only. Real automatic orders are NOT enabled until authenticated X-WALLET backend trading APIs and account binding are implemented.")
    await query.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN, reply_markup=personal_menu())

async def alert_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if len(args) != 3 or args[0].upper() not in ALERT_SYMBOLS or args[1].lower() not in ("above", "below"):
        await update.effective_message.reply_text(
            "🔔 Price Alert\n\n"
            "Usage: /alert BTC above 100000\n"
            "Or: /alert ETH below 2500\n\n"
            "Supported: BTC, ETH, DOGE, SOL, BNB, XRP, TRX, USDC.\n"
            "Prices are checked against Binance public spot prices."
        )
        return
    try:
        target = float(args[2])
        if target <= 0:
            raise ValueError
        # Validate the market symbol is currently retrievable before saving.
        current = await fetch_market_price(args[0].upper())
    except Exception:
        await update.effective_message.reply_text("⚠️ Could not validate the price/symbol right now. Please try again.")
        return
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "INSERT INTO price_alerts(user_id,symbol,direction,target,created_at,active) VALUES(?,?,?,?,?,1)",
            (update.effective_user.id, args[0].upper(), args[1].lower(), target, int(time.time()))
        )
        alert_id = cur.lastrowid
    await update.effective_message.reply_text(
        f"✅ Alert #{alert_id} saved.\n{args[0].upper()} is currently ${current:,.6f}.\n"
        f"You will be notified when price moves {args[1].lower()} ${target:,.6f}."
    )

async def alerts_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id,symbol,direction,target FROM price_alerts WHERE user_id=? AND active=1 ORDER BY id DESC",
            (update.effective_user.id,)
        ).fetchall()
    if not rows:
        await update.effective_message.reply_text("You have no active alerts. Example: /alert BTC above 100000")
        return
    lines = ["🔔 Your active price alerts:"]
    lines.extend([f"#{r[0]} — {r[1]} {r[2]} ${r[3]:,.6f}" for r in rows])
    lines.append("\nDelete with /delalert ID")
    await update.effective_message.reply_text("\n".join(lines))

async def delalert_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.effective_message.reply_text("Usage: /delalert ID")
        return
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "UPDATE price_alerts SET active=0 WHERE id=? AND user_id=? AND active=1",
            (int(context.args[0]), update.effective_user.id)
        )
    await update.effective_message.reply_text("🗑️ Alert deleted." if cur.rowcount else "Alert not found.")

async def check_price_alerts(context: ContextTypes.DEFAULT_TYPE):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id,user_id,symbol,direction,target FROM price_alerts WHERE active=1"
        ).fetchall()
    if not rows:
        return
    cache = {}
    for alert_id, uid, symbol, direction, target in rows:
        try:
            if symbol not in cache:
                cache[symbol] = await fetch_market_price(symbol)
            price = cache[symbol]
            hit = price >= target if direction == "above" else price <= target
            if hit:
                await context.bot.send_message(
                    chat_id=uid,
                    text=(f"🔔 X-WALLET PRICE ALERT\n\n{symbol}: ${price:,.6f}\n"
                          f"Your target: {direction} ${target:,.6f}\nAlert #{alert_id} has triggered.")
                )
                with sqlite3.connect(DB_PATH) as conn:
                    conn.execute("UPDATE price_alerts SET active=0 WHERE id=?", (alert_id,))
        except Exception as exc:
            logging.warning("Price alert %s check failed: %s", alert_id, exc)

# ===== 广告图文配对（17张图 × 17段文案，按天轮换）=====
AD_PAIRS = [
    # 1. Cyberpunk Night X-WALLET
    (
        "Gemini_Generated_Image_2xj9tz2xj9tz2xj9.png",
        "🌃 *X-WALLET — Non-Custodial Crypto Suite*\n\nMulti-chain wallet supporting BTC, ETH, BNB\nInstitutional-grade security architecture\n24/7 dedicated support team standing by\n\n👇 Join Now"
    ),
    # 2. Security Guardian
    (
        "Gemini_Generated_Image_bhpvugbhpvugbhpv.png",
        "🔐 *X-WALLET — Enterprise Security Standard*\n\nAES-256 encryption · Multi-Party Computation\nCold storage with real-time risk monitoring\nYour private keys, exclusively yours\n\n👇 Trade Securely"
    ),
    # 3. Multi-Chain Treasure
    (
        "Gemini_Generated_Image_bzsrg3bzsrg3bzsr.png",
        "💎 *X-WALLET — Cross-Chain Asset Hub*\n\nBTC · ETH · BNB · USDT unified management\nReal-time price feeds across 50+ exchanges\nInstant cross-chain swaps at optimal rates\n\n👇 Start Trading"
    ),
    # 4. ETH Smart Contract Interaction
    (
        "Gemini_Generated_Image_c6k61dc6k61dc6k6.png",
        "📈 *X-WALLET — DeFi & Smart Contracts*\n\nNative Web3 dApp browser built in\nSeamless DeFi yield farming integration\nGas optimization for every transaction\n\n👇 Connect dApp"
    ),
    # 5. Trading Is Live
    (
        "Gemini_Generated_Image_cfwethcfwethcfwe.png",
        "🏄 *X-WALLET — Spot & Derivatives Trading*\n\nBTC/USDT · ETH/USDT · BNB/USDT live\nDeep liquidity pools, minimal slippage\nLightning-fast order execution engine\n\n👇 Trade Now"
    ),
    # 6. Crypto Vault
    (
        "Gemini_Generated_Image_cg6wfvcg6wfvcg6w.png",
        "🛡️ *X-WALLET — Secured Asset Custody*\n\nMulti-signature authorization protocol\nAnti-phishing protection layer activated\nSOC 2 Type II certified infrastructure\n\n👇 Deposit With Confidence"
    ),
    # 7. Stablecoin Hub
    (
        "Gemini_Generated_Image_e8py8ie8py8ie8py.png",
        "💰 *X-WALLET — Stablecoin Gateway*\n\nUSDT / USDC deposits credited instantly\nFiat on-ramp via 40+ payment methods\nZero confirmation wait for verified users\n\n👇 Deposit USDT"
    ),
    # 8. Web3 Explorer
    (
        "Gemini_Generated_Image_ex6mugex6mugex6m.png",
        "🎮 *X-WALLET — NFT & GameFi Ecosystem*\n\nConnect MetaMask · Trust Wallet · Ledger\nNFT gallery with rarity ranking engine\nGameFi staking rewards up to 45% APY\n\n👇 Enter Web3"
    ),
    # 9. System Update Portal
    (
        "Gemini_Generated_Image_f8gxatf8gxatf8gx.png",
        "⚡ *X-WALLET — v3.2 System Upgrade*\n\nNew: BNB Smart Chain full integration\nEnhanced: KYT anti-money laundering module\nOptimized: Node response time reduced 62%\n\n👇 Read Changelog"
    ),
    # 10. Maximum Security
    (
        "Gemini_Generated_Image_izctmbizctmbizct.png",
        "🔒 *X-WALLET — Zero-Trust Security Model*\n\nHardware Security Module (HSM) certified\nBiometric authentication + 2FA enforcement\nBug bounty program up to $500,000\n\n👇 Audit Report"
    ),
    # 11. Lightning Speed
    (
        "Gemini_Generated_Image_kjabs9kjabs9kjab.png",
        "🏁 *X-WALLET — High-Frequency Performance*\n\nSub-millisecond matching engine\n10,000 TPS throughput capacity\n99.99% uptime SLA commitment\n\n👇 Benchmark Results"
    ),
    # 12. Connect Any Wallet
    (
        "Gemini_Generated_Image_onaydionaydionay.png",
        "🌐 *X-WALLET — Universal Wallet Aggregator*\n\nWalletConnect v2.0 protocol supported\nImport 100+ wallets via seed phrase\nUnified balance dashboard across chains\n\n👇 Connect Wallet"
    ),
    # 13. Leaderboard
    (
        "Gemini_Generated_Image_qtlt6hqtlt6hqtlt.png",
        "🏆 *X-WALLET — Professional Trading Terminal*\n\nBTC $XX,XXX | ETH $X,XXX | BNB $XXX\nAdvanced charting: TradingView integration\nAPI access for algorithmic trading bots\n\n👇 Open Terminal"
    ),
    # 14. Mobile Trading
    (
        "Gemini_Generated_Image_xoze34xoze34xoze.png",
        "📱 *X-WALLET — iOS & Android App*\n\nFull trading functionality on mobile\nFace ID / fingerprint biometric unlock\nPush alerts for price targets & whale moves\n\n👇 Open Now"
    ),
    # 15. Live Market Data
    (
        "Gemini_Generated_Image_yy238xyy238xyy23.png",
        "📊 *X-WALLET — Market Intelligence Suite*\n\nBTC/ETH/BNB real-time order book depth\nOn-chain whale alert & large transfer tracker\nVIX-style volatility index for crypto\n\n👇 View Dashboard"
    ),
    # 16. 24/7 Support
    (
        "Gemini_Generated_Image_z4neepz4neepz4ne.png",
        "🛎️ *X-WALLET — 24/7 Concierge Support*\n\nAverage response time: under 90 seconds\nDedicated account manager for VIP tier\nMulti-language support: EN · 中文 · 日本語\n\n👇 Contact Support"
    ),
    # 17. Bitcoin Power Core
    (
        "Gemini_Generated_Image_z9a2ipz9a2ipz9a2.png",
        "💫 *X-WALLET — BTC Native Experience*\n\nFull node validation, trust minimized\nTaproot & Lightning Network ready\nSegWit addresses for lowest fees\n\n👇 Buy BTC Instantly"
    ),
]


# /start：自动发送欢迎 + 底部键盘
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.args and context.args[0].lower() == "auto":
        await update.effective_message.reply_text(
            "🤖 *X-WALLET AUTO TRADING CENTER*\n\n"
            "Choose a personal service below.\n"
            "For your privacy, these controls are available only in this private chat.\n\n"
            "Use /help to see price-alert commands.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=personal_menu()
        )
        return

    keyboard = [
        [KeyboardButton("🚀 TRADE NOW"), KeyboardButton("🆘 SUPPORT")],
        [KeyboardButton("📊 MARKET"), KeyboardButton("🔔 PRICE ALERTS")],
        [KeyboardButton("🤖 AUTO TRADING")]
    ]
    reply_markup = ReplyKeyboardMarkup(
        keyboard, resize_keyboard=True, one_time_keyboard=False,
        input_field_placeholder="Choose an X-WALLET service"
    )
    await update.effective_message.reply_text(
        "👋 Welcome to *X-WALLET*\n\n"
        "🔐 Your crypto wallet and trading platform\n"
        "📊 Market data, price alerts and trading tools\n"
        "⚡ X-WALLET support and services\n\n"
        "👇 Choose a service below or use /help.",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "*X-WALLET BOT COMMANDS*\n\n"
        "/snapshot — Current market snapshot\n"
        "/alert BTC above 100000 — Create a price alert\n"
        "/alerts — View your active alerts\n"
        "/delalert ID — Delete an alert\n"
        "/help — Show this help\n\n"
        "Price alerts use Binance public spot prices. Alerts are checked automatically while the bot is running.",
        parse_mode=ParseMode.MARKDOWN
    )

async def snapshot_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lines = ["📊 *X-WALLET Market Snapshot*\n"]
    for coin in ["BTC", "ETH", "DOGE", "SOL", "BNB", "XRP", "TRX", "USDC"]:
        try:
            price = await fetch_market_price(coin)
            lines.append(f"{coin}: ${price:,.6f}")
        except Exception:
            lines.append(f"{coin}: temporarily unavailable")
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


# 处理按钮点击
async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    text = update.message.text
    if text == "🚀 TRADE NOW":
        await update.message.reply_text(f"🚀 Opening X-WALLET:\n{TRADE_URL}")
    elif text == "🆘 SUPPORT":
        await update.message.reply_text(f"🆘 Support contact:\n{SUPPORT_CONTACT}")
    elif text == "📊 MARKET":
        await snapshot_command(update, context)
    elif text == "🔔 PRICE ALERTS":
        await alerts_command(update, context)
    elif text == "🤖 AUTO TRADING":
        await update.message.reply_text(
            "🤖 *X-WALLET AUTO TRADING CENTER*",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=personal_menu()
        )
    else:
        await update.message.reply_text("Please choose an option from the X-WALLET menu.")


async def send_daily_channel_ad(context: ContextTypes.DEFAULT_TYPE):
    # 按日期轮换图文配对（每天换一张，17天一轮）
    pair = AD_PAIRS[datetime.date.today().toordinal() % len(AD_PAIRS)]
    img_filename, caption = pair

    keyboard = [
        [
            InlineKeyboardButton("🔥 DEPOSIT", url="https://www.appyourplatform.info/deposit"),
            InlineKeyboardButton("📊 MARKET", url="https://www.appyourplatform.info/market"),
        ],
        [
            InlineKeyboardButton("⚖️ PLAN", url="https://www.appyourplatform.info/plan"),
            InlineKeyboardButton("🤖 AI BOT", url="https://t.me/nexbitsafebot"),
        ],
        [
            InlineKeyboardButton("🚀 TRADE", url=TRADE_URL),
            InlineKeyboardButton(
                "🆘 SUPPORT",
                url=f"https://t.me/{SUPPORT_CONTACT.lstrip('@')}"
            )
        ],
        [
            InlineKeyboardButton("🤖 AUTO TRADING", url=AUTO_TRADING_URL)
        ]
    ]

    img_path = os.path.join(IMAGE_DIR, img_filename)
    with open(img_path, "rb") as img:
        await context.bot.send_photo(
            chat_id=CHANNEL_ID,
            photo=img,
            caption=caption,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode=ParseMode.MARKDOWN
        )

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    init_storage()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("snapshot", snapshot_command))
    app.add_handler(CommandHandler("alert", alert_command))
    app.add_handler(CommandHandler("alerts", alerts_command))
    app.add_handler(CommandHandler("delalert", delalert_command))
    app.add_handler(CallbackQueryHandler(personal_menu_callback, pattern=r"^personal:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_buttons))

    app.job_queue.run_repeating(
        check_price_alerts,
        interval=ALERT_INTERVAL_SECONDS,
        first=15,
        name="personal-price-alerts"
    )

    # ===== Daily Channel Ad (Once Per Day) =====
    app.job_queue.run_repeating(
    send_daily_channel_ad,
    interval=7 * 24 * 60 * 60,  # ✅ 7 天（一个星期）一次
    first=10
)



    print("🤖 X-Wallet Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
