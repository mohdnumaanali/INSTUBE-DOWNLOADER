# INSTUBE DOWNLOADER

A responsive local web application for validating Instagram and YouTube link formats and processing video files you own or are authorized to use.

INSTUBE does **not** retrieve platform metadata or download platform content, bypass login requirements, DRM, or access controls.

**Live Application:** https://instube-downloader.onrender.com/

**Repository:** https://github.com/mohdnumaanali/INSTUBE-DOWNLOADER

---

## Project Overview

INSTUBE is a responsive web application designed to provide a modern and user-friendly interface for validating Instagram and YouTube links and processing authorized video files.

The application features a clean, dark-themed interface, platform detection, video processing capabilities, and responsive design.

The project focuses on simplicity, accessibility, and efficient video management.

---

## Key Features

- Modern, dark-themed, responsive user interface.
- Instagram and YouTube URL validation.
- Automatic platform detection.
- Safe URL verification without contacting external platforms.
- Browser-side preview of uploaded video files.
- Display of video duration and dimensions.
- Video compression using FFmpeg.
- Video conversion between MP4, MOV, and WebM formats.
- JPEG thumbnail extraction from videos.
- Recent completed-job history.
- Download links for generated video files.
- Privacy, Terms, and Contact dialogs.
- File upload validation and helpful error handling.

---

## Technologies Used

### Backend
- Python
- FastAPI
- Uvicorn

### Video Processing
- FFmpeg
- FFprobe

### Frontend
- Responsive web interface
- Browser-based video preview

### Development Tools
- Git
- GitHub
- Visual Studio Code

### Deployment
- Render

---

## Live Application

INSTUBE is deployed online and can be accessed using the following link:

**Website:** https://instube-downloader.onrender.com/

**GitHub Repository:** https://github.com/mohdnumaanali/INSTUBE-DOWNLOADER

---

## How INSTUBE Works

### Step 1: Open the Application

Visit the official website:

https://instube-downloader.onrender.com/

### Step 2: Validate a Link

Enter a supported Instagram or YouTube URL.

The application checks the URL format and identifies the platform.

### Step 3: Upload a Video

Select a video file that you own or have permission to process.

### Step 4: Process the Video

Choose a supported video-processing operation.

Available operations include:

- Video compression
- Video format conversion
- Thumbnail extraction

### Step 5: Download the Result

After processing, download the generated file.

---

## Platform-Link Limitations

The endpoint:

`POST /api/inspect-link`

Validates supported Instagram and YouTube URL formats and identifies the platform.

It does not retrieve:

- Video titles
- Video thumbnails
- Video duration
- Available download formats
- Platform media files

There is intentionally no platform download endpoint or `yt-dlp` integration.

A public URL does not establish that the requester owns the content or has permission to download it.

For authorized content, export the file using the platform's supported creator tools and upload it to INSTUBE.

The endpoint:

`GET /api/jobs`

Returns recent completed processing jobs whose generated output still exists on the server.

Each entry links to:

`GET /api/jobs/{job_id}/download`

---

## Requirements

Before running INSTUBE locally, ensure that the following dependencies are installed:

- Python 3.10 or newer
- FFmpeg
- FFprobe
- pip

FFmpeg and FFprobe must be available on your system PATH.

Check the installation:

```powershell
ffmpeg -version
ffprobe -version
```

Download FFmpeg:

https://ffmpeg.org/download.html

---

## Installation and Setup

### Step 1: Clone the Repository

```bash
git clone https://github.com/mohdnumaanali/INSTUBE-DOWNLOADER.git
```

### Step 2: Navigate to the Project Directory

```bash
cd INSTUBE-DOWNLOADER
```

### Step 3: Create a Virtual Environment

On Windows:

```powershell
py -3 -m venv .venv
```

### Step 4: Activate the Virtual Environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 5: Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### Step 6: Run the Application

```powershell
python -m uvicorn app.main:app --reload
```

### Step 7: Open the Application

Open your browser and visit:

http://127.0.0.1:8000

API Health Check:

http://127.0.0.1:8000/api/health

---

## Alternative Windows Setup

If PowerShell prevents virtual environment activation, use:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run the application:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

---

## Run on macOS or Linux

Create a virtual environment:

```bash
python3 -m venv .venv
```

Activate the environment:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the application:

```bash
python -m uvicorn app.main:app --reload
```

---

## Testing

Install development dependencies:

```powershell
python -m pip install -r requirements-dev.txt
```

Run tests:

```powershell
python -m pytest
```

On Windows, execute these commands from the activated virtual environment.

---

## Data Management

Uploaded original files are removed after processing.

Generated files and minimal processing-job records are stored in the local:

`data/`

directory.

Generated results should be removed when they are no longer required.

---

## Security and Responsible Use

INSTUBE is designed for processing video content that users own or are authorized to use.

Important considerations:

- Only upload authorized video files.
- Keep FFmpeg updated.
- Avoid exposing the development server directly to the public internet.
- Validate uploaded file formats.
- Follow applicable copyright and platform policies.
- Do not attempt to bypass DRM or access restrictions.

Video processing executes on the server hosting INSTUBE.

URL validation checks the submitted URL format and supported host without downloading content.

`yt-dlp` is not a project dependency.

---

## Future Improvements

Potential future enhancements include:

- Improved video-processing performance.
- Additional supported video formats.
- Enhanced user interface animations.
- Improved mobile responsiveness.
- More advanced video compression settings.
- Improved processing progress indicators.
- Expanded video-management features.

---

## Developer

**Mohammed Numaan Ali**

B.Tech Computer Science and Engineering  
Specialization: Artificial Intelligence & Machine Learning  
SR University

Python Developer | AI & ML Enthusiast | Web Development

**GitHub:** https://github.com/mohdnumaanali

**Project Repository:** https://github.com/mohdnumaanali/INSTUBE-DOWNLOADER

**Live Project:** https://instube-downloader.onrender.com/

---

## Disclaimer

INSTUBE is an independent project intended for educational and authorized video-processing purposes.

It is not affiliated with, endorsed by, or officially connected to Instagram, YouTube, Meta, or Google.

Users are responsible for ensuring they have appropriate rights and permissions for any media they upload or process.

---

## Support

If you find this project useful, consider giving the repository a star on GitHub.

**Repository:** https://github.com/mohdnumaanali/INSTUBE-DOWNLOADER

---

© Mohammed Numaan Ali | INSTUBE DOWNLOADER
