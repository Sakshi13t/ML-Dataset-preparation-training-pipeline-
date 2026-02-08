import shutil
from ultralytics import YOLO
from flask import Flask, request, jsonify, Response, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import subprocess, time, os, cv2, traceback
import datetime
import uuid, threading, yaml, configparser
import datetime as dt
from flask import current_app

# ==========================
# FLASK APP + DB INIT
# ==========================
app = Flask(__name__)
CORS(app)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///cameras.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# ==========================
# DATABASE MODEL
# ==========================
class Camera(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    ip = db.Column(db.String(50))
    username = db.Column(db.String(100))
    password = db.Column(db.String(100))
    status = db.Column(db.String(30))
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())

with app.app_context():
    db.create_all()

# ==========================
# GENERIC UTILITIES
# ==========================
def ping_ip(ip: str) -> bool:
    """Check whether the given IP is reachable."""
    try:
        cmd = ["ping", "-n", "1", ip] if os.name == "nt" else ["ping", "-c", "1", ip]
        output = subprocess.check_output(cmd, universal_newlines=True)
        return "TTL=" in output or "ttl=" in output
    except subprocess.CalledProcessError:
        return False
    except Exception as e:
        print(f"[Ping Error] {e}")
        return False

def test_rtsp_connection(rtsp_url: str, timeout: int = 4) -> bool:
    """Try opening RTSP stream to verify connectivity."""
    try:
        cap = cv2.VideoCapture(rtsp_url)
        start = time.time()
        while time.time() - start < timeout:
            ret, _ = cap.read()
            if ret:
                cap.release()
                return True
            time.sleep(0.5)
        cap.release()
        return False
    except Exception as e:
        print(f"[RTSP Test Error] {e}")
        return False


def generate_frames(rtsp_url):
    """Continuously read frames and yield MJPEG stream."""
    try:
        cap = cv2.VideoCapture(rtsp_url)
        if not cap.isOpened():
            print(f"[Stream] Unable to open RTSP stream: {rtsp_url}")
            yield b''  # End the response gracefully
            return

        while True:
            success, frame = cap.read()
            if not success:
                print("[Stream] Frame not read successfully, retrying...")
                time.sleep(0.5)
                continue
            ret, buffer = cv2.imencode('.jpg', frame)
            if not ret:
                print("[Stream] Frame encoding failed, skipping...")
                continue
            frame = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
    except GeneratorExit:
        print("[Stream] Client disconnected.")
    except Exception as e:
        print(f"[Stream Error] {traceback.format_exc()}")
    finally:
        try:
            cap.release()
        except:
            pass

# ==========================
# CAMERA ENDPOINTS (PAGE 1)
# ==========================
@app.route("/camera/test", methods=["POST"])
def test_camera():
    """Ping + RTSP test for given camera credentials."""
    try:
        data = request.json or {}
        ip = data.get("ip")
        username = data.get("username", "")
        password = data.get("password", "")

        if not ip:
            return jsonify({"success": False, "message": "Camera IP required"}), 200

        if not ping_ip(ip):
            return jsonify({"success": False, "message": f"Camera {ip} not reachable"}), 200

        rtsp_url = f"rtsp://{username}:{password}@{ip}:554/cam/realmonitor?channel=1&subtype=0"

        if not test_rtsp_connection(rtsp_url):
            return jsonify({"success": False, "message": f"RTSP connection failed for {ip}"}), 200

        return jsonify({
            "success": True,
            "message": f"Camera {ip} connected successfully",
            "rtsp_url": rtsp_url
        }), 200
    except Exception:
        print(f"[Test Camera Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Internal server error"}), 200


@app.route("/camera/add", methods=["POST"])
def add_camera():
    """Add a new camera to the database."""
    try:
        data = request.json or {}
        name = data.get("name")
        ip = data.get("ip")
        username = data.get("username", "")
        password = data.get("password", "")
        status = data.get("status", "Not Tested")

        if not name or not ip:
            return jsonify({"success": False, "message": "Camera name and IP required"}), 200

        if Camera.query.filter_by(ip=ip).first():
            return jsonify({"success": False, "message": f"Camera with IP {ip} already exists"}), 200

        new_cam = Camera(name=name, ip=ip, username=username, password=password, status=status)
        db.session.add(new_cam)
        db.session.commit()

        return jsonify({"success": True, "message": "Camera added successfully"}), 200
    except Exception:
        print(f"[Add Camera Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to add camera"}), 200

@app.route("/camera/update/<int:id>", methods=["PUT"])
def update_camera(id):
    """Update camera information."""
    try:
        cam = Camera.query.get(id)
        if not cam:
            return jsonify({"success": False, "message": "Camera not found"}), 200

        data = request.json or {}
        cam.name = data.get("name", cam.name)
        cam.ip = data.get("ip", cam.ip)
        cam.username = data.get("username", cam.username)
        cam.password = data.get("password", cam.password)
        cam.status = data.get("status", cam.status)
        db.session.commit()

        return jsonify({"success": True, "message": "Camera updated successfully"}), 200
    except Exception:
        print(f"[Update Camera Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to update camera"}), 200


# ===== MRP + CAMERA DELETE SYNC HELPER =====
CONFIG_FILE = "config.properties"


def _load_cfg() -> configparser.ConfigParser:
    # Use RawConfigParser so '%' is allowed in values (no interpolation)
    cfg = configparser.RawConfigParser()
    if os.path.exists(CONFIG_FILE):
        cfg.read(CONFIG_FILE)
    return cfg


def _save_cfg(cfg: configparser.ConfigParser):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        cfg.write(f)


def _delete_loader_from_cfg(loader_name: str) -> bool:
    """
    Remove loader section(s) from config.properties.
    Returns True if something was removed.
    """
    cfg = _load_cfg()
    changed = False

    # 1) Direct section match
    if cfg.has_section(loader_name):
        cfg.remove_section(loader_name)
        changed = True

    # 2) Match by 'loader' key inside any section
    to_remove = []
    for sec in cfg.sections():
        if cfg.get(sec, "loader", fallback="").strip() == loader_name:
            to_remove.append(sec)

    for sec in to_remove:
        cfg.remove_section(sec)
        changed = True

    if changed:
        _save_cfg(cfg)
    return changed


@app.route("/camera/delete/<int:id>", methods=["DELETE"])
def delete_camera(id):
    """
    Delete a camera from the database AND its corresponding loader from config.properties
    (keeps dashboard and MRP config in sync).
    """
    try:
        cam = Camera.query.get(id)
        if not cam:
            return jsonify({"success": False, "message": "Camera not found"}), 200

        loader_name = cam.name

        # Delete from DB
        db.session.delete(cam)
        db.session.commit()

        # Delete loader config as well
        removed = _delete_loader_from_cfg(loader_name)
        msg = "Camera deleted successfully"
        if removed:
            msg += " and corresponding loader removed from config.properties"

        return jsonify({"success": True, "message": msg}), 200
    except Exception:
        print(f"[Delete Camera Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to delete camera"}), 200

