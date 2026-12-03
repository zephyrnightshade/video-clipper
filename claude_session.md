# Claude Session Memory

## User System Specs
- **OS**: Linux Mint
- **RAM**: 4GB
- **CPU**: Intel i3
- **Constraint**: Low RAM system - all tools optimized for minimal memory usage

## Work Completed

### Files Created
1. `analyze.py` - Video analyzer with scene detection, audio/motion analysis, Gemini AI integration
2. `subtitle.py` - Subtitle generator with whisper.cpp, JA→EN translation, ASS karaoke-style rendering
3. `ui.py` - FastAPI web UI with file upload, analysis, processing pipeline
4. `templates/base.html`, `index.html`, `analyze.html`, `process.html`, `result.html`
5. `static/style.css` - Custom styling
6. `.env` - API key configuration
7. `.gitignore` - Already excludes CLAUDE.md, read.md, .env, venv/, __pycache__

### Files Updated
1. `read.md` - Added system requirements section for Linux Mint 4GB/i3
2. `CLAUDE.md` - Consolidated documentation, added system requirements

## Key Configurations
- whisper.cpp processes audio in **30-second chunks** for 4GB RAM compatibility
- Gemini API key needed in `.env` file
- python-multipart may need to be installed for file uploads

## Next Steps for User
1. Install whisper.cpp: `git clone https://github.com/ggerganov/whisper.cpp && cd whisper.cpp && make && ./models/download-ggml-model.sh base`
2. Add Gemini API key to `.env`
3. Install python-multipart: `pip install python-multipart`
4. Start UI: `source venv/bin/activate && python3 ui.py`
5. Visit http://localhost:8000

## Git Instructions
**DO NOT commit**: CLAUDE.md, read.md, .env, .env.*, venv/, __pycache__
The .gitignore already handles this

## Memory
User = Linux Mint user with 4GB RAM, Intel i3
Need whisper.cpp for subtitles with chunked processing