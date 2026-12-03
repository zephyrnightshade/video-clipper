# Project: Video Clipper Suite

## Overview
A lightweight Python video processing toolkit with AI-powered automation. All tools use FFmpeg stream processing for minimal RAM usage (~30-50 MB).

## Files Created

### 1. clip.py
**Low-RAM Video Clipper & Framer using FFmpeg CLI subprocess**

Manual video clipping tool with:
- Precise video clipping (start time, end time / duration)
- Audio volume adjustment and fade out at the end
- Aspect ratio framing (9:16 Reel, 1:1 square, 16:9 landscape) with center cropping
- Fast, stream-based processing with low RAM usage

**Usage:**
```bash
python3 clip.py -i input.mp4 -o output.mp4 [options]
```

**Options:**
- `-ss/--start` - Start timestamp
- `-to/--to` - End timestamp
- `-t/--duration` - Duration in seconds
- `-ar/--aspect-ratio` - Target ratio (9:16, 16:9, 1:1, or reel)
- `-vol/--volume` - Volume multiplier (0.5 = 50%, 0.2 = 20%)
- `-fo/--fade-out` - Audio fade duration (seconds)
- `--preset` - Encoding speed (ultrafast/veryfast/medium)
- `--crf` - Quality level (0-51)

### 2. download.py
**Video Downloader using yt-dlp**

Downloads videos from URLs to ./raw/ folder:
- Supports YouTube, TikTok, Instagram, Vimeo, etc.
- Auto-saves to ./raw/ directory
- Falls back to Python urllib if yt-dlp not installed

**Usage:**
```bash
python3 download.py "https://youtube.com/watch?v=..."
```

### 3. ai_clip.py
**AI-Powered Video Clipper & Processor**

Fully automated video processing:
- Accepts URL (downloads automatically) OR filename (searches ./raw/)
- Auto-detects framing from text keywords:
  - `reel`, `tiktok`, `9:16`, `shorts` → 9:16 vertical
  - `square`, `1:1` → Square format
  - `landscape`, `16:9` → Widescreen
- Processes and saves to ./export/

**Usage:**
```bash
python3 ai_clip.py "make a 30 second 9:16 reel of myvideo.mp4 -t 30 -v 0.3 -f 2"
python3 ai_clip.py "download this tiktok https://..."
```

**Options:**
- `--duration/-t` - Clip duration in seconds
- `--start/-s` - Start time in seconds (default: 0)
- `--volume/-v` - Audio volume multiplier
- `--fade/-f` - Audio fade-out duration (seconds)
- `--output-name/-o` - Output filename

## Directory Structure
```
Clipper/
├── clip.py          # Manual video clip tool
├── download.py      # Video downloader to ./raw/
├── ai_clip.py       # AI automatic processor → ./export/
├── read.md          # Full documentation
├── CLAUDE.md        # This file - project memory
├── raw/             # Downloaded videos
├── export/          # Final processed videos
└── ...              # Other outputs
```

## Prerequisites
- Python 3
- FFmpeg
- yt-dlp: `pip install yt-dlp`

## Full Workflow Example
```bash
# 1. AI auto-download and reframe
python3 ai_clip.py "make a tiktok reel from https://youtube.com/watch?v=... -t 30 -v 0.3 -f 2"
# Result: ./export/processed_video.mp4

# 2. Or manual download then edit
python3 download.py "https://youtube.com/watch?v=..."
python3 clip.py -i raw/video_name.mp4 -o export/output.mp4 -ar 9:16 -t 15
```

## Key Design Decisions
1. **All tools use FFmpeg subprocess** - No external Python video libraries needed, minimal RAM usage
2. **yt-dlp for downloads** - Handles most platforms; fallback to urllib if unavailable
3. **AI uses keyword detection** - Simple, no heavy AI model required