@app.route("/camera/list", methods=["GET"])
def list_cameras():
    """Return all cameras."""
    try:
        cameras = Camera.query.order_by(Camera.id).all()
        if not cameras:
            return jsonify({"success": True, "cameras": [], "message": "No cameras found"}), 200

        result = [
            {
                "id": c.id,
                "name": c.name,
                "ip": c.ip,
                "username": c.username,
                "password": c.password,
                "status": c.status,
                "created_at": c.created_at
            }
            for c in cameras
        ]
        return jsonify({"success": True, "cameras": result}), 200
    except Exception:
        print(f"[List Cameras Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to fetch cameras"}), 200


@app.route('/camera/stream/<int:id>')
def stream_camera(id):
    """Start streaming from a saved camera."""
    try:
        cam = Camera.query.get(id)
        if not cam:
            return jsonify({"success": False, "message": "Camera not found"}), 200

        rtsp_url = f"rtsp://{cam.username}:{cam.password}@{cam.ip}:554/cam/realmonitor?channel=1&subtype=0"
        print(f"[Stream] Starting stream for camera {cam.name} ({cam.ip})")

        return Response(generate_frames(rtsp_url),
                        mimetype='multipart/x-mixed-replace; boundary=frame')
    except Exception:
        print(f"[Stream Camera Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to start stream"}), 200

@app.route('/camera/preview', methods=['POST'])
def preview_camera():
    """Start live preview stream directly from RTSP credentials (without saving to DB)."""
    try:
        data = request.json or {}
        ip = data.get("ip")
        username = data.get("username", "")
        password = data.get("password", "")

        if not ip:
            return jsonify({"success": False, "message": "Camera IP required"}), 200

        rtsp_url = f"rtsp://{username}:{password}@{ip}:554/cam/realmonitor?channel=1&subtype=0"
        print(f"[Preview] Starting live preview for camera {ip}")

        if not test_rtsp_connection(rtsp_url):
            return jsonify({"success": False, "message": f"Failed to connect to camera {ip}"}), 200

        return Response(generate_frames(rtsp_url),
                        mimetype='multipart/x-mixed-replace; boundary=frame')
    except Exception:
        print(f"[Preview Camera Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to preview camera"}), 200

@app.route("/camera/config/<int:id>", methods=["GET"])
def open_mrp_config(id):
    """Route for Edit icon → Direct to MRP Configuration Page (frontend can use config_url)."""
    try:
        cam = Camera.query.get(id)
        if not cam:
            return jsonify({"success": False, "message": "Camera not found"}), 200

        config_page_url = f"/mrp/config/{cam.id}"
        return jsonify({
            "success": True,
            "message": f"Redirect to MRP config page for {cam.name}",
            "camera": {
                "id": cam.id,
                "name": cam.name,
                "ip": cam.ip,
                "username": cam.username,
                "status": cam.status
            },
            "config_url": config_page_url
        }), 200
    except Exception:
        print(f"[Config Camera Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to open config"}), 200

# ==========================
# MRP CONFIG (PAGE 2)
# ==========================

MRP_DEFAULTS = {
    "ok_confidence": "0.1",
    "notok_confidence": "0.2",
    "relay_command": "R1#1#10#$#",
    "not_ok_counter": "5",
    "centering_threshold": "0.24",
    "cooldown_seconds": "40",
}

# ---- RTSP helpers (simplified, no encoding) ----
def _sanitize_rtsp(url: str) -> str:
    """
    For now, only strip whitespace and return as-is.
    Avoid re-encoding to prevent 'Amazin%4012' -> 'Amazin%254012'.
    """
    return (url or "").strip()


def _build_rtsp(user: str, pw: str, ip: str) -> str:
    """
    Build RTSP from plain username/password/ip, no URL encoding.
    This matches the behaviour of /camera/test.
    """
    return f"rtsp://{user}:{pw}@{ip}:554/cam/realmonitor?channel=1&subtype=0"


def _section_to_dict(sec_name: str, cfg: configparser.ConfigParser) -> dict:
    d = {k: v for k, v in cfg[sec_name].items()}
    d["loader"] = d.get("loader", sec_name)
    return {
        "loader": d.get("loader", "").strip(),
        "rtsp_url": d.get("rtsp_url", "").strip(),
        "relay_ip": d.get("relay_ip", "").strip(),
        "ok_confidence": d.get("ok_confidence", MRP_DEFAULTS["ok_confidence"]),
        "notok_confidence": d.get("notok_confidence", MRP_DEFAULTS["notok_confidence"]),
        "relay_command": d.get("relay_command", MRP_DEFAULTS["relay_command"]),
        "not_ok_counter": d.get("not_ok_counter", MRP_DEFAULTS["not_ok_counter"]),
        "centering_threshold": d.get("centering_threshold", MRP_DEFAULTS["centering_threshold"]),
        "cooldown_seconds": d.get("cooldown_seconds", MRP_DEFAULTS["cooldown_seconds"]),
    }

def _validate_loader(payload: dict):
    name = (payload.get("loader") or "").strip()
    rtsp = (payload.get("rtsp_url") or "").strip()
    relay_ip = (payload.get("relay_ip") or "").strip()
    if not name:
        return False, "loader is required"
    if not relay_ip:
        return False, f"relay_ip is required for loader '{name}'"
    if not rtsp:
        return False, f"rtsp_url is required for loader '{name}' (prefilled from camera page)"
    return True, ""


def _upsert_section(cfg: configparser.ConfigParser, data: dict):
    name = data["loader"].strip()
    if not name:
        raise ValueError("loader missing")
    sec = name
    if not cfg.has_section(sec):
        cfg.add_section(sec)
    fields = {
        "loader": name,
        "rtsp_url": _sanitize_rtsp(data.get("rtsp_url", "")),  # strip only
        "relay_ip": str(data.get("relay_ip", "")),
        "ok_confidence": str(data.get("ok_confidence", MRP_DEFAULTS["ok_confidence"])),
        "notok_confidence": str(data.get("notok_confidence", MRP_DEFAULTS["notok_confidence"])),
        "relay_command": str(data.get("relay_command", MRP_DEFAULTS["relay_command"])),
        "not_ok_counter": str(data.get("not_ok_counter", MRP_DEFAULTS["not_ok_counter"])),
        "centering_threshold": str(data.get("centering_threshold", MRP_DEFAULTS["centering_threshold"])),
        "cooldown_seconds": str(data.get("cooldown_seconds", MRP_DEFAULTS["cooldown_seconds"])),
    }
    for k, v in fields.items():
        cfg.set(sec, k, v)


@app.route("/mrp/defaults", methods=["GET"])
def mrp_defaults():
    """Return default values for a loader form."""
    return jsonify({"success": True, "defaults": MRP_DEFAULTS}), 200


@app.route("/mrp/prefill", methods=["GET"])
def mrp_prefill_from_cameras():
    """
    Build loader rows from Camera DB, overlaying existing config if present.
    Returned list is safe to render into the UI. RTSP is included but your UI can keep it hidden.
    """
    try:
        cfg = _load_cfg()
        existing = {}
        for sec in cfg.sections():
            row = _section_to_dict(sec, cfg)
            existing[row["loader"]] = row

        cameras = Camera.query.order_by(Camera.id).all()
        out = []
        for c in cameras:
            rtsp = _build_rtsp(c.username or "", c.password or "", c.ip)
            base = {
                "loader": c.name,
                "rtsp_url": rtsp,
                "relay_ip": c.ip,
                **MRP_DEFAULTS
            }
            if c.name in existing:
                saved = existing[c.name]
                base.update({k: v for k, v in saved.items() if v not in (None, "")})
            out.append(base)

        return jsonify({"success": True, "loaders": out}), 200
    except Exception:
        print(f"[MRP Prefill Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to prefill loaders"}), 200

