from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
import subprocess, cv2, time, os
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # enable CORS for all routes


# Configure local SQLite (you can later switch to MySQL easily)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///cameras.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# === DATABASE MODEL ===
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


# === UTILS ===
def ping_ip(ip: str) -> bool:
    """Simulate ping (works on Windows/Linux)."""
    try:
        output = subprocess.check_output(["ping", "-n", "1", ip] if os.name == "nt" else ["ping", "-c", "1", ip])
        return "TTL=" in output.decode() or "ttl=" in output.decode()
    except Exception:
        return False


def test_rtsp_connection(rtsp_url: str, timeout: int = 4) -> bool:
    """Try to open RTSP stream (simulate if no camera)."""
    cap = cv2.VideoCapture(rtsp_url)
    start = time.time()
    while time.time() - start < timeout:
        ret, frame = cap.read()
        if ret:
            cap.release()
            return True
        time.sleep(0.5)
    cap.release()
    return False


# === ENDPOINTS ===

@app.route("/camera/test", methods=["POST"])
def test_camera():
    data = request.json
    ip = data.get("ip")
    username = data.get("username", "")
    password = data.get("password", "")

    if not ip:
        return jsonify({"success": False, "message": "Camera IP required"}), 400

    # Simulate test (you can disable this mock mode if you have real cameras)
    simulate_mode = True
    if simulate_mode:
        if ip.startswith("192.168"):
            return jsonify({"success": True, "message": f"Simulated connection to {ip} successful"})
        else:
            return jsonify({"success": False, "message": f"Simulated failure to {ip}"})

    # Otherwise, perform real test
    if not ping_ip(ip):
        return jsonify({"success": False, "message": f"Camera {ip} not reachable"})

    rtsp_url = f"rtsp://{username}:{password}@{ip}:554/cam/realmonitor?channel=1&subtype=0"
    if not test_rtsp_connection(rtsp_url):
        return jsonify({"success": False, "message": f"RTSP connection failed for {ip}"})

    return jsonify({"success": True, "message": f"Camera {ip} connected successfully"})

@app.route("/camera/add", methods=["POST"])
def add_camera():
    data = request.json
    name = data.get("name")
    ip = data.get("ip")
    username = data.get("username", "")
    password = data.get("password", "")
    status = data.get("status", "Not Tested")

    if not name or not ip:
        return jsonify({"success": False, "message": "Camera name and IP are required"}), 400

    new_cam = Camera(name=name, ip=ip, username=username, password=password, status=status)
    db.session.add(new_cam)
    db.session.commit()

    return jsonify({"success": True, "message": "Camera added successfully"})


@app.route("/camera/update/<int:id>", methods=["PUT"])
def update_camera(id):
    cam = Camera.query.get(id)
    if not cam:
        return jsonify({"success": False, "message": "Camera not found"}), 404

    data = request.json
    cam.name = data.get("name", cam.name)
    cam.ip = data.get("ip", cam.ip)
    cam.username = data.get("username", cam.username)
    cam.password = data.get("password", cam.password)
    cam.status = data.get("status", cam.status)

    db.session.commit()
    return jsonify({"success": True, "message": "Camera updated successfully"})


@app.route("/camera/delete/<int:id>", methods=["DELETE"])
def delete_camera(id):
    cam = Camera.query.get(id)
    if not cam:
        return jsonify({"success": False, "message": "Camera not found"}), 404

    db.session.delete(cam)
    db.session.commit()
    return jsonify({"success": True, "message": "Camera deleted successfully"})


@app.route("/camera/list", methods=["GET"])
def list_cameras():
    cameras = Camera.query.order_by(Camera.id).all()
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
    return jsonify({"success": True, "cameras": result})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
