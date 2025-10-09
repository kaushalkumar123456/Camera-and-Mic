import os
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory, render_template
from werkzeug.utils import secure_filename
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker

# ---------------- config ----------------
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# DATABASE_URL env var expected, examples:
#  - sqlite (local dev) -> sqlite:///device_db.sqlite
#  - Postgres (recommended on Render) -> postgres://...
#  - MySQL -> mysql+pymysql://user:pass@host:3306/device_db
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///device_db.sqlite")
# ----------------------------------------

engine = create_engine(DATABASE_URL, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

class Device(Base):
    __tablename__ = "devices"
    id = Column(Integer, primary_key=True, index=True)
    device_type = Column(String(50))
    device_index = Column(String(100))
    device_name = Column(String(255))
    extra_info = Column(Text)
    detected_at = Column(DateTime, default=datetime.utcnow)

# create table if not exists
Base.metadata.create_all(bind=engine)

app = Flask(__name__, static_folder="static", template_folder="templates")

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/upload_media", methods=["POST"])
def upload_media():
    """
    Accepts multipart/form-data:
      - file: uploaded Blob (audio/video)
      - device_type (optional)
      - device_name (optional)
      - device_index (optional)
    Saves file to uploads/ and inserts a row in devices table.
    """
    f = request.files.get("file")
    if not f:
        return jsonify({"error": "no file provided"}), 400

    filename = secure_filename(f.filename) or f"upload_{int(datetime.utcnow().timestamp())}"
    # prefix timestamp to avoid collisions
    filename = f"{int(datetime.utcnow().timestamp())}_{filename}"
    dest = os.path.join(UPLOAD_DIR, filename)
    f.save(dest)

    device_type = request.form.get("device_type", "recording")
    device_name = request.form.get("device_name", filename)
    device_index = request.form.get("device_index", "")

    db = SessionLocal()
    dev = Device(
        device_type=device_type,
        device_index=str(device_index),
        device_name=device_name,
        extra_info=f"saved:{filename}",
        detected_at=datetime.utcnow()
    )
    db.add(dev)
    db.commit()
    db.refresh(dev)
    db.close()

    return jsonify({"status": "saved", "file": filename, "id": dev.id}), 200

@app.route("/register_devices", methods=["POST"])
def register_devices():
    """
    Accepts JSON { devices: [ { kind, deviceId, label } ] }
    This is for registering client-side enumerated devices (mic/camera) into the DB.
    """
    payload = request.get_json(force=True, silent=True)
    if not payload or "devices" not in payload:
        return jsonify({"error": "no devices in payload"}), 400

    devices = payload["devices"]
    db = SessionLocal()
    inserted = []
    for d in devices:
        # determine type: "audioinput", "videoinput", "audiooutput"
        kind = d.get("kind", "unknown")
        device_type = "audio" if kind == "audioinput" else ("video" if kind == "videoinput" else kind)
        device_index = d.get("deviceId", "")
        device_name = d.get("label", f"{device_type}_{device_index}")
        dev = Device(
            device_type=device_type,
            device_index=str(device_index),
            device_name=device_name,
            extra_info="from client enumerate",
            detected_at=datetime.utcnow()
        )
        db.add(dev)
        db.commit()
        db.refresh(dev)
        inserted.append({"id": dev.id, "device_name": device_name})
    db.close()
    return jsonify({"inserted": inserted}), 200

@app.route("/devices", methods=["GET"])
def list_devices():
    """Return recent device rows (JSON)."""
    limit = int(request.args.get("limit", 100))
    db = SessionLocal()
    rows = db.query(Device).order_by(Device.detected_at.desc()).limit(limit).all()
    db.close()
    return jsonify([{
        "id": r.id,
        "device_type": r.device_type,
        "device_index": r.device_index,
        "device_name": r.device_name,
        "extra_info": r.extra_info,
        "detected_at": r.detected_at.isoformat() if r.detected_at else None
    } for r in rows])

@app.route("/uploads/<path:filename>")
def get_upload(filename):
    """Serve uploaded files (for testing only)."""
    return send_from_directory(UPLOAD_DIR, filename, as_attachment=False)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    # debug=True only for local testing
    app.run(host="0.0.0.0", port=port, debug=True)


