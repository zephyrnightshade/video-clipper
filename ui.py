#!/usr/bin/env python3
"""
ui.py - FastAPI Web UI for Clipper Suite

Web interface for:
- Uploading videos to ./raw/
- Analyzing videos for engagement scoring
- Processing clips with subtitles
- Downloading final exports
"""

import os
import sys
import json
import uuid
import shutil
import threading
import subprocess
import tempfile
from datetime import datetime
from typing import List, Dict, Optional, Any
from pathlib import Path
from dataclasses import dataclass, asdict

from fastapi import FastAPI, Request, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Import local modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

script_dir = os.path.dirname(os.path.abspath(__file__))
raw_dir = os.path.join(script_dir, "raw")
export_dir = os.path.join(script_dir, "export")

# Ensure directories exist
os.makedirs(raw_dir, exist_ok=True)
os.makedirs(export_dir, exist_ok=True)

app = FastAPI(title="Clipper Suite - Video Analysis & Processing",
              description="AI-powered video analysis and subtitle generation")

# Mount static files
app.mount("/static", StaticFiles(directory=os.path.join(script_dir, "static")), name="static")

templates = Jinja2Templates(directory=os.path.join(script_dir, "templates"))

# In-memory job queue
jobs: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()


def get_gemini_api_key() -> Optional[str]:
    """Get Gemini API key from environment."""
    return os.environ.get("GEMINI_API_KEY")


def get_whisper_model() -> str:
    """Get Whisper model from environment."""
    return os.environ.get("WHISPER_MODEL", "base")


def get_whisper_path() -> Optional[str]:
    """Get Whisper binary path from environment."""
    return os.environ.get("WHISPER_CPP_PATH")


def list_videos(directory: str) -> List[Dict[str, Any]]:
    """List video files in directory with metadata."""
    videos = []
    for f in os.listdir(directory):
        filepath = os.path.join(directory, f)
        if os.path.isfile(filepath) and f.lower().endswith(('.mp4', '.mov', '.avi', '.mkv', '.webm')):
            try:
                result = subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=noprint_wrappers=1:nokey=1", filepath],
                    capture_output=True, text=True
                )
                duration = float(result.stdout.strip()) if result.stdout.strip() else 0
            except:
                duration = 0

            videos.append({
                "name": f,
                "path": filepath,
                "size": os.path.getsize(filepath),
                "duration": duration,
                "upload_time": datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat()
            })
    return sorted(videos, key=lambda x: x["upload_time"], reverse=True)


def create_job(video: str, segments: Optional[List] = None, options: Optional[Dict] = None) -> str:
    """Create a new processing job."""
    job_id = str(uuid.uuid4())[:8]
    with jobs_lock:
        jobs[job_id] = {
            "id": job_id,
            "video": video,
            "segments": segments or [],
            "options": options or {},
            "status": "pending",
            "progress": 0,
            "result_path": None,
            "error": None,
            "created_at": datetime.now().isoformat()
        }
    return job_id


def get_job(job_id: str) -> Optional[Dict]:
    """Get job by ID."""
    with jobs_lock:
        return jobs.get(job_id)


def update_job(job_id: str, **kwargs):
    """Update job status."""
    with jobs_lock:
        if job_id in jobs:
            jobs[job_id].update(kwargs)


def run_analysis_job(job_id: str):
    """Run video analysis in background."""
    job = get_job(job_id)
    if not job:
        return

    try:
        update_job(job_id, status="analyzing", progress=10)

        # Import analyze module
        from analyze import analyze_video, VideoSegment

        api_key = get_gemini_api_key()

        # Run analysis
        analysis = analyze_video(job["video"], api_key=api_key)

        segments = []
        for seg in analysis.segments[:5]:  # Top 5 segments
            segments.append(seg.to_dict())

        update_job(job_id, status="complete", progress=100, segments=segments)

    except Exception as e:
        update_job(job_id, status="error", error=str(e))


