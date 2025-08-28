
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
    """Detect if URL is from Instagram - Enhanced for all formats"""
    url_lower = url.lower()
    domain = urlparse(url).netloc.lower()
    
    instagram_domains = [
        'instagram.com', 'www.instagram.com', 'm.instagram.com',
        'instagr.am', 'www.instagr.am', 'ig.me', 'ig.me'
    ]
    
    # Check domains
    for ig_domain in instagram_domains:
        if ig_domain in domain:
            return True
    
    # Check for Instagram-specific patterns in URL
    instagram_patterns = [
        r'instagram\.com',
        r'instagr\.am',
        r'/p/',
        r'/reel/',
        r'/tv/',
        r'/stories/',
        r'instagram\.com/[^/]+/?$',  # Profile URLs
        r'ig\.me'
    ]
    
    for pattern in instagram_patterns:
        if re.search(pattern, url_lower):
            return True
    
    return False

def extract_instagram_shortcode(url):
    """Extract Instagram shortcode from URL - Enhanced for all formats"""
    # Remove tracking parameters and clean URL
    url = url.split('?')[0].split('#')[0]
    
    patterns = [
        # Standard post patterns
        r'instagram\.com/p/([A-Za-z0-9_-]+)',
        r'instagram\.com/reel/([A-Za-z0-9_-]+)',
        r'instagram\.com/tv/([A-Za-z0-9_-]+)',
        r'instagr\.am/p/([A-Za-z0-9_-]+)',
        
        # Stories patterns
        r'instagram\.com/stories/[^/]+/([A-Za-z0-9_-]+)',
        r'instagram\.com/s/([A-Za-z0-9_-]+)',
        
        # Short links
        r'ig\.me/([A-Za-z0-9_-]+)',
        
        # Mobile patterns
        r'm\.instagram\.com/p/([A-Za-z0-9_-]+)',
        r'm\.instagram\.com/reel/([A-Za-z0-9_-]+)',
        
        # Alternative patterns with additional path elements
        r'instagram\.com/[^/]+/p/([A-Za-z0-9_-]+)',
        r'instagram\.com/[^/]+/reel/([A-Za-z0-9_-]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    # Try to extract from query parameters
    from urllib.parse import parse_qs, urlparse
    parsed = urlparse(url)
    if parsed.query:
        query_params = parse_qs(parsed.query)
        if 'igshid' in query_params:
            return query_params['igshid'][0]
    
    return None

def download_instagram_yt_dlp_enhanced(url, audio_only=False):
    """Enhanced yt-dlp download with better configuration for all Instagram formats"""
    try:
        # Enhanced User Agent rotation
        user_agents = [
            'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
            'Mozilla/5.0 (Android 13; Mobile; rv:109.0) Gecko/109.0 Firefox/116.0',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Instagram 302.0.0.23.103 Android',
            'Instagram 268.0.0.18.75 (iPhone14,2; iOS 16_1_2; en_US; en; scale=3.00; 1170x2532; 414904435)'
        ]
        
        selected_ua = random.choice(user_agents)
        
        base_opts = {
            'quiet': True,
            'no_warnings': True,
            'user_agent': selected_ua,
            'http_headers': {
                'User-Agent': selected_ua,
                'Accept': '*/*',
                'Accept-Language': 'en-US,en;q=0.9,ar;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Cache-Control': 'max-age=0',
                'X-Requested-With': 'XMLHttpRequest' if 'Instagram' in selected_ua else None
            },
            'extract_flat': False,
            'no_check_certificate': True,
            'ignoreerrors': False,
            'retries': 8,
            'socket_timeout': 60,
            'outtmpl': 'downloads/instagram_%(id)s_%(uploader)s.%(ext)s',
            
            # Instagram-specific enhancements
            'sleep_interval': random.uniform(2, 4),
            'max_sleep_interval': 6,
            'sleep_interval_subtitles': 1,
            'extractor_retries': 5,
            'file_access_retries': 5,
            'fragment_retries': 5,
            
            # Cookie and session management
            'cookiesfrombrowser': None,
            'cookiefile': None,
            
            # Enhanced format selection for all video types
            'writesubtitles': False,
            'writeautomaticsub': False,
            'subtitleslangs': [],
        }

        # Enhanced format selection based on content type
        if audio_only:
            base_opts['format'] = 'bestaudio[ext=m4a]/bestaudio[ext=mp3]/bestaudio/best[height<=480]/best/worst'
            base_opts['postprocessors'] = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'm4a',
                'preferredquality': '128',
            }]
        else:
            # Support for all Instagram video formats (posts, reels, IGTV, stories)
            base_opts['format'] = (
                'best[height<=1080][width<=1080]/best[height<=720][width<=720]/'
                'best[height<=480]/bestvideo[height<=1080]+bestaudio/'
                'bestvideo[height<=720]+bestaudio/best/worst'
            )

        # Try multiple attempts with different configurations
        attempts = [
            base_opts,
            {**base_opts, 'format': 'worst/best' if not audio_only else 'worstaudio/worst'},
            {**base_opts, 'extract_flat': True, 'format': 'best/worst'},
        ]

        for attempt_num, opts in enumerate(attempts, 1):
            try:
                logger.info(f"Instagram yt-dlp attempt {attempt_num}")
                
                with YoutubeDL(opts) as ydl:
                    # Add random delay between attempts
                    if attempt_num > 1:
                        time.sleep(random.uniform(3, 6))
                    
                    info = ydl.extract_info(url, download=True)
                    filename = ydl.prepare_filename(info)
                    
                    # Handle post-processed files
                    if audio_only and 'postprocessors' in opts:
                        # Look for the audio file
                        base_name = os.path.splitext(filename)[0]
                        for ext in ['.m4a', '.mp3', '.aac']:
                            audio_file = base_name + ext
                            if os.path.exists(audio_file):
                                filename = audio_file
                                break
                    
                    title = info.get('title', 'Instagram Post')
                    uploader = info.get('uploader', 'Unknown')
                    
                    return filename, title, uploader
                    
            except Exception as attempt_error:
                logger.warning(f"Instagram yt-dlp attempt {attempt_num} failed: {attempt_error}")
                if attempt_num < len(attempts):
                    continue
                else:
                    raise attempt_error

    except Exception as e:
        logger.error(f"Enhanced yt-dlp Instagram download failed: {e}")
        raise e