@app.route("/mrp/config", methods=["GET"])
def mrp_get_config():
    """Return config.properties as JSON sections."""
    try:
        cfg = _load_cfg()
        sections = []
        for sec in cfg.sections():
            sections.append(_section_to_dict(sec, cfg))
        return jsonify({"success": True, "sections": sections}), 200
    except Exception:
        print(f"[MRP Get Config Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to read config"}), 200

@app.route("/mrp/config", methods=["PUT"])
def mrp_save_all():
    """
    Save ALL loaders to config.properties.
    Body:
    {
      "loaders": [ {loader, rtsp_url, relay_ip, ok_confidence, notok_confidence,
                    relay_command, not_ok_counter, centering_threshold, cooldown_seconds}, ... ]
    }
    """
    try:
        data = request.json or {}
        loaders = data.get("loaders") or []
        if not isinstance(loaders, list) or not loaders:
            return jsonify({"success": False, "message": "loaders array required"}), 200

        # Use RawConfigParser here as well to avoid '%' interpolation issues
        cfg = configparser.RawConfigParser()

        for row in loaders:
            ok, msg = _validate_loader(row)
            if not ok:
                return jsonify({"success": False, "message": msg}), 200
            _upsert_section(cfg, row)

        _save_cfg(cfg)
        return jsonify({"success": True, "message": f"Saved {len(loaders)} loader configuration(s)."}), 200
    except Exception:
        print(f"[MRP Save All Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to save config"}), 200

@app.route("/mrp/loader/<string:loader_name>", methods=["GET"])
def mrp_get_single_loader(loader_name: str):
    """
    Return a single loader row, merging:
    - config.properties (if exists)
    - otherwise Camera DB + defaults (like /mrp/prefill)
    Useful for per-loader 'Reset' in the UI.
    """
    try:
        cfg = _load_cfg()

        # 1) Direct config section match
        if cfg.has_section(loader_name):
            row = _section_to_dict(loader_name, cfg)
            return jsonify({"success": True, "loader": row}), 200

        # 2) Search section where loader field matches
        for sec in cfg.sections():
            if cfg.get(sec, "loader", fallback="").strip() == loader_name:
                row = _section_to_dict(sec, cfg)
                return jsonify({"success": True, "loader": row}), 200

        # 3) Fallback: Camera DB + defaults (same logic as mrp_prefill)
        cam = Camera.query.filter_by(name=loader_name).first()
        if cam:
            row = {
                "loader": cam.name,
                "rtsp_url": _build_rtsp(cam.username or "", cam.password or "", cam.ip),
                "relay_ip": cam.ip,
                **MRP_DEFAULTS
            }
            return jsonify({"success": True, "loader": row}), 200

        return jsonify({"success": False, "message": "Loader not found"}), 200
    except Exception:
        print(f"[MRP Get Single Loader Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to fetch loader"}), 200


@app.route("/mrp/config/download", methods=["GET"])
def mrp_download_config():
    """
    Download the current config.properties file.

    Frontend can call this directly via a link or button.
    If the file does not exist yet, returns a JSON error.
    """
    try:
        if not os.path.exists(CONFIG_FILE):
            # Stay consistent with your other APIs: 200 with success=false
            return jsonify({
                "success": False,
                "message": f"'{CONFIG_FILE}' not found. Please save at least one loader configuration first."
            }), 200

        # Use send_file to trigger browser download
        return send_file(
            CONFIG_FILE,
            mimetype="text/plain",
            as_attachment=True,
            download_name="config.properties"
        )
    except Exception:
        print(f"[MRP Download Config Error] {traceback.format_exc()}")
        return jsonify({
            "success": False,
            "message": "Failed to download config file"
        }), 200

@app.route("/mrp/loader/<string:loader_name>", methods=["PATCH"])
def mrp_upsert_single(loader_name: str):
    """
    Upsert a single loader section.
    Body: same fields as a loader row. loader field is optional; path param wins.
    """
    try:
        payload = request.json or {}
        payload["loader"] = loader_name
        ok, msg = _validate_loader(payload)
        if not ok:
            return jsonify({"success": False, "message": msg}), 200

        cfg = _load_cfg()
        _upsert_section(cfg, payload)
        _save_cfg(cfg)
        return jsonify({"success": True, "message": f"Saved loader '{loader_name}'."}), 200
    except Exception:
        print(f"[MRP Upsert Loader Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to save loader"}), 200

@app.route("/mrp/loader/<string:loader_name>", methods=["DELETE"])
def mrp_delete_loader(loader_name: str):
    """
    Delete a loader section from config.properties AND the corresponding camera from DB.
    Mirrors PyQt remove_camera_everywhere behaviour.
    """
    try:
        removed_cfg = _delete_loader_from_cfg(loader_name)

        removed_cam = False
        cam = Camera.query.filter_by(name=loader_name).first()
        if cam:
            db.session.delete(cam)
            db.session.commit()
            removed_cam = True

        if not removed_cfg and not removed_cam:
            return jsonify({"success": False, "message": "Loader/camera not found"}), 200

        parts = []
        if removed_cfg:
            parts.append("loader removed from config")
        if removed_cam:
            parts.append("camera deleted from DB")

        return jsonify({"success": True, "message": ", ".join(parts)}), 200
    except Exception:
        print(f"[MRP Delete Loader Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to delete loader"}), 200

@app.route("/mrp/rtsp/<string:loader_name>", methods=["GET"])
def mrp_get_rtsp(loader_name: str):
    """
    Return sanitized RTSP for the given loader. Prefer config; fall back to DB camera.
    """
    try:
        cfg = _load_cfg()
        # direct section
        if cfg.has_section(loader_name):
            url = cfg.get(loader_name, "rtsp_url", fallback="").strip()
            if url:
                return jsonify({"success": True, "rtsp_url": _sanitize_rtsp(url)}), 200

        # match by loader key
        for sec in cfg.sections():
            if cfg.get(sec, "loader", fallback="").strip() == loader_name:
                url = cfg.get(sec, "rtsp_url", fallback="").strip()
                if url:
                    return jsonify({"success": True, "rtsp_url": _sanitize_rtsp(url)}), 200

        # fallback DB
        cam = Camera.query.filter_by(name=loader_name).first()
        if cam:
            rtsp = _build_rtsp(cam.username or "", cam.password or "", cam.ip)
            return jsonify({"success": True, "rtsp_url": _sanitize_rtsp(rtsp)}), 200

        return jsonify({"success": False, "message": "RTSP not found for loader"}), 200
    except Exception:
        print(f"[MRP Get RTSP Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to fetch RTSP"}), 200

