
import os
import logging
import requests
import json
from urllib.parse import urlparse
import re
import instaloader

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

def download_instagram(url, audio_only=False):
    """Download Instagram post using instaloader"""
    try:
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
        logger.error(f"Instagram download failed: {e}")
        raise e

def get_instagram_info(url):
    """Get Instagram post information without downloading"""
    try:
        # Extract shortcode
        shortcode = extract_instagram_shortcode(url)
        if not shortcode:
            return None
        
        # Initialize instaloader
        L = instaloader.Instaloader(quiet=True)
        
        # Get post info
        post = instaloader.Post.from_shortcode(L.context, shortcode)
        
        return {
            'title': post.caption[:100] if post.caption else f"Instagram Post {shortcode}",
            'uploader': post.owner_username,
            'likes': post.likes,
            'is_video': post.is_video,
            'date': post.date_utc.strftime("%Y-%m-%d") if post.date_utc else 'Unknown'
        }
        
    except Exception as e:
        logger.warning(f"Could not get Instagram info: {e}")
        return {
            'title': 'Instagram Post',
            'uploader': 'Unknown',
            'likes': 0,
            'is_video': False,
            'date': 'Unknown'
        }
