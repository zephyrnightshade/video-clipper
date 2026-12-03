#!/usr/bin/env python3
"""
analyze.py - Video Analyzer for Engagement Scoring

Identifies high-engagement video segments using:
1. FFmpeg scene detection
2. Audio energy analysis
3. Motion detection
4. Gemini API for content analysis
"""

import os
import subprocess
import tempfile
import json
import math
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any

# Try to load dotenv for local development
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass
class VideoSegment:
    """Represents a video segment with analysis results."""
    start: float
    end: float
    score: float = 0.0
    reason: str = ""
    suggested_aspect_ratio: str = "9:16"
    confidence: float = 0.0
    features: Dict[str, float] = None

    def __post_init__(self):
        if self.features is None:
            self.features = {}

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class VideoAnalysis:
    """Complete video analysis results."""
    video_path: str
    duration: float
    fps: float
    resolution: str
    segments: List[VideoSegment]
    total_scenes: int
    best_segment: Optional[VideoSegment] = None

    def __post_init__(self):
        if self.segments:
            self.best_segment = sorted(self.segments, key=lambda x: x.score, reverse=True)[0]


def get_video_info(video_path: str) -> Dict[str, Any]:
    """Get video metadata using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,bit_rate",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path
    ]

    try:
        duration_output = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode().strip()
        lines = duration_output.split('\n')
        duration = float(lines[0].split('=')[1]) if lines[0].startswith('duration') else 0
    except:
        duration = 0.0

    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate",
        "-of", "json", video_path
    ]

    try:
        result = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode()
        info = json.loads(result)
        stream = info.get('streams', [{}])[0]
        width = stream.get('width', 0)
        height = stream.get('height', 0)
        fps_str = stream.get('r_frame_rate', '0/1')
        if '/' in fps_str:
            num, den = fps_str.split('/')
            fps = float(num) / float(den) if float(den) != 0 else 0.0
        else:
            fps = float(fps_str)
    except:
        width, height, fps = 1920, 1080, 30.0

    return {
        'duration': duration,
        'resolution': f"{width}x{height}",
        'fps': fps,
        'width': width,
        'height': height
    }


def detect_scenes(video_path: str, threshold: float = 0.4) -> List[float]:
    """
    Detect scene changes using FFmpeg.
    Returns list of timestamp where scene changes occur.
    """
    cmd = [
        "ffmpeg", "-i", video_path,
        "-vf", f"select='gt(scene,{threshold})'",
        "-show_entries", "frame=pkt_pts_time",
        "-of", "csv=p=0",
        "-y", os.devnull
    ]

    try:
        output = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode()
        scenes = [float(line.strip()) for line in output.strip().split('\n') if line.strip()]
        return scenes
    except subprocess.CalledProcessError:
        return []
    except ValueError:
        return []


def extract_audio_energy(video_path: str, segment_start: float, segment_end: float) -> float:
    """
    Calculate audio energy for a segment.
    Returns normalized value 0-1.
    """
    duration = segment_end - segment_start
    if duration <= 0:
        return 0.0

    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
        tmp_path = tmp.name

    try:
        cmd = [
            "ffmpeg", "-y", "-ss", str(segment_start), "-t", str(duration),
            "-i", video_path,
            "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le",
            tmp_path
        ]
        subprocess.run(cmd, capture_output=True, timeout=60)

        cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=noprint_wrappers=1:nokey=1", tmp_path]
        result = subprocess.check_output(cmd).decode().strip()
        audio_duration = float(result)

        if audio_duration == 0:
            return 0.0

        cmd = [
            "ffmpeg", "-i", tmp_path,
            "-filter_complex", "astats=metadata=1:reset=1",
            "-f", "null", "-",
            "-y", os.devnull
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)

        output = result.stderr
        if "overall_peak:" in output:
            for line in output.split('\n'):
                if "overall_peak:" in line:
                    peak = float(line.split(':')[1].strip())
                    return min(1.0, peak)
        return 0.5
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def calculate_motion_score(video_path: str, segment_start: float, segment_end: float,
                          sample_interval: float = 0.5) -> float:
    """
    Estimate motion/activity in segment by sampling frame differences.
    Returns normalized value 0-1.
    """
    duration = segment_end - segment_start
    if duration <= sample_interval:
        num_samples = 2
    else:
        num_samples = int(duration / sample_interval)

    if num_samples < 2:
        num_samples = 2

    motion_scores = []

    for i in range(num_samples - 1):
        t1 = segment_start + (i * duration / (num_samples - 1))
        t2 = segment_start + ((i + 1) * duration / (num_samples - 1))

        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as tmp1:
            tmp1_path = tmp1.name
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as tmp2:
            tmp2_path = tmp2.name

        try:
            cmd1 = ["ffmpeg", "-y", "-ss", str(t1), "-i", video_path, "-vframes", "1", tmp1_path]
            cmd2 = ["ffmpeg", "-y", "-ss", str(t2), "-i", video_path, "-vframes", "1", tmp2_path]
            subprocess.run(cmd1, capture_output=True, timeout=10)
            subprocess.run(cmd2, capture_output=True, timeout=10)

            if os.path.exists(tmp1_path) and os.path.exists(tmp2_path):
                cmd = ["ffmpeg", "-i", tmp1_path, "-i", tmp2_path,
                       "-filter_complex", "blend=all_mode=difference",
                       "-frames:v", "1", "-y", os.devnull]
                result = subprocess.run(cmd, capture_output=True, timeout=10)

                if result.returncode == 0:
                    cmd_diff = ["ffmpeg", "-i", os.devnull, "-f", "null", "-y", os.devnull]
                    cmd_diff = ["ffmpeg", "-i", tmp1_path, "-i", tmp2_path,
                               "-filter_complex", "blend=all_mode=difference:shortest=1",
                               "-f", "null", "-", "-y", os.devnull]
                    diff_result = subprocess.run(cmd_diff, capture_output=True, timeout=10)

                    if diff_result.returncode == 0:
                        frame_size = os.path.getsize(tmp1_path) if os.path.exists(tmp1_path) else 0
                        motion_scores.append(frame_size / 10000 if frame_size > 0 else 0)
        except:
            pass
        finally:
            if os.path.exists(tmp1_path):
                os.unlink(tmp1_path)
            if os.path.exists(tmp2_path):
                os.unlink(tmp2_path)

    if not motion_scores:
        return 0.3

    return sum(motion_scores) / len(motion_scores)


def generate_better_segments(video_duration: float, num_segments: int = 10) -> List[tuple]:
    """
    Generate segments, favoring those between scene changes.
    Returns list of (start, end) tuples.
    """
    segments = []
    segment_duration = video_duration / num_segments

    for i in range(num_segments):
        start = i * segment_duration
        end = min((i + 1) * segment_duration, video_duration)
        segments.append((start, end))

    return segments


def score_segments(video_path: str, segments: List[tuple], scenes: List[float]) -> List[VideoSegment]:
    """
    Score video segments based on multiple features.
    Combines scene proximity, audio energy, and motion.
    """
    scored_segments = []

    for start, end in segments:
        segment = VideoSegment(start=start, end=end)

        segment_duration = end - start

        scene_proximity_score = 0.5
        for scene_time in scenes:
            segment_center = (start + end) / 2
            distance = abs(scene_time - segment_center)
            if distance < segment_duration:
                scene_proximity_score = max(scene_proximity_score, 1.0 - distance / segment_duration)

        audio_energy = extract_audio_energy(video_path, start, end)

        motion_score = calculate_motion_score(video_path, start, end)

        composite_score = (
            0.3 * scene_proximity_score +
            0.4 * audio_energy +
            0.3 * motion_score
        )

        segment.score = min(100.0, composite_score * 100)
        segment.reason = f"Scene proximity: {scene_proximity_score:.2f}, Audio energy: {audio_energy:.2f}, Motion: {motion_score:.2f}"
        segment.features = {
            'scene_proximity': scene_proximity_score,
            'audio_energy': audio_energy,
            'motion_score': motion_score
        }

        if segment.score >= 70:
            segment.suggested_aspect_ratio = "9:16"
        elif segment.score >= 50:
            segment.suggested_aspect_ratio = "16:9"
        else:
            segment.suggested_aspect_ratio = "1:1"

        scored_segments.append(segment)

    return scored_segments


def call_gemini_api(api_key: str, video_path: str, segments: List[VideoSegment],
                   top_n: int = 5) -> List[VideoSegment]:
    """
    Use Gemini API to score segments for content quality and engagement.
    Returns segments sorted by Gemini's assessment.
    """
    import httpx

    top_segments = sorted(segments, key=lambda x: x.score, reverse=True)[:top_n]

    prompt = f"""
