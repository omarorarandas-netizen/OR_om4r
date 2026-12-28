import os
import re
import tempfile
import shutil
from pathlib import Path
from flask import Flask, request, jsonify, send_file, send_from_directory, after_this_request
from flask_cors import CORS
import yt_dlp

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

BASE_DIR = Path(__file__).resolve().parent

ALLOWED_HOSTS = (
    "tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com",
    "vt.tiktok.com"
)

def valid_tiktok_url(value: str) -> bool:
    from urllib.parse import urlparse
    try:
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower()
        return parsed.scheme in ("http", "https") and any(
            host == domain or host.endswith("." + domain)
            for domain in ALLOWED_HOSTS
        )
    except Exception:
        return False

@app.get("/")
def home():
    # Show the website interface when index.html exists beside app.py.
    index_file = BASE_DIR / "index.html"
    if index_file.is_file():
        return send_from_directory(str(BASE_DIR), "index.html")
    return jsonify({
        "service": "OR_om4r TikTok downloader",
        "status": "online",
        "message": "index.html is missing"
    }), 200

@app.get("/health")
def health():
    return jsonify({"ok": True})

@app.post("/api/download")
def download():
    data = request.get_json(silent=True) or {}
    url = str(data.get("url", "")).strip()
    file_type = str(data.get("format", "mp4")).lower()
    quality = str(data.get("quality", "best")).lower()

    if not valid_tiktok_url(url):
        return jsonify({"error": "حط رابط TikTok صحيح يبدأ بـ https://"}), 400
    if file_type not in ("mp4", "mp3"):
        return jsonify({"error": "الإصدار الحالي يدعم فيديو MP4 أو صوت MP3 فقط."}), 400

    temp_dir = tempfile.mkdtemp(prefix="or_om4r_")
    output_template = str(Path(temp_dir) / "OR_om4r.%(ext)s")

    if file_type == "mp3":
        fmt = "bestaudio/best"
    else:
        height = {"1080": 1080, "720": 720, "480": 480}.get(quality)
        fmt = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best" if height else "bestvideo+bestaudio/best"

    opts = {
        "outtmpl": output_template,
        "format": fmt,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "merge_output_format": "mp4" if file_type == "mp4" else None,
        "retries": 2,
        "socket_timeout": 25,
        "max_filesize": 300 * 1024 * 1024,
    }
    if file_type == "mp3":
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
        files = [p for p in Path(temp_dir).iterdir() if p.is_file() and p.stat().st_size > 0]
        if not files:
            raise RuntimeError("لم يتم إنشاء ملف. قد يكون الفيديو خاصًا أو الرابط غير متاح.")
        result = files[0]

        @after_this_request
        def cleanup(response):
            response.call_on_close(lambda: shutil.rmtree(temp_dir, ignore_errors=True))
            return response

        return send_file(
            result,
            as_attachment=True,
            download_name=("OR_om4r.mp3" if file_type == "mp3" else "OR_om4r.mp4"),
            mimetype=("audio/mpeg" if file_type == "mp3" else "video/mp4"),
        )
    except Exception as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        message = str(exc)
        if len(message) > 240:
            message = message[:240]
        return jsonify({"error": "فشل التحميل: " + message}), 502

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)
