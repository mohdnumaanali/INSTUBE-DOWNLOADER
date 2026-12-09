from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import uuid
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field


ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "static"
DATA_DIR = Path(os.environ.get("INSTUBE_DATA_DIR", ROOT_DIR / "data")).resolve()
JOBS_DIR = DATA_DIR / "jobs"
DATABASE_PATH = DATA_DIR / "instube.sqlite3"
MAX_UPLOAD_BYTES = 250 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024
ALLOWED_INPUT_EXTENSIONS = {".avi", ".m4v", ".mkv", ".mov", ".mp4", ".mpeg", ".mpg", ".webm"}
ALLOWED_OUTPUT_FORMATS = {"mp4", "mov", "webm"}
QUALITY_CRF = {"smallest": "28", "balanced": "23", "best": "20"}
ALLOWED_DEMUXERS = "avi,m4v,matroska,webm,mov,mp4,mpeg"
ALLOWED_INPUT_PROTOCOLS = "file,pipe"
LOGGER = logging.getLogger(__name__)

INSTAGRAM_HOSTS = {"instagram.com", "www.instagram.com", "m.instagram.com"}
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")
INSTAGRAM_POST_PATTERN = re.compile(r"^/(?:p|reel|reels|tv)/[A-Za-z0-9_-]+/?$")

DATA_DIR.mkdir(parents=True, exist_ok=True)
JOBS_DIR.mkdir(parents=True, exist_ok=True)
with closing(sqlite3.connect(DATABASE_PATH)) as connection:
    with connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                operation TEXT NOT NULL,
                output_filename TEXT NOT NULL,
                media_type TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

app = FastAPI(
    title="INSTUBE DOWNLOADER",
    description="Local video tools for media you own or are authorized to use.",
    version="1.0.0",
)


# --- INSTUBE REAL DOWNLOADER EXTENSION ---
import uuid as _uuid
import sqlite3 as _sqlite3
from datetime import datetime as _datetime, timezone as _timezone
from pathlib import Path as _Path
from fastapi import APIRouter as _APIRouter, HTTPException as _HTTPException
from fastapi.responses import FileResponse as _FileResponse
from pydantic import BaseModel as _BaseModel
import yt_dlp as _yt_dlp

_dl_router = _APIRouter()

import os as _os
import base64 as _base64
from pathlib import Path as _CookiePath

def _apply_yt_auth(d: dict) -> dict:
    d["no_color"] = True
    raw = _os.environ.get("YOUTUBE_COOKIES", "").strip()
    if raw:
        if "# Netscape" not in raw and "\t" not in raw:
            try:
                raw = _base64.b64decode(raw).decode("utf-8", errors="ignore")
            except Exception:
                pass
        raw = raw.replace("\\r\\n", "\n").replace("\\n", "\n")
        cookie_path = _CookiePath("/tmp/yt_cookies.txt")
        cookie_path.write_text(raw + "\n", encoding="utf-8")
        d["cookiefile"] = str(cookie_path)
    return d

class _YtdlpReq(_BaseModel):
    url: str
    format_id: str = "best_mp4"

def _fmt_dur(sec):
    if not sec:
        return ""
    sec = int(sec)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

def _log_job_sqlite(title: str, filename: str, platform: str):
    db_path = _Path("data/instube.sqlite3")
    if not db_path.exists():
        return
    try:
        conn = _sqlite3.connect(str(db_path))
        cur = conn.cursor()
        cols = [row[1] for row in cur.execute("PRAGMA table_info(jobs)").fetchall()]
        if cols:
            now = _datetime.now(_timezone.utc).isoformat()
            data = {
                "job_type": "download",
                "type": "download",
                "operation": "download",
                "status": "completed",
                "platform": platform,
                "title": title,
                "input_name": title,
                "original_filename": title,
                "output_name": filename,
                "output_filename": filename,
                "file_path": f"data/jobs/{filename}",
                "download_url": f"/api/ytdlp-files/{filename}",
                "created_at": now,
                "updated_at": now,
            }
            use_cols = [c for c in cols if c in data and c != "id"]
            if use_cols:
                placeholders = ", ".join(["?"] * len(use_cols))
                col_names = ", ".join(use_cols)
                cur.execute(f"INSERT INTO jobs ({col_names}) VALUES ({placeholders})", [data[c] for c in use_cols])
                conn.commit()
        conn.close()
    except Exception:
        pass

