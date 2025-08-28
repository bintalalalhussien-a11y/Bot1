
import os
import logging
import requests
import json
from urllib.parse import urlparse
import re
import time
from yt_dlp import YoutubeDL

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

def download_instagram_yt_dlp(url, audio_only=False):
    """Download Instagram using yt-dlp"""
    try:
        if audio_only:
            ydl_opts = {
                'format': 'bestaudio[ext=m4a]/bestaudio/best',
                'outtmpl': 'downloads/instagram_%(id)s.%(ext)s',
                'quiet': True,
                'no_warnings': True,
                'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'Accept-Encoding': 'gzip, deflate',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1'
                },
                'extract_flat': False,
                'no_check_certificate': True,
                'ignoreerrors': False,
                'retries': 3,
                'socket_timeout': 30
            }
        else:
            ydl_opts = {
                'format': 'best[height<=720]/best[height<=480]/best/worst',
                'outtmpl': 'downloads/instagram_%(id)s.%(ext)s',
                'quiet': True,
                'no_warnings': True,
                'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'Accept-Encoding': 'gzip, deflate',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1'
                },
                'extract_flat': False,
                'no_check_certificate': True,
                'ignoreerrors': False,
                'retries': 3,
                'socket_timeout': 30
            }

        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            
            # Get title and uploader from info
            title = info.get('title', 'Instagram Post')
            uploader = info.get('uploader', 'Unknown')
            
            return filename, title, uploader

    except Exception as e:
        logger.error(f"yt-dlp Instagram download failed: {e}")
        raise e

def download_instagram_instaloader(url, audio_only=False):
    """Download Instagram using instaloader as fallback"""
    try:
        import instaloader
        
        # Initialize instaloader
        L = instaloader.Instaloader(
            download_videos=not audio_only,
            download_pictures=False,
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            compress_json=False,
            quiet=True
        )
        
        # Set custom directory
        download_dir = "downloads"
        os.makedirs(download_dir, exist_ok=True)
        L.dirname_pattern = download_dir
        
        # Extract shortcode from URL
        shortcode = extract_instagram_shortcode(url)
        if not shortcode:
            raise Exception("Could not extract shortcode from Instagram URL")
        
        # Get post
        post = instaloader.Post.from_shortcode(L.context, shortcode)
        
        # Get post info
        title = post.caption[:50] if post.caption else f"Instagram_{shortcode}"
        uploader = post.owner_username
        
        if audio_only:
            # For audio-only, we need to download video first then extract audio
            if not post.is_video:
                raise Exception("This Instagram post does not contain video/audio")
            
            # Download video
            L.download_post(post, target=download_dir)
            
            # Find the downloaded video file
            video_files = []
            for file in os.listdir(download_dir):
                if shortcode in file and file.endswith('.mp4'):
                    video_files.append(os.path.join(download_dir, file))
            
            if not video_files:
                raise Exception("Could not find downloaded video file")
            
            video_file = video_files[0]
            
            # Extract audio using ffmpeg (if available) or return video file
            try:
                import subprocess
                audio_file = video_file.replace('.mp4', '.mp3')
                subprocess.run([
                    'ffmpeg', '-i', video_file, '-vn', '-acodec', 'mp3', 
                    '-ab', '192k', '-ar', '44100', '-y', audio_file
                ], check=True, capture_output=True)
                
                # Remove video file
                os.remove(video_file)
                return audio_file, title, uploader
                
            except (subprocess.CalledProcessError, FileNotFoundError):
                # If ffmpeg is not available, return the video file
                logger.warning("ffmpeg not available, returning video file instead of audio")
                return video_file, title, uploader
        else:
            # Download video or image
            L.download_post(post, target=download_dir)
            
            # Find the downloaded file
            downloaded_files = []
            for file in os.listdir(download_dir):
                if shortcode in file and (file.endswith('.mp4') or file.endswith('.jpg')):
                    downloaded_files.append(os.path.join(download_dir, file))
            
            if not downloaded_files:
                raise Exception("Could not find downloaded file")
            
            return downloaded_files[0], title, uploader
            
    except Exception as e:
        logger.error(f"Instaloader download failed: {e}")
        raise e

def download_instagram_api(url, audio_only=False):
    """Download Instagram using API method"""
    try:
        shortcode = extract_instagram_shortcode(url)
        if not shortcode:
            raise Exception("Could not extract shortcode from Instagram URL")
        
        # Try using a public API service
        api_url = f"https://api.saveig.app/api/v2/instagram"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        
        data = {
            'url': url
        }
        
        response = requests.post(api_url, json=data, headers=headers, timeout=30)
        
        if response.status_code != 200:
            raise Exception(f"API request failed with status {response.status_code}")
        
        result = response.json()
        
        if not result.get('success') or not result.get('data'):
            raise Exception("API returned no data")
        
        media_data = result['data']
        download_url = None
        
        # Find the best download URL
        if audio_only and media_data.get('video_url'):
            download_url = media_data['video_url']
        elif not audio_only:
            if media_data.get('video_url'):
                download_url = media_data['video_url']
            elif media_data.get('image_url'):
                download_url = media_data['image_url']
        
        if not download_url:
            raise Exception("No suitable media URL found")
        
        # Download the file
        file_response = requests.get(download_url, headers=headers, timeout=60)
        file_response.raise_for_status()
        
        # Determine file extension
        content_type = file_response.headers.get('content-type', '')
        if 'video' in content_type:
            ext = '.mp4'
        elif 'image' in content_type:
            ext = '.jpg'
        else:
            ext = '.mp4'  # Default to mp4
        
        # Save file
        filename = f"downloads/instagram_api_{shortcode}{ext}"
        os.makedirs('downloads', exist_ok=True)
        
        with open(filename, 'wb') as f:
            f.write(file_response.content)
        
        title = media_data.get('title', f'Instagram_{shortcode}')
        uploader = media_data.get('username', 'Unknown')
        
        return filename, title, uploader
        
    except Exception as e:
        logger.error(f"Instagram API download failed: {e}")
        raise e

def download_instagram(url, audio_only=False):
    """Download Instagram post using multiple methods"""
    methods = [
        ('yt_dlp', download_instagram_yt_dlp),
        ('api', download_instagram_api),
        ('instaloader', download_instagram_instaloader)
    ]
    
    last_error = None
    
    for method_name, method_func in methods:
        try:
            logger.info(f"Trying Instagram download method: {method_name}")
            result = method_func(url, audio_only)
            logger.info(f"Instagram download successful with method: {method_name}")
            return result
            
        except Exception as e:
            logger.warning(f"Instagram download method '{method_name}' failed: {e}")
            last_error = e
            
            # Add delay between attempts to avoid rate limiting
            if method_name != 'instaloader':  # Don't delay before last method
                time.sleep(2)
            continue
    
    # If all methods failed, raise the last error
    raise last_error

def get_instagram_info(url):
    """Get Instagram post information without downloading"""
    try:
        # Try yt-dlp first for info extraction
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
            'skip_download': True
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
        
        # Fallback to basic info
        shortcode = extract_instagram_shortcode(url)
        return {
            'title': f'Instagram Post {shortcode}' if shortcode else 'Instagram Post',
            'uploader': 'Unknown',
            'likes': 0,
            'is_video': True,  # Assume video for safety
            'date': 'Unknown'
        }