@app.route('/mrp/preview/<string:loader_name>', methods=['GET'])
def mrp_preview_loader(loader_name: str):
    """
    MJPEG preview for a loader. RTSP from config, else DB.
    Does not pre-test RTSP; generate_frames handles failures.
    """
    try:
        cfg = _load_cfg()
        rtsp = ""

        # config direct section
        if cfg.has_section(loader_name):
            rtsp = cfg.get(loader_name, "rtsp_url", fallback="").strip()

        # search by loader field
        if not rtsp:
            for sec in cfg.sections():
                if cfg.get(sec, "loader", fallback="").strip() == loader_name:
                    rtsp = cfg.get(sec, "rtsp_url", fallback="").strip()
                    break

        # fallback DB
        if not rtsp:
            cam = Camera.query.filter_by(name=loader_name).first()
            if cam:
                rtsp = _build_rtsp(cam.username or "", cam.password or "", cam.ip)

        if not rtsp:
            return jsonify({"success": False, "message": f"No RTSP URL for loader '{loader_name}'"}), 200

        rtsp = _sanitize_rtsp(rtsp)
        print(f"[MRP Preview] Using RTSP: {rtsp}")

        return Response(generate_frames(rtsp), mimetype='multipart/x-mixed-replace; boundary=frame')
    except Exception:
        print(f"[MRP Preview Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to preview loader"}), 200

### ===Video Recording=== ###

# =============== DATASET RECORDING CONFIG ===============
DATASET_DIR = "recorded_videos"
os.makedirs(DATASET_DIR, exist_ok=True)

# in-memory store for active recordings
# recording_id -> dict with metadata and control objects
active_recordings = {}

LAST_RECORDED_VIDEO_PATH = None
LAST_RECORDED_FILE_NAME = None

def _record_rtsp_to_file(recording_id: str, rtsp_url: str, max_seconds: int = 180):
    """
    Background worker: record RTSP stream to an .avi file for up to max_seconds
    or until stop_event is set.

    This version fixes the "video too fast" issue by:
    - Prefering camera-reported FPS *if* it's in a sane range (5–30)
    - Falling back to a conservative default FPS (e.g. 10) otherwise
    - Not doing any aggressive FPS "estimation" that can overshoot
    """
    rec = active_recordings.get(recording_id)
    if not rec:
        print(f"[Record] Unknown recording_id={recording_id}")
        return

    file_path = rec["file_path"]
    stop_event = rec["stop_event"]
    print(f"[Record] Starting recording {recording_id} -> {file_path}")

    cap = cv2.VideoCapture(rtsp_url)
    if not cap.isOpened():
        print(f"[Record] Failed to open RTSP: {rtsp_url}")
        rec["status"] = "error"
        rec["error"] = "Failed to open RTSP stream"
        return

    writer = None
    frame_count = 0
    start_time = time.time()

    # --------- DECIDE FPS (simple & safe) ---------
    DEFAULT_FPS = 10.0  # <-- tweak this if you want slightly faster/slower playback
    cam_fps = cap.get(cv2.CAP_PROP_FPS)

    if cam_fps is not None and cam_fps >= 5 and cam_fps <= 30:
        fps = float(cam_fps)
        print(f"[Record] Using camera FPS: {fps}")
    else:
        fps = DEFAULT_FPS
        print(f"[Record] CAP_PROP_FPS invalid ({cam_fps}), using default FPS={fps}")

    try:
        while not stop_event.is_set() and (time.time() - start_time) < max_seconds:
            ret, frame = cap.read()
            if not ret or frame is None:
                # small delay to avoid busy loop if stream hiccups
                time.sleep(0.05)
                continue

            if writer is None:
                # Initialize writer using the first valid frame
                h, w = frame.shape[:2]
                fourcc = cv2.VideoWriter_fourcc(*'XVID')
                writer = cv2.VideoWriter(file_path, fourcc, fps, (w, h))
                rec["width"] = w
                rec["height"] = h
                rec["fps"] = fps

            writer.write(frame)
            frame_count += 1

        duration = time.time() - start_time
        rec["frame_count"] = frame_count
        rec["duration_seconds"] = round(duration, 2)
        rec["status"] = "finished"
        print(
            f"[Record] Finished recording {recording_id}, "
            f"frames={frame_count}, duration={duration:.2f}s, fps_header={fps:.2f}"
        )
    except Exception:
        print(f"[Record Error] {traceback.format_exc()}")
        rec["status"] = "error"
        rec["error"] = "Exception during recording"
    finally:
        if writer is not None:
            writer.release()
        cap.release()


@app.route("/dataset/record/start", methods=["POST"])
def dataset_start_record():
    """
    Start recording a dataset video.

    Body JSON (either):
    {
      "rtsp_url": "rtsp://user:pass@ip:554/...",
      "max_seconds": 180
    }
    OR
    {
      "camera_id": 1,
      "max_seconds": 180
    }
    """
    global LAST_RECORDED_VIDEO_PATH, LAST_RECORDED_FILE_NAME

    try:
        data = request.json or {}
        rtsp_url = (data.get("rtsp_url") or "").strip()
        camera_id = data.get("camera_id")
        max_seconds = int(data.get("max_seconds", 180))

        # --- Resolve RTSP if camera_id is provided ---
        if not rtsp_url and camera_id is not None:
            cam = Camera.query.get(camera_id)
            if not cam:
                return jsonify({"success": False, "message": "Camera not found"}), 200

            # Same pattern used elsewhere
            rtsp_url = f"rtsp://{cam.username or ''}:{cam.password or ''}@{cam.ip}:554/cam/realmonitor?channel=1&subtype=0"

        if not rtsp_url:
            return jsonify({"success": False, "message": "rtsp_url or camera_id is required"}), 200

        # prepare file name + metadata
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        file_name = f"video_{ts}.avi"
        file_path = os.path.join(DATASET_DIR, file_name)

        recording_id = str(uuid.uuid4())
        stop_event = threading.Event()

        active_recordings[recording_id] = {
            "id": recording_id,
            "rtsp_url": rtsp_url,
            "file_name": file_name,
            "file_path": file_path,
            "status": "recording",
            "created_at": dt.datetime.utcnow().isoformat() + "Z",
            "frame_count": 0,
            "duration_seconds": 0,
            "stop_event": stop_event,
            "error": None
        }

        # Remember this as "last recorded video" for the single-user system
        LAST_RECORDED_VIDEO_PATH = file_path
        LAST_RECORDED_FILE_NAME = file_name

        t = threading.Thread(
            target=_record_rtsp_to_file,
            args=(recording_id, rtsp_url, max_seconds),
            daemon=True
        )
        active_recordings[recording_id]["thread"] = t
        t.start()

        return jsonify({
            "success": True,
            "recording_id": recording_id,
            "file_name": file_name,
            "file_path": file_path,
            "max_seconds": max_seconds
        }), 200

    except Exception:
        print(f"[Dataset Start Record Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to start recording"}), 200

@app.route("/dataset/record/stop/<string:recording_id>", methods=["POST"])
def dataset_stop_record(recording_id: str):
    """
    Stop an ongoing recording earlier than max_seconds.
    """
    try:
        rec = active_recordings.get(recording_id)
        if not rec:
            return jsonify({"success": False, "message": "Recording not found"}), 200

        if rec["status"] not in ("recording",):
            # already finished or errored -> just return current state
            return jsonify({"success": True, "recording": _public_recording(rec)}), 200

        rec["stop_event"].set()
        return jsonify({"success": True, "message": "Stopping recording", "recording": _public_recording(rec)}), 200
    except Exception:
        print(f"[Dataset Stop Record Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to stop recording"}), 200

