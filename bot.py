from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler
import json
import os
from datetime import datetime, timedelta
import random
import re

# ================== CONFIG ==================
TOKEN = "8744993400:AAHG-oiAMgOpV2ixjrsD7QPzNW2TfBgD4gY"
ADMIN_ID = 8170952537  # Your Telegram ID
QR_IMAGE = "https://kommodo.ai/i/qF4FLWL7wK3SjLsyNmH1"
CHANNEL_LINK = "https://t.me/yourchannel"
CHANNEL_USERNAME = "@yourchannel"
SUPPORT_LINK = "https://t.me/your_support"
WEBSITE_LINK = "https://yourwebsite.com"

# Plans configuration
PLANS = {
    "1": {"days": "1", "price": "120", "coins": "0", "discount": "0"},
    "7": {"days": "7", "price": "220", "coins": "0", "discount": "8"},
    "15": {"days": "15", "price": "350", "coins": "0", "discount": "12"},
    "30": {"days": "30", "price": "700", "coins": "0", "discount": "20"},
}

# Reseller plans
RESELLER_PLANS = {
    "50": {"keys": "50", "price": "2500", "saving": "35"},
    "100": {"keys": "100", "price": "4500", "saving": "45"},
    "500": {"keys": "500", "price": "20000", "saving": "50"},
}

# Data files
DATA_FILE = "user_data.json"
KEYS_FILE = "keys_data.json"
PENDING_FILE = "pending_payments.json"
SETTINGS_FILE = "settings.json"

# Conversation states
WAITING_FOR_UTR = 1
WAITING_FOR_SCREENSHOT = 2
WAITING_FOR_KEY = 3
WAITING_FOR_BROADCAST = 4
WAITING_FOR_PRICE_UPDATE = 5
WAITING_FOR_RESELLER_KEY = 6

# ================== DATA MANAGEMENT ==================
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r') as f:
            return json.load(f)
    return {"users": {}, "referrals": {}, "coins": {}, "resellers": {}, "used_keys": {}}

def save_data(data):
    with open(DATA_FILE, 'w') as f:
        json.dump(data, f, indent=4)

def load_keys():
    if os.path.exists(KEYS_FILE):
        with open(KEYS_FILE, 'r') as f:
            return json.load(f)
    return {"apk_keys": [], "used_keys": [], "reseller_keys": []}

def save_keys(keys_data):
    with open(KEYS_FILE, 'w') as f:
        json.dump(keys_data, f, indent=4)

def load_pending():
    if os.path.exists(PENDING_FILE):
        with open(PENDING_FILE, 'r') as f:
            return json.load(f)
    return []

def save_pending(pending):
    with open(PENDING_FILE, 'w') as f:
        json.dump(pending, f, indent=4)

def load_settings():
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, 'r') as f:
            return json.load(f)
    return {"auto_approve": False, "referral_coins": 1, "free_key_coins": 10, "welcome_message": ""}

def save_settings(settings):
    with open(SETTINGS_FILE, 'w') as f:
        json.dump(settings, f, indent=4)

# ================== HELPER FUNCTIONS ==================
async def check_channel_join(user_id, context):
    try:
        member = await context.bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except:
        return False

def generate_transaction_id():
    return f"TXN{random.randint(1000000000, 9999999999)}"

def format_price(price):
    return f"₹{int(price):,}"

