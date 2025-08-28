
import os
import logging
import requests
import json
from urllib.parse import urlparse
import re
import time
from yt_dlp import YoutubeDL
import random

logger = logging.getLogger(__name__)

def detect_instagram_url(url):
    """Detect if URL is from Instagram"""
    domain = urlparse(url).netloc.lower()
    
    return ('instagram.com' in domain or 
            'instagr.am' in domain)

def extract_instagram_shortcode(url):
    """Extract Instagram shortcode from URL"""
    patterns = [
        r'instagram\.com/p/([A-Za-z0-9_-]+)',
        r'instagram\.com/reel/([A-Za-z0-9_-]+)',
        r'instagram\.com/tv/([A-Za-z0-9_-]+)',
        r'instagr\.am/p/([A-Za-z0-9_-]+)'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return None

def download_instagram_yt_dlp_enhanced(url, audio_only=False):
    """Enhanced yt-dlp download with better configuration"""
    try:
        # تحسين User Agent وإعدادات إضافية
        user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]
        
        selected_ua = random.choice(user_agents)
        
        base_opts = {
            'quiet': True,
            'no_warnings': True,
            'user_agent': selected_ua,
            'http_headers': {
                'User-Agent': selected_ua,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9,ar;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Cache-Control': 'max-age=0'
            },
            'extract_flat': False,
            'no_check_certificate': True,
            'ignoreerrors': False,
            'retries': 5,
            'socket_timeout': 45,
            'outtmpl': 'downloads/instagram_%(id)s.%(ext)s',
            # تحسينات إضافية
            'sleep_interval': 1,
            'max_sleep_interval': 3,
            'sleep_interval_subtitles': 1,
            'extractor_retries': 3,
            'file_access_retries': 3,
            'fragment_retries': 3
        }

        if audio_only:
            base_opts['format'] = 'bestaudio[ext=m4a]/bestaudio/best'
        else:
            base_opts['format'] = 'best[height<=720]/best[height<=480]/best/worst'

        with YoutubeDL(base_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            
            title = info.get('title', 'Instagram Post')
            uploader = info.get('uploader', 'Unknown')
            
            return filename, title, uploader

    except Exception as e:
        logger.error(f"Enhanced yt-dlp Instagram download failed: {e}")
        raise e

def download_instagram_rapidapi(url, audio_only=False):
    """Download using RapidAPI Instagram downloader"""
    try:
        shortcode = extract_instagram_shortcode(url)
        if not shortcode:
            raise Exception("Could not extract shortcode from Instagram URL")
        
        # استخدام خدمة RapidAPI مجانية
        api_url = "https://instagram-downloader-download-instagram-videos-stories.p.rapidapi.com/index"
        
        headers = {
            'X-RapidAPI-Key': 'your-rapidapi-key-here',  # يمكن تركها فارغة للاختبار
            'X-RapidAPI-Host': 'instagram-downloader-download-instagram-videos-stories.p.rapidapi.com',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        params = {'url': url}
        
        response = requests.get(api_url, headers=headers, params=params, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            
            if data.get('media') and len(data['media']) > 0:
                media_item = data['media'][0]
                download_url = media_item.get('url')
                
                if download_url:
                    # تنزيل الملف
                    file_response = requests.get(download_url, timeout=60)
                    file_response.raise_for_status()
                    
                    # تحديد امتداد الملف
                    if audio_only:
                        ext = '.mp3'
                    else:
                        ext = '.mp4' if media_item.get('type') == 'video' else '.jpg'
                    
                    filename = f"downloads/instagram_rapidapi_{shortcode}{ext}"
                    os.makedirs('downloads', exist_ok=True)
                    
                    with open(filename, 'wb') as f:
                        f.write(file_response.content)
                    
                    title = f"Instagram_{shortcode}"
                    uploader = "Unknown"
                    
                    return filename, title, uploader
        
        raise Exception("RapidAPI method failed")
        
    except Exception as e:
        logger.error(f"RapidAPI Instagram download failed: {e}")
        raise e

def download_instagram_snapinsta(url, audio_only=False):
    """Download using SnapInsta API"""
    try:
        api_url = "https://snapinsta.app/api/ajaxSearch"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/javascript, */*; q=0.01',
            'Accept-Language': 'en-US,en;q=0.9',
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
            'X-Requested-With': 'XMLHttpRequest',
            'Referer': 'https://snapinsta.app/',
            'Origin': 'https://snapinsta.app'
        }
        
        data = {
            'q': url,
            'vt': 'home'
        }
        
        response = requests.post(api_url, headers=headers, data=data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            
            if result.get('status') == 'ok' and result.get('data'):
                # البحث عن روابط التنزيل في البيانات المُرجعة
                import re
                data_html = result['data']
                
                # استخراج روابط التنزيل من HTML
                download_links = re.findall(r'href="([^"]*)" class="[^"]*download[^"]*"', data_html)
                
                if download_links:
                    download_url = download_links[0]
                    
                    # تنزيل الملف
                    file_response = requests.get(download_url, timeout=60)
                    file_response.raise_for_status()
                    
                    shortcode = extract_instagram_shortcode(url) or "unknown"
                    
                    # تحديد امتداد الملف
                    content_type = file_response.headers.get('content-type', '')
                    if 'video' in content_type:
                        ext = '.mp4'
                    elif 'image' in content_type:
                        ext = '.jpg'
                    else:
                        ext = '.mp4'
                    
                    filename = f"downloads/instagram_snapinsta_{shortcode}{ext}"
                    os.makedirs('downloads', exist_ok=True)
                    
                    with open(filename, 'wb') as f:
                        f.write(file_response.content)
                    
                    title = f"Instagram_{shortcode}"
                    uploader = "Unknown"
                    
                    return filename, title, uploader
        
        raise Exception("SnapInsta method failed")
        
    except Exception as e:
        logger.error(f"SnapInsta Instagram download failed: {e}")
        raise e

def download_instagram_inloader(url, audio_only=False):
    """Download using Inloader service"""
    try:
        api_url = "https://v3.inloader.io/api/video/instagram"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json',
            'Content-Type': 'application/json',
            'Referer': 'https://inloader.io/',
            'Origin': 'https://inloader.io'
        }
        
        data = {
            'url': url
        }
        
        response = requests.post(api_url, json=data, headers=headers, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            
            if result.get('success') and result.get('data'):
                media_data = result['data']
                download_url = None
                
                if audio_only and media_data.get('video_url'):
                    download_url = media_data['video_url']
                elif not audio_only:
                    if media_data.get('video_url'):
                        download_url = media_data['video_url']
                    elif media_data.get('image_url'):
                        download_url = media_data['image_url']
                
                if download_url:
                    # تنزيل الملف
                    file_response = requests.get(download_url, timeout=60)
                    file_response.raise_for_status()
                    
                    shortcode = extract_instagram_shortcode(url) or "unknown"
                    
                    # تحديد امتداد الملف
                    content_type = file_response.headers.get('content-type', '')
                    if 'video' in content_type:
                        ext = '.mp4'
                    elif 'image' in content_type:
                        ext = '.jpg'
                    else:
                        ext = '.mp4'
                    
                    filename = f"downloads/instagram_inloader_{shortcode}{ext}"
                    os.makedirs('downloads', exist_ok=True)
                    
                    with open(filename, 'wb') as f:
                        f.write(file_response.content)
                    
                    title = media_data.get('title', f'Instagram_{shortcode}')
                    uploader = media_data.get('username', 'Unknown')
                    
                    return filename, title, uploader
        
        raise Exception("Inloader method failed")
        
    except Exception as e:
        logger.error(f"Inloader Instagram download failed: {e}")
        raise e

def download_instagram_instaloader(url, audio_only=False):
    """Download Instagram using instaloader with enhanced configuration"""
    try:
        import instaloader
        
        # إعداد instaloader محسن
        L = instaloader.Instaloader(
            download_videos=not audio_only,
            download_pictures=not audio_only,
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            compress_json=False,
            quiet=True,
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        
        # إعداد تأخير عشوائي لتجنب الحظر
        L.sleep = lambda: time.sleep(random.uniform(1, 3))
        
        download_dir = "downloads"
        os.makedirs(download_dir, exist_ok=True)
        L.dirname_pattern = download_dir
        
        shortcode = extract_instagram_shortcode(url)
        if not shortcode:
            raise Exception("Could not extract shortcode from Instagram URL")
        
        # محاولة تحميل جلسة مخزنة (إن وجدت)
        session_file = "instagram_session"
        try:
            L.load_session_from_file("instagram_user", session_file)
        except:
            pass  # لا توجد جلسة محفوظة
        
        post = instaloader.Post.from_shortcode(L.context, shortcode)
        
        title = post.caption[:50] if post.caption else f"Instagram_{shortcode}"
        uploader = post.owner_username
        
        L.download_post(post, target=download_dir)
        
        # البحث عن الملف المحمل
        downloaded_files = []
        for file in os.listdir(download_dir):
            if shortcode in file and (file.endswith('.mp4') or file.endswith('.jpg')):
                downloaded_files.append(os.path.join(download_dir, file))
        
        if not downloaded_files:
            raise Exception("Could not find downloaded file")
        
        return downloaded_files[0], title, uploader
            
    except Exception as e:
        logger.error(f"Enhanced instaloader download failed: {e}")
        raise e

def download_instagram(url, audio_only=False):
    """Download Instagram post using multiple enhanced methods"""
    methods = [
        ('yt_dlp_enhanced', download_instagram_yt_dlp_enhanced),
        ('snapinsta', download_instagram_snapinsta),
        ('inloader', download_instagram_inloader),
        ('instaloader_enhanced', download_instagram_instaloader),
        ('rapidapi', download_instagram_rapidapi)
    ]
    
    last_error = None
    
    for method_name, method_func in methods:
        try:
            logger.info(f"Trying Instagram download method: {method_name}")
            
            # تأخير عشوائي بين المحاولات
            if method_name != 'yt_dlp_enhanced':
                time.sleep(random.uniform(2, 5))
            
            result = method_func(url, audio_only)
            logger.info(f"Instagram download successful with method: {method_name}")
            return result
            
        except Exception as e:
            logger.warning(f"Instagram download method '{method_name}' failed: {e}")
            last_error = e
            continue
    
    # إذا فشلت جميع الطرق
    raise last_error or Exception("All Instagram download methods failed")

def get_instagram_info(url):
    """Get Instagram post information without downloading"""
    try:
        # محاولة الحصول على المعلومات باستخدام yt-dlp أولاً
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
            'skip_download': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            return {
                'title': info.get('title', 'Instagram Post')[:100],
                'uploader': info.get('uploader', 'Unknown'),
                'likes': info.get('like_count', 0),
                'is_video': info.get('ext') in ['mp4', 'webm', 'mkv'],
                'date': info.get('upload_date', 'Unknown')
            }
            
    except Exception as e:
        logger.warning(f"Could not get Instagram info with yt-dlp: {e}")
        
        # معلومات أساسية كبديل
        shortcode = extract_instagram_shortcode(url)
        return {
            'title': f'Instagram Post {shortcode}' if shortcode else 'Instagram Post',
            'uploader': 'Unknown',
            'likes': 0,
            'is_video': True,
            'date': 'Unknown'
        }