@_dl_router.post("/api/ytdlp-inspect")
def _ytdlp_inspect(req: _YtdlpReq):
    url = req.url.strip()
    if not any(d in url.lower() for d in ("youtube.com", "youtu.be", "instagram.com")):
        raise _HTTPException(status_code=400, detail="Please paste a valid YouTube or Instagram link.")
    opts = _apply_yt_auth({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True})
    try:
        with _yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        raise _HTTPException(status_code=400, detail=f"Could not fetch video info: {exc}")

    thumb = info.get("thumbnail") or ""
    if not thumb and info.get("thumbnails"):
        thumb = info["thumbnails"][-1].get("url", "")

    platform = "YouTube" if "youtu" in url.lower() else "Instagram"
    return {
        "title": info.get("title") or "Untitled Media",
        "thumbnail": thumb,
        "duration": _fmt_dur(info.get("duration")),
        "uploader": info.get("uploader") or info.get("channel") or platform,
        "platform": platform,
        "formats": [
            {"id": "best_mp4", "label": "Best Quality (MP4)"},
            {"id": "1080p", "label": "Full HD 1080p (MP4)"},
            {"id": "720p", "label": "HD 720p (MP4)"},
            {"id": "480p", "label": "Standard 480p (MP4)"},
            {"id": "mp3", "label": "Audio Only (MP3)"},
        ],
    }

