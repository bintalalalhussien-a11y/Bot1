import os
import logging
import re
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from yt_dlp import YoutubeDL
import requests
import sqlite3
from urllib.parse import urlparse, parse_qs
from archive_icon import create_archive_icon

# إعدادات التسجيل
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# إعداد قاعدة البيانات لتسجيل التنزيلات
def init_db():
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS downloads
                 (user_id INTEGER, username TEXT, platform TEXT, url TEXT, download_date TEXT, download_type TEXT)''')
    
    # إنشاء جدول لتخزين الروابط المؤقتة
    c.execute('''CREATE TABLE IF NOT EXISTS temp_urls
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, url TEXT, platform TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # إضافة عمود download_type إذا لم يكن موجوداً
    try:
        c.execute("ALTER TABLE downloads ADD COLUMN download_type TEXT DEFAULT 'video'")
    except sqlite3.OperationalError:
        pass  # العمود موجود بالفعل
    
    conn.commit()
    conn.close()

init_db()

# تخزين رابط مؤقت وإرجاع المعرف
def store_temp_url(user_id, url, platform):
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()
    
    # حذف الروابط القديمة (أكثر من ساعة)
    c.execute("DELETE FROM temp_urls WHERE created_at < datetime('now', '-1 hour')")
    
    # إدراج الرابط الجديد
    c.execute("INSERT INTO temp_urls (user_id, url, platform) VALUES (?, ?, ?)", (user_id, url, platform))
    temp_id = c.lastrowid
    
    conn.commit()
    conn.close()
    
    return temp_id

# استرداد رابط مؤقت
def get_temp_url(temp_id, user_id):
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()
    
    c.execute("SELECT url, platform FROM temp_urls WHERE id=? AND user_id=?", (temp_id, user_id))
    result = c.fetchone()
    
    if result:
        # حذف الرابط بعد الاستخدام
        c.execute("DELETE FROM temp_urls WHERE id=?", (temp_id,))
        conn.commit()
    
    conn.close()
    
    return result

def log_download(user_id, username, platform, url, download_type='video'):
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()
    c.execute("INSERT INTO downloads VALUES (?, ?, ?, ?, ?, ?)",
              (user_id, username, platform, url, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), download_type))
    conn.commit()
    conn.close()

# معالجة الروابط القصيرة
def resolve_short_url(url):
    try:
        session = requests.Session()
        resp = session.head(url, allow_redirects=True, timeout=5)
        return resp.url
    except:
        return url

