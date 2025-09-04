import os
import logging
import re
import sys
import time
import threading
import schedule
from datetime import datetime
from dotenv import load_dotenv

# تحميل متغيرات البيئة من ملف .env
load_dotenv()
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

    # جدول نقاط المستخدمين
    c.execute('''CREATE TABLE IF NOT EXISTS user_points
                 (user_id INTEGER PRIMARY KEY,
                  username TEXT,
                  points INTEGER DEFAULT 10,
                  total_earned INTEGER DEFAULT 10,
                  total_spent INTEGER DEFAULT 0,
                  referral_code TEXT UNIQUE,
                  referred_by INTEGER,
                  join_date TEXT)''')

    # جدول الإحالات
    c.execute('''CREATE TABLE IF NOT EXISTS referrals
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  referrer_id INTEGER,
                  referred_id INTEGER,
                  points_awarded INTEGER DEFAULT 3,
                  created_at TEXT,
                  FOREIGN KEY (referrer_id) REFERENCES user_points (user_id),
                  FOREIGN KEY (referred_id) REFERENCES user_points (user_id))''')

    # جدول القنوات المطلوبة للاشتراك
    c.execute('''CREATE TABLE IF NOT EXISTS required_channels
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  channel_id TEXT UNIQUE,
                  channel_name TEXT,
                  channel_username TEXT,
                  points_reward INTEGER DEFAULT 5,
                  is_active INTEGER DEFAULT 1)''')

    # جدول اشتراكات المستخدمين في القنوات
    c.execute('''CREATE TABLE IF NOT EXISTS user_subscriptions
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  channel_id TEXT,
                  points_earned INTEGER DEFAULT 5,
                  subscribed_at TEXT,
                  FOREIGN KEY (user_id) REFERENCES user_points (user_id),
                  FOREIGN KEY (channel_id) REFERENCES required_channels (channel_id))''')

    # جدول سجل النقاط
    c.execute('''CREATE TABLE IF NOT EXISTS points_history
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  points_change INTEGER,
                  reason TEXT,
                  created_at TEXT,
                  FOREIGN KEY (user_id) REFERENCES user_points (user_id))''')

    # إضافة القنوات الافتراضية إذا لم تكن موجودة
    c.execute("SELECT COUNT(*) FROM required_channels")
    channel_count = c.fetchone()[0]

    if channel_count == 0:
        # إضافة القنوات الافتراضية
        default_channels = [
            ("@bb_llbot", "قناة البوت الرسمية", "bb_llbot", 5, 1),
            ("+dYOtTDLiUL40MjA0", "قناة خاصة 1", "+dYOtTDLiUL40MjA0", 5, 1),
            ("+9jPcyhPY9hQ5YjY0", "قناة خاصة 2", "+9jPcyhPY9hQ5YjY0", 5, 1),
            ("+s90_Jkl_1R81OThk", "قناة خاصة 3", "+s90_Jkl_1R81OThk", 5, 1),
            ("@AMZN_global", "قناة Amazon Global", "AMZN_global", 5, 1),
            ("@Dongfeng_motors", "قناة Dongfeng Motors", "Dongfeng_motors", 5, 1)
        ]
        
        for channel_data in default_channels:
            c.execute("""INSERT OR IGNORE INTO required_channels 
                         (channel_id, channel_name, channel_username, points_reward, is_active) 
                         VALUES (?, ?, ?, ?, ?)""", channel_data)
    
    # التأكد من وجود جميع القنوات المطلوبة حتى لو كان العدد أكبر من 0
    required_channels_list = [
        ("@bb_llbot", "قناة البوت الرسمية", "bb_llbot", 5, 1),
        ("+dYOtTDLiUL40MjA0", "قناة خاصة 1", "+dYOtTDLiUL40MjA0", 5, 1),
        ("+9jPcyhPY9hQ5YjY0", "قناة خاصة 2", "+9jPcyhPY9hQ5YjY0", 5, 1),
        ("+s90_Jkl_1R81OThk", "قناة خاصة 3", "+s90_Jkl_1R81OThk", 5, 1),
        ("@AMZN_global", "قناة Amazon Global", "AMZN_global", 5, 1),
        ("@Dongfeng_motors", "قناة Dongfeng Motors", "Dongfeng_motors", 5, 1)
    ]
    
    for channel_data in required_channels_list:
        c.execute("""INSERT OR IGNORE INTO required_channels 
                     (channel_id, channel_name, channel_username, points_reward, is_active) 
                     VALUES (?, ?, ?, ?, ?)""", channel_data)

    conn.commit()
    conn.close()

