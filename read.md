# Video Tools Suite (`clip.py` + `download.py` + `ai_clip.py` + NEW FEATURES)

A lightweight video toolkit consisting of:
1. **`clip.py`** - Low-RAM video clipper & framer using FFmpeg
2. **`download.py`** - Video downloader for online sources
3. **`ai_clip.py`** - AI-powered automated video processor
4. **`analyze.py`** - NEW: Video analyzer for finding high-engagement segments
5. **`subtitle.py`** - NEW: Subtitle generator with word-by-word animated subtitles
6. **`ui.py`** - NEW: Web interface (FastAPI + HTMX)

---

## Prerequisites

This suite is designed for **Linux Mint** with **4GB RAM and an Intel i3 processor** - optimized for low-resource systems.

### Install FFmpeg:
```bash
sudo apt update && sudo apt install ffmpeg
```

### Install Python Packages:
```bash
# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate

# Install required packages
pip install yt-dlp fastapi uvicorn jinja2 httpx python-dotenv python-multipart googletrans==4.0.0rc1
```

### For Subtitles (whisper.cpp - recommended for low RAM):
```bash
# Download whisper.cpp for transcription (local, fast, no API cost)
# Visit: https://github.com/ggerganov/whisper.cpp
# Build with:
cd whisper.cpp
make
# Download a model (base is ideal for 4GB RAM systems):
./models/download-ggml-model.sh base
```

**Note:** whisper.cpp processes audio in **30-second chunks** to minimize memory usage on your 4GB RAM system.

---

## File Structure

```
Clipper/
├── clip.py          # Videos → Trim, crop, fade audio, adjust volume
├── download.py      # Downloads videos from URLs to ./raw/
├── ai_clip.py       # AI Processor - URL or filename → auto-process → ./export/
├── analyze.py       # NEW: Video analyzer - scene detection + engagement scoring
├── subtitle.py      # NEW: Subtitle generator with JA→EN translation
├── ui.py            # NEW: Web interface for upload + analysis + processing
├── .env             # API keys (gitignored)
├── .gitignore       # Updated to exclude .env and CLAUDE.md
├── read.md          # This documentation
├── raw/             # Downloaded videos are saved here
├── export/          # Final processed videos go here
├── templates/       # HTML templates for web UI
│   ├── base.html
│   ├── index.html
│   ├── analyze.html
│   ├── process.html
│   └── result.html
└── static/          # Static assets
    └── style.css
```

---

## Configuration

### .env File Setup

Create a `.env` file in the project root:

```bash
# .env (gitignored)
GEMINI_API_KEY=your_gemini_api_key_here
WHISPER_MODEL=base  # tiny, base, small, medium, large
WHISPER_CPP_PATH=/usr/local/bin/whisper  # optional
OPENAI_API_KEY=your_openai_key_here  # optional
```

Get your Gemini API key from: https://makersuite.google.com/app/apikey

---

## Web UI (ui.py)

### How to Start the Web UI

```bash
cd /path/to/Clipper
source venv/bin/activate
python3 ui.py
```

Then open http://localhost:8000 in your browser.

### Features

- **Dashboard**: View all videos in `./raw/` folder
- **Upload**: Drag-and-drop or file picker to upload videos
- **Analyze**: Run AI analysis to find high-engagement segments
- **Process**: Select segments, choose options (aspect ratio, subtitles), generate final video
- **Results**: Preview and download your processed video

### UI Controls

| Feature | Description |
|---------|-------------|
| Upload Video | Drag file to dropzone or click to browse |
| Analyze | Run engagement analysis on video |
| Select Segment | Click on a segment card to select it |
| Aspect Ratio | Choose 9:16 (Reel), 1:1 (Square), or 16:9 (Landscape) |
| Volume | Slider to adjust audio volume (0.1-2.0) |
| Fade Out | Audio fade-out duration in seconds |
| Subtitles | Enable animated word-by-word subtitles (JA→EN) |

---

## analyze.py - Video Analyzer

Identifies high-engagement video segments using:
1. **Scene Detection** - FFmpeg `select='gt(scene,0.4)'` to find scene boundaries
2. **Audio Energy Analysis** - Loudness and speech density detection
3. **Motion Detection** - Frame difference scoring for activity
4. **Gemini AI** - Content analysis for hook potential and viral potential

### How to Run (CLI)

```bash
python3 analyze.py <video_file> [--json]
```

### Options

| Flag | Description | Default |
|------|-------------|---------|
| video | Path to video file (required) | - |
| --api-key | Gemini API key (uses env var if not provided) | GEMINI_API_KEY |
| --json | Output results as JSON | False |

### Output Format

```json
{
  "video_path": "raw/video.mp4",
  "duration": 120.5,
  "resolution": "1920x1080",
  "fps": 30.0,
  "total_scenes": 5,
  "segments": [
    {
      "start": 10.5,
      "end": 25.3,
      "score": 85.2,
      "reason": "Scene change + high audio energy",
      "suggested_aspect_ratio": "9:16",
      "confidence": 0.9
    }
  ],
  "best_segment": {
    "start": 15.0,
    "end": 30.0,
    "score": 92.5
  }
}
```

### Integration with Processing Pipeline

