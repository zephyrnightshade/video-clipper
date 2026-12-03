#!/usr/bin/env python3
"""
ai_clip.py - AI-Powered Video Clipper & Processor

This program automatically:
1. Accepts either a video URL or a filename (looks in ./raw/)
2. Processes the video with intelligent presets based on your description
3. Saves the final output to ./export/

Features:
- Detects whether you want Landscape (16:9), Square (1:1), or Portrait/Reel (9:16)
- Handles audio volume control, fade-out, and time clipping
- Fully automated workflow - just tell it what you need!

Usage:
    python3 ai_clip.py <name_or_url> [--output-name name.mp4]
"""

import argparse
import os
import re
import subprocess
import sys


def parse_args():
    parser = argparse.ArgumentParser(
        description="AI-Powered Video Clipper - Tell it what you want, it does the rest!",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="Video URL to download OR filename (searches ./raw/ folder)",
    )
    parser.add_argument(
        "--output-name", "-o",
        default="processed_video.mp4",
        help="Output filename (saved to ./export/). Default: %%(default)s",
    )
    parser.add_argument(
        "--duration", "-t",
        type=float,
        default=None,
        help="Clip duration in seconds (e.g., 30 for 30 seconds)",
    )
    parser.add_argument(
        "--start", "-s",
        type=float,
        default=0.0,
        help="Start time in seconds (default: %%(default)s)",
    )
    parser.add_argument(
        "--volume", "-v",
        type=float,
        default=1.0,
        metavar="MULTIPLIER",
        help="Audio volume multiplier (0.5 = half volume, 0.2 = low audio)",
    )
    parser.add_argument(
        "--fade", "-f",
        type=float,
        default=None,
        metavar="SECONDS",
        help="Audio fade-out duration in seconds (e.g., 2.0 for 2-second fade)",
    )
    return parser.parse_args()


def is_valid_url(source):
    """Check if source looks like a URL."""
    url_pattern = re.compile(
        r'^https?://(www\.|(.*\.)?youtube\.com|youtu\.be|vm\.tiktok\.com|www\.tiktok\.com|'
        r'instagram\.com|www\.instagram\.com|vimeo\.com|twitter\.com|xcom\.com)',
        re.IGNORECASE
    )
    return bool(url_pattern.match(source))


def detect_aspect_ratio(source):
    """
    Analyze the input source text to detect requested aspect ratio.
    Returns: None = use original, "9:16", "1:1", "16:9", or custom ratio
    """
    source_lower = source.lower()

    # Portrait / Reel / TikTok / Shorts keywords
    reel_keywords = ["8:9", "9:16", "reel", "tiktok", "shorts", "portrait", "vertical"]

    # Square keywords
    square_keywords = ["1:1", "square"]

    # Landscape / Widescreen keywords
    landscape_keywords = ["16:9", "landscape", "wide"]

    # Check for explicit ratios
    for match in re.finditer(r'(\d+):(\d+)', source):
        w, h = int(match.group(1)), int(match.group(2))
        if w > 0 and h > 0:
            return f"{w}:{h}"

    # Check for keywords
    for word in reel_keywords:
        if word in source_lower:
            if word.isdigit() or word.replace(":", "").isdigit():
                continue
            return "9:16"

    for word in square_keywords:
        if word in source_lower:
            if word.isdigit() or word.replace(":", "").isdigit():
                continue
            return "1:1"

    for word in landscape_keywords:
        if word in source_lower:
            if word.isdigit() or word.replace(":", "").isdigit():
                continue
            return "16:9"

    return None


def download_video(url, raw_dir):
    """Download video using yt-dlp. Returns path to downloaded file."""
    os.makedirs(raw_dir, exist_ok=True)
    output_template = os.path.join(raw_dir, "%(title)s.%(ext)s")

    cmd = [
        "yt-dlp",
        "--no-overwrites",
        "--continue",
        "--format", "bestvideo+bestaudio/best",
        "--output", output_template,
        "--no-warn-on-existing",
        url,
    ]

    print(f"Downloading from: {url}")
    try:
        subprocess.run(cmd, check=True)
        # Find the downloaded file
        for f in os.listdir(raw_dir):
            filepath = os.path.join(raw_dir, f)
            if os.path.isfile(filepath):
                print(f"Downloaded: {filepath}")
                return filepath
    except subprocess.CalledProcessError as e:
        print(f"yt-dlp download failed: {e}", file=sys.stderr)
        return None

    return None


