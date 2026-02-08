1. Camera Endpoints (Dashboard / Page 1)
1.1 Test camera connection

POST /camera/test

Checks IP reachability and RTSP connectivity (ping + OpenCV).

Request body:

{
  "ip": "192.168.3.100",
  "username": "admin",
  "password": "Amazin@12"
}


Success response:

{
  "success": true,
  "message": "Camera 192.168.3.100 connected successfully",
  "rtsp_url": "rtsp://admin:Amazin@12@192.168.3.100:554/cam/realmonitor?channel=1&subtype=0"
}


Failure response (example):

{
  "success": false,
  "message": "Camera 192.168.3.100 not reachable"
}


or

{
  "success": false,
  "message": "RTSP connection failed for 192.168.3.100"
}

1.2 Add a camera

POST /camera/add

Adds a camera record to the DB (used for dashboard and MRP prefill).

Request body:

{
  "name": "TL-1",
  "ip": "192.168.3.100",
  "username": "admin",
  "password": "Amazin@12",
  "status": "Connected"
}


status is optional (defaults to "Not Tested").

ip must be unique in the DB.

Success:

{
  "success": true,
  "message": "Camera added successfully"
}


Failure (duplicate IP):

{
  "success": false,
  "message": "Camera with IP 192.168.3.100 already exists"
}

1.3 Update a camera

PUT /camera/update/<id>

Updates fields of an existing camera.

Example: /camera/update/1

Request body (any subset):

{
  "name": "TL-1",
  "ip": "192.168.3.100",
  "username": "admin",
  "password": "NewPass123",
  "status": "Connected"
}


Success:

{
  "success": true,
  "message": "Camera updated successfully"
}


Not found:

{
  "success": false,
  "message": "Camera not found"
}


⚠️ Note: This does not auto-update config.properties. Name-based sync is handled on delete (see below) or via MRP endpoints.

1.4 Delete a camera (with config sync)

DELETE /camera/delete/<id>

Deletes a camera from DB and removes any matching loader sections from config.properties where loader == camera.name.

Example: /camera/delete/1

Success (camera + loader removed):

{
  "success": true,
  "message": "Camera deleted successfully and corresponding loader removed from config.properties"
}


Success (camera only, no loader in config):

{
  "success": true,
  "message": "Camera deleted successfully"
}


Not found:

{
  "success": false,
  "message": "Camera not found"
}

1.5 List cameras

GET /camera/list

Returns all stored cameras.

Response (example):

{
  "success": true,
  "cameras": [
    {
      "id": 1,
      "name": "TL-1",
      "ip": "192.168.3.100",
      "username": "admin",
      "password": "Amazin@12",
      "status": "Connected",
      "created_at": "2025-11-13T08:15:42"
    }
  ],
  "message": "No cameras found"  // only present if empty
}


If no cameras:

{
  "success": true,
  "cameras": [],
  "message": "No cameras found"
}

1.6 Stream from a saved camera

GET /camera/stream/<id>

Returns an MJPEG stream from the camera with that ID.

Example:
<img src="http://localhost:5000/camera/stream/1">

On success:

Response is multipart/x-mixed-replace; boundary=frame

Frontend should render as <img> / <video> tag pointing to this URL.

On failure:

{
  "success": false,
  "message": "Camera not found"
}


or

{
  "success": false,
  "message": "Failed to start stream"
}

1.7 Live preview without saving camera

POST /camera/preview

Starts a live MJPEG stream based on raw credentials (useful on Dashboard "Preview" button before saving).

Request body:

{
  "ip": "192.168.3.100",
  "username": "admin",
  "password": "Amazin@12"
}


On success:

Returns MJPEG stream like /camera/stream.

On failure (RTSP fail):

{
  "success": false,
  "message": "Failed to connect to camera 192.168.3.100"
}

1.8 Get MRP config URL for a camera

GET /camera/config/<id>

Used when user clicks “Edit / Configure MRP” icon in Dashboard.

Example: /camera/config/1

Response:

{
  "success": true,
  "message": "Redirect to MRP config page for TL-1",
  "camera": {
    "id": 1,
    "name": "TL-1",
    "ip": "192.168.3.100",
    "username": "admin",
    "status": "Connected"
  },
  "config_url": "/mrp/config/1"
}


Frontend can use config_url to navigate to the MRP configuration page.

2. MRP Config Endpoints (Page 2 – Loader Config)
2.1 Get default loader values

