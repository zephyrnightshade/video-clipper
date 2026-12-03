#!/usr/bin/env python3
"""
subtitle.py - Subtitle Generator with Reel-Style Animated Subtitles

Features:
1. Transcribe audio using whisper.cpp (local, fast, supports JA/EN)
2. Translate Japanese→English via Gemini or googletrans
3. Render reel-style word-by-word animated subtitles
4. Burn subtitles into video using FFmpeg

Requirements:
- whisper.cpp binary (see https://github.com/ggerganov/whisper.cpp)
- FFmpeg with drawtext filter
- Gemini API key or googletrans for translation
"""

import os
import subprocess
import tempfile
import json
import re
import shutil
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass
class TranscriptionSegment:
    """A transcribed segment with timing."""
    start: float
    end: float
    text: str
    detected_language: str = "en"


@dataclass
class SubtitledVideo:
    """Result of subtitle generation."""
    input_path: str
    output_path: str
    segments: List[TranscriptionSegment]
    srt_content: str
    ass_content: str


def check_whisper_cpp(whisper_path: Optional[str] = None) -> Optional[str]:
    """Check if whisper.cpp is available. Returns path to binary or None."""
    if whisper_path and os.path.exists(whisper_path):
        return whisper_path

    # Common locations
    common_paths = [
        "/usr/local/bin/whisper",
        "/usr/local/bin/whisper-cpp",
        "/usr/bin/whisper",
        "./whisper",
        "./whisper.exe",
    ]

    for path in common_paths:
        if os.path.exists(path) or shutil.which(path.split('/')[-1]):
            return path.split('/')[-1]

    # Check PATH
    which_result = shutil.which("whisper") or shutil.which("whisper-cpp")
    return which_result


def extract_audio(video_path: str, output_path: str) -> bool:
    """Extract audio from video to WAV file."""
    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le",
        output_path
    ]

    try:
        subprocess.run(cmd, capture_output=True, timeout=120)
        return True
    except subprocess.TimeoutExpired:
        return False
    except Exception:
        return False


def transcribe_with_whisper_cpp(audio_path: str, model: str = "base",
                                whisper_path: Optional[str] = None) -> List[TranscriptionSegment]:
    """
    Transcribe audio using whisper.cpp.

    Args:
        audio_path: Path to audio file
        model: Whisper model size (tiny, base, small, medium, large)
        whisper_path: Path to whisper binary

    Returns:
        List of transcription segments with timing
    """
    wh_path = check_whisper_cpp(whisper_path)
    if not wh_path:
        raise RuntimeError("whisper.cpp not found. Install from https://github.com/ggerganov/whisper.cpp")

    # Use -otsv for timestamped output
    output_file = audio_path.replace('.wav', '.txt')

    cmd = [
        wh_path,
        "-m", f"models/{model}.bin",
        "-f", audio_path,
        "-otsv",  # Output as timestamped SV
        "--no-tqdm",
        "-ngl", "0"  # CPU only (set higher for GPU)
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)

        segments = []
        for line in result.stdout.strip().split('\n'):
            if '\t' in line:
                parts = line.split('\t')
                if len(parts) >= 3:
                    try:
                        start = float(parts[0].split('-')[0])
                        end = float(parts[0].split('-')[1])
                        text = parts[2].strip()
                        segments.append(TranscriptionSegment(
                            start=start,
                            end=end,
                            text=text
                        ))
                    except (ValueError, IndexError):
                        continue

        return segments if segments else []
    except subprocess.TimeoutExpired:
        raise RuntimeError("Transcription timed out")


def get_language(text: str) -> str:
    """Detect language of text (very basic heuristic)."""
    japanese_chars = sum(1 for c in text if '぀' <= c <= 'ゟ' or '゠' <= c <= 'ヿ' or '一' <= c <= '龯')
    english_chars = sum(1 for c in text if c.isalpha() and ord(c) < 128)

    if japanese_chars > english_chars:
        return "ja"
    return "en"


def translate_with_gemini(text: str, api_key: str, source_lang: str = "auto",
                         target_lang: str = "en") -> str:
    """Translate text using Gemini API."""
    import httpx

    prompt = f"""
Translate the following text to {target_lang}. Return ONLY the translation.

Text: {text}
"""

    try:
        client = httpx.Client(timeout=30.0)
        resp = client.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent",
            params={"key": api_key},
            json={
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": 100}
            }
        )
        resp.raise_for_status()
        result = resp.json()
        return result.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', text)
    except Exception:
        return text


def translate_with_googletrans(text: str, source_lang: str = "auto",
                               target_lang: str = "en") -> str:
    """Translate text using googletrans (free, may be unreliable)."""
    try:
        from googletrans import Translator
        translator = Translator()
        result = translator.translate(text, src=source_lang, dest=target_lang)
        return result.text
    except Exception:
        return text