def _public_recording(rec: dict) -> dict:
    return {
        "id": rec.get("id"),
        "rtsp_url": rec.get("rtsp_url"),
        "file_name": rec.get("file_name"),
        "status": rec.get("status"),
        "created_at": rec.get("created_at"),
        "frame_count": rec.get("frame_count"),
        "duration_seconds": rec.get("duration_seconds"),
        "error": rec.get("error"),
    }

@app.route("/dataset/record/status/<string:recording_id>", methods=["GET"])
def dataset_record_status(recording_id: str):
    """
    Get current status of a recording.
    status: recording | finished | error
    """
    try:
        rec = active_recordings.get(recording_id)
        if not rec:
            return jsonify({"success": False, "message": "Recording not found"}), 200

        return jsonify({"success": True, "recording": _public_recording(rec)}), 200
    except Exception:
        print(f"[Dataset Record Status Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to fetch status"}), 200

@app.route("/dataset/videos", methods=["GET"])
def dataset_list_videos():
    """
    List recorded video files in DATASET_DIR.
    """
    try:
        files = []
        for fname in sorted(os.listdir(DATASET_DIR)):
            if not fname.lower().endswith((".avi", ".mp4", ".mkv")):
                continue
            path = os.path.join(DATASET_DIR, fname)
            size = os.path.getsize(path)
            files.append({
                "file_name": fname,
                "size_bytes": size
            })
        return jsonify({"success": True, "videos": files}), 200
    except Exception:
        print(f"[Dataset List Videos Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to list videos"}), 200

@app.route("/dataset/video/<path:file_name>", methods=["GET"])
def dataset_download_video(file_name: str):
    try:
        path = os.path.join(DATASET_DIR, file_name)
        if not os.path.exists(path):
            return jsonify({"success": False, "message": "File not found"}), 200

        return send_file(
            path,
            as_attachment=True,
            download_name=file_name,
            mimetype="application/octet-stream",
            conditional=False
        )
    except Exception:
        print(f"[Dataset Download Video Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to download video"}), 200

# ============================================================
# =============== FRAME EXTRACTION ENDPOINTS =================
# ============================================================

UPLOAD_DIR = "uploads/videos"
FRAME_OUT_DIR = "filtered_frames"
ALL_FRAMES_DIR = os.path.join("Filtered_Frames", "All_Frames")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(FRAME_OUT_DIR, exist_ok=True)
os.makedirs(ALL_FRAMES_DIR, exist_ok=True)

# In-memory extraction tasks
frame_tasks = {}     # task_id -> metadata + status + flags

@app.route("/frames/upload", methods=["POST"])
def upload_video_file():
    """
    Upload a custom video for frame extraction.
    Frontend: <input type="file">
    """
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "message": "No file part"}), 200

        f = request.files["file"]

        if f.filename == "":
            return jsonify({"success": False, "message": "Empty filename"}), 200

        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in [".mp4", ".avi", ".mov", ".mkv"]:
            return jsonify({"success": False, "message": "Invalid video format"}), 200

        save_name = f"{uuid.uuid4()}{ext}"
        save_path = os.path.abspath(os.path.join(UPLOAD_DIR, save_name))
        # save_path = os.path.join(UPLOAD_DIR, save_name)
        f.save(save_path)

        return jsonify({
            "success": True,
            "file_name": save_name,
            "file_path": save_path
        }), 200

    except Exception:
        print(f"[Upload Video Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to upload"}), 200

def _frame_extraction_worker(task_id: str):
    """Background worker for frame extraction."""
    task = frame_tasks.get(task_id)
    if not task:
        return

    video_path = task["video_path"]
    model_path = task["model_path"]
    conf_th = task["confidence"]
    center_tol = task["center_tol"]
    area_ratio = task["area_ratio"]
    stop_event = task["stop_event"]

    try:
        model = YOLO(model_path)
        cap = cv2.VideoCapture(video_path)

        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        vid_name = os.path.splitext(os.path.basename(video_path))[0]
        out_dir = os.path.join(FRAME_OUT_DIR, f"extracted_{vid_name}_{ts}")

        if os.path.exists(out_dir):
            shutil.rmtree(out_dir)
        os.makedirs(out_dir, exist_ok=True)

        count = 0
        saved = 0

        while cap.isOpened():
            if stop_event.is_set():
                task["status"] = "stopped"
                break

            ret, frame = cap.read()
            if not ret:
                break

            results = model(frame)
            boxes = results[0].boxes

            h, w = frame.shape[:2]
            frame_center_x = w / 2
            frame_center_y = h / 2
            frame_area = w * h

            matched = False

            if boxes is not None:
                for box in boxes:
                    conf = box.conf.item()
                    if conf < conf_th:
                        continue

                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    cx = (x1 + x2) / 2
                    cy = (y1 + y2) / 2
                    box_area = (x2 - x1) * (y2 - y1)

                    x_off = abs(cx - frame_center_x) / w
                    y_off = abs(cy - frame_center_y) / h

                    if (
                        x_off < center_tol and
                        y_off < center_tol and
                        (box_area / frame_area) > area_ratio
                    ):
                        saved_path = os.path.join(out_dir, f"frame_{count}.jpg")
                        cv2.imwrite(saved_path, frame)
                        saved += 1
                        matched = True
                        break

            count += 1
            if count % 30 == 0:
                task["progress"] = f"Checked {count} frames..."

        cap.release()

        # Copy all frames into consolidated folder
        global_counter = task.get("global_counter", 0)
        for fname in sorted(os.listdir(out_dir)):
            if fname.lower().endswith((".jpg", ".png")):
                src = os.path.join(out_dir, fname)
                dst = os.path.join(ALL_FRAMES_DIR, f"frame_{global_counter}.jpg")
                shutil.copy2(src, dst)
                global_counter += 1

        task["global_counter"] = global_counter
        task["saved"] = saved
        task["output_dir"] = out_dir
        if task["status"] != "stopped":
            task["status"] = "completed"

    except Exception:
        task["status"] = "error"
        task["error"] = traceback.format_exc()

@app.route("/frames/extract/start", methods=["POST"])
def start_frame_extraction():
    """
    Starts a background extraction process.
    Body:
    {
      "video_path": "uploads/videos/xxx.mp4",
      "model_path": "bag_detector.pt",
      "confidence": 0.7,
      "center_tolerance": 0.2,
      "area_ratio": 0.10
    }
    """
    try:
        # data = request.json or {}
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form.to_dict()

        video_path = data.get("video_path")
        model_path = data.get("model_path", "BAG-DETECTOR/bag_detector.pt")
        conf = float(data.get("confidence", 0.7))
        center = float(data.get("center_tolerance", 0.2))
        area = float(data.get("min_area_ratio", 0.10))

        if not video_path or not os.path.exists(video_path):
            return jsonify({"success": False, "message": "Invalid video_path"}), 200

        task_id = str(uuid.uuid4())
        stop_event = threading.Event()

        frame_tasks[task_id] = {
            "id": task_id,
            "video_path": video_path,
            "model_path": model_path,
            "confidence": conf,
            "center_tol": center,
            "area_ratio": area,
            "progress": "Starting...",
            "status": "running",
            "stop_event": stop_event,
            "saved": 0,
            "output_dir": None,
            "error": None
        }

        t = threading.Thread(target=_frame_extraction_worker, args=(task_id,), daemon=True)
        frame_tasks[task_id]["thread"] = t
        t.start()

        return jsonify({"success": True, "task_id": task_id}), 200

    except Exception:
        print(f"[Start Frame Extraction Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to start extraction"}), 200