init_db()

# وظائف إدارة النقاط
def generate_referral_code(user_id):
    """توليد كود إحالة فريد للمستخدم"""
    import hashlib
    import time
    raw_code = f"{user_id}_{int(time.time())}"
    return hashlib.md5(raw_code.encode()).hexdigest()[:8].upper()

def get_or_create_user_points(user_id, username):
    """الحصول على نقاط المستخدم أو إنشاء حساب جديد"""
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    c.execute("SELECT * FROM user_points WHERE user_id = ?", (user_id,))
    user = c.fetchone()

    if not user:
        # إنشاء حساب جديد برصيد افتتاحي 10 نقاط
        referral_code = generate_referral_code(user_id)
        c.execute("""INSERT INTO user_points 
                     (user_id, username, points, total_earned, total_spent, referral_code, join_date) 
                     VALUES (?, ?, 10, 10, 0, ?, ?)""", 
                  (user_id, username, referral_code, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        # تسجيل النقاط الافتتاحية
        c.execute("""INSERT INTO points_history 
                     (user_id, points_change, reason, created_at) 
                     VALUES (?, 10, 'رصيد افتتاحي', ?)""", 
                  (user_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        conn.commit()
        user = (user_id, username, 10, 10, 0, referral_code, None, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    conn.close()
    return user

def get_user_points(user_id):
    """الحصول على نقاط المستخدم الحالية"""
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    c.execute("SELECT points FROM user_points WHERE user_id = ?", (user_id,))
    result = c.fetchone()

    conn.close()
    return result[0] if result else 0

def deduct_points(user_id, points_to_deduct, reason):
    """خصم نقاط من المستخدم"""
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    # التحقق من الرصيد الحالي
    c.execute("SELECT points FROM user_points WHERE user_id = ?", (user_id,))
    current_points = c.fetchone()

    if not current_points or current_points[0] < points_to_deduct:
        conn.close()
        return False

    # خصم النقاط
    new_points = current_points[0] - points_to_deduct
    c.execute("UPDATE user_points SET points = ?, total_spent = total_spent + ? WHERE user_id = ?", 
              (new_points, points_to_deduct, user_id))

    # تسجيل العملية
    c.execute("""INSERT INTO points_history 
                 (user_id, points_change, reason, created_at) 
                 VALUES (?, ?, ?, ?)""", 
              (user_id, -points_to_deduct, reason, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    conn.commit()
    conn.close()
    return True

def add_points(user_id, points_to_add, reason):
    """إضافة نقاط للمستخدم"""
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    c.execute("UPDATE user_points SET points = points + ?, total_earned = total_earned + ? WHERE user_id = ?", 
              (points_to_add, points_to_add, user_id))

    # تسجيل العملية
    c.execute("""INSERT INTO points_history 
                 (user_id, points_change, reason, created_at) 
                 VALUES (?, ?, ?, ?)""", 
              (user_id, points_to_add, reason, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    conn.commit()
    conn.close()

def process_referral(referral_code, new_user_id):
    """معالجة الإحالة وإضافة النقاط"""
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    # البحث عن المستخدم المحيل
    c.execute("SELECT user_id FROM user_points WHERE referral_code = ?", (referral_code,))
    referrer = c.fetchone()

    if not referrer:
        conn.close()
        return False

    referrer_id = referrer[0]

    # التحقق من عدم وجود إحالة سابقة
    c.execute("SELECT id FROM referrals WHERE referred_id = ?", (new_user_id,))
    existing = c.fetchone()

    if existing or referrer_id == new_user_id:
        conn.close()
        return False

    # إضافة الإحالة
    c.execute("""INSERT INTO referrals (referrer_id, referred_id, points_awarded, created_at) 
                 VALUES (?, ?, 3, ?)""", 
              (referrer_id, new_user_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    # تحديث المستخدم الجديد بمعرف المحيل
    c.execute("UPDATE user_points SET referred_by = ? WHERE user_id = ?", (referrer_id, new_user_id))

    conn.commit()
    conn.close()

    # إضافة النقاط للمحيل
    add_points(referrer_id, 3, f"إحالة مستخدم جديد ({new_user_id})")

    return True

def get_user_referral_info(user_id):
    """الحصول على معلومات الإحالة الخاصة بالمستخدم"""
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    # الحصول على كود الإحالة
    c.execute("SELECT referral_code FROM user_points WHERE user_id = ?", (user_id,))
    referral_code = c.fetchone()

    # عدد الإحالات الناجحة
    c.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id = ?", (user_id,))
    referral_count = c.fetchone()[0]

    # النقاط المكتسبة من الإحالات
    c.execute("SELECT SUM(points_awarded) FROM referrals WHERE referrer_id = ?", (user_id,))
    referral_points = c.fetchone()[0] or 0

    conn.close()

    return {
        'referral_code': referral_code[0] if referral_code else None,
        'referral_count': referral_count,
        'referral_points': referral_points
    }

def get_available_channels():
    """الحصول على القنوات المتاحة للاشتراك"""
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    c.execute("""SELECT channel_id, channel_name, channel_username, points_reward 
                 FROM required_channels 
                 WHERE is_active = 1""")
    channels = c.fetchall()

    conn.close()
    return channels

def check_user_subscription(user_id, channel_id):
    """التحقق من اشتراك المستخدم في قناة معينة"""
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    c.execute("""SELECT id FROM user_subscriptions 
                 WHERE user_id = ? AND channel_id = ?""", (user_id, channel_id))
    subscription = c.fetchone()

    conn.close()
    return subscription is not None

def record_subscription(user_id, channel_id, points_earned):
    """تسجيل اشتراك المستخدم في قناة وإضافة النقاط"""
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    # تسجيل الاشتراك
    c.execute("""INSERT INTO user_subscriptions 
                 (user_id, channel_id, points_earned, subscribed_at) 
                 VALUES (?, ?, ?, ?)""", 
              (user_id, channel_id, points_earned, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    conn.commit()
    conn.close()

    # إضافة النقاط للمستخدم
    add_points(user_id, points_earned, f"الاشتراك في قناة {channel_id}")

async def check_subscription_status(bot, user_id, channel_username):
    """التحقق من حالة اشتراك المستخدم في قناة"""
    try:
        # إزالة @ من اسم المستخدم إذا كان موجوداً
        if channel_username.startswith('@'):
            channel_username = channel_username[1:]

        member = await bot.get_chat_member(f"@{channel_username}", user_id)

        # التحقق من حالة العضوية
        if member.status in ['member', 'administrator', 'creator']:
            return True
        else:
            return False
    except Exception as e:
        logger.warning(f"Error checking subscription for user {user_id} in channel @{channel_username}: {e}")
        return False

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

    # التحقق من أزرار النقاط أولاً
    if data in ["show_points", "earn_points", "get_referral_link", "earn_from_channels"] or data.startswith("check_sub_"):
        await points_button_handler(update, context)
        return

    # تحليل البيانات: download_type_temp_id
    parts = data.split('_', 1)
    if len(parts) != 2:
        await query.edit_message_text("❌ خطأ في البيانات المرسلة.")
        return

    download_type, temp_id = parts
    audio_only = (download_type == 'audio')

    # التحقق من النقاط قبل التنزيل
    get_or_create_user_points(user.id, user.username)
    user_points = get_user_points(user.id)

    if user_points < 1:
        keyboard = [
            [
                InlineKeyboardButton("💰 كسب نقاط", callback_data="earn_points"),
                InlineKeyboardButton("🔄 عرض رصيدي", callback_data="show_points")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "❌ رصيدك من النقاط غير كافي!\n\n"
            f"💰 رصيدك الحالي: {user_points} نقطة\n"
            "🎯 تحتاج إلى نقطة واحدة على الأقل للتنزيل\n\n"
            "💡 يمكنك كسب النقاط عبر:\n"
            "🔗 دعوة الأصدقاء (3 نقاط لكل دعوة)\n"
            "📺 الاشتراك في القنوات (5 نقاط لكل اشتراك)",
            reply_markup=reply_markup
        )
        return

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

            # خصم نقطة واحدة بعد التنزيل الناجح
            if deduct_points(user.id, 1, f"تنزيل {type_text} من {platform}"):
                remaining_points = get_user_points(user.id)
                points_msg = f"\n\n💰 تم خصم نقطة واحدة | رصيدك الحالي: {remaining_points} نقطة"
            else:
                points_msg = ""

            # تحديث الرسالة لإظهار نجاح التنزيل
            try:
                await query.edit_message_text(f"✅ تم تنزيل {type_text} بنجاح من {platform}!{points_msg}")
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
    username = update.message.from_user.username
    current_time = datetime.now().timestamp()

    # التحقق من معاملات البدء (للوصول للملفات أو معالجة الإحالات)
    if context.args:
        arg = context.args[0]
        if arg.startswith('file_'):
            await handle_file_access(update, context, arg)
            return
        elif arg.startswith('ref_'):
            # معالجة رابط الإحالة
            referral_code = arg[4:]  # إزالة 'ref_'
            user_data = get_or_create_user_points(user_id, username)

            if process_referral(referral_code, user_id):
                await update.message.reply_text(
                    "🎉 تهانينا! تم تفعيل رابط الإحالة بنجاح!\n"
                    "💰 تم إضافة المكافآت لحساب من قام بدعوتك\n"
                    "🎁 وحصلت أنت على الرصيد الافتتاحي: 5 نقاط\n\n"
                    "مرحباً بك في عائلة البوت! 🚀"
                )
            else:
                await update.message.reply_text(
                    "⚠️ رابط الإحالة غير صالح أو مستخدم مسبقاً\n"
                    "🎁 ولكن حصلت على الرصيد الافتتاحي: 5 نقاط\n\n"
                    "مرحباً بك! 🚀"
                )
        else:
            # إنشاء حساب النقاط للمستخدم
            get_or_create_user_points(user_id, username)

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

    # إنشاء حساب النقاط إذا لم يكن موجوداً
    user_data = get_or_create_user_points(user_id, username)
    current_points = get_user_points(user_id)

    await update.message.reply_text(
        "🎬 **أهلاً وسهلاً بك!** 🎬\n\n"
        "🚀 **أنا بوتك المتخصص في تنزيل المحتوى من جميع المنصات الشهيرة!**\n\n"
        "✨ **المنصات المدعومة:**\n"
        "🎥 يوتيوب - أفضل جودة متاحة\n"
        "🐦 تويتر/X - فيديوهات وصوتيات\n"
        "📘 فيسبوك - جميع الفيديوهات\n"
        "🎵 تيك توك - محتوى عالي الجودة\n"
        "📸 انستغرام - جميع الأنواع\n\n"
        "🔥 **مميزات انستغرام الحصرية:**\n"
        "📱 المنشورات والصور\n"
        "🎬 الريلز والفيديوهات\n"
        "📺 IGTV ومقاطع الفيديو الطويلة\n"
        "📷 الألبومات والمجموعات\n"
        "⚡ الستوريز المؤقتة\n\n"
        "🎯 **كيف تستخدم البوت؟**\n"
        "1️⃣ أرسل أي رابط من المنصات المدعومة\n"
        "2️⃣ اختر نوع التنزيل (فيديو 🎥 أو صوت 🎵)\n"
        "3️⃣ احصل على ملفك فوراً!\n\n"
        f"💰 **رصيدك الحالي: {current_points} نقطة**\n"
        "💡 تكلفة كل تنزيل: نقطة واحدة\n\n"
        "👨‍💻 **المطور:** @Xiaomi_LLC"
    )

# أمر أرشيف المستخدم
async def my_archive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user

    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()

    # جلب آخر 5 ملفات مرسلة للمستخدم فقط
    c.execute("""SELECT platform, file_name, file_size, file_type, download_type, sent_date, original_url, file_link 
                 FROM sent_files 
                 WHERE user_id=? 
                 ORDER BY sent_date DESC 
                 LIMIT 5""", (user.id,))
    sent_files = c.fetchall()

    conn.close()

    if not sent_files:
        await update.message.reply_text("📂 أرشيفك فارغ. لم تقم بتنزيل أي ملفات بعد.")
        return

    # إنشاء رسالة الأرشيف بدون صورة
    try:
        archive_message = f"📂 أرشيف ملفاتك المرسلة (آخر {len(sent_files)} ملف):\n\n"

        for i, (platform, file_name, file_size, file_type, download_type, sent_date, original_url, file_link) in enumerate(sent_files, 1):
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
                try:
                    link_parts = file_link.split('_')
                    if len(link_parts) >= 3:
                        chat_id = link_parts[-2]
                        message_id = link_parts[-1]
                        archive_message += f"   🔗 [رابط الملف]({file_link})\n"
                    else:
                        archive_message += f"   🔗 [رابط الملف]({file_link})\n"
                except:
                    archive_message += f"   🔗 [رابط الملف]({file_link})\n"
            else:
                archive_message += f"   🔗 رابط غير متوفر\n"
            archive_message += "\n"

        # إرسال الرسالة بدون صورة مع تفعيل Markdown للروابط
        await update.message.reply_text(archive_message, parse_mode='Markdown')

    except Exception as e:
        logger.error(f"Error in archive: {e}")
        # في حالة الخطأ، إرسال نسخة مبسطة بدون Markdown
        simple_message = f"📂 أرشيف ملفاتك المرسلة (آخر {len(sent_files)} ملف):\n\n"

        for i, (platform, file_name, file_size, file_type, download_type, sent_date, original_url, file_link) in enumerate(sent_files, 1):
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

    # تحقق إذا كان المستخدم مشرفًا
    admin_id = os.getenv('ADMIN_USER_ID', '7378995491')
    if user.id != int(admin_id):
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

# أمر عرض النقاط
async def points_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    user_data = get_or_create_user_points(user.id, user.username)
    referral_info = get_user_referral_info(user.id)

    # الحصول على آخر المعاملات
    conn = sqlite3.connect('downloads.db')
    c = conn.cursor()
    c.execute("""SELECT points_change, reason, created_at 
                 FROM points_history 
                 WHERE user_id = ? 
                 ORDER BY created_at DESC 
                 LIMIT 5""", (user.id,))
    recent_transactions = c.fetchall()
    conn.close()

    points_msg = f"💰 رصيد نقاطك:\n\n"
    points_msg += f"🔹 الرصيد الحالي: {user_data[2]} نقطة\n"
    points_msg += f"🔹 إجمالي المكتسب: {user_data[3]} نقطة\n"
    points_msg += f"🔹 إجمالي المستخدم: {user_data[4]} نقطة\n\n"

    points_msg += f"🔗 معلومات الإحالة:\n"
    points_msg += f"📋 كودك: {referral_info['referral_code']}\n"
    points_msg += f"👥 عدد دعواتك: {referral_info['referral_count']}\n"
    points_msg += f"💎 نقاط من الإحالات: {referral_info['referral_points']}\n\n"

    if recent_transactions:
        points_msg += "📊 آخر المعاملات:\n"
        for change, reason, date in recent_transactions:
            symbol = "+" if change > 0 else ""
            points_msg += f"• {symbol}{change} - {reason} ({date.split()[0]})\n"

    keyboard = [
        [
            InlineKeyboardButton("🔗 رابط الإحالة", callback_data="get_referral_link"),
            InlineKeyboardButton("📺 كسب من القنوات", callback_data="earn_from_channels")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    try:
        await update.message.reply_text(points_msg, reply_markup=reply_markup)
    except Exception as e:
        # في حالة فشل الإرسال، جرب بدون تنسيق
        logger.error(f"Error sending points message: {e}")
        simple_msg = f"💰 رصيد نقاطك:\n\n"
        simple_msg += f"🔹 الرصيد الحالي: {user_data[2]} نقطة\n"
        simple_msg += f"🔹 إجمالي المكتسب: {user_data[3]} نقطة\n"
        simple_msg += f"🔹 إجمالي المستخدم: {user_data[4]} نقطة\n\n"
        simple_msg += f"📋 كود الإحالة: {referral_info['referral_code']}\n"
        simple_msg += f"👥 عدد الدعوات: {referral_info['referral_count']}\n"
        await update.message.reply_text(simple_msg, reply_markup=reply_markup)

# معالج الأزرار الإضافية للنقاط
async def points_button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user = query.from_user

    try:
        await query.answer()
    except:
        pass

    if query.data == "show_points":
        user_data = get_or_create_user_points(user.id, user.username)
        referral_info = get_user_referral_info(user.id)

        points_msg = f"💰 رصيد نقاطك:\n\n"
        points_msg += f"🔹 الرصيد الحالي: {user_data[2]} نقطة\n"
        points_msg += f"🔹 إجمالي المكتسب: {user_data[3]} نقطة\n"
        points_msg += f"🔹 إجمالي المستخدم: {user_data[4]} نقطة\n\n"

        keyboard = [
            [
                InlineKeyboardButton("🔗 رابط الإحالة", callback_data="get_referral_link"),
                InlineKeyboardButton("📺 كسب من القنوات", callback_data="earn_from_channels")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        try:
            await query.edit_message_text(points_msg, reply_markup=reply_markup)
        except Exception as e:
            logger.error(f"Error editing points message: {e}")
            await query.edit_message_text(
                f"💰 رصيد نقاطك:\n\n"
                f"الرصيد الحالي: {user_data[2]} نقطة\n"
                f"إجمالي المكتسب: {user_data[3]} نقطة\n"
                f"إجمالي المستخدم: {user_data[4]} نقطة",
                reply_markup=reply_markup
            )

    elif query.data == "earn_points":
        keyboard = [
            [
                InlineKeyboardButton("🔗 رابط الإحالة", callback_data="get_referral_link"),
                InlineKeyboardButton("📺 كسب من القنوات", callback_data="earn_from_channels")
            ],
            [
                InlineKeyboardButton("💰 عرض رصيدي", callback_data="show_points")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "💡 طرق كسب النقاط:\n\n"
            "🔗 دعوة الأصدقاء (3 نقاط لكل دعوة):\n"
            "شارك رابط الإحالة الخاص بك مع الأصدقاء\n\n"
            "📺 الاشتراك في القنوات (5 نقاط لكل قناة):\n"
            "اشترك في قنوات البوت واحصل على النقاط\n\n"
            "اختر الطريقة المناسبة لك:",
            reply_markup=reply_markup
        )

    elif query.data == "get_referral_link":
        referral_info = get_user_referral_info(user.id)
        bot_username = context.bot.username
        referral_link = f"https://t.me/{bot_username}?start=ref_{referral_info['referral_code']}"

        referral_msg = f"🔗 رابط الإحالة الخاص بك:\n\n"
        referral_msg += f"{referral_link}\n\n"
        referral_msg += f"💎 مكافآتك:\n"
        referral_msg += f"• 3 نقاط لكل شخص يسجل عبر رابطك\n"
        referral_msg += f"• الشخص الجديد يحصل على 5 نقاط كبداية\n\n"
        referral_msg += f"📊 إحصائياتك:\n"
        referral_msg += f"👥 عدد الدعوات: {referral_info['referral_count']}\n"
        referral_msg += f"💰 النقاط المكتسبة: {referral_info['referral_points']}\n\n"
        referral_msg += "شارك الرابط مع أصدقائك واكسب النقاط! 🎉"

        keyboard = [
            [InlineKeyboardButton("↩️ العودة", callback_data="earn_points")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        try:
            await query.edit_message_text(referral_msg, reply_markup=reply_markup)
        except Exception as e:
            logger.error(f"Error editing referral message: {e}")
            simple_msg = f"🔗 رابط الإحالة:\n{referral_link}\n\nعدد الدعوات: {referral_info['referral_count']}\nالنقاط المكتسبة: {referral_info['referral_points']}"
            await query.edit_message_text(simple_msg, reply_markup=reply_markup)

    elif query.data == "earn_from_channels":
        # الحصول على القنوات المتاحة
        available_channels = get_available_channels()

        if not available_channels:
            channels_msg = f"📺 لا توجد قنوات متاحة حالياً\n\n"
            channels_msg += f"🔜 ترقب إضافة قنوات جديدة قريباً!"

            keyboard = [
                [InlineKeyboardButton("↩️ العودة", callback_data="earn_points")]
            ]
        else:
            channels_msg = f"📺 اكسب نقاط من الاشتراك في القنوات:\n\n"
            channels_msg += f"💰 احصل على نقاط مقابل الاشتراك في القنوات التالية:\n\n"

            keyboard = []
            for channel_id, channel_name, channel_username, points_reward in available_channels:
                # التحقق من اشتراك المستخدم السابق
                is_subscribed = check_user_subscription(user.id, channel_id)

                if is_subscribed:
                    channels_msg += f"✅ {channel_name} - تم الاشتراك\n"
                else:
                    channels_msg += f"📺 {channel_name} - {points_reward} نقاط\n"
                    channels_msg += f"   👆 اشترك ثم اضغط 'تحقق من الاشتراك'\n\n"

                    # إضافة أزرار للقناة
                    channel_button = InlineKeyboardButton(
                        f"📺 {channel_name}", 
                        url=f"https://t.me/{channel_username}"
                    )
                    check_button = InlineKeyboardButton(
                        f"✅ تحقق من الاشتراك", 
                        callback_data=f"check_sub_{channel_username}"
                    )
                    keyboard.append([channel_button])
                    keyboard.append([check_button])

            # إضافة زر العودة
            keyboard.append([InlineKeyboardButton("↩️ العودة", callback_data="earn_points")])

        reply_markup = InlineKeyboardMarkup(keyboard)
        try:
            await query.edit_message_text(channels_msg, reply_markup=reply_markup)
        except Exception as e:
            logger.error(f"Error editing channels message: {e}")
            simple_msg = f"📺 القنوات المتاحة:\n\n{len(available_channels)} قناة متاحة للاشتراك"
            await query.edit_message_text(simple_msg, reply_markup=reply_markup)

    elif query.data.startswith("check_sub_"):
        # التحقق من الاشتراك في قناة معينة
        channel_username = query.data.replace("check_sub_", "")

        # البحث عن معلومات القناة
        available_channels = get_available_channels()
        channel_info = None

        for channel_id, channel_name, ch_username, points_reward in available_channels:
            if ch_username == channel_username:
                channel_info = (channel_id, channel_name, ch_username, points_reward)
                break

        if not channel_info:
            await query.edit_message_text("❌ لم يتم العثور على معلومات القناة.")
            return

        channel_id, channel_name, ch_username, points_reward = channel_info

        # التحقق من الاشتراك السابق
        if check_user_subscription(user.id, channel_id):
            await query.answer("✅ أنت مشترك بالفعل في هذه القناة!", show_alert=True)
            return

        # التحقق من حالة الاشتراك
        is_subscribed = await check_subscription_status(context.bot, user.id, ch_username)

        if is_subscribed:
            # تسجيل الاشتراك وإضافة النقاط
            record_subscription(user.id, channel_id, points_reward)
            current_points = get_user_points(user.id)

            success_msg = f"🎉 تهانينا! تم تأكيد اشتراكك في {channel_name}\n\n"
            success_msg += f"💰 تم إضافة {points_reward} نقاط إلى رصيدك\n"
            success_msg += f"🔹 رصيدك الحالي: {current_points} نقطة\n\n"
            success_msg += f"شكراً لك على الاشتراك! 💙"

            keyboard = [
                [InlineKeyboardButton("📺 قنوات أخرى", callback_data="earn_from_channels")],
                [InlineKeyboardButton("💰 عرض رصيدي", callback_data="show_points")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await query.edit_message_text(success_msg, reply_markup=reply_markup)
        else:
            await query.answer(
                f"❌ لم يتم العثور على اشتراكك في {channel_name}.\n"
                "تأكد من الاشتراك أولاً ثم حاول مرة أخرى.",
                show_alert=True
            )

# متغير عام للتحكم في إعادة التشغيل
should_restart = False

def restart_bot():
    """وظيفة لإعادة تشغيل البوت"""
    global should_restart
    should_restart = True
    print("⏰ تم جدولة إعادة تشغيل البوت...")

def schedule_restart():
    """جدولة إعادة التشغيل كل ساعة"""
    schedule.every().hour.do(restart_bot)
    
    while True:
        schedule.run_pending()
        time.sleep(60)  # فحص كل دقيقة

def main():
    global should_restart
    
    while True:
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
        application.add_handler(CommandHandler("points", points_command))
        application.add_handler(CommandHandler("mypoints", points_command))

        # معالجة الأزرار التفاعلية
        application.add_handler(CallbackQueryHandler(button_handler))

        # معالجة الرسائل
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

        # بدء مؤشر الجدولة في خيط منفصل
        scheduler_thread = threading.Thread(target=schedule_restart, daemon=True)
        scheduler_thread.start()

        # بدء البوت
        print("🚀 Bot is starting...")
        print("⏰ Auto-restart scheduled every hour")
        
        try:
            should_restart = False
            application.run_polling(stop_signals=None)
        except Exception as e:
            print(f"❌ Bot error: {e}")
            
        # التحقق من إعادة التشغيل
        if should_restart:
            print("🔄 Restarting bot...")
            time.sleep(2)  # انتظار قصير قبل إعادة التشغيل
            continue
        else:
            print("🛑 Bot stopped")
            break

if __name__ == '__main__':
    # إنشاء مجلد التنزيلات إذا لم يكن موجودًا
    if not os.path.exists('downloads'):
        os.makedirs('downloads')

    main()