def translate_segments(segments: List[TranscriptionSegment], target_lang: str = "en",
                      source_lang: str = "auto", api_key: Optional[str] = None) -> List[TranscriptionSegment]:
    """Translate transcription segments to target language."""
    translated = []

    for seg in segments:
        if source_lang == "auto":
            source_lang = get_language(seg.text)

        if source_lang == "ja" and target_lang == "en":
            if api_key:
                translated_text = translate_with_gemini(seg.text, api_key, source_lang, target_lang)
            else:
                translated_text = translate_with_googletrans(seg.text, source_lang, target_lang)
            translated.append(TranscriptionSegment(
                start=seg.start,
                end=seg.end,
                text=translated_text,
                detected_language=source_lang
            ))
        else:
            translated.append(TranscriptionSegment(
                start=seg.start,
                end=seg.end,
                text=seg.text,
                detected_language=seg.detected_language or source_lang
            ))

    return translated


def generate_srt(segments: List[TranscriptionSegment]) -> str:
    """Generate SRT subtitle content."""
    lines = []
    for i, seg in enumerate(segments, 1):
        def format_time(t: float) -> str:
            hours = int(t // 3600)
            minutes = int((t % 3600) // 60)
            seconds = int(t % 60)
            millis = int((t % 1) * 1000)
            return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"

        lines.append(f"{i}")
        lines.append(f"{format_time(seg.start)} --> {format_time(seg.end)}")
        lines.append(seg.text)
        lines.append("")

    return "\n".join(lines)


def generate_ass_reel_style(segments: List[TranscriptionSegment],
                            video_width: int = 1080,
                            video_height: int = 1920) -> str:
    """
    Generate ASS subtitle file with reel-style word-by-word animation.
    Positioned in lower third, with karaoke-style highlight.
    """
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1920",
        "PlayResY: 1080",
        "Timer: 100.0000",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Fira Code,48,&H000000,&HFFFFFF,&H000000,&H80000000,-1,0,0,0,100,100,2,0,1,2,2,2,10,10,40,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    ]

    for seg in segments:
        def format_ass_time(t: float) -> str:
            h = int(t // 3600)
            m = int((t % 3600) // 60)
            s = int(t % 60)
            cs = int((t % 1) * 100)
            return f"{h:02d}:{m:02d}:{s:02d}.{cs:02d}"

        words = seg.text.split()
        if len(words) == 1:
            text = seg.text.replace('\\', '\\\\').replace('{', '\\{').replace('}', '\\}')
            lines.append(f"Dialogue: 0,{format_ass_time(seg.start)},{format_ass_time(seg.end)},Default,,0,0,0,,{text}")
        else:
            start_time = seg.start
            end_time = seg.end
            duration_per_word = (seg.end - seg.start) / len(words)

            text_parts = []
            for i, word in enumerate(words):
                word = word.replace('\\', '\\\\').replace('{', '\\{').replace('}', '\\}')

                if i == 0:
                    text_parts.append(f"{{\\pos(540,950)\\fs48\\b1{word}")
                else:
                    fade_in_start = start_time + i * duration_per_word
                    fade_in_end = start_time + (i + 0.5) * duration_per_word

                    word_cmd = (
                        f"{{\\pos(540,950)\\fs48\\b1"
                        f"\\t({fade_in_start-start_time:.2f},{fade_in_end-start_time:.2f},\\alpha&HFF&)"
                        f"{word}\\alpha&H00&}}"
                    )
                    text_parts.append(word_cmd)

            text_parts.append("}")

            full_text = " ".join(words)

            karaoke_cmd = ""
            for i, word in enumerate(words):
                if i > 0:
                    karaoke_cmd += f"\\N"
                karaoke_cmd += f"{{\\k{int(duration_per_word * 10)}}} {word.replace('\\', '\\\\')}"

            lines.append(f"Dialogue: 0,{format_ass_time(seg.start)},{format_ass_time(seg.end)},Default,,0,0,0,{karaoke_cmd}")

    return "\n".join(lines)


def resolve_video_size(video_path: str) -> Tuple[int, int]:
    """Get video dimensions using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "json", video_path
    ]

    try:
        result = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode()
        info = json.loads(result)
        stream = info.get('streams', [{}])[0]
        return stream.get('width', 1080), stream.get('height', 1920)
    except:
        return 1080, 1920


def burn_subtitles(video_path: str, subtitle_path: str, output_path: str,
                   is_ass: bool = False) -> bool:
    """Burn subtitles into video using FFmpeg."""
    if is_ass:
        cmd = [
            "ffmpeg", "-y", "-i", video_path,
            "-vf", f"ass={subtitle_path}",
            "-c:a", "copy",
            output_path
        ]
    else:
        cmd = [
            "ffmpeg", "-y", "-i", video_path,
            "-i", subtitle_path,
            "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "copy",
            "-map", "0:v", "-map", "0:a", "-map", "1:s",
            "-c:s", "mov_text",
            output_path
        ]

    try:
        subprocess.run(cmd, capture_output=True, timeout=600)
        return True
    except subprocess.TimeoutExpired:
        return False
    except Exception:
        return False


def generate_subtitles(video_path: str, output_path: Optional[str] = None,
                      source_lang: str = "auto",
                      target_lang: str = "en",
                      style: str = "reel",
                      whisper_model: str = "base",
                      api_key: Optional[str] = None,
                      whisper_path: Optional[str] = None) -> SubtitledVideo:
    """
    Generate and burn subtitles into video.

    Args:
        video_path: Input video path
        output_path: Output video path (optional, defaults to same dir with _subtitled suffix)
        source_lang: Source language ('auto', 'ja', 'en')
        target_lang: Target language ('en', 'ja')
        style: Subtitle style ('reel' for animated, 'srt' for burned-in)
        whisper_model: Whisper model size
        api_key: Gemini API key for translation
        whisper_path: Path to whisper binary

    Returns:
        SubtitledVideo object with paths and content
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video not found: {video_path}")

    if output_path is None:
        base, ext = os.path.splitext(video_path)
        output_path = f"{base}_subtitled{ext}"

    # Extract audio
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
        audio_path = tmp.name

    try:
        print(f"Extracting audio from {video_path}...")
        if not extract_audio(video_path, audio_path):
            raise RuntimeError("Failed to extract audio")

        # Transcribe
        print(f"Transcribing with whisper.cpp ({whisper_model} model)...")
        segments = transcribe_with_whisper_cpp(audio_path, model=whisper_model, whisper_path=whisper_path)

        if not segments:
            raise RuntimeError("No transcription segments generated")

        print(f"Generated {len(segments)} segments")

        # Translate
        if source_lang == "auto":
            source_lang = "ja" if get_language(segments[0].text) == "ja" else "en"

        if source_lang == "ja" and target_lang == "en":
            print(f"Translating to {target_lang}...")
            if api_key:
                segments = translate_segments(segments, target_lang="en", api_key=api_key)
            else:
                segments = translate_segments(segments, target_lang="en")

        # Generate SRT
        srt_content = generate_srt(segments)
        srt_path = output_path.replace('.mp4', '.srt')

        # Generate ASS for reel style
        video_width, video_height = resolve_video_size(video_path)
        ass_content = generate_ass_reel_style(segments, video_width, video_height)
        ass_path = output_path.replace('.mp4', '.ass')

        # Write subtitle files
        with open(srt_path, 'w') as f:
            f.write(srt_content)
        with open(ass_path, 'w') as f:
            f.write(ass_content)

        # Burn subtitles
        if style == "reel":
            print(f"Burning ASS subtitles (reel style)...")
            success = burn_subtitles(video_path, ass_path, output_path, is_ass=True)
        else:
            print(f"Burning SRT subtitles...")
            success = burn_subtitles(video_path, srt_path, output_path, is_ass=False)

        if not success:
            raise RuntimeError("Failed to burn subtitles")

        print(f"Subtitled video saved to: {output_path}")

        return SubtitledVideo(
            input_path=video_path,
            output_path=output_path,
            segments=segments,
            srt_content=srt_content,
            ass_content=ass_content
        )

    finally:
        if os.path.exists(audio_path):
            os.unlink(audio_path)


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate animated subtitles for video (word-by-word reel style)"
    )
    parser.add_argument("video", help="Input video file")
    parser.add_argument("-o", "--output", help="Output video path (default: input_subtitled.mp4)")
    parser.add_argument("-s", "--source-lang", default="auto",
                       help="Source language (auto, ja, en)")
    parser.add_argument("-t", "--target-lang", default="en",
                       help="Target language (default: en)")
    parser.add_argument("-m", "--model", default="base",
                       help="Whisper model (tiny, base, small, medium, large)")
    parser.add_argument("-w", "--whisper-path", help="Path to whisper binary")

    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY")

    try:
        result = generate_subtitles(
            args.video,
            output_path=args.output,
            source_lang=args.source_lang,
            target_lang=args.target_lang,
            whisper_model=args.model,
            api_key=api_key,
            whisper_path=args.whisper_path
        )
        print(f"\nSuccess! Output: {result.output_path}")
        print(f"Segments: {len(result.segments)}")
        return 0
    except Exception as e:
        print(f"Error: {e}", flush=True)
        return 1


if __name__ == "__main__":
    exit(main())