@app.route("/frames/extract/stop/<task_id>", methods=["POST"])
def stop_frame_extraction(task_id):
    """Stop extraction early."""
    task = frame_tasks.get(task_id)
    if not task:
        return jsonify({"success": False, "message": "Task not found"}), 200

    if task["status"] != "running":
        return jsonify({"success": True, "message": "Task already completed"}), 200

    task["stop_event"].set()
    task["status"] = "stopping"

    return jsonify({"success": True, "message": "Stopping extraction"}), 200

@app.route("/frames/extract/status/<task_id>", methods=["GET"])
def frame_extraction_status(task_id):
    """Poll extraction task status."""
    task = frame_tasks.get(task_id)
    if not task:
        return jsonify({"success": False, "message": "Task not found"}), 200

    return jsonify({
        "success": True,
        "task": {
            "id": task_id,
            "status": task["status"],
            "progress": task.get("progress", ""),
            "saved_frames": task.get("saved", 0),
            "output_dir": task.get("output_dir"),
            "error": task.get("error")
        }
    }), 200

@app.route("/frames/extract/list/<task_id>", methods=["GET"])
def list_extracted_frames(task_id):
    """List all frames extracted for this task."""
    task = frame_tasks.get(task_id)
    if not task or not task.get("output_dir"):
        return jsonify({"success": False, "message": "Task not found or not completed"}), 200

    out_dir = task["output_dir"]
    files = [
        f for f in sorted(os.listdir(out_dir))
        if f.lower().endswith((".jpg", ".png"))
    ]

    return jsonify({
        "success": True,
        "frames": files
    }), 200

@app.route("/frames/extract/frame/<task_id>/<file_name>", methods=["GET"])
def download_extracted_frame(task_id, file_name):
    """Download a single extracted frame."""
    task = frame_tasks.get(task_id)
    if not task or not task.get("output_dir"):
        return jsonify({"success": False, "message": "Task not found"}), 200

    path = os.path.join(task["output_dir"], file_name)
    if not os.path.exists(path):
        return jsonify({"success": False, "message": "File not found"}), 200

    return send_file(path, as_attachment=True, download_name=file_name)


# ========Annotation Page=====
# 1. GET all images for annotation
@app.route("/annotation/images", methods=["GET"])
def get_annotation_images():
    """
    Optional query param:
    /annotation/images?image_dir=dataset/annotations/images
    """

    image_dir = request.args.get("image_dir", "dataset/annotations/images")

    if not os.path.exists(image_dir):
        return jsonify({"images": []})

    files = sorted([
        f for f in os.listdir(image_dir)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    ])
    return jsonify({"images": files})

@app.route("/annotation/labels", methods=["GET"])
def get_image_labels():
    """
    /annotation/labels?image_name=file1.jpg&label_dir=dataset/annotations/labels
    """

    image_name = request.args.get("image_name")
    label_dir = request.args.get("label_dir", "dataset/annotations/labels")

    if not image_name:
        return jsonify({"labels": []})

    label_path = os.path.join(label_dir, image_name.rsplit(".", 1)[0] + ".txt")

    if not os.path.exists(label_path):
        return jsonify({"labels": []})

    boxes = []
    with open(label_path, "r") as f:
        for line in f:
            cls, x, y, w, h = map(float, line.split())
            boxes.append({
                "class": int(cls),
                "x": x, "y": y,
                "w": w, "h": h
            })

    return jsonify({"labels": boxes})

# POST to save annotation boxes
@app.route("/annotation/save", methods=["POST"])
def save_annotation():
    """
    Request Body:
    {
       "image_name": "001.jpg",
       "label_dir": "dataset/annotations/labels",
       "boxes": [
          { "class": 0, "x":0.55, "y":0.41, "w":0.22, "h":0.11 }
       ]
    }
    """

    data = request.json or {}

    image_name = data.get("image_name")
    label_dir = data.get("label_dir", "dataset/annotations/labels")
    boxes = data.get("boxes", [])

    if not image_name:
        return jsonify({"success": False, "message": "image_name required"}), 400

    os.makedirs(label_dir, exist_ok=True)

    label_path = os.path.join(
        label_dir,
        image_name.rsplit(".", 1)[0] + ".txt"
    )

    with open(label_path, "w") as f:
        for b in boxes:
            f.write(f"{b['class']} {b['x']} {b['y']} {b['w']} {b['h']}\n")

    return jsonify({"success": True, "message": "Saved"}), 200


# 4. AUTO-ANNOTATION using YOLO model

AUTO_MODEL_PATH = "models/best.pt"
auto_model = YOLO(AUTO_MODEL_PATH)
# ======================
# 1️⃣ START AUTO ANNOTATION
# ======================
@app.route("/annotation/auto", methods=["POST"])
def auto_annotate():
    """
    Request Body (JSON):
    {
        "image_dir": "dataset/annotations/images",
        "label_dir": "dataset/annotations/labels"
    }
    """

    try:
        data = request.json or {}

        image_dir = data.get("image_dir")
        label_dir = data.get("label_dir")

        # Validate folders
        if not image_dir or not os.path.exists(image_dir):
            return jsonify({
                "success": False,
                "message": "Invalid or missing image_dir"
            }), 400

        if not label_dir:
            return jsonify({
                "success": False,
                "message": "Missing label_dir"
            }), 400

        os.makedirs(label_dir, exist_ok=True)

        # List all images
        images = sorted([
            f for f in os.listdir(image_dir)
            if f.lower().endswith((".jpg", ".jpeg", ".png"))
        ])

        if len(images) == 0:
            return jsonify({
                "success": False,
                "message": "No images found in image_dir"
            }), 200

        results = []

        for img_name in images:

            img_path = os.path.join(image_dir, img_name)
            label_path = os.path.join(
                label_dir,
                img_name.rsplit(".", 1)[0] + ".txt"
            )

            # Skip already annotated images
            if os.path.exists(label_path):
                results.append({
                    "image": img_name,
                    "status": "already_annotated"
                })
                continue

            # Read image
            img = cv2.imread(img_path)
            if img is None:
                results.append({
                    "image": img_name,
                    "status": "failed_to_read"
                })
                continue

            H, W = img.shape[:2]

            # YOLO inference
            pred = auto_model(img)[0]
            boxes = pred.boxes.xyxy.cpu().numpy()
            cls_ids = pred.boxes.cls.cpu().numpy()

            # Write YOLO labels
            with open(label_path, "w") as f:
                for box, cls in zip(boxes, cls_ids):
                    x1, y1, x2, y2 = box

                    # Convert to YOLO normalized format
                    cx = (x1 + x2) / 2 / W
                    cy = (y1 + y2) / 2 / H
                    w = (x2 - x1) / W
                    h = (y2 - y1) / H

                    f.write(f"{int(cls)} {cx} {cy} {w} {h}\n")

            results.append({
                "image": img_name,
                "status": "auto_annotated"
            })

        return jsonify({
            "success": True,
            "message": "Auto-annotation completed",
            "results": results
        }), 200

    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Error: {str(e)}"
        }), 500