def run_processing_job(job_id: str):
    """Run video processing in background."""
    import time

    job = get_job(job_id)
    if not job:
        return

    try:
        update_job(job_id, status="processing", progress=20)

        video_path = job["video"]
        segments = job.get("segments", [])
        options = job.get("options", {})

        # Find the best segment or use all
        if segments:
            best = max(segments, key=lambda x: x.get("score", 0))
            start = best.get("start", 0)
            duration = best.get("end", 0) - start
        else:
            from analyze import analyze_video
            api_key = get_gemini_api_key()
            analysis = analyze_video(video_path, api_key=api_key)
            if analysis.best_segment:
                start = analysis.best_segment.start
                duration = analysis.best_segment.end - start
            else:
                start = 0
                duration = min(30, analysis.duration) if analysis.duration else 30

        # Build output filename
        base_name = os.path.basename(video_path)
        name, ext = os.path.splitext(base_name)
        output_name = options.get("output_name", f"{name}_processed{ext}")

        # Step 1: Clip the video
        update_job(job_id, status="clipping", progress=40)

        clip_cmd = [
            sys.executable,
            os.path.join(script_dir, "clip.py"),
            "-i", video_path,
            "-o", os.path.join(export_dir, output_name),
            "-ss", str(start)
        ]

        if duration:
            clip_cmd.extend(["-t", str(duration)])

        aspect_ratio = options.get("aspect_ratio", "9:16")
        if aspect_ratio:
            clip_cmd.extend(["-ar", aspect_ratio])

        volume = options.get("volume", 1.0)
        if volume != 1.0:
            clip_cmd.extend(["-vol", str(volume)])

        fade_out = options.get("fade_out")
        if fade_out:
            clip_cmd.extend(["-fo", str(fade_out)])

        time.sleep(1)  # Simulate processing

        try:
            subprocess.run(clip_cmd, check=True, capture_output=True, timeout=600)
        except subprocess.TimeoutExpired:
            raise RuntimeError("Video clipping timeout")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"Clip failed: {e.stderr.decode() if e.stderr else str(e)}")

        processed_path = os.path.join(export_dir, output_name)

        # Step 2: Add subtitles if requested
        if options.get("subtitles"):
            update_job(job_id, status="adding_subtitles", progress=70)

            subtitle_cmd = [
                sys.executable,
                os.path.join(script_dir, "subtitle.py"),
                processed_path,
                "-o", os.path.join(export_dir, f"{name}_subtitled{ext}"),
                "-s", "auto",
                "-t", "en"
            ]

            whisper_model = get_whisper_model()
            if whisper_model:
                subtitle_cmd.extend(["-m", whisper_model])

            whisper_path = get_whisper_path()
            if whisper_path:
                subtitle_cmd.extend(["-w", whisper_path])

            time.sleep(1)

            try:
                subprocess.run(subtitle_cmd, check=True, capture_output=True, timeout=1200)
            except subprocess.TimeoutExpired:
                raise RuntimeError("Subtitle generation timeout")
            except subprocess.CalledProcessError as e:
                raise RuntimeError(f"Subtitle generation failed: {e.stderr.decode() if e.stderr else str(e)}")

            processed_path = os.path.join(export_dir, f"{name}_subtitled{ext}")

        update_job(job_id, status="complete", progress=100, result_path=processed_path)

    except Exception as e:
        update_job(job_id, status="error", error=str(e))


# ============== Routes ==============

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Dashboard - list videos in raw/ folder."""
    videos = list_videos(raw_dir)
    return templates.TemplateResponse("index.html", {
        "request": request,
        "videos": videos,
        "jobs": [],
        "api_key": bool(get_gemini_api_key()),
        "whisper_available": shutil.which("whisper") is not None or shutil.which("whisper-cpp") is not None
    })


@app.post("/upload")
async def upload_video(request: Request, background_tasks: BackgroundTasks):
    """Upload video file."""
    form = await request.form()
    file = form.get("file")

    if not file:
        return JSONResponse({"error": "No file provided"}, status_code=400)

    # Save file
    content = await file.read()
    filename = os.path.basename(file.filename)
    filepath = os.path.join(raw_dir, f"{uuid.uuid4().hex}_{filename}")

    with open(filepath, "wb") as f:
        f.write(content)

    return {"success": True, "video": {"name": filename, "path": filepath}}


@app.get("/analyze/{video_name}")
async def analyze_video_endpoint(video_name: str):
    """Analyze a video and return segments."""
    video_path = os.path.join(raw_dir, video_name)

    if not os.path.exists(video_path):
        return JSONResponse({"error": "Video not found"}, status_code=404)

    try:
        from analyze import analyze_video
        api_key = get_gemini_api_key()
        analysis = analyze_video(video_path, api_key=api_key)

        segments = []
        for seg in analysis.segments[:5]:
            segments.append(seg.to_dict())

        return {
            "video": video_name,
            "duration": analysis.duration,
            "resolution": analysis.resolution,
            "segments": segments,
            "best_segment": analysis.best_segment.to_dict() if analysis.best_segment else None
        }
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.post("/process")
async def process_video(job_id: str = Form(None), video: str = Form(None),
                       segment: str = Form(None), aspect_ratio: str = Form(None),
                       volume: float = Form(1.0), fade_out: float = Form(None),
                       subtitles: bool = Form(False), output_name: str = Form(None)):
    """Process video with given options."""
    if not job_id:
        job_id = create_job(video, options={
            "aspect_ratio": aspect_ratio or "9:16",
            "volume": volume,
            "fade_out": fade_out,
            "subtitles": subtitles,
            "output_name": output_name
        })

    # Parse segment if provided
    segments = []
    if segment:
        try:
            seg_data = json.loads(segment)
            segments = [seg_data]
        except:
            pass

    update_job(job_id, video=video, segments=segments, options={
        "aspect_ratio": aspect_ratio or "9:16",
        "volume": volume,
        "fade_out": fade_out,
        "subtitles": subtitles,
        "output_name": output_name
    }, status="queued")

    # Run in background
    threading.Thread(target=run_processing_job, args=(job_id,), daemon=True).start()

    return {"job_id": job_id, "status": "queued"}


@app.get("/status/{job_id}")
async def get_status(job_id: str):
    """Get job status."""
    job = get_job(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    return job


@app.get("/export/{filename}")
async def download_export(filename: str):
    """Download exported video."""
    filepath = os.path.join(export_dir, filename)
    if not os.path.exists(filepath):
        return JSONResponse({"error": "File not found"}, status_code=404)
    return FileResponse(filepath, media_type="video/mp4", filename=filename)


@app.get("/raw/{filename}")
async def download_raw(filename: str):
    """Download raw video."""
    filepath = os.path.join(raw_dir, filename)
    if not os.path.exists(filepath):
        return JSONResponse({"error": "File not found"}, status_code=404)
    return FileResponse(filepath)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)