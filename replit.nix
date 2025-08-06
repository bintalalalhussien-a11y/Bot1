{ pkgs }: {
  deps = [
    pkgs.python38
    pkgs.python38Packages.python-telegram-bot
    pkgs.python38Packages.youtube-dl
    pkgs.python38Packages.instaloader
    pkgs.python38Packages.requests
    pkgs.ffmpeg
  ];
}