# ================== MAIN MENU ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    user_id = str(user.id)
    data = load_data()
    
    # Register user
    if user_id not in data['users']:
        data['users'][user_id] = {
            "name": user.first_name,
            "username": user.username,
            "joined": datetime.now().isoformat(),
            "total_spent": 0,
            "is_reseller": False
        }
        save_data(data)
    
    # Handle referral
    if context.args and context.args[0].startswith('ref_'):
        referrer_id = context.args[0].replace('ref_', '')
        if referrer_id != user_id and user_id not in data['referrals'].get(referrer_id, []):
            if referrer_id not in data['referrals']:
                data['referrals'][referrer_id] = []
            if user_id not in data['referrals'][referrer_id]:
                data['referrals'][referrer_id].append(user_id)
                coins_to_add = load_settings()["referral_coins"]
                data['coins'][referrer_id] = data['coins'].get(referrer_id, 0) + coins_to_add
                save_data(data)
                
                # Notify referrer
                await context.bot.send_message(
                    chat_id=int(referrer_id),
                    text=f"🎉 **New Referral!**\n\n"
                         f"👤 **User:** {user.first_name}\n"
                         f"🪙 **Coins Earned:** +{coins_to_add}\n"
                         f"💰 **Total Coins:** {data['coins'].get(referrer_id, 0)}",
                    parse_mode='Markdown'
                )
    
    # Check channel join
    if not await check_channel_join(user_id, context):
        keyboard = [
            [InlineKeyboardButton("📢 Join Channel", url=CHANNEL_LINK)],
            [InlineKeyboardButton("✅ Check Membership", callback_data="check_join")]
        ]
        await update.message.reply_text(
            "🔐 **Access Restricted**\n\n"
            "Please join our official channel to use this bot!",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    # Main menu keyboard
    main_keyboard = [
        [
            InlineKeyboardButton("💰 Buy Key", callback_data="buy_menu"),
            InlineKeyboardButton("🔄 Reseller", callback_data="reseller_menu")
        ],
        [
            InlineKeyboardButton("🎁 Referral", callback_data="referral"),
            InlineKeyboardButton("👤 Account", callback_data="my_account")
        ],
        [
            InlineKeyboardButton("📱 Download APK", callback_data="apk_download"),
            InlineKeyboardButton("❓ Help", callback_data="help")
        ]
    ]
    
    if user_id == str(ADMIN_ID) or data['users'].get(user_id, {}).get('is_reseller'):
        main_keyboard.append([InlineKeyboardButton("⚙️ Admin Panel", callback_data="admin_panel")])
    
    welcome_text = f"**🌟 Welcome {user.first_name}! 🌟**\n\n"
    welcome_text += "**✨ Premium Key Shop**\n"
    welcome_text += "✅ 24/7 Auto Delivery\n"
    welcome_text += "✅ Best Prices Guaranteed\n"
    welcome_text += "✅ Instant Support\n\n"
    welcome_text += "**📌 Select an option below:**"
    
    await update.message.reply_text(
        welcome_text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(main_keyboard)
    )

# ================== BUY MENU ==================
async def buy_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = []
    for key, plan in PLANS.items():
        discount_text = f" 🔥 -{plan['discount']}%" if int(plan['discount']) > 0 else ""
        keyboard.append([InlineKeyboardButton(
            f"📦 {plan['days']} Days - {format_price(plan['price'])}{discount_text}", 
            callback_data=f"select_plan_{key}"
        )])
    
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="main_menu")])
    
    await query.edit_message_text(
        "**💎 Select Your Plan**\n\n"
        "**📋 Available Plans:**\n"
        f"• **1 Day** - {format_price(PLANS['1']['price'])}\n"
        f"• **7 Days** - {format_price(PLANS['7']['price'])} (Save 8%)\n"
        f"• **15 Days** - {format_price(PLANS['15']['price'])} (Save 12%)\n"
        f"• **30 Days** - {format_price(PLANS['30']['price'])} (Save 20%)\n\n"
        "**💳 Payment Methods:**\n"
        "✅ UPI / Bank Transfer / Crypto\n\n"
        "**⚡ Features:**\n"
        "✓ Premium Access\n"
        "✓ 24/7 Support\n"
        "✓ Instant Delivery",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def select_plan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    plan_id = query.data.replace('select_plan_', '')
    plan = PLANS[plan_id]
    context.user_data['selected_plan'] = plan_id
    context.user_data['transaction_id'] = generate_transaction_id()
    
    keyboard = [
        [InlineKeyboardButton("💳 Proceed to Payment", callback_data=f"payment_method_{plan_id}")],
        [InlineKeyboardButton("🔙 Back", callback_data="buy_menu")]
    ]
    
    await query.edit_message_text(
        f"**📦 Plan Details**\n\n"
        f"**⏰ Duration:** {plan['days']} Days\n"
        f"**💰 Price:** {format_price(plan['price'])}\n"
        f"**🆔 Transaction ID:** `{context.user_data['transaction_id']}`\n\n"
        f"**📝 Instructions:**\n"
        f"1️⃣ Make payment to below QR\n"
        f"2️⃣ Send UTR number with screenshot\n"
        f"3️⃣ Get instant key delivery\n\n"
        f"Click 'Proceed to Payment' to continue",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def payment_method(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    plan_id = query.data.replace('payment_method_', '')
    plan = PLANS[plan_id]
    
    keyboard = [
        [InlineKeyboardButton("✅ I have paid", callback_data=f"paid_{plan_id}")],
        [InlineKeyboardButton("❌ Cancel", callback_data="buy_menu")]
    ]
    
    await query.edit_message_text(
        f"**💳 Payment Information**\n\n"
        f"**💰 Amount:** {format_price(plan['price'])}\n"
        f"**🆔 Transaction ID:** `{context.user_data['transaction_id']}`\n\n"
        f"**📲 Scan QR Code to Pay:**",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    
    # Send QR image
    await context.bot.send_photo(
        chat_id=query.message.chat_id,
        photo=QR_IMAGE,
        caption=f"**🔑 Payment Details**\n\n"
                f"**UPI ID:** `yourupi@bank`\n"
                f"**Transaction ID:** `{context.user_data['transaction_id']}`\n\n"
                f"**📝 After payment:**\n"
                f"1️⃣ Copy Transaction ID/UTR\n"
                f"2️⃣ Click 'I have paid'\n"
                f"3️⃣ Send screenshot and UTR",
        parse_mode='Markdown'
    )

async def paid_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    plan_id = query.data.replace('paid_', '')
    plan = PLANS[plan_id]
    context.user_data['payment_plan'] = plan_id
    
    await query.edit_message_text(
        "**📸 Payment Verification**\n\n"
        "Please send:\n"
        "1️⃣ **Screenshot** of payment\n"
        "2️⃣ **UTR Number**\n\n"
        "Send the screenshot now:",
        parse_mode='Markdown'
    )
    
    return WAITING_FOR_SCREENSHOT

async def handle_payment_screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo:
        await update.message.reply_text("❌ Please send a screenshot of your payment!")
        return WAITING_FOR_SCREENSHOT
    
    user = update.message.from_user
    plan_id = context.user_data.get('payment_plan')
    plan = PLANS.get(plan_id, {})
    transaction_id = context.user_data.get('transaction_id', generate_transaction_id())
    
    # Save pending payment
    pending_data = {
        "user_id": user.id,
        "username": user.username,
        "name": user.first_name,
        "plan": plan.get('days', '1'),
        "price": plan.get('price', '0'),
        "transaction_id": transaction_id,
        "photo_id": update.message.photo[-1].file_id,
        "timestamp": datetime.now().isoformat(),
        "status": "pending"
    }
    
    pending = load_pending()
    pending.append(pending_data)
    save_pending(pending)
    
    # Notify admin
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Approve", callback_data=f"approve_payment_{len(pending)-1}"),
            InlineKeyboardButton("❌ Reject", callback_data=f"reject_payment_{len(pending)-1}")
        ],
        [InlineKeyboardButton("📱 Send Key", callback_data=f"manual_key_{len(pending)-1}")]
    ])
    
    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=update.message.photo[-1].file_id,
        caption=f"**💸 New Payment Request**\n\n"
                f"**👤 User:** {user.first_name}\n"
                f"**🆔 ID:** `{user.id}`\n"
                f"**📦 Plan:** {plan.get('days', 'N/A')} Days\n"
                f"**💰 Amount:** {format_price(plan.get('price', '0'))}\n"
                f"**🆔 Transaction:** `{transaction_id}`\n"
                f"**⏰ Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        parse_mode='Markdown',
        reply_markup=keyboard
    )
    
    await update.message.reply_text(
        "✅ **Payment Request Sent!**\n\n"
        "⏳ **Waiting for admin approval...**\n"
        "📱 You will receive your key within 5-10 minutes.\n\n"
        "🔗 Need help? Contact @support",
        parse_mode='Markdown'
    )
    
    return ConversationHandler.END