def download_instagram_snapinsta_enhanced(url, audio_only=False):
    """Enhanced SnapInsta with support for all Instagram formats"""
    try:
        api_endpoints = [
            "https://snapinsta.app/api/ajaxSearch",
            "https://snapinsta.io/api/ajaxSearch",
            "https://snapinsta.com/api/ajaxSearch"
        ]
        
        for api_url in api_endpoints:
            try:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1',
                    'Accept': 'application/json, text/javascript, */*; q=0.01',
                    'Accept-Language': 'en-US,en;q=0.9,ar;q=0.8',
                    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                    'X-Requested-With': 'XMLHttpRequest',
                    'Referer': api_url.replace('/api/ajaxSearch', '/'),
                    'Origin': api_url.replace('/api/ajaxSearch', '')
                }
                
                data = {
                    'q': url,
                    'vt': 'home',
                    'lang': 'en'
                }
                
                response = requests.post(api_url, headers=headers, data=data, timeout=30)
                
                if response.status_code == 200:
                    result = response.json()
                    
                    if result.get('status') == 'ok' and result.get('data'):
                        data_html = result['data']
                        
                        # Enhanced link extraction for all formats
                        download_patterns = [
                            r'href="([^"]*)" class="[^"]*download[^"]*"',
                            r'href="([^"]*)" class="[^"]*btn[^"]*download[^"]*"',
                            r'href="([^"]*download[^"]*)"[^>]*class="[^"]*btn[^"]*"',
                            r'data-url="([^"]*)"[^>]*download',
                            r'<a[^>]*href="([^"]*)"[^>]*>.*?download.*?</a>',
                            r'"url":"([^"]*)"'
                        ]
                        
                        download_links = []
                        for pattern in download_patterns:
                            links = re.findall(pattern, data_html, re.IGNORECASE)
                            download_links.extend(links)
                        
                        # Filter and validate download links
                        valid_links = []
                        for link in download_links:
                            if link.startswith('http') and any(ext in link.lower() for ext in ['.mp4', '.jpg', '.jpeg', '.png', '.m4a']):
                                valid_links.append(link)
                        
                        if valid_links:
                            download_url = valid_links[0]
                            
                            # Enhanced file download with retry
                            for retry in range(3):
                                try:
                                    file_response = requests.get(download_url, timeout=90, 
                                                               headers={'User-Agent': headers['User-Agent']})
                                    file_response.raise_for_status()
                                    
                                    shortcode = extract_instagram_shortcode(url) or f"post_{int(time.time())}"
                                    
                                    # Enhanced content type detection
                                    content_type = file_response.headers.get('content-type', '').lower()
                                    if 'video' in content_type or '.mp4' in download_url:
                                        ext = '.mp4'
                                    elif 'image' in content_type or any(img_ext in download_url for img_ext in ['.jpg', '.jpeg', '.png']):
                                        ext = '.jpg'
                                    elif audio_only:
                                        ext = '.m4a'
                                    else:
                                        ext = '.mp4'  # Default to video
                                    
                                    filename = f"downloads/instagram_snapinsta_{shortcode}{ext}"
                                    os.makedirs('downloads', exist_ok=True)
                                    
                                    with open(filename, 'wb') as f:
                                        f.write(file_response.content)
                                    
                                    title = f"Instagram_Content_{shortcode}"
                                    uploader = "Unknown"
                                    
                                    return filename, title, uploader
                                    
                                except Exception as download_error:
                                    if retry < 2:
                                        time.sleep(2)
                                        continue
                                    else:
                                        raise download_error
                            
            except Exception as endpoint_error:
                logger.warning(f"SnapInsta endpoint {api_url} failed: {endpoint_error}")
                continue
        
        raise Exception("All SnapInsta endpoints failed")
        
    except Exception as e:
        logger.error(f"Enhanced SnapInsta Instagram download failed: {e}")
        raise e