```python
from analyze import analyze_video
from clip import build_ffmpeg_command

# Analyze video
analysis = analyze_video("raw/video.mp4", api_key="your_gemini_key")

# Get best segment
best = analysis.best_segment
duration = best.end - best.start

# Build clip command
cmd = build_ffmpeg_command({
    'input': 'raw/video.mp4',
    'output': 'export/best_clip.mp4',
    'start': best.start,
    'duration': duration,
    'aspect_ratio': best.suggested_aspect_ratio,
    'volume': 1.0,
    'fade_out': 2.0,
    'preset': 'veryfast',
    'crf': 23
})
```

---

## subtitle.py - Subtitle Generator

Generates animated word-by-word subtitles for reels:
1. **Transcription** - Uses whisper.cpp (local, fast, no API cost) or Whisper API
2. **Translation** - Japanese→English via Gemini or googletrans
3. **Rendering** - ASS subtitle format with karaoke-style animation
4. **Burn-in** - Hardcoded into video using FFmpeg

### How to Run (CLI)

```bash
python3 subtitle.py <video_file> [-o output.mp4] [--model base]
```

### Options

| Flag | Short | Description | Default |
|------|-------|-------------|---------|
| video | - | Input video file | (required) |
| --output | -o | Output video path | input_subtitled.mp4 |
| --source-lang | -s | Source language (auto, ja, en) | auto |
| --target-lang | -t | Target language (en, ja) | en |
| --model | -m | Whisper model (tiny, base, small, medium, large) | base |
| --whisper-path | -w | Path to whisper binary | PATH |

### Features

- **Word-by-word animation**: Subtitles appear word by word with pop-in effect
- **Lower third positioning**: Subtitles appear in lower third (not middle, not bottom)
- **Karaoke style**: Current word highlighted while others fade
- **Multi-language support**: Automatic language detection, JA↔EN translation
- **Low RAM**: Processes audio in 30-second chunks

### Examples

```bash
# Generate subtitles for Japanese video
python3 subtitle.py "raw/japanese_video.mp4" -o "export/subtitled.mp4"

# Use specific whisper model
python3 subtitle.py "video.mp4" -m small

# Translate English to Japanese
python3 subtitle.py "video.mp4" -s en -t ja

# Full pipeline: clip then subtitle
python3 clip.py -i raw/video.mp4 -o export/clip.mp4 -t 30 -ar 9:16
python3 subtitle.py "export/clip.mp4" -o "export/final_reel.mp4"
```

### ASS Subtitle Format

The subtitles use ASS (Advanced SubStation Alpha) format for rich styling:

```
[V4+ Styles]
Style: Default,Fira Code,48,&H000000,&HFFFFFF,&H000000,&H80000000,-1,0,0,0,100,100,2,0,1,2,2,2,10,10,40,1

[Events]
Dialogue: 0,0:00:01.00,0:00:03.00,Default,,0,0,0,\NFirst line of subtitle
```

---

## Full Workflow Example

### Web UI Flow
```
1. Upload video via drag-and-drop
2. Click "Analyze" → wait for results
3. Select best segment (highest score)
4. Choose options: 9:16 aspect ratio, volume 0.3, add subtitles
5. Click "Generate" → real-time progress
6. Download final video
```

### CLI Flow
```bash
# 1. Analyze video
python3 analyze.py "raw/myvideo.mp4"

# 2. Get best segment from output (e.g., 15.0s - 35.0s)

# 3. Clip to segment
python3 clip.py -i raw/myvideo.mp4 -o export/clip.mp4 -ss 15 -t 20 -ar 9:16

# 4. Add subtitles
python3 subtitle.py "export/clip.mp4" -o "export/final_reel.mp4"

# 5. Result: export/final_reel.mp4 with animated subtitles
```

### Complete Automation
```bash
# All in one using AI processor
python3 ai_clip.py "make a 30 second 9:16 reel of myvideo.mp4 -t 30 -v 0.3 -f 2"
```

---

## API Endpoints (Web UI)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | / | Dashboard - list videos |
| POST | /upload | Upload video file |
| GET | /analyze/{filename} | Analyze video, return segments |
| POST | /process | Process video with options |
| GET | /status/{job_id} | Get job status (polling) |
| GET | /export/{filename} | Download processed video |
| GET | /raw/{filename} | Download raw video |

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

## System Requirements

This toolkit is optimized for **low-resource systems**:

| Component | RAM Usage |
|-----------|-----------|
| clip.py, download.py, ai_clip.py, analyze.py | ~30-50 MB (FFmpeg stream processing) |
| subtitle.py (whisper.cpp) | 30-second chunks for 4GB RAM compatibility |
| Web UI (FastAPI) | Minimal overhead, lightweight |

**Your System:** Linux Mint, 4GB RAM, Intel i3 - All tools will run efficiently.

---

## Troubleshooting

### Video not found in raw/
- Ensure video file is in `./raw/` directory
- Check file extension is supported (MP4, MOV, AVI, MKV, WEBM)

### whisper.cpp not found
- Install whisper.cpp from https://github.com/ggerganov/whisper.cpp
- Set `WHISPER_CPP_PATH` in `.env` or pass `-w` flag

### Gemini API error
- Get API key from https://makersuite.google.com/app/apikey
- Set `GEMINI_API_KEY` in `.env`

### Transcription timeout
- Try smaller model (`tiny` instead of `large`)
- Reduce chunk size by modifying the code
- Check audio extraction worked correctly