# ================== ADMIN PAYMENT HANDLING ==================
async def approve_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    action, _, index = query.data.split('_')
    index = int(index)
    
    pending = load_pending()
    if index >= len(pending):
        await query.edit_message_text("❌ Request not found!")
        return
    
    payment = pending[index]
    
    # Auto-approve with key sending option
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔑 Send APK Key", callback_data=f"send_apk_{index}")],
        [InlineKeyboardButton("📝 Send Custom Key", callback_data=f"send_custom_{index}")]
    ])
    
    await query.edit_message_text(
        f"**✅ Payment Approved!**\n\n"
        f"**👤 User:** {payment['name']}\n"
        f"**📦 Plan:** {payment['plan']} Days\n"
        f"**💰 Amount:** {format_price(payment['price'])}\n\n"
        f"**Select key type to send:**",
        parse_mode='Markdown',
        reply_markup=keyboard
    )

async def reject_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    _, _, index = query.data.split('_')
    index = int(index)
    
    pending = load_pending()
    if index >= len(pending):
        await query.edit_message_text("❌ Request not found!")
        return
    
    payment = pending.pop(index)
    save_pending(pending)
    
    # Notify user
    await context.bot.send_message(
        chat_id=payment['user_id'],
        text="❌ **Payment Rejected**\n\n"
             "Your payment could not be verified.\n"
             "Please contact support for assistance.\n\n"
             f"**Support:** {SUPPORT_LINK}",
        parse_mode='Markdown'
    )
    
    await query.edit_message_text("✅ Payment rejected and user notified!")

