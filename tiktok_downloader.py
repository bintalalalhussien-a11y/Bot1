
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
    try:
        if audio_only:
            ydl_opts = {
                'format': 'bestaudio[ext=m4a]/bestaudio/worst',
                'outtmpl': 'downloads/tiktok_%(id)s.%(ext)s',
                'quiet': True,
                'no_warnings': True,
                'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Referer': 'https://www.tiktok.com/',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'Accept-Encoding': 'gzip, deflate',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1'
                },
                'extractor_args': {
                    'tiktok': {
                        'webpage_url_basename': 'video'
                    }
                }
            }
        else:
            ydl_opts = {
                'format': 'best[height<=720]/best[height<=480]/worst',
                'outtmpl': 'downloads/tiktok_%(id)s.%(ext)s',
                'quiet': True,
                'no_warnings': True,
                'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Referer': 'https://www.tiktok.com/',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'Accept-Encoding': 'gzip, deflate',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1'
                },
                'extractor_args': {
                    'tiktok': {
                        'webpage_url_basename': 'video'
                    }
                }
            }

        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            
            # Get video info for better naming
            title = info.get('title', 'TikTok Video')
            uploader = info.get('uploader', 'Unknown')
            
            return filename, title, uploader

    except Exception as e:
        logger.error(f"TikTok download error: {e}")
        raise e

def get_tiktok_info(url):
    """Get TikTok video information without downloading"""
    try:
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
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
        logger.error(f"Error getting TikTok info: {e}")
        return None
