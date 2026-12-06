# INSTUBE DOWNLOADER

A responsive local web app for validating Instagram and YouTube link formats and processing video files you own or are authorized to use. INSTUBE does **not** retrieve platform metadata or download platform content, bypass login requirements, DRM, or access controls.

## Features

- Dark, responsive landing page with Instagram and YouTube link validation.
- Platform detection with safe URL checks. Link checking does not contact the platform.
- Browser-side preview of a selected local video, including its duration and dimensions.
- Video compression, MP4/MOV/WebM conversion, and JPEG thumbnail extraction with FFmpeg.
- Recent completed-job history and safe local download links for generated results.
- Accessible Privacy, Terms, and Contact dialogs.
- Upload limits and allowlisted formats, generated file names, FFprobe validation, bounded processing time, and helpful errors.

Uploaded originals are removed after processing. Generated files and minimal job records are stored in the local `data/` directory; remove results from that directory when they are no longer needed.

## Platform-link limitations

`POST /api/inspect-link` validates supported Instagram and YouTube URL formats and identifies the platform. It does not retrieve a title, thumbnail, duration, available formats, or media. There is intentionally no platform download endpoint or `yt-dlp` integration: a public URL does not establish that the requester owns the content or has permission to download it. For content you are authorized to use, export it using the platform's supported creator tools and upload the resulting file to INSTUBE.

`GET /api/jobs` returns recent completed jobs whose generated output still exists on this server. Each entry links to `GET /api/jobs/{job_id}/download`.

## Requirements

- Python 3.10 or newer
- FFmpeg, including `ffmpeg` and `ffprobe` available on your `PATH`

Check the FFmpeg installation with:

```powershell
ffmpeg -version
ffprobe -version
```

Install FFmpeg from your operating system's package manager or from [ffmpeg.org](https://ffmpeg.org/download.html).

## Install and run on Windows

From the project directory in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

If PowerShell prevents environment activation, run the virtual environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The API health check is at [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health).

## Run on macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

## Tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

On Windows, run those commands from the activated `.venv`.

## Data and safe use

The app is intended for local use. Keep FFmpeg up to date and avoid exposing the development server to the public internet. Video processing runs on the server hosting this app, not in the browser. Only upload files you own or have permission to process. Link validation checks the submitted URL shape and supported host; it does not fetch content or claim ownership rights. `yt-dlp` is not a project dependency.