def download_instagram_instasave(url, audio_only=False):
    """Download using InstaSave service - new method"""
    try:
        api_url = "https://instasave.website/system/action.php"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
            'X-Requested-With': 'XMLHttpRequest',
            'Referer': 'https://instasave.website/',
            'Origin': 'https://instasave.website'
        }
        
        data = {
            'url': url,
            'action': 'post'
        }
        
        response = requests.post(api_url, headers=headers, data=data, timeout=30)
        
        if response.status_code == 200:
            result = response.text
            
            # Extract download links from response
            video_patterns = [
                r'"video_url":"([^"]*)"',
                r'"url":"([^"]*\.mp4[^"]*)"',
                r'href="([^"]*\.mp4[^"]*)"'
            ]
            
            image_patterns = [
                r'"image_url":"([^"]*)"',
                r'"url":"([^"]*\.jpg[^"]*)"',
                r'href="([^"]*\.jpg[^"]*)"'
            ]
            
            download_url = None
            
            # Try video first, then image
            for pattern in video_patterns:
                matches = re.findall(pattern, result)
                if matches:
                    download_url = matches[0].replace('\/', '/')
                    break
            
            if not download_url and not audio_only:
                for pattern in image_patterns:
                    matches = re.findall(pattern, result)
                    if matches:
                        download_url = matches[0].replace('\/', '/')
                        break
            
            if download_url:
                # Download the file
                file_response = requests.get(download_url, timeout=60)
                file_response.raise_for_status()
                
                shortcode = extract_instagram_shortcode(url) or f"post_{int(time.time())}"
                
                # Determine file extension
                if '.mp4' in download_url or 'video' in file_response.headers.get('content-type', ''):
                    ext = '.mp4'
                elif '.jpg' in download_url or '.jpeg' in download_url or 'image' in file_response.headers.get('content-type', ''):
                    ext = '.jpg'
                else:
                    ext = '.mp4'
                
                filename = f"downloads/instagram_instasave_{shortcode}{ext}"
                os.makedirs('downloads', exist_ok=True)
                
                with open(filename, 'wb') as f:
                    f.write(file_response.content)
                
                title = f"Instagram_Content_{shortcode}"
                uploader = "Unknown"
                
                return filename, title, uploader
        
        raise Exception("InstaSave method failed")
        
    except Exception as e:
        logger.error(f"InstaSave Instagram download failed: {e}")
        raise e

def download_instagram_instaloader_enhanced(url, audio_only=False):
    """Enhanced instaloader with better Instagram format support"""
    try:
        import instaloader
        
        # Enhanced instaloader configuration
        L = instaloader.Instaloader(
            download_videos=True,
            download_pictures=True,
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            compress_json=False,
            quiet=True,
            user_agent='Instagram 302.0.0.23.103 Android (28/9; 480dpi; 1080x2034; samsung; SM-G973F; beyond1; exynos9820; en_US; 451551808)',
            sleep=True
        )
        
        # Enhanced sleep configuration
        L.sleep = lambda: time.sleep(random.uniform(2, 5))
        
        download_dir = "downloads"
        os.makedirs(download_dir, exist_ok=True)
        L.dirname_pattern = download_dir
        L.filename_pattern = "instagram_instaloader_{shortcode}_{profile}"
        
        shortcode = extract_instagram_shortcode(url)
        if not shortcode:
            raise Exception("Could not extract shortcode from Instagram URL")
        
        # Try to load existing session
        session_file = "instagram_session"
        try:
            L.load_session_from_file("instagram_user", session_file)
        except:
            pass
        
        # Enhanced post extraction with error handling
        post = None
        for attempt in range(3):
            try:
                post = instaloader.Post.from_shortcode(L.context, shortcode)
                break
            except Exception as post_error:
                logger.warning(f"Instaloader post extraction attempt {attempt + 1} failed: {post_error}")
                if attempt < 2:
                    time.sleep(random.uniform(3, 6))
                    continue
                else:
                    raise post_error
        
        if not post:
            raise Exception("Could not extract post information")
        
        title = (post.caption[:50] if post.caption else f"Instagram_Post_{shortcode}").replace('\n', ' ')
        uploader = post.owner_username
        
        # Download the post
        L.download_post(post, target=download_dir)
        
        # Enhanced file search with multiple patterns
        downloaded_files = []
        search_patterns = [
            f"*{shortcode}*",
            f"instagram_instaloader_{shortcode}_*",
            f"*{uploader}*{shortcode}*"
        ]
        
        import glob
        for pattern in search_patterns:
            for ext in ['*.mp4', '*.jpg', '*.jpeg', '*.png']:
                files = glob.glob(os.path.join(download_dir, f"{pattern}.{ext.split('.')[-1]}"))
                downloaded_files.extend(files)
        
        # Filter and select best file
        if downloaded_files:
            # Prefer video files, then images
            video_files = [f for f in downloaded_files if f.endswith('.mp4')]
            image_files = [f for f in downloaded_files if f.endswith(('.jpg', '.jpeg', '.png'))]
            
            if video_files and not audio_only:
                selected_file = video_files[0]
            elif image_files and not audio_only:
                selected_file = image_files[0]
            elif video_files:  # For audio extraction
                selected_file = video_files[0]
            else:
                selected_file = downloaded_files[0]
            
            return selected_file, title, uploader
        else:
            raise Exception("No files were downloaded")
            
    except Exception as e:
        logger.error(f"Enhanced instaloader download failed: {e}")
        raise e