# delete an image - removes both image and its corresponding label
@app.route("/annotation/delete", methods=["DELETE"])
def delete_annotation_image():
    """
    DELETE /annotation/delete
    Body:
    {
        "image_name": "001.jpg",
        "image_dir": "dataset/annotations/images",
        "label_dir": "dataset/annotations/labels"
    }
    """

    data = request.json or {}

    image_name = data.get("image_name")
    image_dir = data.get("image_dir", "dataset/annotations/images")
    label_dir = data.get("label_dir", "dataset/annotations/labels")

    if not image_name:
        return jsonify({"success": False, "message": "image_name required"}), 400

    img_path = os.path.join(image_dir, image_name)
    label_path = os.path.join(label_dir, image_name.rsplit(".", 1)[0] + ".txt")

    if os.path.exists(img_path):
        os.remove(img_path)
    if os.path.exists(label_path):
        os.remove(label_path)

    return jsonify({"success": True, "message": "Deleted", "image": image_name})

#======VIEW ALL CAMERA PAGE=======
@app.route("/camera/streams/all", methods=["GET"])
def get_all_camera_streams():
    """
    Returns list of stream URLs for all cameras (max 12 grid slots).
    Equivalent to 'View All Cameras' grid in PyQt5.
    """
    try:
        cameras = Camera.query.order_by(Camera.id).all()

        response_list = []
        total_slots = 12

        for cam in cameras:
            # Build RTSP URL
            rtsp_url = f"rtsp://{cam.username}:{cam.password}@{cam.ip}:554/cam/realmonitor?channel=1&subtype=0"

            # Check live status (optional: lightweight)
            is_reachable = ping_ip(cam.ip)
            if not is_reachable:
                cam_status = "Not Connected"
                stream_url = None
            else:
                ok = test_rtsp_connection(rtsp_url)
                cam_status = "Connected" if ok else "Not Connected"
                stream_url = f"/camera/stream/{cam.id}" if ok else None

            response_list.append({
                "id": cam.id,
                "name": cam.name,
                "ip": cam.ip,
                "status": cam_status,
                "stream_url": stream_url
            })

        # Fill empty slots up to 12
        for _ in range(total_slots - len(response_list)):
            response_list.append({
                "id": None,
                "name": "Empty Slot",
                "ip": None,
                "status": "No Camera",
                "stream_url": None
            })

        return jsonify({"success": True, "streams": response_list}), 200

    except Exception:
        print(f"[View All Cameras Error] {traceback.format_exc()}")
        return jsonify({"success": False, "message": "Failed to load streams"}), 200

# --- Model training API (drop into your existing Flask app) ---
# in your file where `app` is defined
training_runs = {}  # run_id -> metadata + control objects

TRAINING_BASE = "training_runs"
os.makedirs(TRAINING_BASE, exist_ok=True)

DEFAULT_MODEL_PATH = "models/best.pt"
MODEL_CONFIG_FILE = "model_config.properties"

def _public_run_summary(r):
    return {
        "id": r["id"],
        "status": r["status"],
        "created_at": r.get("created_at"),
        "epochs_done": r.get("epochs_done", 0),
        "epochs_total": r.get("epochs_total", 0),
        "best_model_path": r.get("best_model_path"),
        "output_dir": r.get("output_dir"),
        "error": r.get("error")
    }

def _create_dataset_split(image_dir, label_dir, split, run_dir):
    """
    Copy images/labels into run_dir/images/{train,val} and labels/{train,val}
    Returns path to generated data.yaml
    """
    imgs = sorted([f for f in os.listdir(image_dir) if f.lower().endswith(('.jpg', '.png', '.jpeg'))])
    split_idx = int(len(imgs) * split)
    train_imgs = imgs[:split_idx]
    val_imgs = imgs[split_idx:]

    os.makedirs(os.path.join(run_dir, "images", "train"), exist_ok=True)
    os.makedirs(os.path.join(run_dir, "images", "val"), exist_ok=True)
    os.makedirs(os.path.join(run_dir, "labels", "train"), exist_ok=True)
    os.makedirs(os.path.join(run_dir, "labels", "val"), exist_ok=True)

    for img in train_imgs:
        shutil.copy(os.path.join(image_dir, img), os.path.join(run_dir, "images", "train", img))
        label_name = img.rsplit(".", 1)[0] + ".txt"
        src_label = os.path.join(label_dir, label_name)
        dst_label = os.path.join(run_dir, "labels", "train", label_name)
        if os.path.exists(src_label):
            shutil.copy(src_label, dst_label)

    for img in val_imgs:
        shutil.copy(os.path.join(image_dir, img), os.path.join(run_dir, "images", "val", img))
        label_name = img.rsplit(".", 1)[0] + ".txt"
        src_label = os.path.join(label_dir, label_name)
        dst_label = os.path.join(run_dir, "labels", "val", label_name)
        if os.path.exists(src_label):
            shutil.copy(src_label, dst_label)

    data_yaml = {
        'train': os.path.abspath(os.path.join(run_dir, "images", "train")).replace("\\", "/"),
        'val': os.path.abspath(os.path.join(run_dir, "images", "val")).replace("\\", "/"),
        'nc': 2,  # keep same as your pyqt code; change if dynamic
        'names': ['ok', 'notok']
    }
    yaml_path = os.path.join(run_dir, "data.yaml")
    with open(yaml_path, "w") as f:
        yaml.dump(data_yaml, f, default_flow_style=False)
    return yaml_path

def _start_training_worker(run_id, params):
    """
    Worker thread target - runs YOLO training and updates training_runs[run_id].
    Uses same epoch-callback approach as your QThread.
    """
    meta = training_runs[run_id]
    image_dir = params["image_dir"]
    label_dir = params["label_dir"]
    split = params.get("split", 0.8)
    model_path = params.get("model_path", DEFAULT_MODEL_PATH)
    epochs = int(params.get("epochs", 50))
    batch = int(params.get("batch", 16))
    img_size = int(params.get("img_size", 640))
    augment = bool(params.get("augment", False))
    device = params.get("device", "cpu")
    freeze = int(params.get("freeze", 0))
    patience = int(params.get("patience", 20))

    try:
        meta["status"] = "preparing"
        meta["logs"].append("Preparing dataset and training directories...")

        timestamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        run_dir = os.path.join(TRAINING_BASE, f"run_{timestamp}_{run_id}")
        os.makedirs(run_dir, exist_ok=True)

        # Copy dataset split and create data.yaml
        yaml_path = _create_dataset_split(image_dir, label_dir, split, run_dir)
        meta["output_dir"] = run_dir
        meta["epochs_total"] = epochs

        meta["logs"].append("Starting training loop...")
        meta["status"] = "training"

        model = YOLO(model_path)

        # epoch callback
        def on_epoch_end(trainer):
            try:
                current = trainer.epoch + 1
                total = trainer.epochs
                metrics = trainer.metrics or {}
                loss = metrics.get("loss", 0)
                map50 = metrics.get("metrics/mAP50(B)", 0)

                meta["logs"].append(f"Epoch {current}/{total} — Loss: {loss:.4f}, mAP50: {map50:.4f}")
                meta["epochs_done"] = current

                # handle stop request gracefully
                if meta.get("stop_requested"):
                    trainer.stop_training = True
                    meta["logs"].append("Stop requested: finishing current epoch then halting...")
            except Exception as e:
                meta["logs"].append(f"[Callback error] {e}")

        # register callback
        model.add_callback("on_train_epoch_end", on_epoch_end)

        results = model.train(
            data=yaml_path,
            epochs=epochs,
            imgsz=img_size,
            batch=batch,
            augment=augment,
            save=True,
            device=device,
            freeze=freeze,
            patience=patience
        )

        # Save path to best weights
        best_model_path = os.path.join(results.save_dir, "weights", "best.pt")
        meta["best_model_path"] = best_model_path if os.path.exists(best_model_path) else None
        meta["status"] = "completed"
        meta["logs"].append("Training completed successfully.")
    except Exception as e:
        meta["status"] = "failed"
        meta["error"] = str(e)
        meta["logs"].append(f"❌ Training error: {traceback.format_exc()}")