GET /mrp/defaults

Returns the default values for new/blank loaders.

Response:

{
  "success": true,
  "defaults": {
    "ok_confidence": "0.1",
    "notok_confidence": "0.2",
    "relay_command": "R1#1#10#$#",
    "not_ok_counter": "5",
    "centering_threshold": "0.24",
    "cooldown_seconds": "40"
  }
}

2.2 Prefill loaders from cameras (initial page load)

GET /mrp/prefill

Use this to build the loader list when entering the MRP config page.

Logic:

For each camera in DB:

Build a loader with:

loader = camera.name

rtsp_url from camera credentials

relay_ip = camera.ip

plus defaults

If that loader already exists in config.properties, overlay its saved values.

Response example:

{
  "success": true,
  "loaders": [
    {
      "loader": "TL-1",
      "rtsp_url": "rtsp://admin:Amazin@12@192.168.3.100:554/cam/realmonitor?channel=1&subtype=0",
      "relay_ip": "192.168.3.100",
      "ok_confidence": "0.1",
      "notok_confidence": "0.2",
      "relay_command": "R1#1#10#$#",
      "not_ok_counter": "5",
      "centering_threshold": "0.24",
      "cooldown_seconds": "40"
    }
  ]
}

2.3 Get all loaders from config.properties

GET /mrp/config

Returns every section in config.properties as a loader row.

Response example:

{
  "success": true,
  "sections": [
    {
      "loader": "TL-1",
      "rtsp_url": "rtsp://admin:Amazin@12@192.168.3.100:554/cam/realmonitor?channel=1&subtype=0",
      "relay_ip": "192.168.3.100",
      "ok_confidence": "0.1",
      "notok_confidence": "0.2",
      "relay_command": "R1#1#10#$#",
      "not_ok_counter": "5",
      "centering_threshold": "0.24",
      "cooldown_seconds": "40"
    }
  ]
}

2.4 Save all loaders (global "Save All" button)

PUT /mrp/config

⚠️ This overwrites the entire config.properties file.
UI must send the full current list of loaders, not just the ones edited.

Request body example:

{
  "loaders": [
    {
      "loader": "TL-1",
      "rtsp_url": "rtsp://admin:Amazin@12@192.168.3.100:554/cam/realmonitor?channel=1&subtype=0",
      "relay_ip": "192.168.3.100",
      "ok_confidence": "0.1",
      "notok_confidence": "0.2",
      "relay_command": "R1#1#10#$#",
      "not_ok_counter": "5",
      "centering_threshold": "0.24",
      "cooldown_seconds": "40"
    },
    {
      "loader": "TL-2",
      "rtsp_url": "rtsp://admin:pass@192.168.3.101:554/cam/realmonitor?channel=1&subtype=0",
      "relay_ip": "192.168.3.101",
      "ok_confidence": "0.1",
      "notok_confidence": "0.2",
      "relay_command": "R1#1#10#$#",
      "not_ok_counter": "5",
      "centering_threshold": "0.24",
      "cooldown_seconds": "40"
    }
  ]
}


Success:

{
  "success": true,
  "message": "Saved 2 loader configuration(s)."
}


Failure (validation error):

{
  "success": false,
  "message": "rtsp_url is required for loader 'TL-1' (prefilled from camera page)"
}

2.5 Get a single loader (for per-loader Reset or edit)

GET /mrp/loader/<loader_name>

Example: /mrp/loader/TL-1

Logic priority:

If config.properties has a section named TL-1 → return that.

Else if any section has loader = TL-1 → return that.

Else fall back to Camera DB entry where Camera.name = TL-1 + defaults.

Success response:

{
  "success": true,
  "loader": {
    "loader": "TL-1",
    "rtsp_url": "rtsp://admin:Amazin@12@192.168.3.100:554/cam/realmonitor?channel=1&subtype=0",
    "relay_ip": "192.168.3.100",
    "ok_confidence": "0.1",
    "notok_confidence": "0.2",
    "relay_command": "R1#1#10#$#",
    "not_ok_counter": "5",
    "centering_threshold": "0.24",
    "cooldown_seconds": "40"
  }
}


Not found anywhere:

{
  "success": false,
  "message": "Loader not found"
}

2.6 Save a single loader (per-loader “Save” button)

PATCH /mrp/loader/<loader_name>

Example: /mrp/loader/TL-1

Path loader_name is the source of truth; request body’s loader is optional.