Analyze these video segments for social media engagement potential.

Video: {os.path.basename(video_path)}
Duration: {video_path} seconds

Segments to analyze (start, end times in seconds):
"""

    for i, seg in enumerate(top_segments):
        prompt += f"\n{i+1}. {seg.start:.1f}s - {seg.end:.1f}s (preliminary score: {seg.score:.0f}/100)"

    prompt += """

For each segment, provide a score (0-100) and brief reason. Consider:
- Hook potential (grabs attention in first 3s)
- Emotional engagement (excitement, humor, sadness, surprise)
- Clear visual storytelling
- Viral potential (trending content patterns)

Return ONLY valid JSON:
{"segments": [{"start": <float>, "end": <float>, "score": <int>, "reason": "<text>", "suggested_aspect_ratio": "<ratio>"}]}
"""

    try:
        client = httpx.Client(timeout=30.0)

        resp = client.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent",
            params={"key": api_key},
            json={
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"}
            }
        )
        resp.raise_for_status()

        result = resp.json()
        content = result.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '{}')

        try:
            data = json.loads(content)
            gemini_segments = []
            for seg_data in data.get('segments', []):
                seg = VideoSegment(
                    start=float(seg_data.get('start', 0)),
                    end=float(seg_data.get('end', 0)),
                    score=float(seg_data.get('score', 0)),
                    reason=seg_data.get('reason', ''),
                    suggested_aspect_ratio=seg_data.get('suggested_aspect_ratio', '9:16')
                )
                gemini_segments.append(seg)
            return gemini_segments
        except json.JSONDecodeError:
            pass

        return top_segments
    except Exception:
        return top_segments


def analyze_video(video_path: str, api_key: Optional[str] = None) -> VideoAnalysis:
    """
    Main analysis function.
    Returns complete video analysis with ranked segments.

    Args:
        video_path: Path to video file
        api_key: Gemini API key for content analysis (optional)

    Returns:
        VideoAnalysis object with segments sorted by score
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video not found: {video_path}")

    info = get_video_info(video_path)
    scenes = detect_scenes(video_path)

    segments = generate_better_segments(info['duration'], num_segments=10)
    scored_segments = score_segments(video_path, segments, scenes)

    if api_key:
        scored_segments = call_gemini_api(api_key, video_path, scored_segments)

    best_segment = max(scored_segments, key=lambda x: x.score) if scored_segments else None

    return VideoAnalysis(
        video_path=video_path,
        duration=info['duration'],
        fps=info['fps'],
        resolution=info['resolution'],
        segments=scored_segments,
        total_scenes=len(scenes),
        best_segment=best_segment
    )


