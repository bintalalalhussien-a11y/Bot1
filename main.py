import os
import logging
import re
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from yt_dlp import YoutubeDL
import requests
from instaloader import Instaloader, Post
import sqlite3
from urllib.parse import urlparse, parse_qs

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
                 (user_id INTEGER, username TEXT, platform TEXT, url TEXT, download_date TEXT)''')
    conn.commit()
    conn.close()

init_db()

def log_download(user_id, username, platform, url):
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()
    c.execute("INSERT INTO downloads VALUES (?, ?, ?, ?, ?)",
              (user_id, username, platform, url, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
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
    ydl_opts = {
        'format': 'bestvideo+bestaudio/best' if not audio_only else 'bestaudio/best',
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'quiet': True,
        'no_warnings': True,
    }
    if audio_only:
        ydl_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }]

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        if audio_only:
            filename = os.path.splitext(filename)[0] + '.mp3'
        return filename

# تنزيل من إنستغرام
def download_instagram(url, audio_only=False):
    L = Instaloader()
    L.save_metadata = False
    L.download_pictures = False
    L.download_videos = not audio_only
    L.download_geotags = False
    L.download_comments = False
    L.save_metadata = False

    post = Post.from_shortcode(L.context, url.split("/")[-2])
    L.download_post(post, target='downloads')

    if audio_only:
        # تحويل إلى mp3 (يتطلب ffmpeg)
        video_path = f"downloads/{post.owner_username}/{post.shortcode}.mp4"
        audio_path = f"downloads/{post.owner_username}/{post.shortcode}.mp3"
        os.system(f"ffmpeg -i {video_path} -vn -acodec libmp3lame -ab 192k {audio_path}")
        return audio_path
    else:
        return f"downloads/{post.owner_username}/{post.shortcode}.mp4"

# تنزيل من تيك توك
def download_tiktok(url, audio_only=False):
    ydl_opts = {
        'format': 'best' if not audio_only else 'bestaudio',
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'quiet': True,
    }
    if audio_only:
        ydl_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }]

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        if audio_only:
            filename = os.path.splitext(filename)[0] + '.mp3'
        return filename

# تنزيل من تويتر
def download_twitter(url, audio_only=False):
    ydl_opts = {
        'format': 'best' if not audio_only else 'bestaudio',
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'quiet': True,
    }
    if audio_only:
        ydl_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }]

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        if audio_only:
            filename = os.path.splitext(filename)[0] + '.mp3'
        return filename

# تنزيل من فيسبوك
def download_facebook(url, audio_only=False):
    ydl_opts = {
        'format': 'best' if not audio_only else 'bestaudio',
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'quiet': True,
    }
    if audio_only:
        ydl_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }]

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        if audio_only:
            filename = os.path.splitext(filename)[0] + '.mp3'
        return filename

# تحديد المنصة من الرابط
def detect_platform(url):
    domain = urlparse(url).netloc.lower()

    if 'youtube.com' in domain or 'youtu.be' in domain:
        return 'youtube'
    elif 'instagram.com' in domain:
        return 'instagram'
    elif 'tiktok.com' in domain or 'vm.tiktok.com' in domain:
        return 'tiktok'
    elif 'twitter.com' in domain or 'x.com' in domain:
        return 'twitter'
    elif 'facebook.com' in domain or 'fb.com' in domain or 'fb.watch' in domain:
        return 'facebook'
    else:
        return None

# معالجة الرسائل الواردة
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    message = update.message.text

    # تحقق من وجود رابط في الرسالة
    urls = re.findall(r'(https?://\S+)', message)
    if not urls:
        await update.message.reply_text("⚠️ الرجاء إرسال رابط فيديو صالح من إحدى المنصات المدعومة.")
        return

    url = urls[0]
    original_url = url

    try:
        # حل الروابط القصيرة
        url = resolve_short_url(url)

        # تحديد المنصة
        platform = detect_platform(url)

        if not platform:
            await update.message.reply_text("❌ المنصة غير مدعومة. الرجاء إرسال رابط من يوتيوب، إنستغرام، تيك توك، تويتر أو فيسبوك.")
            return

        # تحقق إذا كان المستخدم يريد الصوت فقط
        audio_only = 'صوت' in message.lower() or 'audio' in message.lower()

        # إعلام المستخدم بالبدء في التنزيل
        await update.message.reply_text(f"⏳ جاري تنزيل الفيديو من {platform}...")

        # تنزيل الفيديو حسب المنصة
        if platform == 'youtube':
            file_path = download_youtube(url, audio_only)
        elif platform == 'instagram':
            file_path = download_instagram(url, audio_only)
        elif platform == 'tiktok':
            file_path = download_tiktok(url, audio_only)
        elif platform == 'twitter':
            file_path = download_twitter(url, audio_only)
        elif platform == 'facebook':
            file_path = download_facebook(url, audio_only)

        # إرسال الفيديو/الصوت للمستخدم
        if audio_only:
            with open(file_path, 'rb') as audio_file:
                await update.message.reply_audio(audio_file)
        else:
            with open(file_path, 'rb') as video_file:
                await update.message.reply_video(video_file)

        # تسجيل التنزيل في قاعدة البيانات
        log_download(user.id, user.username, platform, original_url)

        # حذف الملف بعد الإرسال
        os.remove(file_path)

    except Exception as e:
        logger.error(f"Error: {e}")
        await update.message.reply_text("❌ حدث خطأ أثناء معالجة طلبك. الرجاء المحاولة لاحقًا.")

# أمر البدء
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "مرحبًا! 👋 أنا بوت تنزيل الفيديوهات.\n\n"
        "ما عليك سوى إرسال رابط فيديو من:\n"
        "- يوتيوب\n- إنستغرام\n- تيك توك\n- تويتر\n- فيسبوك\n\n"
        "لتنزيل الصوت فقط، أضف كلمة 'صوت' أو 'audio' إلى رسالتك.\n\n"
        "المطور: @YourUsername"
    )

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
    platforms = ['youtube', 'instagram', 'tiktok', 'twitter', 'facebook']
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
    application.add_handler(CommandHandler("stats", stats))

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