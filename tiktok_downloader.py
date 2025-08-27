
import os
import logging
import requests
import json
from urllib.parse import urlparse
import re

logger = logging.getLogger(__name__)

def detect_tiktok_url(url):
    """Detect if URL is from TikTok"""
    domain = urlparse(url).netloc.lower()
    url_lower = url.lower()
    
    return ('tiktok.com' in domain or 
            'vm.tiktok.com' in domain or 
            'vt.tiktok.com' in domain or 
            'm.tiktok.com' in domain)

def extract_tiktok_id(url):
    """Extract TikTok video ID from URL"""
    patterns = [
        r'tiktok\.com.*?/video/(\d+)',
        r'vm\.tiktok\.com/([A-Za-z0-9]+)',
        r'vt\.tiktok\.com/([A-Za-z0-9]+)',
        r'm\.tiktok\.com.*?/video/(\d+)'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return None

def download_tiktok_api(url, audio_only=False):
    """Download TikTok using TikTok API method"""
    try:
        # Extract video ID
        video_id = extract_tiktok_id(url)
        if not video_id:
            raise Exception("Could not extract video ID from TikTok URL")
        
        # API endpoint for TikTok download
        api_url = "https://www.tikwm.com/api/"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://www.tikwm.com/',
            'Origin': 'https://www.tikwm.com'
        }
        
        # Request data
        data = {
            'url': url,
            'count': 12,
            'cursor': 0,
            'web': 1,
            'hd': 1
        }
        
        response = requests.post(api_url, headers=headers, data=data, timeout=30)
        
        if response.status_code != 200:
            raise Exception(f"API request failed with status {response.status_code}")
        
        result = response.json()
        
        if result.get('code') != 0:
            raise Exception(f"API error: {result.get('msg', 'Unknown error')}")
        
        video_data = result.get('data', {})
        
        # Get video info
        title = video_data.get('title', 'TikTok Video')
        author = video_data.get('author', {}).get('unique_id', 'Unknown')
        
        # Choose download URL
        if audio_only:
            download_url = video_data.get('music')
            if not download_url:
                raise Exception("Audio not available for this TikTok video")
            file_extension = 'mp3'
        else:
            # Try HD first, then fallback to normal quality
            download_url = video_data.get('hdplay') or video_data.get('play')
            if not download_url:
                raise Exception("Video not available for download")
            file_extension = 'mp4'
        
        # Download the file
        logger.info(f"Downloading TikTok {'audio' if audio_only else 'video'} from: {download_url}")
        
        download_response = requests.get(download_url, headers=headers, timeout=60)
        
        if download_response.status_code != 200:
            raise Exception(f"Download failed with status {download_response.status_code}")
        
        # Create filename
        safe_title = re.sub(r'[^\w\s-]', '', title)[:50]
        filename = f"downloads/tiktok_{safe_title}_{video_id}.{file_extension}"
        
        # Save file
        os.makedirs('downloads', exist_ok=True)
        with open(filename, 'wb') as f:
            f.write(download_response.content)
        
        logger.info(f"TikTok download successful: {filename}")
        return filename, title, author
        
    except Exception as e:
        logger.error(f"TikTok API download failed: {e}")
        raise e

def download_tiktok_alternative(url, audio_only=False):
    """Alternative TikTok download method using ssstik.io"""
    try:
        # API endpoint
        api_url = "https://ssstik.io/abc"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
            'Origin': 'https://ssstik.io',
            'Referer': 'https://ssstik.io/en',
            'X-Requested-With': 'XMLHttpRequest'
        }
        
        data = {
            'id': url,
            'locale': 'en',
            'tt': 'WGZ6MW0w'
        }
        
        response = requests.post(api_url, headers=headers, data=data, timeout=30)
        
        if response.status_code != 200:
            raise Exception(f"API request failed with status {response.status_code}")
        
        # Parse the response to extract download links
        content = response.text
        
        if audio_only:
            # Extract audio download link
            audio_match = re.search(r'<a[^>]*href="([^"]*)"[^>]*>.*?music.*?</a>', content, re.IGNORECASE | re.DOTALL)
            if not audio_match:
                raise Exception("Audio download link not found")
            download_url = audio_match.group(1)
            file_extension = 'mp3'
        else:
            # Extract video download link (without watermark if available)
            video_match = re.search(r'<a[^>]*href="([^"]*)"[^>]*>.*?(?:without watermark|download).*?</a>', content, re.IGNORECASE | re.DOTALL)
            if not video_match:
                # Fallback to any video link
                video_match = re.search(r'<a[^>]*href="([^"]*)"[^>]*>.*?video.*?</a>', content, re.IGNORECASE | re.DOTALL)
            
            if not video_match:
                raise Exception("Video download link not found")
            download_url = video_match.group(1)
            file_extension = 'mp4'
        
        # Download the file
        logger.info(f"Downloading TikTok {'audio' if audio_only else 'video'} from alternative source")
        
        download_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Referer': 'https://ssstik.io/'
        }
        
        download_response = requests.get(download_url, headers=download_headers, timeout=60)
        
        if download_response.status_code != 200:
            raise Exception(f"Download failed with status {download_response.status_code}")
        
        # Create filename
        video_id = extract_tiktok_id(url) or 'unknown'
        filename = f"downloads/tiktok_alt_{video_id}.{file_extension}"
        
        # Save file
        os.makedirs('downloads', exist_ok=True)
        with open(filename, 'wb') as f:
            f.write(download_response.content)
        
        logger.info(f"TikTok alternative download successful: {filename}")
        return filename, "TikTok Video", "Unknown"
        
    except Exception as e:
        logger.error(f"TikTok alternative download failed: {e}")
        raise e

def download_tiktok(url, audio_only=False):
    """Download TikTok video or audio using multiple methods"""
    
    methods = [
        ('tikwm_api', download_tiktok_api),
        ('ssstik_alternative', download_tiktok_alternative)
    ]
    
    for method_name, method_func in methods:
        try:
            logger.info(f"Trying TikTok download method: {method_name}")
            result = method_func(url, audio_only)
            logger.info(f"TikTok download successful with method: {method_name}")
            return result
            
        except Exception as e:
            logger.warning(f"TikTok download method '{method_name}' failed: {e}")
            if method_name == methods[-1][0]:  # Last method
                logger.error(f"All TikTok download methods failed")
                raise e
            continue

def get_tiktok_info(url):
    """Get TikTok video information without downloading"""
    try:
        # Try to get info using tikwm API
        api_url = "https://www.tikwm.com/api/"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Referer': 'https://www.tikwm.com/'
        }
        
        data = {
            'url': url,
            'count': 12,
            'cursor': 0,
            'web': 1,
            'hd': 1
        }
        
        response = requests.post(api_url, headers=headers, data=data, timeout=15)
        
        if response.status_code == 200:
            result = response.json()
            if result.get('code') == 0:
                video_data = result.get('data', {})
                return {
                    'title': video_data.get('title', 'TikTok Video'),
                    'uploader': video_data.get('author', {}).get('unique_id', 'Unknown'),
                    'duration': video_data.get('duration', 0),
                    'view_count': video_data.get('play_count', 0),
                    'like_count': video_data.get('digg_count', 0),
                    'description': video_data.get('title', '')
                }
    except Exception as e:
        logger.warning(f"Could not get TikTok info: {e}")
    
    # Return default info if API fails
    return {
        'title': 'TikTok Video',
        'uploader': 'Unknown',
        'duration': 0,
        'view_count': 0,
        'like_count': 0,
        'description': ''
    }