@_dl_router.post("/api/ytdlp-download")
def _ytdlp_download(req: _YtdlpReq):
    url = req.url.strip()
    jobs_dir = _Path("data/jobs")
    jobs_dir.mkdir(parents=True, exist_ok=True)
    job_id = _uuid.uuid4().hex[:10]
    outtmpl = str(jobs_dir / f"{job_id}_%(title).50s.%(ext)s")

    fmt_map = {
        "1080p": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best[height<=1080]/best",
        "720p": "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best[height<=720]/best",
        "480p": "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480][ext=mp4]/best[height<=480]/best",
        "best_mp4": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    }

    ydl_opts = _apply_yt_auth({
        "outtmpl": outtmpl,
        "restrictfilenames": True,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    })

    if req.format_id == "mp3":
        ydl_opts["format"] = "bestaudio/best"
        ydl_opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
    else:
        ydl_opts["format"] = fmt_map.get(req.format_id, fmt_map["best_mp4"])
        ydl_opts["merge_output_format"] = "mp4"

    try:
        with _yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except Exception as exc:
        raise _HTTPException(status_code=400, detail=f"Download failed: {exc}")

    matches = sorted(jobs_dir.glob(f"{job_id}_*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise _HTTPException(status_code=500, detail="File was processed but not found in data/jobs.")

    saved = matches[0]
    title = info.get("title") or saved.stem
    platform = "YouTube" if "youtu" in url.lower() else "Instagram"
    _log_job_sqlite(title, saved.name, platform)

    return {
        "title": title,
        "filename": saved.name,
        "download_url": f"/api/ytdlp-files/{saved.name}",
    }

@_dl_router.get("/api/ytdlp-files/{filename}")
def _serve_ytdlp_file(filename: str):
    safe = _Path(filename).name
    target = _Path("data/jobs") / safe
    if not target.exists():
        raise _HTTPException(status_code=404, detail="File not found.")
    return _FileResponse(path=str(target), filename=safe, media_type="application/octet-stream")

app.include_router(_dl_router)

app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")


class LinkPreviewRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


def detect_supported_link(raw_url: str) -> tuple[str, str]:
    """Validate a platform content URL without fetching the linked content."""
    candidate = raw_url.strip()
    if not candidate:
        raise HTTPException(status_code=400, detail="Paste an Instagram or YouTube link to continue.")
    if "://" not in candidate:
        candidate = f"https://{candidate}"

    try:
        parsed = urlsplit(candidate)
        hostname = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="That link is not formatted correctly.") from exc

    if parsed.scheme != "https" or not hostname or parsed.username or parsed.password or port not in (None, 443):
        raise HTTPException(status_code=400, detail="Use a secure Instagram or YouTube content link.")

    if hostname in INSTAGRAM_HOSTS:
        if not INSTAGRAM_POST_PATTERN.fullmatch(parsed.path):
            raise HTTPException(
                status_code=400,
                detail="Use an Instagram post, reel, or IGTV link rather than a profile link.",
            )
        return "Instagram", candidate

    if hostname == "youtu.be":
        match = re.fullmatch(r"/([A-Za-z0-9_-]{11})/?", parsed.path)
        video_id = match.group(1) if match else ""
    elif hostname in YOUTUBE_HOSTS:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        else:
            match = re.fullmatch(r"/(?:shorts|embed|live)/([A-Za-z0-9_-]{11})/?", parsed.path)
            video_id = match.group(1) if match else ""
    else:
        raise HTTPException(status_code=400, detail="Only Instagram and YouTube links are supported.")

    if not VIDEO_ID_PATTERN.fullmatch(video_id):
        raise HTTPException(status_code=400, detail="That YouTube link does not contain a valid video ID.")
    return "YouTube", candidate


def _database_connection() -> sqlite3.Connection:
    return sqlite3.connect(DATABASE_PATH, timeout=10)


def _require_media_tools() -> tuple[str, str]:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise HTTPException(
            status_code=503,
            detail="FFmpeg and ffprobe are required for video tools. Install FFmpeg and restart INSTUBE.",
        )
    return ffmpeg, ffprobe


def _probe_video(ffprobe: str, input_path: Path) -> dict:
    command = [
        ffprobe,
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,width,height",
        "-of",
        "json",
        "-protocol_whitelist",
        ALLOWED_INPUT_PROTOCOLS,
        "-format_whitelist",
        ALLOWED_DEMUXERS,
        str(input_path),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=422, detail="The video took too long to inspect.") from exc

    if result.returncode != 0:
        raise HTTPException(status_code=422, detail="This file could not be read as a video.")
    try:
        metadata = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="Video metadata could not be read.") from exc

    video_stream = next(
        (stream for stream in metadata.get("streams", []) if stream.get("codec_type") == "video"),
        None,
    )
    if not video_stream:
        raise HTTPException(status_code=422, detail="Choose a file that contains a video track.")
    try:
        duration = max(0.0, float(metadata.get("format", {}).get("duration", 0)))
    except (TypeError, ValueError):
        duration = 0.0
    return {
        "duration_seconds": round(duration, 2),
        "width": video_stream.get("width"),
        "height": video_stream.get("height"),
    }


def _build_ffmpeg_command(
    ffmpeg: str,
    input_path: Path,
    output_path: Path,
    operation: str,
    output_format: str,
    quality: str,
    thumbnail_time: float,
) -> list[str]:
    command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    if operation == "thumbnail":
        return command + [
            "-ss",
            f"{thumbnail_time:.2f}",
            "-protocol_whitelist",
            ALLOWED_INPUT_PROTOCOLS,
            "-format_whitelist",
            ALLOWED_DEMUXERS,
            "-i",
            str(input_path),
            "-frames:v",
            "1",
            "-vf",
            "scale='min(1280,iw)':-2",
            "-q:v",
            "2",
            str(output_path),
        ]

    command.extend(
        [
            "-protocol_whitelist",
            ALLOWED_INPUT_PROTOCOLS,
            "-format_whitelist",
            ALLOWED_DEMUXERS,
            "-i",
            str(input_path),
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
        ]
    )
    if operation == "compress":
        command.extend(["-c:v", "libx264", "-preset", "medium", "-crf", QUALITY_CRF[quality]])
        command.extend(["-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"])
    elif output_format == "webm":
        command.extend(["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-c:a", "libopus"])
    else:
        command.extend(["-c:v", "libx264", "-preset", "medium", "-crf", "23"])
        command.extend(["-c:a", "aac", "-b:a", "192k"])
        if output_format == "mp4":
            command.extend(["-movflags", "+faststart"])
    return command + [str(output_path)]


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(ASSETS_DIR / "index.html")


