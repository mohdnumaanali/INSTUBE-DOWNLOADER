import sqlite3
import uuid
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    data_directory = tmp_path / "data"
    jobs_directory = data_directory / "jobs"
    jobs_directory.mkdir(parents=True)
    database_path = data_directory / "instube.sqlite3"

    monkeypatch.setattr(main, "JOBS_DIR", jobs_directory)
    monkeypatch.setattr(main, "DATABASE_PATH", database_path)

    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute(
            """
            CREATE TABLE jobs (
                id TEXT PRIMARY KEY,
                operation TEXT NOT NULL,
                output_filename TEXT NOT NULL,
                media_type TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    with TestClient(main.app) as test_client:
        yield test_client


def add_job(job_id, output_filename="instube-compress.mp4", created_at="2026-12-06 10:00:00"):
    job_directory = main.JOBS_DIR / job_id
    job_directory.mkdir()
    (job_directory / output_filename).write_bytes(b"processed-video")
    with closing(sqlite3.connect(main.DATABASE_PATH)) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO jobs (id, operation, output_filename, media_type, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (job_id, "compress", output_filename, "video/mp4", created_at),
            )


def test_inspect_link_only_validates_supported_urls(client):
    response = client.post(
        "/api/inspect-link",
        json={"url": "www.youtube.com/watch?v=abcdefghijk"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "platform": "YouTube",
        "url": "https://www.youtube.com/watch?v=abcdefghijk",
        "preview": "link",
        "message": (
            "YouTube link recognized. INSTUBE validates links without fetching platform metadata "
            "or downloading content. Export media using the platform's supported tools, then upload "
            "a video you own or are authorized to process."
        ),
    }


def test_crawler_files_are_served_with_expected_content_types(client):
    robots_response = client.get("/robots.txt")
    sitemap_response = client.get("/sitemap.xml")

    assert robots_response.status_code == 200
    assert robots_response.headers["content-type"] == "text/plain; charset=utf-8"
    assert "User-agent: *" in robots_response.text
    assert "Sitemap: https://instube-downloader.onrender.com/sitemap.xml" in robots_response.text

    assert sitemap_response.status_code == 200
    assert sitemap_response.headers["content-type"] == "application/xml"
    assert "<loc>https://instube-downloader.onrender.com/</loc>" in sitemap_response.text
    assert "<lastmod>2026-12-19</lastmod>" in sitemap_response.text
    assert "<changefreq>weekly</changefreq>" in sitemap_response.text
    assert "<priority>1.0</priority>" in sitemap_response.text


def test_inspect_link_rejects_unsupported_and_lookalike_urls(client):
    response = client.post(
        "/api/inspect-link",
        json={"url": "https://youtube.com.attacker.example/watch?v=abcdefghijk"},
    )

    assert response.status_code == 400


def test_recent_jobs_lists_only_completed_files(client):
    newest_id = uuid.uuid4().hex
    older_id = uuid.uuid4().hex
    missing_output_id = uuid.uuid4().hex
    add_job(newest_id, created_at="2026-12-06 11:00:00")
    add_job(older_id, created_at="2026-12-06 10:00:00")
    with closing(sqlite3.connect(main.DATABASE_PATH)) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO jobs (id, operation, output_filename, media_type, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    missing_output_id,
                    "compress",
                    "instube-compress.mp4",
                    "video/mp4",
                    "2026-12-06 12:00:00",
                ),
            )

    response = client.get("/api/jobs?limit=1")

    assert response.status_code == 200
    assert response.json()["jobs"] == [
        {
            "job_id": newest_id,
            "operation": "compress",
            "output_filename": "instube-compress.mp4",
            "created_at": "2026-12-06 11:00:00",
            "download_url": f"/api/jobs/{newest_id}/download",
        }
    ]


def test_job_download_serves_only_recorded_output(client):
    job_id = uuid.uuid4().hex
    add_job(job_id)

    response = client.get(f"/api/jobs/{job_id}/download")
    missing_response = client.get(f"/api/jobs/{uuid.uuid4().hex}/download")

    assert response.status_code == 200
    assert response.content == b"processed-video"
    assert response.headers["content-type"] == "video/mp4"
    assert missing_response.status_code == 404


def test_job_history_ignores_path_traversal_records(client, tmp_path):
    job_id = uuid.uuid4().hex
    outside_file = tmp_path / "private.txt"
    outside_file.write_text("not a job result", encoding="utf-8")
    job_directory = main.JOBS_DIR / job_id
    job_directory.mkdir()
    with closing(sqlite3.connect(main.DATABASE_PATH)) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO jobs (id, operation, output_filename, media_type, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (job_id, "compress", "..\\private.txt", "text/plain", "2026-12-06 12:00:00"),
            )

    response = client.get("/api/jobs")
    download_response = client.get(f"/api/jobs/{job_id}/download")

    assert response.status_code == 200
    assert response.json()["jobs"] == []
    assert download_response.status_code == 404


@pytest.mark.parametrize("limit", [0, 51])
def test_recent_jobs_rejects_out_of_range_limit(client, limit):
    response = client.get(f"/api/jobs?limit={limit}")

    assert response.status_code == 400