def download_instagram(url, audio_only=False):
    """Enhanced Instagram downloader with support for all formats and multiple methods"""
    
    # Enhance URL by resolving redirects and cleaning parameters
    try:
        response = requests.head(url, allow_redirects=True, timeout=10)
        url = response.url
    except:
        pass  # Use original URL if redirect resolution fails
    
    # Remove tracking parameters
    url = url.split('?')[0].split('#')[0]
    
    methods = [
        ('yt_dlp_enhanced', download_instagram_yt_dlp_enhanced),
        ('instasave', download_instagram_instasave),
        ('snapinsta_enhanced', download_instagram_snapinsta_enhanced),
        ('instaloader_enhanced', download_instagram_instaloader_enhanced),
    ]
    
    last_error = None
    
    for method_name, method_func in methods:
        try:
            logger.info(f"Trying Instagram download method: {method_name}")
            
            # Random delay between methods to avoid rate limiting
            if method_name != 'yt_dlp_enhanced':
                time.sleep(random.uniform(3, 7))
            
            result = method_func(url, audio_only)
            
            # Validate result
            if isinstance(result, tuple) and len(result) >= 3:
                filename, title, uploader = result
                if filename and os.path.exists(filename) and os.path.getsize(filename) > 1024:  # At least 1KB
                    logger.info(f"Instagram download successful with method: {method_name}")
                    return result
            
        except Exception as e:
            logger.warning(f"Instagram download method '{method_name}' failed: {e}")
            last_error = e
            continue
    
    # If all methods fail
    raise last_error or Exception("All Instagram download methods failed - the content might be private, deleted, or temporarily unavailable")

def get_instagram_info(url):
    """Enhanced Instagram info extraction for all content types"""
    try:
        # Enhanced URL cleaning
        url = url.split('?')[0].split('#')[0]
        
        # Try yt-dlp first for info extraction
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
            'skip_download': True,
            'user_agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
            'retries': 3,
            'socket_timeout': 30
        }
        
        try:
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                
                return {
                    'title': (info.get('title', 'Instagram Content')[:100]).replace('\n', ' '),
                    'uploader': info.get('uploader', 'Unknown'),
                    'likes': info.get('like_count', 0),
                    'is_video': info.get('ext') in ['mp4', 'webm', 'mkv'] or 'video' in str(info.get('formats', [])),
                    'date': info.get('upload_date', 'Unknown'),
                    'duration': info.get('duration', 0),
                    'view_count': info.get('view_count', 0)
                }
        except:
            pass
        
        # Fallback: Basic info from URL
        shortcode = extract_instagram_shortcode(url)
        url_type = "Unknown"
        
        if '/reel/' in url:
            url_type = "Reel"
        elif '/p/' in url:
            url_type = "Post"
        elif '/tv/' in url:
            url_type = "IGTV"
        elif '/stories/' in url:
            url_type = "Story"
        
        return {
            'title': f'Instagram {url_type} {shortcode}' if shortcode else 'Instagram Content',
            'uploader': 'Unknown',
            'likes': 0,
            'is_video': True,
            'date': 'Unknown',
            'duration': 0,
            'view_count': 0
        }
            
    except Exception as e:
        logger.warning(f"Could not get Instagram info: {e}")
        
        return {
            'title': 'Instagram Content',
            'uploader': 'Unknown',
            'likes': 0,
            'is_video': True,
            'date': 'Unknown',
            'duration': 0,
            'view_count': 0
        }
