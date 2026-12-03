# Video Tools Suite (`clip.py` + `download.py` + `ai_clip.py`)

A lightweight video toolkit consisting of:
1. **`clip.py`** - Low-RAM video clipper & framer using FFmpeg
2. **`download.py`** - Video downloader for online sources
3. **`ai_clip.py`** - AI-powered automated video processor

---

## Prerequisites

Make sure **Python 3** and **FFmpeg** are installed on your system, then install `yt-dlp` for downloading videos:

### Install FFmpeg:
- **Linux (Ubuntu/Debian)**: `sudo apt update && sudo apt install ffmpeg`
- **macOS (Homebrew)**: `brew install ffmpeg`
- **Windows**: Download from [ffmpeg.org](https://ffmpeg.org/download.html) or install via `winget install ffmpeg`.

### Install yt-dlp (for video downloading):
```bash
pip3 install yt-dlp
```

---

## File Structure

```
Clipper/
├── clip.py          # Videos → Trim, crop, fade audio, adjust volume
├── download.py      # Downloads videos from URLs to ./raw/
├── ai_clip.py       # AI Processor - URL or filename → auto-process → ./export/
├── read.md          # This documentation
├── raw/             # Downloaded videos are saved here
├── export/          # Final processed videos go here
└── ...              
```

---

## ai_clip.py - AI-Powered Video Clipper (NEW!)

The AI processor automatically:
1. Accepts either a **video URL** (downloads it) OR a **filename** (looks in `./raw/`)
2. **Detects** what framing you want from your text (9:16 Reel, Square, Landscape)
3. Processes the video with intelligent presets
4. Saves the final output to `./export/`

### How to Run

```bash
python3 ai_clip.py <name_or_url> [options]
```

---

## Examples

### 1. AI Clip from a YouTube URL
```bash
# AI auto-detects Reel format from keywords
python3 ai_clip.py "download a tiktok reel from https://youtube.com/watch?v=..."

# Output saved to ./export/processed_video.mp4
```

### 2. AI Clip from a Local File Name
Make sure your video is in `./raw/` folder:
```bash
# Process a video already in ./raw/mycat.mp4
python3 ai_clip.py "make a 30 second 9:16 reel of mycat.mp4"

# Specific output name
python3 ai_clip.py "tiktok for mydog.mp4" --output-name dog_reel.mp4
```

### 3. AI Auto-Detect Framing

The AI detects these keywords:

| Keywords | Aspect Ratio |
|---|---|
| `reel`, `tiktok`, `shorts`, `portrait`, `vertical`, `9:16`, `8:9` | 9:16 (Vertical Reels) |
| `square`, `1:1` | 1:1 (Square) |
| `landscape`, `wide`, `16:9` | 16:9 (Widescreen) |

### 4. Full AI Workflow (URL → Download → Edit)

```bash
# Step 1: AI downloads from URL and creates a 9:16 Reel
python3 ai_clip.py "make reel of https://youtube.com/watch?v=abc123 -t 30 -v 0.3 -f 2"

# The file ends up at: ./export/processed_video.mp4
```

### 5. AI with Custom Duration and Volume
```bash
python3 ai_clip.py "convert video.mp4 to 9:16 reel" -t 15 -v 0.5 -f 3
# Creates: ./export/processed_video.mp4 (15s, halved audio, 3s fade)
```

---

## download.py - Video Downloader

Download videos from URLs (YouTube, TikTok, Instagram, etc.) and automatically save to `./raw/` folder.

### How to Run

```bash
python3 download.py <video_url>
```

### Examples

```bash
# Download a YouTube video
python3 download.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

# Download from TikTok or Instagram
python3 download.py "https://www.tiktok.com/@user/video/1234567890"
```

### Options

| Flag | Short | Description | Default |
|---|---|---|---|
| `--output-dir` | `-o` | Output directory for downloaded videos | `raw` |

### Behavior

- Videos are saved to `./raw/` folder automatically (`<script_dir>/raw/`)
- Uses best available quality (`bestvideo+bestaudio/best`)
- Skips partial downloads if file already exists
- If `yt-dlp` isn't installed, falls back to Python's `urllib` (may not work for all platforms)

---

## clip.py - Low-RAM Video Clipper & Framer

A lightweight, efficient Python program to trim videos, adjust audio volume/fade-out, and re-frame videos into social media formats (like **9:16 Instagram Reels / TikTok / YouTube Shorts**) using **center cropping**.

Because this tool leverages `ffmpeg` stream processing, **it uses virtually no system RAM** (~30–50 MB RAM regardless of video size or length) and runs cleanly even on low-spec hardware.

---

## How to Run / Command-Line Options

Run the CLI using `python3 clip.py`:

```bash
python3 clip.py -i <input_video> -o <output_video> [options]
```

### Core Options

| Flag | Short | Description | Example |
|---|---|---|---|
| `--input` | `-i` | Input video file path (Required) | `-i input.mp4` |
| `--output` | `-o` | Output video file path (Required) | `-o output.mp4` |
| `--start` | `-ss` | Start clipping timestamp | `-ss 10` or `-ss 01:15` |
| `--to` | `-to` | End timestamp | `-to 45` or `-to 02:30` |
| `--duration` | `-t` | Duration of the clip (seconds) | `-t 15` or `-t 00:30` |
| `--aspect-ratio` | `-ar` | Center crop to standard ratio or reel format | `-ar 9:16` or `-ar reel` |
| `--volume` | `-vol` | Adjust audio volume multiplier | `-vol 0.3` (30% sound) |
| `--fade-out` | `-fo` | Audio fade out duration at the end (seconds) | `-fo 2.0` (fade out over last 2s) |
| `--scale` | `-s` | Output resolution resize | `-s 1080:1920` |
| `--preset` | | FFmpeg speed preset (`ultrafast`, `veryfast`, `medium`) | `--preset veryfast` |
| `--crf` | | Quality level (0-51, lower is higher quality) | `--crf 23` |

---

## Examples

### 1. Simple Video Clip (Start & End Time)
Clip a video from `00:15` (15 seconds) to `01:00` (60 seconds):
```bash
python3 clip.py -i input.mp4 -o clip.mp4 -ss 00:15 -to 01:00
```

### 2. Clip with Specific Duration
Clip 30 seconds starting from 1 minute in:
```bash
python3 clip.py -i input.mp4 -o clip.mp4 -ss 01:00 -t 30
```

### 3. Convert to 9:16 Reel / TikTok Format (Center Cropped)
Crop the middle of any horizontal (16:9) video into a portrait (9:16) Reel format:
```bash
python3 clip.py -i input.mp4 -o reel.mp4 -ar 9:16
```
*Alternatively, you can use the preset keyword `reel`:*
```bash
python3 clip.py -i input.mp4 -o reel.mp4 -ar reel
```

### 4. Lower Audio Volume & Fade Out Audio at the End
Lower sound volume to 20% (`-vol 0.2`) and add a 3-second audio fade-out (`-fo 3`) at the end of the clip:
```bash
python3 clip.py -i video.mp4 -o output.mp4 -ss 10 -t 20 -vol 0.2 -fo 3
```

### 5. Full Combination (Clip + 9:16 Reel Frame + Lower Sound + Fade Out)
Clip a 15-second snippet starting at 30 seconds, framed in **9:16 Reel format**, lowered audio volume (30%), and a 2-second audio fade out at the end:

```bash
python3 clip.py -i full_video.mp4 -o reel_final.mp4 -ss 30 -t 15 -ar 9:16 -vol 0.3 -fo 2
```

---

## Workflow: Download Then Edit

```bash
# Step 1: Download a video
python3 download.py "https://www.youtube.com/watch?v=..."

# Step 2: Find the downloaded file in ./raw/
# (e.g., video_title.mp4)

# Step 3: Clip and reframe it for Reels
python3 clip.py -i raw/video_title.mp4 -o output_reel.mp4 -ar reel -t 30 -vol 0.5 -fo 2
```

---

## Supported Time Formats

Timestamps can be entered in any of the following formats:
- Seconds: `45`, `90.5`
- Minutes & Seconds (`MM:SS`): `01:30`
- Hours, Minutes & Seconds (`HH:MM:SS`): `01:15:30`

## Supported Framing / Aspect Ratios

- `9:16` or `reel` / `tiktok` / `shorts` (Vertical 9:16)
- `1:1` or `square` (Square 1:1)
- `16:9` or `landscape` (Widescreen 16:9)
- Custom ratio `W:H` (e.g. `4:5`)

---

## Why is it Low RAM?

Unlike Python video editing libraries like MoviePy or OpenCV which load raw video frames into Python memory buffers, `clip.py` streams video data directly through FFmpeg using C pipelines. Python acts only as a light control wrapper, using **less than 50 MB of memory**.