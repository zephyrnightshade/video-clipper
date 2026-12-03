#!/usr/bin/env python3
"""
clip.py - Low-RAM Video Clipper & Framer using FFmpeg CLI subprocess.

Features:
- Precise video clipping (start time, end time / duration)
- Audio volume adjustment and fade out at the end
- Aspect ratio framing (e.g. 9:16 portrait reel, 1:1 square, 16:9 landscape, 4:5 vertical) with center cropping
- Fast, stream-based processing with low RAM usage (FFmpeg handles stream processing)
"""

import argparse
import os
import re
import subprocess
import sys


def parse_time(time_str):
    """
    Parse a time string into seconds.
    Supported formats:
    - Seconds as float/int: "45", "90.5"
    - MM:SS or MM:SS.sss: "01:30", "01:30.5"
    - HH:MM:SS or HH:MM:SS.sss: "01:15:30", "00:01:30.5"
    Returns float or None.
    """
    if time_str is None:
        return None

    time_str = str(time_str).strip()
    if not time_str:
        return None

    # Standard seconds format
    if re.match(r"^\d+(\.\d+)?$", time_str):
        return float(time_str)

    # MM:SS or HH:MM:SS format
    parts = time_str.split(":")
    try:
        if len(parts) == 2:
            minutes, seconds = parts
            return float(minutes) * 60 + float(seconds)
        elif len(parts) == 3:
            hours, minutes, seconds = parts
            return float(hours) * 3600 + float(minutes) * 60 + float(seconds)
        else:
            raise ValueError(f"Invalid time format: '{time_str}'")
    except ValueError as e:
        raise argparse.ArgumentTypeError(
            f"Invalid time format: '{time_str}'. Use seconds (e.g. 90, 45.5), MM:SS (e.g. 01:30), or HH:MM:SS (e.g. 01:15:30)."
        ) from e