Upserts this loader into config.properties (adds or updates).

Request body example:

{
  "rtsp_url": "rtsp://admin:Amazin@12@192.168.3.100:554/cam/realmonitor?channel=1&subtype=0",
  "relay_ip": "192.168.3.100",
  "ok_confidence": "0.15",
  "notok_confidence": "0.25",
  "relay_command": "R1#1#10#$#",
  "not_ok_counter": "6",
  "centering_threshold": "0.25",
  "cooldown_seconds": "45"
}


Success:

{
  "success": true,
  "message": "Saved loader 'TL-1'."
}


Failure (missing required fields):

{
  "success": false,
  "message": "relay_ip is required for loader 'TL-1'"
}

2.7 Delete a loader (and corresponding camera)

DELETE /mrp/loader/<loader_name>

Example: /mrp/loader/TL-1

Deletes loader section(s) from config where:

section name == TL-1 OR

loader = TL-1

Also deletes Camera where name == TL-1 (if present).

Success (both removed):

{
  "success": true,
  "message": "loader removed from config, camera deleted from DB"
}


Success (only loader or only camera):

{
  "success": true,
  "message": "loader removed from config"
}


or

{
  "success": true,
  "message": "camera deleted from DB"
}


Nothing to delete:

{
  "success": false,
  "message": "Loader/camera not found"
}

2.8 Get RTSP for a loader (for RTSP field below preview)

GET /mrp/rtsp/<loader_name>

Example: /mrp/rtsp/TL-1

Logic:

Look in config section <loader_name> → rtsp_url.

Look in any section where loader=<loader_name>.

Fallback to Camera DB (build RTSP from username/password/ip).

Success:

{
  "success": true,
  "rtsp_url": "rtsp://admin:Amazin@12@192.168.3.100:554/cam/realmonitor?channel=1&subtype=0"
}


Failure:

{
  "success": false,
  "message": "RTSP not found for loader"
}

2.9 Preview stream for a loader (camera icon per loader)

GET /mrp/preview/<loader_name>

Example:
<img src="http://localhost:5000/mrp/preview/TL-1">

Logic:

Try config section <loader_name> → rtsp_url.

Try a section where loader = <loader_name>.

Fallback to Camera DB where name = <loader_name>.

If RTSP still empty → returns JSON error.

On success:

Returns MJPEG stream from rtsp_url via generate_frames.

On failure:

{
  "success": false,
  "message": "No RTSP URL for loader 'TL-1'"
}


💡 For Refresh Preview button:
Frontend can just re-set the src of the <img> to
/mrp/preview/TL-1?t=<timestamp>
to force a new stream (and avoid browser cache).

2.10 Download config.properties

GET /mrp/config/download

Used when user clicks a “Download Config” icon.

If file exists → returns it as attachment config.properties.

If not, returns JSON with success:false.

Success (file download):

Response headers ask browser to download: config.properties

No JSON body (it’s the file contents).

Failure (no file yet):

{
  "success": false,
  "message": "'config.properties' not found. Please save at least one loader configuration first."
}

3. Mapping UI Actions → Endpoints

You can share this table with the frontend team.

Dashboard (Camera page)

Test Camera → POST /camera/test

Preview (before saving) → POST /camera/preview

Save Camera → POST /camera/add

Update Camera → PUT /camera/update/<id>

Delete Camera → DELETE /camera/delete/<id>
(also removes loader from config)

Stream Camera in dashboard → GET /camera/stream/<id>

Open MRP Config Page for camera → GET /camera/config/<id> (then route to config_url)

MRP Config Page (Loader side)

Per-loader:

Per-loader Preview (camera icon) → GET /mrp/preview/<loader_name>

RTSP field under preview → GET /mrp/rtsp/<loader_name>

Per-loader Save → PATCH /mrp/loader/<loader_name>

Per-loader Reset → GET /mrp/loader/<loader_name> then replace form fields

Per-loader Delete → DELETE /mrp/loader/<loader_name>
(also deletes camera with same name)

Global / page-level:

Initial load of loaders → GET /mrp/prefill

Global Save All → PUT /mrp/config (send full loaders array)

Download Config → GET /mrp/config/download

Create manual loader (“Add More” / Global “Add Loader”):

Just add a new loader object in UI, then:

Either include it in the next PUT /mrp/config,

Or call PATCH /mrp/loader/<new_loader_name> with full fields.