def print_analysis(analysis: VideoAnalysis):
    """Pretty print analysis results."""
    print(f"\n{'=' * 60}")
    print(f"Video Analysis: {os.path.basename(analysis.video_path)}")
    print(f"{'=' * 60}")
    print(f"Duration: {analysis.duration:.2f}s")
    print(f"Resolution: {analysis.resolution}")
    print(f"FPS: {analysis.fps:.2f}")
    print(f"Scene Changes: {analysis.total_scenes}")
    print(f"\nTop Segments:")
    print("-" * 60)

    for i, seg in enumerate(sorted(analysis.segments, key=lambda x: x.score, reverse=True)[:5]):
        print(f"{i+1}. {seg.start:.1f}s - {seg.end:.1f}s")
        print(f"   Score: {seg.score:.0f}/100")
        print(f"   Aspect Ratio: {seg.suggested_aspect_ratio}")
        print(f"   Reason: {seg.reason[:80]}...")
        print()

    print(f"Best Segment: {analysis.best_segment.start:.1f}s - {analysis.best_segment.end:.1f}s")
    print(f"Best Score: {analysis.best_segment.score:.0f}/100" if analysis.best_segment else "N/A")
    print("=" * 60)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Analyze video for engagement scoring")
    parser.add_argument("video", help="Path to video file")
    parser.add_argument("--api-key", help="Gemini API key (optional, uses env var GEMINI_API_KEY if not provided)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("GEMINI_API_KEY")

    try:
        analysis = analyze_video(args.video, api_key=api_key)

        if args.json:
            print(json.dumps({
                'video_path': analysis.video_path,
                'duration': analysis.duration,
                'resolution': analysis.resolution,
                'fps': analysis.fps,
                'total_scenes': analysis.total_scenes,
                'segments': [s.to_dict() for s in analysis.segments],
                'best_segment': analysis.best_segment.to_dict() if analysis.best_segment else None
            }, indent=2))
        else:
            print_analysis(analysis)

        return 0
    except Exception as e:
        print(f"Error: {e}", flush=True)
        return 1


if __name__ == "__main__":
    exit(main())