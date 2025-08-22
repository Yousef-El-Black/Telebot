import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, CallbackContext
import sqlite3
import random
import time

# إعدادات البوت
TOKEN = "7992689630:AAEniV3PxkJfeVYHpFUAuPkjMI7dfW0uGok"
ADMIN_ID = "6136750050"

# إعداد قاعدة البيانات
def init_db():
    conn = sqlite3.connect('ad_bot.db')
    c = conn.cursor()

    # جدول المستخدمين
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY, username TEXT, points INTEGER, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')

    # جدول الإعلانات
    c.execute('''CREATE TABLE IF NOT EXISTS ads
                 (ad_id INTEGER PRIMARY KEY AUTOINCREMENT, ad_url TEXT, points_value INTEGER, active BOOLEAN, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')

    # جدول المشاهدات
    c.execute('''CREATE TABLE IF NOT EXISTS views
                 (view_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, ad_id INTEGER, viewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                 FOREIGN KEY(user_id) REFERENCES users(user_id), FOREIGN KEY(ad_id) REFERENCES ads(ad_id))''')

    conn.commit()
    conn.close()

# بدء البوت
async def start(update: Update, context: CallbackContext):
    user_id = update.effective_user.id
    username = update.effective_user.username

    # إضافة المستخدم إذا لم يكن موجوداً
    conn = sqlite3.connect('ad_bot.db')
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, username, points) VALUES (?, ?, ?)", (user_id, username, 0))
    conn.commit()
    conn.close()

    keyboard = [
        [InlineKeyboardButton("📺 مشاهدة إعلان", callback_data='watch_ad')],
        [InlineKeyboardButton("💰 نقاطي", callback_data='my_points'),
         InlineKeyboardButton("🏆 المتصدرين", callback_data='leaderboard')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        f"مرحباً {update.effective_user.first_name}! 👋\n\n"
        "يمكنك كسب النقاط بمشاهدة الإعلانات واستبدالها لاحقاً بمكافآت.\n\n"
        "اختر من الخيارات أدناه:",
        reply_markup=reply_markup
    )

# عرض إعلان عشوائي
async def show_ad(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    # الحصول على إعلان عشوائي نشط
    conn = sqlite3.connect('ad_bot.db')
    c = conn.cursor()
    c.execute("SELECT ad_id, ad_url, points_value FROM ads WHERE active = 1 ORDER BY RANDOM() LIMIT 1")
    ad = c.fetchone()

    if not ad:
        await query.edit_message_text("لا توجد إعلانات متاحة حالياً. 😐\nحاول مرة أخرى لاحقاً.")
        conn.close()
        return

    ad_id, ad_url, points_value = ad

    # التحقق مما إذا كان المستخدم شاهد هذا الإعلان مؤخراً
    c.execute("SELECT viewed_at FROM views WHERE user_id = ? AND ad_id = ? ORDER BY viewed_at DESC LIMIT 1", (user_id, ad_id))
    last_view = c.fetchone()

    if last_view:
        last_view_time = last_view[0]
        # منع إعادة مشاهدة نفس الإعلان قبل 24 ساعة
        if time.time() - last_view_time < 86400:  # 24 ساعة بالثواني
            await query.edit_message_text("لقد شاهدت هذا الإعلان مؤخراً. 🕒\nحاول مرة أخرى بعد قليل.")
            conn.close()
            return

    # عرض الإعلان
    keyboard = [
        [InlineKeyboardButton("✅ شاهدت الإعلان", callback_data=f'confirm_view_{ad_id}')],
        [InlineKeyboardButton("🔙 رجوع", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        f"شاهد هذا الإعلان لمدة 30 ثانية على الأقل: \n\n{ad_url}\n\n"
        f"بعد المشاهدة، اضغط على زر '✅ شاهدت الإعلان' لتحصل على {points_value} نقطة.",
        reply_markup=reply_markup
    )
    conn.close()

# تأكيد مشاهدة الإعلان
async def confirm_view(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    ad_id = int(query.data.split('_')[-1])

    conn = sqlite3.connect('ad_bot.db')
    c = conn.cursor()

    # الحصول على قيمة النقاط للإعلان
    c.execute("SELECT points_value FROM ads WHERE ad_id = ?", (ad_id,))
    points_value = c.fetchone()[0]

    # تسجيل المشاهدة
    c.execute("INSERT INTO views (user_id, ad_id) VALUES (?, ?)", (user_id, ad_id))

    # إضافة النقاط للمستخدم
    c.execute("UPDATE users SET points = points + ? WHERE user_id = ?", (points_value, user_id))

    conn.commit()

    # الحصول على إجمالي نقاط المستخدم
    c.execute("SELECT points FROM users WHERE user_id = ?", (user_id,))
    total_points = c.fetchone()[0]

    conn.close()

    keyboard = [
        [InlineKeyboardButton("📺 مشاهدة إعلان آخر", callback_data='watch_ad')],
        [InlineKeyboardButton("💰 نقاطي", callback_data='my_points'),
         InlineKeyboardButton("🔙 الرئيسية", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        f"مبروك! 🎉\nلقد حصلت على {points_value} نقطة!\n\n"
        f"إجمالي نقاطك الآن: {total_points} نقطة.",
        reply_markup=reply_markup
    )

# عرض نقاط المستخدم
async def show_points(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    conn = sqlite3.connect('ad_bot.db')
    c = conn.cursor()
    c.execute("SELECT points FROM users WHERE user_id = ?", (user_id,))
    points = c.fetchone()[0]
    conn.close()

    keyboard = [
        [InlineKeyboardButton("📺 مشاهدة إعلان", callback_data='watch_ad')],
        [InlineKeyboardButton("🔙 الرئيسية", callback_data='main_menu')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        f"إجمالي نقاطك: {points} نقطة 💰\n\n"
        "استمر بمشاهدة الإعلانات لجمع المزيد من النقاط!",
        reply_markup=reply_markup
    )

# لوحة المتصدرين
async def leaderboard(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()

    conn = sqlite3.connect('ad_bot.db')
    c = conn.cursor()
    c.execute("SELECT username, points FROM users ORDER BY points DESC LIMIT 10")
    top_users = c.fetchall()
    conn.close()

    leaderboard_text = "🏆 أعلى 10 لاعبين:\n\n"
    for i, (username, points) in enumerate(top_users, 1):
        leaderboard_text += f"{i}. {username or 'مستخدم'} - {points} نقطة\n"

    keyboard = [[InlineKeyboardButton("🔙 الرئيسية", callback_data='main_menu')]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(leaderboard_text, reply_markup=reply_markup)

# العودة للقائمة الرئيسية
async def main_menu(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("📺 مشاهدة إعلان", callback_data='watch_ad')],
        [InlineKeyboardButton("💰 نقاطي", callback_data='my_points'),
         InlineKeyboardButton("🏆 المتصدرين", callback_data='leaderboard')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        "اختر من الخيارات أدناه:",
        reply_markup=reply_markup
    )

def main():
    # إعداد البوت
    application = Application.builder().token(TOKEN).build()

    # تهيئة قاعدة البيانات
    init_db()

    # إضافة handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(show_ad, pattern='^watch_ad$'))
    application.add_handler(CallbackQueryHandler(confirm_view, pattern='^confirm_view_'))
    application.add_handler(CallbackQueryHandler(show_points, pattern='^my_points$'))
    application.add_handler(CallbackQueryHandler(leaderboard, pattern='^leaderboard$'))
    application.add_handler(CallbackQueryHandler(main_menu, pattern='^main_menu$'))

    # بدء البوت
    application.run_polling()
    print("Bot is running...")

if __name__ == '__main__':
    main()
