import logging
import os
import uuid
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, flash, jsonify, render_template, request
from flask_wtf.csrf import CSRFProtect, generate_csrf
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent


def env_bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "t", "yes", "y", "on"}


def env_int(name, default):
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def ensure_dir(path_value):
    path = Path(path_value)
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

upload_folder = ensure_dir(os.getenv("UPLOAD_FOLDER", BASE_DIR / "uploads"))
max_upload_mb = env_int("MAX_CONTENT_LENGTH_MB", 100)
log_file = Path(os.getenv("LOG_FILE", BASE_DIR / "proctoring.log"))
allowed_video_extensions = {
    ext.strip().lower().lstrip(".")
    for ext in os.getenv("ALLOWED_VIDEO_EXTENSIONS", "mp4,mov,mkv,avi,webm").split(",")
    if ext.strip()
}

app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY", "change-this-in-production"),
    UPLOAD_FOLDER=upload_folder,
    MAX_CONTENT_LENGTH=max_upload_mb * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=env_bool("SESSION_COOKIE_SECURE", False),
    SESSION_COOKIE_SAMESITE=os.getenv("SESSION_COOKIE_SAMESITE", "Lax"),
)

csrf = CSRFProtect(app)


def configure_logging():
    app.logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    app.logger.handlers.clear()
    app.logger.addHandler(stream_handler)
    app.logger.addHandler(file_handler)


configure_logging()

if app.config["SECRET_KEY"] == "change-this-in-production":
    app.logger.warning("SECRET_KEY is using the default value. Set SECRET_KEY in production.")


@app.context_processor
def inject_csrf_token():
    return {"csrf_token": generate_csrf}


@app.after_request
def apply_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


def allowed_video(filename):
    if not filename or "." not in filename:
        return False
    return filename.rsplit(".", 1)[1].lower() in allowed_video_extensions


def analyze_video(file_path):
    # Placeholder hook for real ML/video proctoring pipeline integration.
    file_size_mb = round((Path(file_path).stat().st_size / (1024 * 1024)), 2)
    return {
        "status": "uploaded",
        "message": "Video uploaded and queued for analysis.",
        "size_mb": file_size_mb,
    }


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "proctoring-saas"}), 200


@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    if request.method == "POST":
        video = request.files.get("video")
        if not video or not video.filename:
            flash("Video file is required.")
            return render_template("index.html", result=result)

        if not allowed_video(video.filename):
            allowed = ", ".join(sorted(allowed_video_extensions))
            flash(f"Invalid video file type. Allowed: {allowed}.")
            return render_template("index.html", result=result)

        safe_name = secure_filename(video.filename)
        video_name = f"{uuid.uuid4()}_{safe_name}"
        file_path = os.path.join(app.config["UPLOAD_FOLDER"], video_name)

        try:
            video.save(file_path)
            analysis = analyze_video(file_path)
            result = (
                f"Status: {analysis['status']}\n"
                f"Message: {analysis['message']}\n"
                f"Video size (MB): {analysis['size_mb']}"
            )
            app.logger.info("Video processed filename=%s", safe_name)
        except Exception as error:
            app.logger.exception("Video processing failed")
            flash(f"Video processing failed: {error}")
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)

    return render_template("index.html", result=result)


@app.errorhandler(413)
def file_too_large(_error):
    flash(f"File too large. Max size is {max_upload_mb} MB.")
    return render_template("index.html", result=None), 413


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=env_int("PORT", 5000), debug=env_bool("FLASK_DEBUG", False))
