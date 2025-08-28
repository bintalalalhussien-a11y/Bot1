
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
        # Enhanced User Agent rotation with more realistic options
        user_agents = [
            'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
            'Mozilla/5.0 (Android 14; Mobile; rv:120.0) Gecko/120.0 Firefox/120.0',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36'
        ]
        
        selected_ua = random.choice(user_agents)
        
        # More conservative approach to avoid rate limiting
        base_opts = {
            'quiet': True,
            'no_warnings': True,
            'user_agent': selected_ua,
            'http_headers': {
                'User-Agent': selected_ua,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1'
            },
            'extract_flat': False,
            'no_check_certificate': True,
            'ignoreerrors': True,  # Changed to True to handle errors gracefully
            'retries': 3,  # Reduced retries to avoid hitting rate limits
            'socket_timeout': 30,  # Reduced timeout
            'outtmpl': 'downloads/instagram_%(id)s.%(ext)s',
            
            # Conservative settings to avoid detection
            'sleep_interval': random.uniform(5, 10),  # Increased sleep interval
            'max_sleep_interval': 15,
            'extractor_retries': 2,  # Reduced retries
            'file_access_retries': 2,
            'fragment_retries': 2,
            
            # Disable features that might trigger detection
            'writesubtitles': False,
            'writeautomaticsub': False,
            'writeinfojson': False,
            'writethumbnail': False,
        }

        # Simplified format selection
        if audio_only:
            base_opts['format'] = 'bestaudio/worst'
        else:
            base_opts['format'] = 'best[height<=720]/best[height<=480]/worst'

        # Single attempt with better error handling
        try:
            logger.info("Instagram yt-dlp download attempt")
            
            with YoutubeDL(base_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                
                if not info:
                    raise Exception("No video information extracted")
                    
                filename = ydl.prepare_filename(info)
                
                if not filename or not os.path.exists(filename):
                    raise Exception("File was not downloaded")
                
                title = info.get('title', 'Instagram Content')[:100]
                uploader = info.get('uploader', 'Unknown')
                
                return filename, title, uploader
                
        except Exception as yt_error:
            # Check if it's a rate limit error
            error_str = str(yt_error).lower()
            if any(phrase in error_str for phrase in ['rate limit', 'login required', 'not available', '401', 'unauthorized']):
                logger.warning(f"Instagram rate limited or requires login: {yt_error}")
                # Don't raise, let other methods try
                raise Exception("Rate limited - trying alternative methods")
            else:
                logger.error(f"Instagram yt-dlp failed with unexpected error: {yt_error}")
                raise yt_error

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

def download_instagram_rapidapi(url, audio_only=False):
    """Download using RapidAPI Instagram downloader"""
    try:
        api_endpoints = [
            "https://instagram-downloader-download-instagram-videos-stories.p.rapidapi.com/index",
            "https://instagram-bulk-profile-scrapper.p.rapidapi.com/clients/api/ig/media_info",
            "https://instagram-stories-and-posts-downloader.p.rapidapi.com/download"
        ]
        
        # You would need to add your RapidAPI key here
        # For now, we'll use a public endpoint
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        
        # Try direct scraping first
        shortcode = extract_instagram_shortcode(url)
        if not shortcode:
            raise Exception("Could not extract shortcode")
            
        # Simple media endpoint
        media_url = f"https://www.instagram.com/p/{shortcode}/media/"
        
        session = requests.Session()
        session.headers.update(headers)
        
        # Get media info
        response = session.get(media_url, timeout=20)
        
        if response.status_code == 200:
            # This is a simplified approach - Instagram's media endpoint
            # serves the direct content
            content_type = response.headers.get('content-type', '').lower()
            
            if 'video' in content_type:
                ext = '.mp4'
                file_type = 'video'
            elif 'image' in content_type:
                ext = '.jpg'
                file_type = 'image'
            else:
                # Try to determine from content
                if len(response.content) > 1024:  # Reasonable size check
                    # Default to mp4 for videos, jpg for images
                    if audio_only:
                        ext = '.mp4'  # We'll extract audio later
                        file_type = 'video'
                    else:
                        ext = '.jpg'
                        file_type = 'image'
                else:
                    raise Exception("Content too small or invalid")
            
            filename = f"downloads/instagram_rapidapi_{shortcode}{ext}"
            os.makedirs('downloads', exist_ok=True)
            
            with open(filename, 'wb') as f:
                f.write(response.content)
            
            # Verify file was created and has content
            if not os.path.exists(filename) or os.path.getsize(filename) < 1024:
                raise Exception("Downloaded file is invalid or too small")
            
            title = f"Instagram_{file_type}_{shortcode}"
            uploader = "Unknown"
            
            return filename, title, uploader
        else:
            raise Exception(f"Failed to fetch media: {response.status_code}")
        
    except Exception as e:
        logger.error(f"RapidAPI Instagram download failed: {e}")
        raise e

def download_instagram_instasave(url, audio_only=False):
    """Download using InstaSave service - simplified and more reliable"""
    try:
        # Simplified approach using direct Instagram CDN patterns
        shortcode = extract_instagram_shortcode(url)
        if not shortcode:
            raise Exception("Could not extract Instagram shortcode")
            
        # Try multiple InstaSave-like endpoints
        api_endpoints = [
            "https://api.snapinsta.app/download",
            "https://v3.saveig.app/api/ajaxSearch",
            "https://downloadgram.org/api.php"
        ]
        
        for api_url in api_endpoints:
            try:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15',
                    'Accept': 'application/json, text/plain, */*',
                    'Content-Type': 'application/x-www-form-urlencoded'
                }
                
                data = {
                    'q': url,
                    'vt': 'home'
                }
                
                response = requests.post(api_url, headers=headers, data=data, timeout=20)
                
                if response.status_code == 200:
                    try:
                        result = response.json()
                        
                        # Look for download URLs in various response formats
                        download_url = None
                        
                        # Try different response structures
                        if isinstance(result, dict):
                            # Common response patterns
                            for key in ['url', 'video_url', 'download_url', 'media_url']:
                                if key in result and result[key]:
                                    download_url = result[key]
                                    break
                            
                            # Check nested structures
                            if not download_url and 'data' in result:
                                data_obj = result['data']
                                if isinstance(data_obj, dict):
                                    for key in ['url', 'video_url', 'download_url']:
                                        if key in data_obj and data_obj[key]:
                                            download_url = data_obj[key]
                                            break
                        
                        if download_url:
                            # Clean the URL
                            download_url = download_url.replace('\/', '/')
                            
                            # Download the actual file
                            file_response = requests.get(download_url, timeout=30, 
                                                       headers={'User-Agent': headers['User-Agent']})
                            file_response.raise_for_status()
                            
                            # Determine file type
                            content_type = file_response.headers.get('content-type', '').lower()
                            if 'video' in content_type or '.mp4' in download_url:
                                ext = '.mp4'
                            elif 'image' in content_type or any(img_ext in download_url for img_ext in ['.jpg', '.jpeg', '.png']):
                                ext = '.jpg'
                            else:
                                ext = '.mp4'  # Default
                            
                            filename = f"downloads/instagram_instasave_{shortcode}{ext}"
                            os.makedirs('downloads', exist_ok=True)
                            
                            with open(filename, 'wb') as f:
                                f.write(file_response.content)
                            
                            # Verify file
                            if os.path.exists(filename) and os.path.getsize(filename) > 1024:
                                title = f"Instagram_Content_{shortcode}"
                                uploader = "Unknown"
                                return filename, title, uploader
                    
                    except (json.JSONDecodeError, KeyError):
                        # If not JSON, try parsing as HTML
                        html_content = response.text
                        
                        # Look for direct media URLs in HTML
                        url_patterns = [
                            r'href="([^"]*\.mp4[^"]*)"',
                            r'src="([^"]*\.mp4[^"]*)"',
                            r'"url":"([^"]*\.mp4[^"]*)"',
                            r'href="([^"]*\.jpg[^"]*)"',
                            r'src="([^"]*\.jpg[^"]*)"'
                        ]
                        
                        for pattern in url_patterns:
                            matches = re.findall(pattern, html_content)
                            if matches:
                                download_url = matches[0].replace('\/', '/')
                                
                                try:
                                    file_response = requests.get(download_url, timeout=30)
                                    file_response.raise_for_status()
                                    
                                    ext = '.mp4' if '.mp4' in download_url else '.jpg'
                                    filename = f"downloads/instagram_instasave_{shortcode}{ext}"
                                    os.makedirs('downloads', exist_ok=True)
                                    
                                    with open(filename, 'wb') as f:
                                        f.write(file_response.content)
                                    
                                    if os.path.exists(filename) and os.path.getsize(filename) > 1024:
                                        title = f"Instagram_Content_{shortcode}"
                                        uploader = "Unknown"
                                        return filename, title, uploader
                                        
                                except:
                                    continue
                                    
            except Exception as endpoint_error:
                logger.warning(f"InstaSave endpoint {api_url} failed: {endpoint_error}")
                continue
        
        raise Exception("All InstaSave endpoints failed")
        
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
    
    # Reorder methods - start with more reliable ones that are less likely to hit rate limits
    methods = [
        ('rapidapi', download_instagram_rapidapi),
        ('instasave', download_instagram_instasave),
        ('snapinsta_enhanced', download_instagram_snapinsta_enhanced),
        ('yt_dlp_enhanced', download_instagram_yt_dlp_enhanced),
        ('instaloader_enhanced', download_instagram_instaloader_enhanced),
    ]
    
    last_error = None
    rate_limited = False
    
    for method_name, method_func in methods:
        try:
            logger.info(f"Trying Instagram download method: {method_name}")
            
            # Add progressive delays to avoid detection
            if method_name != 'rapidapi':
                base_delay = 2 if not rate_limited else 8
                delay = random.uniform(base_delay, base_delay + 3)
                time.sleep(delay)
            
            result = method_func(url, audio_only)
            
            # Validate result
            if isinstance(result, tuple) and len(result) >= 3:
                filename, title, uploader = result
                if filename and os.path.exists(filename) and os.path.getsize(filename) > 1024:  # At least 1KB
                    logger.info(f"Instagram download successful with method: {method_name}")
                    return result
            
        except Exception as e:
            error_str = str(e).lower()
            
            # Check if this is a rate limiting issue
            if any(phrase in error_str for phrase in ['rate limit', 'login required', 'unauthorized', '401', '429']):
                rate_limited = True
                logger.warning(f"Instagram method '{method_name}' hit rate limit: {e}")
            else:
                logger.warning(f"Instagram download method '{method_name}' failed: {e}")
            
            last_error = e
            continue
    
    # Provide more specific error messages
    if rate_limited:
        raise Exception("Instagram is currently rate limiting requests. Please try again in a few minutes, or the content might be private.")
    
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