async def send_apk_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    _, _, index = query.data.split('_')
    index = int(index)
    
    keys_data = load_keys()
    if not keys_data["apk_keys"]:
        await query.edit_message_text("❌ No APK keys available! Please add keys first.")
        return
    
    key = keys_data["apk_keys"].pop(0)
    save_keys(keys_data)
    
    pending = load_pending()
    payment = pending[index]
    
    # Calculate expiry
    expiry = datetime.now() + timedelta(days=int(payment['plan']))
    
    # Send key to user
    await context.bot.send_message(
        chat_id=payment['user_id'],
        text=f"✅ **Payment Approved!**\n\n"
             f"**📦 Plan:** {payment['plan']} Days\n"
             f"**🔑 Your Key:**\n`{key}`\n\n"
             f"**⏰ Expires:** {expiry.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
             f"**📱 Download APK:** Click below",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📱 Download APK", callback_data="apk_download")]
        ])
    )
    
    # Remove from pending
    pending.pop(index)
    save_pending(pending)
    
    # Add to used keys
    keys_data["used_keys"].append({"key": key, "user": payment['user_id'], "plan": payment['plan']})
    save_keys(keys_data)
    
    await query.edit_message_text("✅ Key sent to user successfully!")

async def manual_key_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    _, _, index = query.data.split('_')
    context.user_data['manual_key_index'] = int(index)
    
    await query.edit_message_text(
        "📝 **Send Custom Key**\n\n"
        "Type or paste the key you want to send to the user:",
        parse_mode='Markdown'
    )
    
    return WAITING_FOR_KEY

async def send_custom_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    key = update.message.text
    index = context.user_data.get('manual_key_index')
    
    if index is None:
        await update.message.reply_text("❌ Session expired!")
        return ConversationHandler.END
    
    pending = load_pending()
    if index >= len(pending):
        await update.message.reply_text("❌ Request not found!")
        return ConversationHandler.END
    
    payment = pending[index]
    
    # Calculate expiry
    expiry = datetime.now() + timedelta(days=int(payment['plan']))
    
    # Send key to user
    await context.bot.send_message(
        chat_id=payment['user_id'],
        text=f"✅ **Payment Approved!**\n\n"
             f"**📦 Plan:** {payment['plan']} Days\n"
             f"**🔑 Your Key:**\n`{key}`\n\n"
             f"**⏰ Expires:** {expiry.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
             f"**📱 Download APK:** Click below",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📱 Download APK", callback_data="apk_download")]
        ])
    )
    
    # Remove from pending
    pending.pop(index)
    save_pending(pending)
    
    await update.message.reply_text("✅ Key sent to user successfully!")
    
    return ConversationHandler.END