def get_video_duration(input_path):
    """Fetch total video duration in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        input_path,
    ]
    try:
        output = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode().strip()
        return float(output)
    except (subprocess.CalledProcessError, ValueError):
        return None


def parse_aspect_ratio(aspect_str):
    """
    Parse preset or custom ratio W:H into numerical float ratio (width / height).
    Examples: "9:16", "reel", "16:9", "1:1", "4:5"
    """
    if not aspect_str:
        return None

    aspect_str = aspect_str.lower().strip()
    presets = {
        "reel": (9, 16),
        "shorts": (9, 16),
        "tiktok": (9, 16),
        "portrait": (9, 16),
        "square": (1, 1),
        "landscape": (16, 9),
    }

    if aspect_str in presets:
        w, h = presets[aspect_str]
        return w / h

    if ":" in aspect_str:
        parts = aspect_str.split(":")
        if len(parts) == 2:
            try:
                w, h = float(parts[0]), float(parts[1])
                if w > 0 and h > 0:
                    return w / h
            except ValueError:
                pass

    raise argparse.ArgumentTypeError(
        f"Invalid aspect ratio format: '{aspect_str}'. Use standard ratios like '9:16', '16:9', '1:1', or preset names like 'reel', 'square', 'landscape'."
    )


def build_ffmpeg_command(args):
    """Construct the ffmpeg command string list based on arguments."""
    cmd = ["ffmpeg", "-y"]

    # Input file
    cmd.extend(["-i", args.input])

    # Time Clipping parameters (-ss before input for fast seek, but after input when filters are combined)
    # Using -ss after -i with video filters ensures exact frame accuracy
    if args.start is not None:
        cmd.extend(["-ss", str(args.start)])

    if args.to is not None:
        cmd.extend(["-to", str(args.to)])
    elif args.duration is not None:
        cmd.extend(["-t", str(args.duration)])

    video_filters = []
    audio_filters = []

    # Aspect ratio crop filter (Center crop)
    target_ratio = parse_aspect_ratio(args.aspect_ratio) if args.aspect_ratio else None
    if target_ratio is not None:
        # Filter expression:
        # crop='if(gte(a,{r}), ih*{r}, iw)':'if(gte(a,{r}), ih, iw/{r})':'(iw-ow)/2':'(ih-oh)/2'
        # This crops the center of the screen based on whether the original ratio is wider or taller than target
        crop_expr = (
            f"crop='if(gte(a,{target_ratio:.6f}), ih*{target_ratio:.6f}, iw)':"
            f"'if(gte(a,{target_ratio:.6f}), ih, iw/{target_ratio:.6f})':"
            f"'(iw-ow)/2':'(ih-oh)/2'"
        )
        video_filters.append(crop_expr)

    # Resolution scaling (optional)
    if args.scale:
        video_filters.append(f"scale={args.scale}")

    # Audio Volume
    if args.volume != 1.0:
        audio_filters.append(f"volume={args.volume}")

    # Audio Fade Out
    if args.fade_out is not None and args.fade_out > 0:
        # Determine clip duration to compute start of fade out
        clip_duration = None
        if args.duration is not None:
            clip_duration = args.duration
        elif args.start is not None and args.to is not None:
            clip_duration = args.to - args.start
        else:
            total_dur = get_video_duration(args.input)
            if total_dur is not None:
                start_sec = args.start if args.start is not None else 0
                clip_duration = total_dur - start_sec

        if clip_duration is not None and clip_duration > args.fade_out:
            fade_start = clip_duration - args.fade_out
            audio_filters.append(f"afade=t=out:st={fade_start:.2f}:d={args.fade_out}")
        else:
            print(f"Warning: Fade out duration ({args.fade_out}s) is longer than clip duration. Skipping fade out.")

    # Apply video filters
    if video_filters:
        cmd.extend(["-vf", ",".join(video_filters)])

    # Apply audio filters
    if audio_filters:
        cmd.extend(["-af", ",".join(audio_filters)])

    # Re-encode video and audio codecs (fast presets)
    cmd.extend([
        "-c:v", "libx264",
        "-preset", args.preset,
        "-crf", str(args.crf),
        "-c:a", "aac",
        "-b:a", "192k",
    ])

    # Output file
    cmd.append(args.output)
    return cmd


def main():
    parser = argparse.ArgumentParser(
        description="Low-RAM Video Clipper & Framer - Trim videos, adjust audio volume/fade, and crop center to 9:16 Reel format or other aspect ratios.",
        formatter_class=argparse.RawTextHelpFormatter,
    )

    parser.add_argument("-i", "--input", required=True, help="Path to input video file.")
    parser.add_argument("-o", "--output", required=True, help="Path to output clipped video file.")

    # Time trimming options
    time_group = parser.add_argument_group("Time Clipping Options")
    time_group.add_argument(
        "-ss", "--start", type=parse_time, help="Start time (seconds e.g. 10.5, MM:SS e.g. 01:30, or HH:MM:SS)."
    )
    time_group.add_argument(
        "-to", "--to", type=parse_time, help="End time timestamp (e.g. 45, 02:15, 01:00:00)."
    )
    time_group.add_argument(
        "-t", "--duration", type=parse_time, help="Duration of clip in seconds or MM:SS format."
    )

    # Framing / Aspect ratio options
    frame_group = parser.add_argument_group("Framing / Aspect Ratio Options (Center Cropped)")
    frame_group.add_argument(
        "-ar", "--aspect-ratio",
        help=(
            "Aspect ratio for center cropping. Options:\n"
            "  - '9:16' or 'reel' (Reels / TikTok / Shorts)\n"
            "  - '1:1' or 'square'\n"
            "  - '16:9' or 'landscape'\n"
            "  - Custom format 'W:H' (e.g., '4:5')"
        ),
    )
    frame_group.add_argument(
        "-s", "--scale",
        help="Optional resize output (e.g., '1080:1920', '720:1280', '-1:1080')."
    )

    # Audio options
    audio_group = parser.add_argument_group("Audio Options")
    audio_group.add_argument(
        "-vol", "--volume", type=float, default=1.0,
        help="Audio volume multiplier (e.g., 0.5 for half volume, 0.2 for low audio, 1.5 for louder). Default: 1.0"
    )
    audio_group.add_argument(
        "-fo", "--fade-out", type=float, default=None,
        help="Duration of audio fade-out at the end of the clip in seconds (e.g., 2.0)."
    )

    # Encoding speed & quality
    encode_group = parser.add_argument_group("Encoding Options")
    encode_group.add_argument(
        "--preset", default="veryfast",
        choices=["ultrafast", "superfast", "veryfast", "faster", "fast", "medium"],
        help="FFmpeg encoding preset. 'veryfast' or 'ultrafast' uses minimal CPU/RAM. Default: 'veryfast'."
    )
    encode_group.add_argument(
        "--crf", type=int, default=23,
        help="Video quality (Constant Rate Factor 0-51). Lower is better quality. Default: 23."
    )

    args = parser.parse_args()

    # Validate input file existence
    if not os.path.isfile(args.input):
        print(f"Error: Input video file '{args.input}' not found.", file=sys.stderr)
        sys.exit(1)

    if args.to is not None and args.duration is not None:
        print("Error: Specify either --to or --duration, not both.", file=sys.stderr)
        sys.exit(1)

    cmd = build_ffmpeg_command(args)

    print("Running FFmpeg processing...")
    print(f"Command: {' '.join(cmd)}\n")

    try:
        subprocess.run(cmd, check=True)
        print(f"\nSuccessfully saved clipped video to: {args.output}")
    except subprocess.CalledProcessError as e:
        print(f"\nFFmpeg process failed with exit code {e.returncode}.", file=sys.stderr)
        sys.exit(e.returncode)
    except FileNotFoundError:
        print("Error: 'ffmpeg' binary not found. Please install ffmpeg on your system.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
