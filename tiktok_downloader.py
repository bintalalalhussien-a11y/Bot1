
import os
import logging
from yt_dlp import YoutubeDL
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

def detect_tiktok_url(url):
    """Detect if URL is from TikTok"""
    domain = urlparse(url).netloc.lower()
    url_lower = url.lower()
    
    return ('tiktok.com' in domain or 
            'vm.tiktok.com' in domain or 
            'vt.tiktok.com' in domain or 
            'm.tiktok.com' in domain)

def download_tiktok(url, audio_only=False):
    """Download TikTok video or audio"""
    
    # Try multiple methods for TikTok download
    methods = [
        {
            'name': 'standard',
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'extractor_args': {
                'tiktok': {
                    'webpage_url_basename': 'video'
                }
            }
        },
        {
            'name': 'mobile',
            'user_agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 14_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 Mobile/15E148 Safari/604.1',
            'extractor_args': {}
        },
        {
            'name': 'simple',
            'user_agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)',
            'extractor_args': {}
        }
    ]
    
    for method in methods:
        try:
            logger.info(f"Trying TikTok download method: {method['name']}")
            
            if audio_only:
                ydl_opts = {
                    'format': 'bestaudio/worst',
                    'outtmpl': 'downloads/tiktok_%(id)s.%(ext)s',
                    'quiet': True,
                    'no_warnings': True,
                    'user_agent': method['user_agent'],
                    'no_check_certificate': True,
                    'ignoreerrors': False,
                    'extractor_args': method['extractor_args']
                }
            else:
                ydl_opts = {
                    'format': 'best/worst',
                    'outtmpl': 'downloads/tiktok_%(id)s.%(ext)s',
                    'quiet': True,
                    'no_warnings': True,
                    'user_agent': method['user_agent'],
                    'no_check_certificate': True,
                    'ignoreerrors': False,
                    'extractor_args': method['extractor_args']
                }

            # Add headers for the first two methods
            if method['name'] in ['standard', 'mobile']:
                ydl_opts['http_headers'] = {
                    'User-Agent': method['user_agent'],
                    'Referer': 'https://www.tiktok.com/',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'DNT': '1',
                    'Connection': 'keep-alive'
                }

            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                filename = ydl.prepare_filename(info)
                
                # Get video info for better naming
                title = info.get('title', 'TikTok Video')
                uploader = info.get('uploader', 'Unknown')
                
                logger.info(f"TikTok download successful with method: {method['name']}")
                return filename, title, uploader

        except Exception as e:
            logger.warning(f"TikTok download method '{method['name']}' failed: {e}")
            if method == methods[-1]:  # Last method
                logger.error(f"All TikTok download methods failed")
                raise e
            continue

def get_tiktok_info(url):
    """Get TikTok video information without downloading"""
    try:
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'no_check_certificate': True,
            'ignoreerrors': True
        }
        
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            return {
                'title': info.get('title', 'TikTok Video'),
                'uploader': info.get('uploader', 'Unknown'),
                'duration': info.get('duration', 0),
                'view_count': info.get('view_count', 0),
                'like_count': info.get('like_count', 0),
                'description': info.get('description', '')
            }
    except Exception as e:
        logger.warning(f"Could not get TikTok info, will proceed with download: {e}")
        return {
            'title': 'TikTok Video',
            'uploader': 'Unknown',
            'duration': 0,
            'view_count': 0,
            'like_count': 0,
            'description': ''
        }
