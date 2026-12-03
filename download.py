#!/usr/bin/env python3
"""
download.py - Video Downloader using yt-dlp (youtube-dl fork)

This script downloads videos from URLs (YouTube, TikTok, Instagram, etc.) and saves them
to /raw/ folder in the clipper directory.

Requirements:
- yt-dlp Python package OR system yt-dlp binary
- FFmpeg (for re-encoding if needed)
"""

import argparse
import os
import subprocess
import sys
import urllib.request
import zipfile
import shutil


def is_yt_dlp_available():
    """Check if yt-dlp is installed either via pip or as a system binary."""
    # Check system binary
    if shutil.which("yt-dlp"):
        return True
    # Check Python module
    try:
        import yt_dlp  # noqa: F401
        return True
    except ImportError:
        return False


def download_with_python(url, output_path):
    """Fallback downloader that works with any publicly accessible video URL."""
    import urllib.parse
    import re

    # Create output directory if needed
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Extract filename from URL or Content-Disposition header
    try:
        # First, try to get filename from URL path
        parsed = urllib.parse.urlparse(url)
        path_parts = parsed.path.rstrip("/").split("/")
        proposed_name = path_parts[-1] if path_parts[-1] else ""

        # If no name, try HEAD request for Content-Disposition
        if not proposed_name:
            req = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(req, timeout=30) as response:
                cd = response.headers.get("Content-Disposition", "")
                if "filename=" in cd:
                    proposed_name = re.findall(r'filename="?([^"]+)"?', cd)[0]

        if proposed_name:
            # Use the detected name, but validate extension
            base, ext = os.path.splitext(proposed_name)
            if ext.lower() in (".mp4", ".webm", ".mkv", ".mov", ".avi"):
                output_path = os.path.join(
                    os.path.dirname(output_path), proposed_name
                )
    except Exception:
        pass

    print(f"Downloading from: {url}")
    print(f"Saving to: {output_path}")

    try:
        urllib.request.urlretrieve(url, output_path)
        print(f"Successfully downloaded: {output_path}")
        return True
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return False


def download_video_yt_dlp(url, output_dir):
    """Download video using yt-dlp with best quality."""
    os.makedirs(output_dir, exist_ok=True)

    # Output template: %(title)s.%(ext)s
    output_template = os.path.join(output_dir, "%(title)s.%(ext)s")

    # Build yt-dlp command
    cmd = [
        "yt-dlp",
        "--no-overwrites",
        "--continue",
        "--format", "bestvideo+bestaudio/best",
        "--output", output_template,
        "--no-warn-on-existing",
        url,
    ]

    print(f"Download URL: {url}")
    print(f"Output directory: {output_dir}\n")

    try:
        result = subprocess.run(cmd, check=True)
        print("\nDownload completed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\nyt-dlp download failed with code {e.returncode}", file=sys.stderr)
        return False
    except FileNotFoundError:
        print("'yt-dlp' not found in PATH.", file=sys.stderr)
        return False


def download_video_with_python_lib(url, output_dir):
    """Download using Python yt-dlp library if available."""
    try:
        from yt_dlp import YoutubeDL

        os.makedirs(output_dir, exist_ok=True)

        ydl_opts = {
            "format": "bestvideo+bestaudio/best",
            "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
            "no_overwrites": True,
            "continuedl": True,
            "quiet": False,
            "no_warnings_on_existing": True,
        }

        print(f"Download URL: {url}")
        print(f"Output directory: {output_dir}\n")

        with YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        print("\nDownload completed successfully!")
        return True
    except ImportError:
        print("yt-dlp Python library not installed.", file=sys.stderr)
        return False
    except Exception as e:
        print(f"yt-dlp library error: {e}", file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Download video from a URL and save to ./raw/ directory.",
        formatter_class=argparse.RawTextHelpFormatter,
    )

    parser.add_argument(
        "url",
        help="Video URL to download (YouTube, TikTok, Instagram, etc.).",
    )

    parser.add_argument(
        "-o",
        "--output-dir",
        default="raw",
        help="Output directory for downloaded videos (default: ./raw)",
    )

    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose output",
    )

    args = parser.parse_args()

    # Get absolute path for output directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(script_dir, args.output_dir)

    # Ensure we're using the full raw path
    if args.output_dir != "raw" and not os.path.isabs(args.output_dir):
        output_dir = os.path.abspath(args.output_dir)

    print(f"Video Download Tool")
    print(f"Output directory: {output_dir}")
    print(f"=" * 40)

    # Try yt-dlp first (handles most platforms well)
    if is_yt_dlp_available():
        print("Using yt-dlp for download...")
        if shutil.which("yt-dlp"):
            success = download_video_yt_dlp(args.url, output_dir)
        else:
            success = download_video_with_python_lib(args.url, output_dir)
        sys.exit(0 if success else 1)

    # Fallback: use Python's urllib
    print("yt-dlp not available, using built-in downloader...")
    print("(Note: This fallback may not work for all platforms)")

    # Try to get a reasonable filename
    try:
        from urllib.parse import urlparse

        parsed = urlparse(args.url)
        url_basename = os.path.basename(parsed.path.split("?")[0])
        if not url_basename or url_basename == "":
            url_basename = "downloaded_video"

        # Try to preserve extension if detected from URL
        output_path = os.path.join(output_dir, url_basename)

    except Exception:
        output_path = os.path.join(output_dir, "downloaded_video")

    success = download_with_python(args.url, output_path)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()