# تنزيل من اليوتيوب
def download_youtube(url, audio_only=False):
    if audio_only:
        ydl_opts = {
            'format': 'bestaudio[ext=m4a]/bestaudio',
            'outtmpl': 'downloads/%(title)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        }
    else:
        ydl_opts = {
            'format': 'best[height<=720]/best',
            'outtmpl': 'downloads/%(title)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        }

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        return filename



# تنزيل من تويتر
def download_twitter(url, audio_only=False):
    if audio_only:
        ydl_opts = {
            'format': 'bestaudio[ext=m4a]/bestaudio/worst',
            'outtmpl': 'downloads/%(uploader)s_%(title)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            },
            'extractor_args': {
                'twitter': {
                    'api': ['syndication']
                }
            }
        }
    else:
        ydl_opts = {
            'format': 'best[height<=720]/best[height<=480]/worst',
            'outtmpl': 'downloads/%(uploader)s_%(title)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            },
            'extractor_args': {
                'twitter': {
                    'api': ['syndication']
                }
            }
        }

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        return filename

# تنزيل من فيسبوك
def download_facebook(url, audio_only=False):
    if audio_only:
        ydl_opts = {
            'format': 'bestaudio[ext=m4a]/bestaudio/worst',
            'outtmpl': 'downloads/%(uploader)s_%(title)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            },
            'cookiefile': None,
            'extract_flat': False
        }
    else:
        ydl_opts = {
            'format': 'best[height<=720]/best[height<=480]/worst',
            'outtmpl': 'downloads/%(uploader)s_%(title)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            },
            'cookiefile': None,
            'extract_flat': False
        }

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        return filename

# تحديد المنصة من الرابط
def detect_platform(url):
    domain = urlparse(url).netloc.lower()

    if 'youtube.com' in domain or 'youtu.be' in domain:
        return 'youtube'
    elif 'twitter.com' in domain or 'x.com' in domain:
        return 'twitter'
    elif 'facebook.com' in domain or 'fb.com' in domain or 'fb.watch' in domain:
        return 'facebook'
    else:
        return None

# قاموس لتتبع الرسائل المعالجة لكل مستخدم
user_last_processed = {}

# معالجة الرسائل الواردة
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    message = update.message.text
    message_id = update.message.message_id

    # التحقق من تكرار الرسالة
    user_key = f"{user.id}_{message}"
    current_time = datetime.now().timestamp()
    
    # إذا كانت نفس الرسالة تم إرسالها خلال آخر 30 ثانية، تجاهلها
    if user_key in user_last_processed:
        last_time = user_last_processed[user_key]
        if current_time - last_time < 30:  # 30 ثانية
            return
    
    user_last_processed[user_key] = current_time

    # تنظيف الذاكرة من الرسائل القديمة (أكثر من 5 دقائق)
    keys_to_remove = []
    for key, timestamp in user_last_processed.items():
        if current_time - timestamp > 300:  # 5 دقائق
            keys_to_remove.append(key)
    
    for key in keys_to_remove:
        del user_last_processed[key]

    # تحقق من وجود رابط في الرسالة
    urls = re.findall(r'(https?://\S+)', message)
    if not urls:
        await update.message.reply_text("⚠️ الرجاء إرسال رابط فيديو صالح من إحدى المنصات المدعومة.")
        return

    url = urls[0]

    try:
        # حل الروابط القصيرة
        resolved_url = resolve_short_url(url)

        # تحديد المنصة
        platform = detect_platform(resolved_url)

        if not platform:
            await update.message.reply_text("❌ المنصة غير مدعومة. الرجاء إرسال رابط من يوتيوب، تويتر أو فيسبوك.")
            return

        # تخزين الرابط مؤقتاً والحصول على معرف قصير
        temp_id = store_temp_url(user.id, url, platform)
        
        # إنشاء أزرار الاختيار باستخدام المعرف المؤقت
        keyboard = [
            [
                InlineKeyboardButton("🎥 فيديو", callback_data=f"video_{temp_id}"),
                InlineKeyboardButton("🎵 صوت فقط", callback_data=f"audio_{temp_id}")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"📹 تم اكتشاف رابط من {platform.upper()}\n"
            f"ما نوع التنزيل الذي تريده؟",
            reply_markup=reply_markup
        )

    except Exception as e:
        logger.error(f"Error: {e}")
        await update.message.reply_text("❌ حدث خطأ أثناء معالجة طلبك. الرجاء المحاولة لاحقًا.")

# معالج الأزرار التفاعلية
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    data = query.data
    
    # تحليل البيانات: download_type_temp_id
    parts = data.split('_', 1)
    if len(parts) != 2:
        await query.edit_message_text("❌ خطأ في البيانات المرسلة.")
        return
    
    download_type, temp_id = parts
    audio_only = (download_type == 'audio')
    
    try:
        # استرداد الرابط من قاعدة البيانات
        temp_url_data = get_temp_url(int(temp_id), user.id)
        if not temp_url_data:
            await query.edit_message_text("❌ انتهت صلاحية الرابط. الرجاء إرسال الرابط مرة أخرى.")
            return
        
        original_url, platform = temp_url_data
        
        # حل الروابط القصيرة
        url = resolve_short_url(original_url)
        
        # إعلام المستخدم بالبدء في التنزيل
        type_text = "الصوت" if audio_only else "الفيديو"
        await query.edit_message_text(f"⏳ جاري تنزيل {type_text} من {platform}...")

        # تنزيل الفيديو حسب المنصة
        file_path = None
        try:
            if platform == 'youtube':
                file_path = download_youtube(url, audio_only)
            elif platform == 'twitter':
                file_path = download_twitter(url, audio_only)
            elif platform == 'facebook':
                file_path = download_facebook(url, audio_only)

            # التحقق من وجود الملف
            if not file_path or not os.path.exists(file_path):
                await query.edit_message_text("❌ فشل في تنزيل الفيديو. قد يكون الرابط غير صالح أو المحتوى محمي.")
                return

            # إرسال الفيديو/الصوت للمستخدم
            file_size = os.path.getsize(file_path)
            max_size = 50 * 1024 * 1024  # 50MB

            if file_size > max_size:
                await query.edit_message_text("❌ حجم الفيديو كبير جداً (أكثر من 50MB). الرجاء اختيار فيديو أصغر.")
                if os.path.exists(file_path):
                    os.remove(file_path)
                return

            # إرسال الملف
            if audio_only:
                with open(file_path, 'rb') as audio_file:
                    await query.message.reply_audio(audio_file)
            else:
                with open(file_path, 'rb') as video_file:
                    await query.message.reply_video(video_file)

            # تسجيل التنزيل في قاعدة البيانات
            log_download(user.id, user.username, platform, original_url, download_type)

            # تحديث الرسالة لإظهار نجاح التنزيل
            await query.edit_message_text(f"✅ تم تنزيل {type_text} بنجاح من {platform}!")

            # حذف الملف بعد الإرسال
            if os.path.exists(file_path):
                os.remove(file_path)

        except Exception as download_error:
            logger.error(f"Download error for {platform}: {download_error}")
            error_message = f"❌ فشل في تنزيل {type_text} من {platform}."
            
            if "Unable to extract" in str(download_error):
                if platform == 'facebook':
                    error_message += " قد يكون الفيديو محمي أو يتطلب تسجيل دخول."
                elif platform == 'twitter':
                    error_message += " قد يكون التغريد محمي أو محذوف."
                else:
                    error_message += " قد يكون الرابط محمي أو غير متاح حالياً."
            elif "HTTP Error 403" in str(download_error):
                error_message += " الوصول مرفوض من المنصة."
            elif "HTTP Error 404" in str(download_error):
                error_message += " الفيديو غير موجود أو تم حذفه."
            elif "Private video" in str(download_error):
                error_message += " هذا فيديو خاص ولا يمكن تنزيله."
            elif "This tweet is unavailable" in str(download_error):
                error_message += " هذا التغريد غير متاح أو تم حذفه."
            elif platform == 'facebook' and "login" in str(download_error).lower():
                error_message += " يتطلب هذا الفيديو تسجيل دخول إلى فيسبوك."
            else:
                error_message += " الرجاء المحاولة لاحقاً أو التحقق من الرابط."
            
            await query.edit_message_text(error_message)
            
            # حذف الملف في حالة الخطأ
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
            return

    except Exception as e:
        logger.error(f"Error: {e}")
        await query.edit_message_text("❌ حدث خطأ أثناء معالجة طلبك. الرجاء المحاولة لاحقًا.")

# قاموس لتتبع أوامر البدء لكل مستخدم
user_start_commands = {}

# أمر البدء
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    current_time = datetime.now().timestamp()
    
    # التحقق من تكرار أمر البدء
    if user_id in user_start_commands:
        last_start_time = user_start_commands[user_id]
        if current_time - last_start_time < 10:  # 10 ثواني
            return
    
    user_start_commands[user_id] = current_time
    
    # تنظيف الذاكرة من الأوامر القديمة (أكثر من دقيقة)
    users_to_remove = []
    for uid, timestamp in user_start_commands.items():
        if current_time - timestamp > 60:  # دقيقة واحدة
            users_to_remove.append(uid)
    
    for uid in users_to_remove:
        del user_start_commands[uid]
    
    await update.message.reply_text(
        "مرحبًا! 👋 أنا بوت تنزيل الفيديوهات.\n\n"
        "ما عليك سوى إرسال رابط فيديو من:\n"
        "- يوتيوب\n- تويتر\n- فيسبوك\n\n"
        "🎵 **لتنزيل الصوت فقط:** أضف كلمة 'صوت' أو 'audio' إلى رسالتك.\n\n"
        "📂 **لعرض أرشيفك:** اكتب /archive\n\n"
        "المطور: @YourUsername"
    )

# أمر أرشيف المستخدم
async def my_archive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()
    
    # جلب آخر 10 تنزيلات للمستخدم
    c.execute("SELECT platform, url, download_date, download_type FROM downloads WHERE user_id=? ORDER BY download_date DESC LIMIT 10", (user.id,))
    downloads = c.fetchall()
    
    conn.close()
    
    if not downloads:
        await update.message.reply_text("📂 أرشيفك فارغ. لم تقم بتنزيل أي فيديوهات بعد.")
        return
    
    # إنشاء أيقونة الأرشيف
    try:
        create_archive_icon()
        icon_path = 'archive_icon.png'
        
        archive_message = "📂 **أرشيف تنزيلاتك** (آخر 10 تنزيلات):\n\n"
        
        for i, (platform, url, date, download_type) in enumerate(downloads, 1):
            # تقصير الرابط للعرض
            display_url = url[:50] + "..." if len(url) > 50 else url
            type_icon = "🎵" if download_type == 'audio' else "🎥"
            archive_message += f"{i}. {type_icon} **{platform.upper()}**\n"
            archive_message += f"   🔗 {display_url}\n"
            archive_message += f"   📅 {date}\n\n"
        
        # إرسال الأيقونة مع الرسالة
        if os.path.exists(icon_path):
            with open(icon_path, 'rb') as icon_file:
                await update.message.reply_photo(
                    photo=icon_file,
                    caption=archive_message,
                    parse_mode='Markdown'
                )
        else:
            await update.message.reply_text(archive_message, parse_mode='Markdown')
            
    except Exception as e:
        logger.error(f"Error creating archive icon: {e}")
        # في حالة فشل إنشاء الأيقونة، إرسال النص فقط
        archive_message = "📂 **أرشيف تنزيلاتك** (آخر 10 تنزيلات):\n\n"
        
        for i, (platform, url, date, download_type) in enumerate(downloads, 1):
            display_url = url[:50] + "..." if len(url) > 50 else url
            type_icon = "🎵" if download_type == 'audio' else "🎥"
            archive_message += f"{i}. {type_icon} **{platform.upper()}**\n"
            archive_message += f"   🔗 {display_url}\n"
            archive_message += f"   📅 {date}\n\n"
        
        await update.message.reply_text(archive_message, parse_mode='Markdown')

# أمر الإحصائيات (للمشرف فقط)
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user

    # تحقق إذا كان المستخدم مشرفًا (يمكنك تعديل الشرط حسب الحاجة)
    YOUR_ADMIN_USER_ID = 123456789  # استبدل بقيمة ID حسابك
    if user.id != 7378995491:
        await update.message.reply_text("❌ هذا الأمر متاح للمشرفين فقط.")
        return

    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    # إحصائيات عامة
    c.execute("SELECT COUNT(*) FROM downloads")
    total_downloads = c.fetchone()[0]

    c.execute("SELECT COUNT(DISTINCT user_id) FROM downloads")
    total_users = c.fetchone()[0]

    # إحصائيات حسب المنصة
    platforms = ['youtube', 'twitter', 'facebook']
    platform_stats = {}

    for platform in platforms:
        c.execute("SELECT COUNT(*) FROM downloads WHERE platform=?", (platform,))
        platform_stats[platform] = c.fetchone()[0]

    conn.close()

    # إنشاء رسالة الإحصائيات
    stats_message = f"📊 إحصائيات البوت:\n\n"
    stats_message += f"إجمالي التنزيلات: {total_downloads}\n"
    stats_message += f"عدد المستخدمين: {total_users}\n\n"
    stats_message += "التنزيلات حسب المنصة:\n"
    for platform, count in platform_stats.items():
        stats_message += f"- {platform.capitalize()}: {count}\n"

    await update.message.reply_text(stats_message)

def main():
    # استبدل TOKEN بمفتاح API الخاص ببوتك
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token:
        print("❌ Please set TELEGRAM_BOT_TOKEN environment variable")
        return

    # إنشاء التطبيق
    application = Application.builder().token(token).build()

    # الأوامر
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("archive", my_archive))
    application.add_handler(CommandHandler("stats", stats))

    # معالجة الأزرار التفاعلية
    application.add_handler(CallbackQueryHandler(button_handler))

    # معالجة الرسائل
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # بدء البوت
    print("🚀 Bot is starting...")
    application.run_polling()

if __name__ == '__main__':
    # إنشاء مجلد التنزيلات إذا لم يكن موجودًا
    if not os.path.exists('downloads'):
        os.makedirs('downloads')

    main()