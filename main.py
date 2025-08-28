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
from tiktok_downloader import detect_tiktok_url, download_tiktok, get_tiktok_info
from instagram_downloader import detect_instagram_url, download_instagram, get_instagram_info

# إعدادات التسجيل
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# إعداد قاعدة البيانات لتسجيل التنزيلات والملفات المرسلة
def init_db():
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    # جدول الملفات المرسلة للمستخدمين
    c.execute('''CREATE TABLE IF NOT EXISTS sent_files
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER, 
                  username TEXT, 
                  platform TEXT, 
                  original_url TEXT,
                  file_name TEXT,
                  file_size INTEGER,
                  file_type TEXT,
                  download_type TEXT,
                  file_link TEXT,
                  sent_date TEXT)''')

    # إضافة عمود file_link للجدول الموجود إذا لم يكن موجوداً
    c.execute("PRAGMA table_info(sent_files)")
    columns = [column[1] for column in c.fetchall()]
    if 'file_link' not in columns:
        c.execute("ALTER TABLE sent_files ADD COLUMN file_link TEXT")

    # إنشاء جدول لتخزين الروابط المؤقتة
    c.execute('''CREATE TABLE IF NOT EXISTS temp_urls
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, url TEXT, platform TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')

    # الاحتفاظ بالجدول القديم للتوافق
    c.execute('''CREATE TABLE IF NOT EXISTS downloads
                 (user_id INTEGER, username TEXT, platform TEXT, url TEXT, download_date TEXT, download_type TEXT)''')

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

# تسجيل ملف مرسل للمستخدم
def log_sent_file(user_id, username, platform, original_url, file_name, file_size, file_type, download_type, file_link=None):
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()
    c.execute("INSERT INTO sent_files (user_id, username, platform, original_url, file_name, file_size, file_type, download_type, file_link, sent_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
              (user_id, username, platform, original_url, file_name, file_size, file_type, download_type, file_link, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

# للتوافق مع الكود القديم
def log_download(user_id, username, platform, url, download_type='video'):
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()
    c.execute("INSERT INTO downloads VALUES (?, ?, ?, ?, ?, ?)",
              (user_id, username, platform, url, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), download_type))
    conn.commit()
    conn.close()

# تنسيق حجم الملف
def format_file_size(size_bytes):
    if size_bytes == 0:
        return "0 B"
    size_names = ["B", "KB", "MB", "GB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    return f"{size_bytes:.1f} {size_names[i]}"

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
            'format': 'bestaudio[ext=m4a]/bestaudio/best[ext=m4a]/best',
            'outtmpl': 'downloads/%(title)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'extract_flat': False,
            'ignoreerrors': False,
            'no_check_certificate': True
        }
    else:
        ydl_opts = {
            'format': 'best[height<=720]/best[height<=480]/bestvideo[height<=720]+bestaudio/best/worst',
            'outtmpl': 'downloads/%(title)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'extract_flat': False,
            'ignoreerrors': False,
            'no_check_certificate': True
        }

    with YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            return filename
        except Exception as e:
            # Try with more permissive format selection
            logger.warning(f"YouTube download failed, trying alternative formats: {e}")
            fallback_opts = ydl_opts.copy()
            if audio_only:
                fallback_opts['format'] = 'worstaudio/worst'
            else:
                fallback_opts['format'] = 'worst/best'
            
            with YoutubeDL(fallback_opts) as fallback_ydl:
                info = fallback_ydl.extract_info(url, download=True)
                filename = fallback_ydl.prepare_filename(info)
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
    # محاولة تحويل رابط فيسبوك إلى تنسيق أفضل
    if 'fb.watch' in url or 'facebook.com/watch' in url:
        # استخراج معرف الفيديو من الرابط
        video_id = None
        if 'fb.watch' in url:
            video_id = url.split('/')[-1]
        elif 'v=' in url:
            video_id = url.split('v=')[1].split('&')[0]
        
        if video_id:
            url = f"https://www.facebook.com/watch?v={video_id}"
    
    if audio_only:
        ydl_opts = {
            'format': 'bestaudio[ext=m4a]/bestaudio/worst',
            'outtmpl': 'downloads/facebook_%(id)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1'
            },
            'cookiefile': None,
            'extract_flat': False,
            'no_check_certificate': True,
            'ignoreerrors': False,
            'retries': 3,
            'socket_timeout': 30
        }
    else:
        ydl_opts = {
            'format': 'best[height<=720]/best[height<=480]/worst',
            'outtmpl': 'downloads/facebook_%(id)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1'
            },
            'cookiefile': None,
            'extract_flat': False,
            'no_check_certificate': True,
            'ignoreerrors': False,
            'retries': 3,
            'socket_timeout': 30
        }

    with YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            return filename
        except Exception as e:
            # محاولة أخرى بخيارات مختلفة
            logger.warning(f"Facebook download failed, trying alternative method: {e}")
            
            # محاولة أخرى مع إعدادات مبسطة
            simple_opts = {
                'format': 'worst' if audio_only else 'worst[height<=480]/worst',
                'outtmpl': 'downloads/facebook_%(id)s.%(ext)s',
                'quiet': True,
                'no_warnings': True,
                'user_agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)',
                'no_check_certificate': True,
                'ignoreerrors': False
            }
            
            with YoutubeDL(simple_opts) as simple_ydl:
                info = simple_ydl.extract_info(url, download=True)
                filename = simple_ydl.prepare_filename(info)
                return filename

# تحديد المنصة من الرابط
def detect_platform(url):
    domain = urlparse(url).netloc.lower()
    url_lower = url.lower()

    if 'youtube.com' in domain or 'youtu.be' in domain:
        return 'youtube'
    elif 'twitter.com' in domain or 'x.com' in domain:
        return 'twitter'
    elif ('facebook.com' in domain or 'fb.com' in domain or 'fb.watch' in domain or 
          'm.facebook.com' in domain or 'mobile.facebook.com' in domain or
          'www.facebook.com' in domain or 'fb.me' in domain):
        return 'facebook'
    elif detect_tiktok_url(url):
        return 'tiktok'
    elif detect_instagram_url(url):
        return 'instagram'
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
            await update.message.reply_text("❌ المنصة غير مدعومة. الرجاء إرسال رابط من يوتيوب، تويتر، فيسبوك، تيك توك أو انستغرام.\n\n📸 لانستغرام: يدعم جميع أنواع المنشورات (صور، فيديوهات، ريلز، IGTV، ستوريز)")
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

        platform_name = platform.upper()
        if platform == 'tiktok':
            platform_name = "TikTok 🎵"
        elif platform == 'instagram':
            platform_name = "Instagram 📸"
        
        await update.message.reply_text(
            f"📹 تم اكتشاف رابط من {platform_name}\n"
            f"ما نوع التنزيل الذي تريده؟",
            reply_markup=reply_markup
        )

    except Exception as e:
        logger.error(f"Error: {e}")
        await update.message.reply_text("❌ حدث خطأ أثناء معالجة طلبك. الرجاء المحاولة لاحقًا.")

# معالج الأزرار التفاعلية
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    
    # Try to answer the callback query, but don't fail if it's expired
    try:
        await query.answer()
    except Exception as e:
        logger.warning(f"Failed to answer callback query: {e}")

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
            elif platform == 'tiktok':
                result = download_tiktok(url, audio_only)
                if isinstance(result, tuple):
                    file_path, title, uploader = result
                else:
                    file_path = result
            elif platform == 'instagram':
                result = download_instagram(url, audio_only)
                if isinstance(result, tuple):
                    file_path, title, uploader = result
                else:
                    file_path = result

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

            # الحصول على معلومات الملف
            file_name = os.path.basename(file_path)
            file_extension = os.path.splitext(file_name)[1].lower()

            # إرسال الملف وتسجيل معلوماته
            sent_message = None
            if audio_only:
                with open(file_path, 'rb') as audio_file:
                    sent_message = await query.message.reply_audio(audio_file)
                file_type = "audio"
            else:
                with open(file_path, 'rb') as video_file:
                    sent_message = await query.message.reply_video(video_file)
                file_type = "video"

            # إنشاء رابط الملف المرسل
            file_link = None
            if sent_message:
                # استخدام تنسيق رابط عام يعمل للجميع
                chat_id = sent_message.chat.id
                message_id = sent_message.message_id

                if audio_only and sent_message.audio:
                    # إنشاء رابط مباشر للملف الصوتي
                    file_link = f"https://t.me/{context.bot.username}?start=file_{chat_id}_{message_id}"
                elif not audio_only and sent_message.video:
                    # إنشاء رابط مباشر للفيديو
                    file_link = f"https://t.me/{context.bot.username}?start=file_{chat_id}_{message_id}"

            # تسجيل الملف المرسل في قاعدة البيانات
            log_sent_file(
                user.id, 
                user.username, 
                platform, 
                original_url, 
                file_name, 
                file_size, 
                file_type, 
                download_type,
                file_link
            )

            # تحديث الرسالة لإظهار نجاح التنزيل
            try:
                await query.edit_message_text(f"✅ تم تنزيل {type_text} بنجاح من {platform}!")
            except Exception as edit_error:
                logger.warning(f"Failed to edit message: {edit_error}")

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
            elif platform == 'facebook':
                if "login" in str(download_error).lower():
                    error_message += " يتطلب هذا الفيديو تسجيل دخول إلى فيسبوك."
                elif "Cannot parse data" in str(download_error):
                    error_message += " فيسبوك غيّر تنسيق البيانات. جاري محاولة طرق بديلة..."
                elif "Video unavailable" in str(download_error):
                    error_message += " الفيديو غير متاح أو تم حذفه من فيسبوك."
                elif "private" in str(download_error).lower():
                    error_message += " هذا فيديو خاص ولا يمكن الوصول إليه."
                else:
                    error_message += " مشكلة في الوصول لفيديو فيسبوك. قد يكون محمي أو يتطلب تسجيل دخول."
            elif platform == 'tiktok':
                if "Unable to extract" in str(download_error):
                    error_message += " فيديو تيك توك غير متاح أو قد يكون محذوف."
                elif "Private video" in str(download_error):
                    error_message += " هذا فيديو خاص على تيك توك."
                elif "Sign in to confirm" in str(download_error):
                    error_message += " يتطلب تسجيل دخول لتيك توك."
                elif "rate limit" in str(download_error).lower():
                    error_message += " تم تجاوز حد الطلبات من تيك توك. حاول لاحقاً."
                else:
                    error_message += " مشكلة في تنزيل فيديو تيك توك. قد يكون محمي أو محذوف."
            elif platform == 'instagram':
                if "login" in str(download_error).lower() or "authentication" in str(download_error).lower():
                    error_message += " يتطلب هذا المنشور تسجيل دخول إلى انستغرام."
                elif "Private" in str(download_error) or "private" in str(download_error).lower():
                    error_message += " هذا حساب خاص أو منشور محمي."
                elif "not found" in str(download_error).lower() or "404" in str(download_error):
                    error_message += " المنشور غير موجود أو تم حذفه."
                elif "rate limit" in str(download_error).lower() or "429" in str(download_error):
                    error_message += " تم تجاوز حد الطلبات من انستغرام. جاري المحاولة بطريقة أخرى..."
                elif "Checkpoint" in str(download_error) or "challenge" in str(download_error).lower():
                    error_message += " انستغرام يطلب التحقق من الهوية."
                elif "Unauthorized" in str(download_error) or "401" in str(download_error):
                    error_message += " مشكلة في التصريح. جاري المحاولة بطريقة بديلة..."
                elif "All Instagram download methods failed" in str(download_error):
                    error_message += " فشلت جميع طرق التنزيل المتاحة. قد يكون المنشور محمي أو انستغرام يحجب الوصول مؤقتاً."
                elif "Could not extract shortcode" in str(download_error):
                    error_message += " رابط انستغرام غير صالح. تأكد من الرابط (يدعم: منشورات، ريلز، IGTV، ستوريز)."
                elif "temporarily unavailable" in str(download_error).lower():
                    error_message += " المحتوى غير متاح مؤقتاً. حاول مرة أخرى لاحقاً."
                else:
                    error_message += " مشكلة في تنزيل محتوى انستغرام. البوت يدعم جميع أشكال المحتوى (صور، فيديوهات، ريلز، IGTV)."
            else:
                error_message += " الرجاء المحاولة لاحقاً أو التحقق من الرابط."

            try:
                await query.edit_message_text(error_message)
            except Exception as edit_error:
                logger.warning(f"Failed to edit error message: {edit_error}")

            # حذف الملف في حالة الخطأ
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
            return

    except Exception as e:
        logger.error(f"Error: {e}")
        try:
            await query.edit_message_text("❌ حدث خطأ أثناء معالجة طلبك. الرجاء المحاولة لاحقًا.")
        except Exception as edit_error:
            logger.warning(f"Failed to edit final error message: {edit_error}")

# قاموس لتتبع أوامر البدء لكل مستخدم
user_start_commands = {}

# أمر البدء
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    current_time = datetime.now().timestamp()

    # التحقق من معاملات البدء (للوصول للملفات)
    if context.args:
        arg = context.args[0]
        if arg.startswith('file_'):
            await handle_file_access(update, context, arg)
            return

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
        "- يوتيوب 🎥\n- تويتر 🐦\n- فيسبوك 📘\n- تيك توك 🎵\n- انستغرام 📸 (جميع الأنواع)\n\n"
        "📸 **انستغرام يدعم:**\n"
        "• المنشورات العادية\n• الريلز (Reels)\n• فيديوهات IGTV\n• الصور والألبومات\n• الستوريز\n\n"
        "* 📥 لتنزيل الصوت 🎵 او الفيديو 🎥\n\n"
        "📂 **لعرض أرشيفك:** اكتب /archive\n\n"
        "📸 **لتنزيل من انستغرام:** اكتب /instagram [رابط]\n\n"
        "المطور: @queex221"
    )

# أمر أرشيف المستخدم
async def my_archive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user

    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    # جلب آخر 10 ملفات مرسلة للمستخدم (تقليل العدد لتجنب تجاوز حد الطول)
    c.execute("""SELECT platform, file_name, file_size, file_type, download_type, sent_date, original_url, file_link 
                 FROM sent_files 
                 WHERE user_id=? 
                 ORDER BY sent_date DESC 
                 LIMIT 10""", (user.id,))
    sent_files = c.fetchall()

    conn.close()

    if not sent_files:
        await update.message.reply_text("📂 أرشيفك فارغ. لم تقم بتنزيل أي ملفات بعد.")
        return

    # تقسيم الملفات إلى مجموعات صغيرة لتجنب تجاوز حد الطول
    files_per_message = 5
    file_groups = [sent_files[i:i + files_per_message] for i in range(0, len(sent_files), files_per_message)]

    # إنشاء أيقونة الأرشيف للرسالة الأولى فقط
    try:
        create_archive_icon()
        icon_path = 'archive_icon.png'
        
        for group_index, file_group in enumerate(file_groups):
            if group_index == 0:
                archive_message = f"📂 أرشيف ملفاتك المرسلة (آخر {len(sent_files)} ملف):\n\n"
            else:
                archive_message = f"📂 تتمة الأرشيف:\n\n"

            for i, (platform, file_name, file_size, file_type, download_type, sent_date, original_url, file_link) in enumerate(file_group, group_index * files_per_message + 1):
                # تنظيف اسم الملف من الأحرف الخاصة
                if file_name:
                    clean_name = file_name.replace('*', '').replace('_', '').replace('[', '').replace(']', '').replace('`', '').replace('|', '')
                    display_name = clean_name[:25] + "..." if len(clean_name) > 25 else clean_name
                else:
                    display_name = "ملف غير محدد"
                    
                type_icon = "🎵" if file_type == 'audio' else "🎥"
                formatted_size = format_file_size(file_size)
                formatted_date = sent_date.split(' ')[0]  # عرض التاريخ فقط بدون الوقت

                archive_message += f"{i}. {type_icon} {display_name}\n"
                archive_message += f"   🌐 {platform.upper()} | 📁 {formatted_size} | 📅 {formatted_date}\n"
                
                # عرض رابط الملف الفعلي إذا كان متوفراً
                if file_link and file_link.startswith('https://'):
                    # استخراج chat_id و message_id من رابط الملف
                    try:
                        link_parts = file_link.split('_')
                        if len(link_parts) >= 3:
                            chat_id = link_parts[-2]
                            message_id = link_parts[-1]
                            # إنشاء رابط مباشر للرسالة
                            direct_link = f"https://t.me/c/{abs(int(chat_id))}/{message_id}" if int(chat_id) < 0 else f"https://t.me/{context.bot.username}?start=file_{chat_id}_{message_id}"
                            archive_message += f"   🔗 [رابط الملف]({file_link})\n"
                        else:
                            archive_message += f"   🔗 [رابط الملف]({file_link})\n"
                    except:
                        archive_message += f"   🔗 [رابط الملف]({file_link})\n"
                else:
                    archive_message += f"   🔗 رابط غير متوفر\n"
                archive_message += "\n"

            # إرسال المجموعة الحالية من الملفات
            if group_index == 0 and os.path.exists(icon_path):
                # إرسال الرسالة الأولى مع الأيقونة وتفعيل Markdown للروابط
                with open(icon_path, 'rb') as icon_file:
                    await update.message.reply_photo(
                        photo=icon_file,
                        caption=archive_message,
                        parse_mode='Markdown'
                    )
            else:
                # إرسال باقي الرسائل كنص مع تفعيل Markdown للروابط
                await update.message.reply_text(archive_message, parse_mode='Markdown')

    except Exception as e:
        logger.error(f"Error in archive: {e}")
        # في حالة الخطأ، إرسال نسخة مبسطة بدون Markdown
        simple_message = f"📂 أرشيف ملفاتك المرسلة (آخر {len(sent_files)} ملف):\n\n"

        for i, (platform, file_name, file_size, file_type, download_type, sent_date, original_url, file_link) in enumerate(sent_files[:5], 1):  # عرض أول 5 فقط في حالة الخطأ
            if file_name:
                clean_name = file_name.replace('*', '').replace('_', '').replace('[', '').replace(']', '').replace('`', '').replace('|', '')
                display_name = clean_name[:25] + "..." if len(clean_name) > 25 else clean_name
            else:
                display_name = "ملف غير محدد"
                
            type_icon = "🎵" if file_type == 'audio' else "🎥"
            formatted_size = format_file_size(file_size)
            formatted_date = sent_date.split(' ')[0]

            simple_message += f"{i}. {type_icon} {display_name}\n"
            simple_message += f"   🌐 {platform.upper()} | 📁 {formatted_size} | 📅 {formatted_date}\n"
            
            if file_link and file_link.startswith('https://'):
                simple_message += f"   🔗 رابط الملف متوفر\n"
            else:
                simple_message += f"   🔗 رابط غير متوفر\n"
            simple_message += "\n"

        await update.message.reply_text(simple_message)

# معالج الوصول للملفات من خلال الروابط
async def handle_file_access(update: Update, context: ContextTypes.DEFAULT_TYPE, file_arg: str):
    try:
        # تحليل معاملات الملف: file_chat_id_message_id
        parts = file_arg.split('_')
        if len(parts) != 3:
            await update.message.reply_text("❌ رابط الملف غير صالح.")
            return

        _, chat_id, message_id = parts
        chat_id = int(chat_id)
        message_id = int(message_id)

        # البحث عن معلومات الملف في قاعدة البيانات
        conn = sqlite3.connect('downloads.db')
        c = conn.cursor()

        # البحث باستخدام رابط الملف
        c.execute("""SELECT file_name, file_type, platform, original_url 
                     FROM sent_files 
                     WHERE file_link LIKE ? 
                     ORDER BY sent_date DESC 
                     LIMIT 1""", (f"%{chat_id}_{message_id}%",))

        file_info = c.fetchone()
        conn.close()

        if not file_info:
            await update.message.reply_text("❌ لم يتم العثور على معلومات الملف.")
            return

        file_name, file_type, platform, original_url = file_info

        try:
            # محاولة إعادة إرسال الملف من الرسالة الأصلية
            original_message = await context.bot.forward_message(
                chat_id=update.message.chat.id,
                from_chat_id=chat_id,
                message_id=message_id
            )

            type_icon = "🎵" if file_type == 'audio' else "🎥"
            await update.message.reply_text(
                f"{type_icon} تم العثور على الملف:\n"
                f"📁 {file_name}\n"
                f"🌐 من: {platform.upper()}\n\n"
                f"تم إعادة إرسال الملف أعلاه ⬆️"
            )

        except Exception as forward_error:
            logger.error(f"Error forwarding file: {forward_error}")

            # إذا فشل إعادة الإرسال، نقوم بإعادة تنزيل الملف
            await update.message.reply_text(
                f"⏳ جاري إعادة تنزيل الملف...\n"
                f"📁 {file_name}\n"
                f"🌐 من: {platform.upper()}"
            )

            # إعادة تنزيل الملف
            try:
                platform = detect_platform(original_url)
                if not platform:
                    await update.message.reply_text("❌ فشل في تحديد المنصة لإعادة التنزيل.")
                    return

                audio_only = (file_type == 'audio')
                file_path = None

                if platform == 'youtube':
                    file_path = download_youtube(original_url, audio_only)
                elif platform == 'twitter':
                    file_path = download_twitter(original_url, audio_only)
                elif platform == 'facebook':
                    file_path = download_facebook(original_url, audio_only)

                if file_path and os.path.exists(file_path):
                    # إرسال الملف المُعاد تنزيله
                    if audio_only:
                        with open(file_path, 'rb') as audio_file:
                            await update.message.reply_audio(audio_file)
                    else:
                        with open(file_path, 'rb') as video_file:
                            await update.message.reply_video(video_file)

                    # حذف الملف المؤقت
                    os.remove(file_path)

                    await update.message.reply_text("✅ تم إعادة تنزيل وإرسال الملف بنجاح!")
                else:
                    await update.message.reply_text("❌ فشل في إعادة تنزيل الملف. قد يكون الرابط غير متاح.")

            except Exception as redownload_error:
                logger.error(f"Error redownloading file: {redownload_error}")
                await update.message.reply_text("❌ فشل في إعادة تنزيل الملف. قد يكون الرابط الأصلي غير متاح.")

    except Exception as e:
        logger.error(f"Error in file access: {e}")
        await update.message.reply_text("❌ حدث خطأ أثناء محاولة الوصول للملف.")

# أمر Instagram
async def instagram_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    
    if not context.args:
        await update.message.reply_text(
            "📸 أمر انستغرام\n\n"
            "الاستخدام: /instagram [رابط_انستغرام]\n\n"
            "مثال:\n"
            "/instagram https://www.instagram.com/p/ABC123/\n\n"
            "أو يمكنك فقط إرسال رابط انستغرام مباشرة إلى البوت 😊"
        )
        return
    
    url = context.args[0]
    
    # التحقق من أن الرابط من انستغرام
    if not detect_instagram_url(url):
        await update.message.reply_text("❌ هذا ليس رابط انستغرام صالح.")
        return
    
    try:
        # الحصول على معلومات المنشور أولاً
        await update.message.reply_text("🔍 جاري فحص رابط انستغرام...")
        
        post_info = get_instagram_info(url)
        
        if post_info and post_info['title'] != 'Instagram Post':
            info_text = f"📸 معلومات المنشور:\n\n"
            info_text += f"📝 الوصف: {post_info['title'][:50]}...\n" if len(post_info['title']) > 50 else f"📝 الوصف: {post_info['title']}\n"
            info_text += f"👤 المؤلف: @{post_info['uploader']}\n"
            
            if post_info['likes']:
                info_text += f"❤️ الإعجابات: {post_info['likes']:,}\n"
            if post_info['date']:
                info_text += f"📅 التاريخ: {post_info['date']}\n"
            
            content_type = "فيديو" if post_info['is_video'] else "صورة"
            info_text += f"📁 النوع: {content_type}\n"
                
            await update.message.reply_text(info_text)
        else:
            await update.message.reply_text("📸 رابط انستغرام جاهز للتنزيل!")
        
        # تخزين الرابط مؤقتاً
        temp_id = store_temp_url(user.id, url, 'instagram')
        
        # إنشاء أزرار الاختيار
        keyboard = [
            [
                InlineKeyboardButton("📸 محتوى", callback_data=f"video_{temp_id}"),
                InlineKeyboardButton("🎵 صوت فقط", callback_data=f"audio_{temp_id}")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "اختر نوع التنزيل:",
            reply_markup=reply_markup
        )
        
    except Exception as e:
        logger.error(f"Instagram command error: {e}")
        await update.message.reply_text("❌ حدث خطأ أثناء معالجة رابط انستغرام.")

# أمر TikTok
async def tiktok_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    
    if not context.args:
        await update.message.reply_text(
            "🎵 أمر تيك توك\n\n"
            "الاستخدام: /tiktok [رابط_تيك_توك]\n\n"
            "مثال:\n"
            "/tiktok https://www.tiktok.com/@username/video/1234567890\n\n"
            "أو يمكنك فقط إرسال رابط تيك توك مباشرة إلى البوت 😊"
        )
        return
    
    url = context.args[0]
    
    # التحقق من أن الرابط من تيك توك
    if not detect_tiktok_url(url):
        await update.message.reply_text("❌ هذا ليس رابط تيك توك صالح.")
        return
    
    try:
        # الحصول على معلومات الفيديو أولاً
        await update.message.reply_text("🔍 جاري فحص رابط تيك توك...")
        
        video_info = get_tiktok_info(url)
        
        if video_info and video_info['title'] != 'TikTok Video':
            info_text = f"🎵 معلومات الفيديو:\n\n"
            info_text += f"📝 العنوان: {video_info['title'][:50]}...\n" if len(video_info['title']) > 50 else f"📝 العنوان: {video_info['title']}\n"
            info_text += f"👤 المؤلف: @{video_info['uploader']}\n"
            
            if video_info['duration']:
                info_text += f"⏱️ المدة: {video_info['duration']} ثانية\n"
            if video_info['view_count']:
                info_text += f"👀 المشاهدات: {video_info['view_count']:,}\n"
            if video_info['like_count']:
                info_text += f"❤️ الإعجابات: {video_info['like_count']:,}\n"
                
            await update.message.reply_text(info_text)
        else:
            await update.message.reply_text("🎵 رابط تيك توك جاهز للتنزيل!")
        
        # تخزين الرابط مؤقتاً
        temp_id = store_temp_url(user.id, url, 'tiktok')
        
        # إنشاء أزرار الاختيار
        keyboard = [
            [
                InlineKeyboardButton("🎥 فيديو", callback_data=f"video_{temp_id}"),
                InlineKeyboardButton("🎵 صوت فقط", callback_data=f"audio_{temp_id}")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "اختر نوع التنزيل:",
            reply_markup=reply_markup
        )
        
    except Exception as e:
        logger.error(f"TikTok command error: {e}")
        await update.message.reply_text("❌ حدث خطأ أثناء معالجة رابط تيك توك.")

# أمر الإحصائيات (للمشرف فقط)
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user

    # تحقق إذا كان المستخدم مشرفًا (يمكنك تعديل الشرط حسب الحاجة)
    YOUR_ADMIN_USER_ID = 7378995491 # استبدل بقيمة ID حسابك
    if user.id != YOUR_ADMIN_USER_ID:
        await update.message.reply_text("❌ هذا الأمر متاح للمشرفين فقط.")
        return

    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    # إحصائيات الملفات المرسلة
    c.execute("SELECT COUNT(*) FROM sent_files")
    total_sent_files = c.fetchone()[0]

    c.execute("SELECT COUNT(DISTINCT user_id) FROM sent_files")
    total_users_sent = c.fetchone()[0]

    # إحصائيات حسب المنصة من الملفات المرسلة
    platforms = ['youtube', 'twitter', 'facebook', 'tiktok', 'instagram']
    platform_stats = {}

    for platform in platforms:
        c.execute("SELECT COUNT(*) FROM sent_files WHERE platform=?", (platform,))
        platform_stats[platform] = c.fetchone()[0]

    # إحصائيات حسب نوع الملف
    c.execute("SELECT file_type, COUNT(*) FROM sent_files GROUP BY file_type")
    file_type_stats = dict(c.fetchall())

    # إجمالي حجم الملفات المرسلة
    c.execute("SELECT SUM(file_size) FROM sent_files")
    total_size = c.fetchone()[0] or 0

    conn.close()

    # إنشاء رسالة الإحصائيات
    stats_message = f"📊 إحصائيات البوت:\n\n"
    stats_message += f"📁 إجمالي الملفات المرسلة: {total_sent_files}\n"
    stats_message += f"👥 عدد المستخدمين النشطين: {total_users_sent}\n"
    stats_message += f"💾 إجمالي حجم الملفات: {format_file_size(total_size)}\n\n"
    stats_message += "📈 الملفات حسب المنصة:\n"
    for platform, count in platform_stats.items():
        stats_message += f"- {platform.capitalize()}: {count}\n"

    stats_message += "\n🎬 الملفات حسب النوع:\n"
    for file_type, count in file_type_stats.items():
        type_icon = "🎵" if file_type == 'audio' else "🎥"
        stats_message += f"- {type_icon} {file_type.capitalize()}: {count}\n"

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
    application.add_handler(CommandHandler("tiktok", tiktok_command))
    application.add_handler(CommandHandler("instagram", instagram_command))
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