# ================== RESELLER SYSTEM ==================
async def reseller_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = []
    for key, plan in RESELLER_PLANS.items():
        keyboard.append([InlineKeyboardButton(
            f"🎫 {plan['keys']} Keys - {format_price(plan['price'])} (Save {plan['saving']}%)",
            callback_data=f"reseller_plan_{key}"
        )])
    
    keyboard.extend([
        [InlineKeyboardButton("ℹ️ Reseller Benefits", callback_data="reseller_benefits")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ])
    
    await query.edit_message_text(
        "**🔄 Reseller Program**\n\n"
        "**🌟 Become a Reseller**\n"
        "✓ Bulk key discounts\n"
        "✓ Priority support\n"
        "✓ Higher profit margins\n\n"
        "**📦 Bulk Plans:**",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def reseller_benefits(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="reseller_menu")]]
    
    await query.edit_message_text(
        "**🌟 Reseller Benefits**\n\n"
        "✅ **Bulk Discounts**\n"
        "• Save up to 50% on keys\n\n"
        "✅ **Priority Support**\n"
        "• 24/7 dedicated support\n\n"
        "✅ **White Label Option**\n"
        "• Your own branding\n\n"
        "✅ **API Access**\n"
        "• Automated key delivery\n\n"
        "**📞 Contact admin to become a reseller:**\n"
        f"@{SUPPORT_LINK}",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def reseller_plan_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    plan_id = query.data.replace('reseller_plan_', '')
    plan = RESELLER_PLANS[plan_id]
    context.user_data['reseller_plan'] = plan_id
    
    keyboard = [
        [InlineKeyboardButton("💳 Purchase", callback_data=f"reseller_purchase_{plan_id}")],
        [InlineKeyboardButton("🔙 Back", callback_data="reseller_menu")]
    ]
    
    await query.edit_message_text(
        f"**🔄 Reseller Plan Details**\n\n"
        f"**📦 Keys:** {plan['keys']} Keys\n"
        f"**💰 Price:** {format_price(plan['price'])}\n"
        f"**💵 Per Key Cost:** {format_price(int(plan['price']) / int(plan['keys']))}\n"
        f"**💸 Selling Price:** {format_price(int(plan['price']) / int(plan['keys']) * 2)}\n"
        f"**📈 Profit Margin:** {format_price((int(plan['price']) / int(plan['keys'])))} per key\n\n"
        f"**🚀 Start your reselling journey today!**",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ================== REFERRAL SYSTEM ==================
async def referral_system(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = str(query.from_user.id)
    data = load_data()
    settings = load_settings()
    
    bot_username = context.bot.username
    ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
    coins = data['coins'].get(user_id, 0)
    referrals = len(data['referrals'].get(user_id, []))
    
    required_coins = settings['free_key_coins']
    
    keyboard = [
        [InlineKeyboardButton("🪙 Redeem Coins", callback_data="redeem_coins")],
        [InlineKeyboardButton("📤 Share Link", url=f"https://t.me/share/url?url={ref_link}&text=🎁 Join this bot and get premium keys for free!")],
        [InlineKeyboardButton("📊 Leaderboard", callback_data="referral_leaderboard")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    
    progress = min(100, (coins / required_coins) * 100)
    progress_bar = "▓" * int(progress/10) + "░" * (10 - int(progress/10))
    
    await query.edit_message_text(
        f"**🎁 Referral Program**\n\n"
        f"**👥 Your Referrals:** {referrals}\n"
        f"**🪙 Your Coins:** {coins}\n\n"
        f"**📊 Progress to Free Key:**\n"
        f"`{progress_bar}` {coins}/{required_coins}\n\n"
        f"**💰 Rewards:**\n"
        f"• {settings['referral_coins']} Coin per referral\n"
        f"• {required_coins} Coins = 1 Day Free Key\n\n"
        f"**🔗 Your Referral Link:**\n"
        f"`{ref_link}`\n\n"
        f"**💡 Tip:** Share on groups & social media!",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def redeem_coins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = str(query.from_user.id)
    data = load_data()
    settings = load_settings()
    coins = data['coins'].get(user_id, 0)
    required = settings['free_key_coins']
    
    if coins >= required:
        data['coins'][user_id] = coins - required
        save_data(data)
        
        # Send free key
        keys_data = load_keys()
        if keys_data["apk_keys"]:
            key = keys_data["apk_keys"].pop(0)
            save_keys(keys_data)
            
            expiry = datetime.now() + timedelta(days=1)
            await context.bot.send_message(
                chat_id=int(user_id),
                text=f"🎉 **Free Key Redeemed!**\n\n"
                     f"🔑 **Your Key:**\n`{key}`\n\n"
                     f"⏰ **Expires:** {expiry.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                     f"📱 Download APK: /apk",
                parse_mode='Markdown'
            )
            await query.edit_message_text("✅ **Free key sent!** Check your DM.")
        else:
            await query.edit_message_text("❌ No keys available. Please contact admin.")
    else:
        await query.edit_message_text(
            f"❌ **Not enough coins!**\n\n"
            f"🪙 You have: {coins}\n"
            f"🎯 Required: {required}\n\n"
            f"Need {required - coins} more referrals!",
            parse_mode='Markdown'
        )

async def referral_leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = load_data()
    referrals_count = {user: len(refs) for user, refs in data['referrals'].items()}
    top_users = sorted(referrals_count.items(), key=lambda x: x[1], reverse=True)[:10]
    
    leaderboard_text = "**🏆 Referral Leaderboard**\n\n"
    for i, (user_id, count) in enumerate(top_users, 1):
        user_name = data['users'].get(user_id, {}).get('name', 'Unknown')
        leaderboard_text += f"{i}. {user_name} - {count} referrals\n"
    
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="referral")]]
    await query.edit_message_text(
        leaderboard_text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ================== USER ACCOUNT ==================
async def my_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = str(query.from_user.id)
    data = load_data()
    user_data = data['users'].get(user_id, {})
    coins = data['coins'].get(user_id, 0)
    referrals = len(data['referrals'].get(user_id, []))
    
    keyboard = [
        [InlineKeyboardButton("📜 Transaction History", callback_data="transaction_history")],
        [InlineKeyboardButton("🎁 Redeem Code", callback_data="redeem_code")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    
    await query.edit_message_text(
        f"**👤 My Account**\n\n"
        f"**🆔 User ID:** `{user_id}`\n"
        f"**👤 Name:** {query.from_user.first_name}\n"
        f"**🪙 Coins:** {coins}\n"
        f"**👥 Referrals:** {referrals}\n"
        f"**💰 Total Spent:** {format_price(user_data.get('total_spent', 0))}\n"
        f"**📅 Joined:** {user_data.get('joined', 'N/A')[:10]}\n\n"
        f"**⭐ Reseller Status:** {'✅ Active' if user_data.get('is_reseller') else '❌ Not Active'}",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ================== ADMIN PANEL ==================
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if str(query.from_user.id) != str(ADMIN_ID):
        await query.edit_message_text("❌ **Admin Access Only!**", parse_mode='Markdown')
        return
    
    data = load_data()
    keys_data = load_keys()
    pending = load_pending()
    settings = load_settings()
    
    total_users = len(data['users'])
    total_referrals = sum(len(refs) for refs in data['referrals'].values())
    total_coins = sum(data['coins'].values())
    
    keyboard = [
        [InlineKeyboardButton(f"📦 Pending ({len(pending)})", callback_data="admin_pending")],
        [InlineKeyboardButton(f"🔑 APK Keys ({len(keys_data['apk_keys'])})", callback_data="admin_keys")],
        [InlineKeyboardButton("📊 Statistics", callback_data="admin_stats")],
        [InlineKeyboardButton("👥 Users", callback_data="admin_users")],
        [InlineKeyboardButton("🔄 Resellers", callback_data="admin_resellers")],
        [InlineKeyboardButton("⚙️ Settings", callback_data="admin_settings")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast")],
        [InlineKeyboardButton("💰 Earnings", callback_data="admin_earnings")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    
    await query.edit_message_text(
        f"**⚙️ Admin Panel**\n\n"
        f"**📊 Quick Stats:**\n"
        f"👥 Users: {total_users}\n"
        f"🔄 Referrals: {total_referrals}\n"
        f"🪙 Coins: {total_coins}\n"
        f"⏳ Pending: {len(pending)}\n"
        f"🔑 Keys: {len(keys_data['apk_keys'])}\n\n"
        f"**🔧 Auto-approve:** {'✅ ON' if settings['auto_approve'] else '❌ OFF'}",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def admin_keys_management(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("➕ Add Keys", callback_data="admin_add_keys")],
        [InlineKeyboardButton("🗑 Clear All", callback_data="admin_clear_keys")],
        [InlineKeyboardButton("📋 Export Keys", callback_data="admin_export_keys")],
        [InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]
    ]
    
    keys_data = load_keys()
    keys_preview = "\n".join(keys_data["apk_keys"][:5]) if keys_data["apk_keys"] else "No keys available"
    
    await query.edit_message_text(
        f"**🔑 Key Management**\n\n"
        f"**Total Keys:** {len(keys_data['apk_keys'])}\n"
        f"**Used Keys:** {len(keys_data['used_keys'])}\n\n"
        f"**Recent Keys:**\n`{keys_preview}`\n\n"
        f"**💡 Tip:** Add keys in bulk (one per line)",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def admin_add_keys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "📝 **Send APK Keys**\n\n"
        "Send keys one per line:\n"
        "```\nKEY-ABC123\nKEY-DEF456\nKEY-GHI789\n```\n\n"
        "Type /cancel to abort",
        parse_mode='Markdown'
    )
    
    return WAITING_FOR_KEY

async def handle_bulk_keys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keys_text = update.message.text
    keys = [k.strip() for k in keys_text.split('\n') if k.strip()]
    
    keys_data = load_keys()
    keys_data["apk_keys"].extend(keys)
    save_keys(keys_data)
    
    await update.message.reply_text(
        f"✅ **Added {len(keys)} keys!**\n\n"
        f"**Total Keys:** {len(keys_data['apk_keys'])}",
        parse_mode='Markdown'
    )
    
    return ConversationHandler.END

async def admin_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    settings = load_settings()
    
    keyboard = [
        [InlineKeyboardButton(f"🔄 Auto-approve ({'ON' if settings['auto_approve'] else 'OFF'})", 
                             callback_data="toggle_auto_approve")],
        [InlineKeyboardButton(f"💰 Referral Coins ({settings['referral_coins']})", 
                             callback_data="set_referral_coins")],
        [InlineKeyboardButton(f"🎁 Free Key Coins ({settings['free_key_coins']})", 
                             callback_data="set_free_key_coins")],
        [InlineKeyboardButton("📝 Set Welcome Message", callback_data="set_welcome")],
        [InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]
    ]
    
    await query.edit_message_text(
        "**⚙️ Bot Settings**\n\n"
        "Configure your bot behavior:",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def toggle_auto_approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    settings = load_settings()
    settings['auto_approve'] = not settings['auto_approve']
    save_settings(settings)
    
    await query.edit_message_text(
        f"✅ Auto-approve is now {'ON' if settings['auto_approve'] else 'OFF'}!",
        parse_mode='Markdown'
    )

async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = load_data()
    keys_data = load_keys()
    pending = load_pending()
    
    total_users = len(data['users'])
    total_referrals = sum(len(refs) for refs in data['referrals'].values())
    total_coins = sum(data['coins'].values())
    resellers = sum(1 for user in data['users'].values() if user.get('is_reseller'))
    
    # Calculate today's earnings
    today = datetime.now().date()
    today_earnings = 0  # You can implement this based on payment history
    
    stats_text = (
        f"**📊 Bot Statistics**\n\n"
        f"**👥 Users:** {total_users}\n"
        f"**🔄 Resellers:** {resellers}\n"
        f"**👥 Referrals:** {total_referrals}\n"
        f"**🪙 Coins:** {total_coins}\n"
        f"**🔑 Keys Available:** {len(keys_data['apk_keys'])}\n"
        f"**🔑 Used Keys:** {len(keys_data['used_keys'])}\n"
        f"**⏳ Pending Payments:** {len(pending)}\n\n"
        f"**💰 Today's Earnings:** {format_price(today_earnings)}\n\n"
        f"**📅 Last Updated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="admin_panel")]]
    await query.edit_message_text(
        stats_text,
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "📢 **Send Broadcast Message**\n\n"
        "Type the message you want to send to all users:\n\n"
        "💡 Tip: Use HTML or Markdown for formatting\n"
        "Type /cancel to abort",
        parse_mode='Markdown'
    )
    
    return WAITING_FOR_BROADCAST

async def send_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message.text
    data = load_data()
    
    sent = 0
    failed = 0
    
    status_msg = await update.message.reply_text("📢 Sending broadcast...")
    
    for user_id in data['users'].keys():
        try:
            await context.bot.send_message(
                chat_id=int(user_id),
                text=f"📢 **Announcement**\n\n{message}",
                parse_mode='Markdown'
            )
            sent += 1
        except:
            failed += 1
    
    await status_msg.edit_text(
        f"✅ **Broadcast Complete!**\n\n"
        f"📤 Sent: {sent}\n"
        f"❌ Failed: {failed}\n"
        f"👥 Total: {sent + failed}",
        parse_mode='Markdown'
    )
    
    return ConversationHandler.END

# ================== HELP & OTHER ==================
async def apk_download(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("📱 Download APK", url="https://your-apk-link.com/app.apk")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    
    await query.edit_message_text(
        "**📱 Download APK**\n\n"
        "**⚠️ Important:**\n"
        "• You need a valid key to use the app\n"
        "• Keys are unique and cannot be shared\n"
        "• One key works on one device only\n\n"
        "**📥 Click below to download:**",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("📞 Support", url=SUPPORT_LINK)],
        [InlineKeyboardButton("📜 Terms & Conditions", callback_data="terms")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    
    await query.edit_message_text(
        "**❓ Help Center**\n\n"
        "**📌 How to buy?**\n"
        "1. Select 'Buy Key'\n"
        "2. Choose your plan\n"
        "3. Make payment\n"
        "4. Send screenshot\n"
        "5. Get key instantly\n\n"
        "**💳 Payment Methods:**\n"
        "✅ UPI\n"
        "✅ Bank Transfer\n"
        "✅ Crypto\n\n"
        "**⏰ Delivery Time:**\n"
        "• 5-10 minutes after payment\n\n"
        "**📞 Need help?**\n"
        f"Contact: {SUPPORT_LINK}",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def terms(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="help")]]
    
    await query.edit_message_text(
        "**📜 Terms & Conditions**\n\n"
        "1. **No Refunds** - All sales are final\n"
        "2. **One Device** - Key works on one device\n"
        "3. **No Sharing** - Keys cannot be shared\n"
        "4. **24/7 Support** - For technical issues\n"
        "5. **Fair Usage** - Abusing will lead to ban\n\n"
        "**⚠️ Violation of terms will result in permanent ban without refund.**",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = str(query.from_user.id)
    data = load_data()
    
    # Register user if not exists
    if user_id not in data['users']:
        data['users'][user_id] = {
            "name": query.from_user.first_name,
            "username": query.from_user.username,
            "joined": datetime.now().isoformat(),
            "total_spent": 0,
            "is_reseller": False
        }
        save_data(data)
    
    # Main menu keyboard
    main_keyboard = [
        [
            InlineKeyboardButton("💰 Buy Key", callback_data="buy_menu"),
            InlineKeyboardButton("🔄 Reseller", callback_data="reseller_menu")
        ],
        [
            InlineKeyboardButton("🎁 Referral", callback_data="referral"),
            InlineKeyboardButton("👤 Account", callback_data="my_account")
        ],
        [
            InlineKeyboardButton("📱 Download APK", callback_data="apk_download"),
            InlineKeyboardButton("❓ Help", callback_data="help")
        ]
    ]
    
    if user_id == str(ADMIN_ID) or data['users'].get(user_id, {}).get('is_reseller'):
        main_keyboard.append([InlineKeyboardButton("⚙️ Admin Panel", callback_data="admin_panel")])
    
    await query.edit_message_text(
        f"**🌟 Welcome Back! 🌟**\n\n"
        f"**✨ Premium Key Shop**\n"
        f"✅ 24/7 Auto Delivery\n"
        f"✅ Best Prices Guaranteed\n\n"
        f"**📌 Select an option:**",
        parse_mode='Markdown',
        reply_markup=InlineKeyboardMarkup(main_keyboard)
    )

async def check_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if await check_channel_join(query.from_user.id, context):
        await query.edit_message_text("✅ **Verification Successful!**\n\nUse /start to access the bot.", parse_mode='Markdown')
    else:
        await query.edit_message_text("❌ **Not a member!**\n\nPlease join our channel first.", parse_mode='Markdown')

# ================== CONVERSATION HANDLERS ==================
conv_payment = ConversationHandler(
    entry_points=[CallbackQueryHandler(paid_confirmation, pattern="^paid_")],
    states={
        WAITING_FOR_SCREENSHOT: [MessageHandler(filters.PHOTO, handle_payment_screenshot)],
    },
    fallbacks=[CommandHandler("cancel", lambda u,c: ConversationHandler.END)],
)

conv_admin_keys = ConversationHandler(
    entry_points=[CallbackQueryHandler(admin_add_keys, pattern="admin_add_keys")],
    states={
        WAITING_FOR_KEY: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_bulk_keys)],
    },
    fallbacks=[CommandHandler("cancel", lambda u,c: ConversationHandler.END)],
)

conv_custom_key = ConversationHandler(
    entry_points=[CallbackQueryHandler(manual_key_input, pattern="manual_key_")],
    states={
        WAITING_FOR_KEY: [MessageHandler(filters.TEXT & ~filters.COMMAND, send_custom_key)],
    },
    fallbacks=[CommandHandler("cancel", lambda u,c: ConversationHandler.END)],
)

conv_broadcast = ConversationHandler(
    entry_points=[CallbackQueryHandler(admin_broadcast, pattern="admin_broadcast")],
    states={
        WAITING_FOR_BROADCAST: [MessageHandler(filters.TEXT & ~filters.COMMAND, send_broadcast)],
    },
    fallbacks=[CommandHandler("cancel", lambda u,c: ConversationHandler.END)],
)

# ================== RUN ==================
app = ApplicationBuilder().token(TOKEN).build()

# Command handlers
app.add_handler(CommandHandler("start", start))

# Callback query handlers
app.add_handler(CallbackQueryHandler(check_join, pattern="check_join"))
app.add_handler(CallbackQueryHandler(main_menu, pattern="main_menu"))
app.add_handler(CallbackQueryHandler(buy_menu, pattern="buy_menu"))
app.add_handler(CallbackQueryHandler(select_plan, pattern="select_plan_"))
app.add_handler(CallbackQueryHandler(payment_method, pattern="payment_method_"))
app.add_handler(CallbackQueryHandler(reseller_menu, pattern="reseller_menu"))
app.add_handler(CallbackQueryHandler(reseller_benefits, pattern="reseller_benefits"))
app.add_handler(CallbackQueryHandler(reseller_plan_select, pattern="reseller_plan_"))
app.add_handler(CallbackQueryHandler(referral_system, pattern="referral"))
app.add_handler(CallbackQueryHandler(redeem_coins, pattern="redeem_coins"))
app.add_handler(CallbackQueryHandler(referral_leaderboard, pattern="referral_leaderboard"))
app.add_handler(CallbackQueryHandler(my_account, pattern="my_account"))
app.add_handler(CallbackQueryHandler(apk_download, pattern="apk_download"))
app.add_handler(CallbackQueryHandler(help_command, pattern="help"))
app.add_handler(CallbackQueryHandler(terms, pattern="terms"))

# Admin handlers
app.add_handler(CallbackQueryHandler(admin_panel, pattern="admin_panel"))
app.add_handler(CallbackQueryHandler(admin_keys_management, pattern="admin_keys"))
app.add_handler(CallbackQueryHandler(admin_stats, pattern="admin_stats"))
app.add_handler(CallbackQueryHandler(admin_settings, pattern="admin_settings"))
app.add_handler(CallbackQueryHandler(toggle_auto_approve, pattern="toggle_auto_approve"))
app.add_handler(CallbackQueryHandler(admin_pending, pattern="admin_pending"))
app.add_handler(CallbackQueryHandler(approve_payment, pattern="approve_payment_"))
app.add_handler(CallbackQueryHandler(reject_payment, pattern="reject_payment_"))
app.add_handler(CallbackQueryHandler(send_apk_key, pattern="send_apk_"))

# Conversation handlers
app.add_handler(conv_payment)
app.add_handler(conv_admin_keys)
app.add_handler(conv_custom_key)
app.add_handler(conv_broadcast)

print("🤖 **Bot Started Successfully!**")
print("✨ Features: Admin Panel | Reseller System | Referral Program")
print("💳 Payment Verification | Auto Key Delivery")
app.run_polling()