@app.get("/robots.txt", include_in_schema=False)
def robots_txt() -> FileResponse:
    return FileResponse(ASSETS_DIR / "robots.txt", media_type="text/plain")


@app.get("/sitemap.xml", include_in_schema=False)
def sitemap_xml() -> FileResponse:
    return FileResponse(ASSETS_DIR / "sitemap.xml", media_type="application/xml")


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
        "ffprobe_available": shutil.which("ffprobe") is not None,
    }


@app.post("/api/preview")
def preview_link(payload: LinkPreviewRequest) -> dict:
    platform, normalized_url = detect_supported_link(payload.url)
    return {
        "platform": platform,
        "url": normalized_url,
        "preview": "link",
        "message": (
            f"{platform} link recognized. INSTUBE validates links without fetching platform metadata "
            "or downloading content. Export media using the platform's supported tools, then upload "
            "a video you own or are authorized to process."
        ),
    }


@app.post("/api/inspect-link")
def inspect_link(payload: LinkPreviewRequest) -> dict:
    """Validate a supported link without retrieving remote content or metadata."""
    return preview_link(payload)


@app.post("/api/process")
async def process_video(
    file: UploadFile = File(...),
    operation: str = Form(...),
    output_format: str = Form("mp4"),
    quality: str = Form("balanced"),
) -> dict:
    if operation not in {"compress", "convert", "thumbnail"}:
        raise HTTPException(status_code=400, detail="Choose compression, conversion, or thumbnail extraction.")
    if operation == "convert" and output_format not in ALLOWED_OUTPUT_FORMATS:
        raise HTTPException(status_code=400, detail="Choose MP4, MOV, or WebM as the output format.")
    if operation == "compress" and quality not in QUALITY_CRF:
        raise HTTPException(status_code=400, detail="Choose a valid compression quality.")

    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_INPUT_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Upload a supported video file such as MP4, MOV, MKV, or WebM.")

    ffmpeg, ffprobe = _require_media_tools()
    job_id = uuid.uuid4().hex
    job_directory = JOBS_DIR / job_id
    job_directory.mkdir(parents=True)
    input_path = job_directory / f"source{extension}"
    selected_format = "jpg" if operation == "thumbnail" else ("mp4" if operation == "compress" else output_format)
    output_filename = f"instube-{operation}.{selected_format}"
    output_path = job_directory / output_filename
    uploaded_bytes = 0

    try:
        with input_path.open("wb") as destination:
            while True:
                chunk = await file.read(UPLOAD_CHUNK_BYTES)
                if not chunk:
                    break
                uploaded_bytes += len(chunk)
                if uploaded_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Video files must be 250 MB or smaller.")
                destination.write(chunk)

        if uploaded_bytes == 0:
            raise HTTPException(status_code=400, detail="The uploaded file is empty.")

        metadata = await run_in_threadpool(_probe_video, ffprobe, input_path)
        seek_time = min(1.0, metadata["duration_seconds"] / 2) if metadata["duration_seconds"] else 0.0
        command = _build_ffmpeg_command(
            ffmpeg,
            input_path,
            output_path,
            operation,
            selected_format,
            quality,
            seek_time,
        )
        try:
            result = await run_in_threadpool(
                subprocess.run,
                command,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise HTTPException(status_code=422, detail="Video processing exceeded the 3-minute time limit.") from exc

        if result.returncode != 0 or not output_path.is_file():
            LOGGER.warning("FFmpeg failed for job %s: %s", job_id, result.stderr[-1000:])
            raise HTTPException(
                status_code=422,
                detail="This video could not be processed with the selected tool. Try another supported file.",
            )

        media_type = "image/jpeg" if selected_format == "jpg" else f"video/{selected_format}"
        with closing(_database_connection()) as connection:
            with connection:
                connection.execute(
                    "INSERT INTO jobs (id, operation, output_filename, media_type) VALUES (?, ?, ?, ?)",
                    (job_id, operation, output_filename, media_type),
                )
        return {
            "job_id": job_id,
            "operation": operation,
            "output_filename": output_filename,
            "download_url": f"/api/jobs/{job_id}/download",
            "input_size_bytes": uploaded_bytes,
            "output_size_bytes": output_path.stat().st_size,
            "duration_seconds": metadata["duration_seconds"],
            "width": metadata["width"],
            "height": metadata["height"],
        }
    finally:
        await file.close()
        input_path.unlink(missing_ok=True)


@app.get("/api/jobs")
def recent_jobs(limit: int = 12) -> dict:
    if not 1 <= limit <= 50:
        raise HTTPException(status_code=400, detail="Choose a job-history limit between 1 and 50.")

    jobs = []
    offset = 0
    batch_size = max(limit, 50)
    while len(jobs) < limit:
        with closing(_database_connection()) as connection:
            rows = connection.execute(
                """
                SELECT id, operation, output_filename, created_at
                FROM jobs
                ORDER BY created_at DESC, id DESC
                LIMIT ? OFFSET ?
                """,
                (batch_size, offset),
            ).fetchall()
        if not rows:
            break
        offset += len(rows)
        for job_id, operation, output_filename, created_at in rows:
            try:
                normalized_id = uuid.UUID(hex=job_id).hex
                output_path = _safe_job_output_path(normalized_id, output_filename)
            except (ValueError, TypeError, AttributeError, HTTPException):
                continue
            if not output_path.is_file():
                continue
            jobs.append(
                {
                    "job_id": normalized_id,
                    "operation": operation,
                    "output_filename": output_filename,
                    "created_at": created_at,
                    "download_url": f"/api/jobs/{normalized_id}/download",
                }
            )
            if len(jobs) == limit:
                break
        if len(rows) < batch_size:
            break
    return {"jobs": jobs}


def _safe_job_output_path(job_id: str, filename: str) -> Path:
    if not filename or Path(filename).name != filename or filename in {".", ".."}:
        raise HTTPException(status_code=404, detail="That video result was not found.")

    jobs_directory = JOBS_DIR.resolve()
    job_directory = JOBS_DIR / job_id
    try:
        resolved_job_directory = job_directory.resolve(strict=False)
    except OSError as exc:
        raise HTTPException(status_code=404, detail="That video result was not found.") from exc
    if resolved_job_directory.parent != jobs_directory:
        raise HTTPException(status_code=404, detail="That video result was not found.")
    output_path = resolved_job_directory / filename
    try:
        resolved_output = output_path.resolve(strict=False)
    except OSError as exc:
        raise HTTPException(status_code=404, detail="That video result was not found.") from exc
    if resolved_output.parent != resolved_job_directory:
        raise HTTPException(status_code=404, detail="That video result was not found.")
    return resolved_output


@app.get("/api/jobs/{job_id}/download")
def download_result(job_id: str) -> FileResponse:
    try:
        normalized_id = uuid.UUID(hex=job_id).hex
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="That video result was not found.") from exc

    with closing(_database_connection()) as connection:
        row = connection.execute(
            "SELECT output_filename, media_type FROM jobs WHERE id = ?",
            (normalized_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="That video result was not found.")

    output_filename, media_type = row
    output_path = _safe_job_output_path(normalized_id, output_filename)
    if not output_path.is_file():
        raise HTTPException(status_code=404, detail="That video result is no longer available.")
    return FileResponse(output_path, filename=output_filename, media_type=media_type)