# --- REST endpoints ---

@app.route("/model/train/start", methods=["POST"])
def api_start_training():
    """
    Start training in background.
    Body JSON:
    {
      "image_dir": "<server-path-to-images>",
      "label_dir": "<server-path-to-labels>",
      "split": 0.8,
      "model_path": "models/best.pt" or uploaded custom,
      "epochs": 50,
      "batch": 16,
      "img_size": 640,
      "augment": true,
      "device": "cuda:0" or "cpu",
      "freeze": 0,
      "patience": 20
    }
    """
    try:
        data = request.json or {}
        image_dir = data.get("image_dir")
        label_dir = data.get("label_dir")
        if not image_dir or not label_dir:
            return jsonify({"success": False, "message": "image_dir and label_dir required (server paths)"}), 200
        if not os.path.exists(image_dir) or not os.path.exists(label_dir):
            return jsonify({"success": False, "message": "Provided paths do not exist on server"}), 200

        run_id = str(uuid.uuid4())[:8]
        training_runs[run_id] = {
            "id": run_id,
            "created_at": dt.datetime.utcnow().isoformat() + "Z",
            "status": "queued",
            "logs": [],
            "epochs_done": 0,
            "epochs_total": 0,
            "best_model_path": None,
            "output_dir": None,
            "error": None,
            "stop_requested": False
        }

        params = {
            "image_dir": image_dir,
            "label_dir": label_dir,
            "split": float(data.get("split", 0.8)),
            "model_path": data.get("model_path", DEFAULT_MODEL_PATH),
            "epochs": int(data.get("epochs", 50)),
            "batch": int(data.get("batch", 16)),
            "img_size": int(data.get("img_size", 640)),
            "augment": bool(data.get("augment", False)),
            "device": data.get("device", "cpu"),
            "freeze": int(data.get("freeze", 0)),
            "patience": int(data.get("patience", 20))
        }

        training_runs[run_id]["params"] = params

        # start worker thread
        t = threading.Thread(target=_start_training_worker, args=(run_id, params), daemon=True)
        training_runs[run_id]["thread"] = t
        t.start()

        return jsonify({"success": True, "run_id": run_id}), 200

    except Exception:
        return jsonify({"success": False, "message": "Failed to start training", "error": traceback.format_exc()}), 200

@app.route("/model/train/stop/<run_id>", methods=["POST"])
def api_stop_training(run_id):
    meta = training_runs.get(run_id)
    if not meta:
        return jsonify({"success": False, "message": "Run not found"}), 200
    if meta.get("status") not in ("training", "queued"):
        return jsonify({"success": True, "message": f"Run already {meta.get('status')}"}), 200

    meta["stop_requested"] = True
    meta["logs"].append("User requested stop for this run.")
    return jsonify({"success": True, "message": "Stop requested; will finish current epoch then halt."}), 200

@app.route("/model/train/status/<run_id>", methods=["GET"])
def api_training_status(run_id):
    meta = training_runs.get(run_id)
    if not meta:
        return jsonify({"success": False, "message": "Run not found"}), 200
    return jsonify({"success": True, "run": _public_run_summary(meta)}), 200

@app.route("/model/train/logs/<run_id>", methods=["GET"])
def api_training_logs(run_id):
    meta = training_runs.get(run_id)
    if not meta:
        return jsonify({"success": False, "message": "Run not found"}), 200
    return jsonify({"success": True, "logs": meta.get("logs", [])}), 200

@app.route("/model/train/download/<run_id>", methods=["GET"])
def api_training_download(run_id):
    meta = training_runs.get(run_id)
    if not meta:
        return jsonify({"success": False, "message": "Run not found"}), 200
    best = meta.get("best_model_path")
    if not best or not os.path.exists(best):
        return jsonify({"success": False, "message": "Best model not available"}), 200
    return send_file(best, as_attachment=True, download_name=os.path.basename(best))

# Assign trained model for detection (write to model_config.properties)
@app.route("/model/model/assign", methods=["POST"])
def api_assign_trained_model():
    try:
        data = request.json or {}
        model_path = data.get("model_path")
        if not model_path or not os.path.exists(model_path):
            return jsonify({"success": False, "message": "model_path missing or does not exist on server"}), 200

        config = configparser.ConfigParser()
        config["MODEL"] = {"model_path": model_path}
        with open(MODEL_CONFIG_FILE, "w") as f:
            config.write(f)
        return jsonify({"success": True, "message": "Model assigned", "model_path": model_path}), 200
    except Exception:
        return jsonify({"success": False, "message": "Failed to assign model", "error": traceback.format_exc()}), 200

# Reset to default model
@app.route("/model/model/reset", methods=["POST"])
def api_reset_model():
    try:
        config = configparser.ConfigParser()
        config["MODEL"] = {"model_path": DEFAULT_MODEL_PATH}
        with open(MODEL_CONFIG_FILE, "w") as f:
            config.write(f)
        return jsonify({"success": True, "message": "Reset to default model", "model_path": DEFAULT_MODEL_PATH}), 200
    except Exception:
        return jsonify({"success": False, "message": "Failed to reset model", "error": traceback.format_exc()}), 200

# Upload custom .pt model
@app.route("/model/model/upload", methods=["POST"])
def api_upload_model():
    """
    Form-data: file field name = 'file'
    Saves to models/uploaded_<uuid>.pt and returns path.
    """
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "message": "file missing"}), 200
        f = request.files["file"]
        if not f.filename.lower().endswith(".pt"):
            return jsonify({"success": False, "message": "Only .pt files accepted"}), 200
        save_name = f"models/uploaded_{uuid.uuid4().hex[:8]}.pt"
        os.makedirs(os.path.dirname(save_name), exist_ok=True)
        f.save(save_name)
        return jsonify({"success": True, "model_path": save_name}), 200
    except Exception:
        return jsonify({"success": False, "message": "Upload failed", "error": traceback.format_exc()}), 200

# ==========================
# SERVER START
# ==========================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)