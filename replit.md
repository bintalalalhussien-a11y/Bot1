# Overview

This is a Telegram bot designed to download and send media content from various social media platforms including TikTok and Instagram. The bot allows users to send social media URLs and receive downloaded video or audio files directly through Telegram. It features automatic platform detection, multiple download formats (video/audio), and comprehensive logging of user interactions and downloads.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Bot Framework
- **Telegram Bot API**: Uses python-telegram-bot library for handling Telegram interactions
- **Command and Message Handlers**: Processes user commands and URL messages with callback query support
- **Asynchronous Processing**: Handles multiple user requests concurrently

## Media Download System
- **Multi-Platform Support**: Modular architecture with separate downloaders for TikTok and Instagram
- **URL Detection**: Pattern matching system to identify platform-specific URLs and extract media IDs
- **Download Options**: Supports both video and audio-only downloads
- **yt-dlp Integration**: Primary download engine with fallback mechanisms

## Data Storage
- **SQLite Database**: Local database storing download history, user interactions, and file metadata
- **File Management**: Local file system storage for downloaded media with organized directory structure
- **Download Tracking**: Records user activity, file sizes, download types, and timestamps

## Background Services
- **Scheduled Tasks**: Uses schedule library for periodic maintenance and cleanup operations
- **Threading**: Separate threads for background tasks and bot operations
- **Logging System**: Comprehensive logging for debugging and monitoring

## File Processing
- **Icon Generation**: PIL-based icon creation for visual elements
- **Format Conversion**: Support for audio extraction from video files
- **File Validation**: Size and type checking before sending to users

# External Dependencies

## Core Libraries
- **python-telegram-bot**: Telegram Bot API wrapper for handling bot interactions
- **yt-dlp**: Primary media download engine supporting multiple platforms
- **Pillow (PIL)**: Image processing for icon generation and media thumbnails
- **requests**: HTTP client for API calls and URL resolution

## Platform-Specific Tools
- **instaloader**: Instagram-specific download functionality
- **sqlite3**: Built-in database for local data storage
- **schedule**: Task scheduling for background operations

## Development Tools
- **python-dotenv**: Environment variable management for API keys and configuration
- **logging**: Built-in Python logging for debugging and monitoring

## Media Processing
- **urllib.parse**: URL parsing and validation
- **re (regex)**: Pattern matching for URL detection and ID extraction
- **json**: Data serialization for API responses and configuration

## External APIs
- **TikTok API**: Third-party API endpoints for TikTok media extraction
- **Instagram API**: Platform-specific endpoints for content access
- **Telegram Bot API**: Official Telegram API for bot functionality