def find_input_file(name_or_url):
    """
    Resolve the input source:
    - If URL: download it, return path
    - If name: search ./raw/ for matching file
    """
    script_dir = os.path.dirname(os.path.abspath(__file__))
    raw_dir = os.path.join(script_dir, "raw")

    if is_valid_url(name_or_url):
        return download_video(name_or_url, raw_dir)

    # Treat as filename - search in raw/
    safe_name = os.path.basename(name_or_url)
    search_patterns = [
        safe_name,
        safe_name.split("?")[0],  # Remove query params
        safe_name.split("#")[0],  # Remove hash
    ]

    for pattern in search_patterns:
        filepath = os.path.join(raw_dir, pattern)
        if os.path.isfile(filepath):
            print(f"Found input file: {filepath}")
            return filepath

    # Try to find a partial match
    for f in os.listdir(raw_dir):
        if pattern.lower() in f.lower():
            filepath = os.path.join(raw_dir, f)
            if os.path.isfile(filepath):
                print(f"Found matching file: {filepath}")
                return filepath

    print(f"Error: Could not find '{name_or_url}' in ./raw/", file=sys.stderr)
    return None


def clip_video(input_path, output_path, aspect_ratio=None, start=0.0, duration=None,
               volume=1.0, fade_out=None):
    """Run clip.py with the given parameters."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    clip_script = os.path.join(script_dir, "clip.py")

    cmd = ["python3", clip_script, "-i", input_path, "-o", output_path]

    if start != 0.0:
        cmd.extend(["-ss", str(start)])

    if duration is not None:
        cmd.extend(["-t", str(duration)])

    if volume != 1.0:
        cmd.extend(["-vol", str(volume)])

    if fade_out is not None:
        cmd.extend(["-fo", str(fade_out)])

    if aspect_ratio:
        cmd.extend(["-ar", aspect_ratio])

    # Use fast preset for quick processing
    cmd.extend(["--preset", "ultrafast"])

    print(f"\nRunning: {' '.join(cmd)}")
    try:
        subprocess.run(cmd, check=True)
        print(f"Output saved to: {output_path}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"clip.py failed: {e}", file=sys.stderr)
        return False


def main():
    args = parse_args()

    if not args.source:
        print("Usage: python3 ai_clip.py <name_or_url> [options]", file=sys.stderr)
        print("Use --help for more information.", file=sys.stderr)
        sys.exit(1)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    export_dir = os.path.join(script_dir, "export")
    os.makedirs(export_dir, exist_ok=True)

    # Resolve input source
    input_path = find_input_file(args.source)
    if not input_path:
        sys.exit(1)

    # Detect aspect ratio from the prompt
    detected_ratio = detect_aspect_ratio(args.source)

    # Build output path
    output_path = os.path.join(export_dir, args.output_name)

    # Print summary
    print(f"\n{'=' * 50}")
    print("AI Video Clip Configuration")
    print(f"{'=' * 50}")
    print(f"  Input:         {input_path}")
    print(f"  Output:        {output_path}")
    print(f"  Start:         {args.start}s")
    if args.duration:
        print(f"  Duration:      {args.duration}s")
    else:
        print(f"  Duration:      (full video)")
    print(f"  Volume:        {args.volume}x")
    if args.fade_out:
        print(f"  Fade:          {args.fade_out}s")
    if detected_ratio:
        print(f"  Aspect Ratio:  {detected_ratio} (detected)")
    else:
        print(f"  Aspect Ratio:  original (keep original)")
    print(f"{'=' * 50}\n")

    # Run the clip
    success = clip_video(
        input_path=input_path,
        output_path=output_path,
        aspect_ratio=detected_ratio,
        start=args.start,
        duration=args.duration,
        volume=args.volume,
        fade_out=args.fade_out,
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()