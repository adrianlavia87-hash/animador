from flask import Flask, request, jsonify, render_template_string, make_response
import requests
import uuid

app = Flask(__name__)

API_KEY = "sk-spicy-01c235971ae141eaa0e1f93bbcb7c513e51e85e3d09fe4ce"
CREATE_URL = "https://api.spicyapi.ai/api/v1/jobs/createTask"
POLL_URL = "https://api.spicyapi.ai/api/v1/jobs/recordInfo"

HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Animador Personal</title>
    <style>
        body { font-family: system-ui, sans-serif; max-width: 600px; margin: 20px auto; padding: 15px; background: #0f0f0f; color: #eee; }
        h1 { text-align: center; font-size: 1.6rem; }
        form { background: #1a1a1a; padding: 16px; border-radius: 12px; }
        input, textarea, button { width: 100%; padding: 12px; margin: 8px 0; border-radius: 8px; border: 1px solid #333; background: #111; color: #fff; box-sizing: border-box; font-size: 16px; }
        button { background: #7c3aed; cursor: pointer; font-weight: bold; }
        #result { margin-top: 20px; text-align: center; }
        video { max-width: 100%; border-radius: 12px; }
        .error { color: #f87171; white-space: pre-wrap; }
        .info { color: #a78bfa; }
        a.download { display: inline-block; margin-top: 10px; padding: 10px 16px; background: #10b981; color: #fff; border-radius: 8px; text-decoration: none; font-weight: bold; }
    </style>
</head>
<body>
    <h1>Animador Personal</h1>
    <p style="text-align:center; opacity:0.7;">Pegá el link directo de una foto y describí cómo querés que se anime</p>
    <form id="form">
        <input type="url" name="image_url" placeholder="https://ejemplo.com/foto.jpg" required>
        <textarea name="prompt" placeholder="Ej: sonríe y mueve la cabeza suavemente" rows="3">anima la foto de forma natural y fluida</textarea>
        <button type="submit">Animar</button>
    </form>
    <button id="check">Chequear video</button>
    <div id="result"></div>
    <script>
        let lastTaskId = null;

        document.getElementById("form").onsubmit = async (e) => {
            e.preventDefault();
            const result = document.getElementById("result");
            result.innerHTML = "<p class='info'>Creando tarea...</p>";
            const formData = new FormData(e.target);
            try {
                const res = await fetch("/create", { method: "POST", body: formData });
                const data = await res.json();
                if (data.task_id) {
                    lastTaskId = data.task_id;
                    result.innerHTML = `<p class='info'>Tarea creada. ID: ${data.task_id}<br>Esperá 40-90 segundos y tocá "Chequear video".</p>`;
                } else {
                    result.innerHTML = `<p class="error">Error: ${data.error || "No se creó la tarea"}</p>`;
                }
            } catch (err) {
                result.innerHTML = `<p class="error">Error: ${err.message}</p>`;
            }
        };

        document.getElementById("check").onclick = async () => {
            if (!lastTaskId) {
                document.getElementById("result").innerHTML = "<p class='error'>Primero tenés que crear una tarea.</p>";
                return;
            }
            const result = document.getElementById("result");
            result.innerHTML = "<p class='info'>Chequeando...</p>";
            try {
                const res = await fetch("/check?task_id=" + lastTaskId);
                const data = await res.json();
                if (data.video_url) {
                    result.innerHTML = `
                        <video controls autoplay loop src="${data.video_url}"></video><br>
                        <a class="download" href="${data.video_url}" download="video.mp4">Descargar video</a>
                    `;
                } else if (data.state) {
                    result.innerHTML = `<p class='info'>Estado: ${data.state}. Esperá un poco más y volvé a chequear.</p>`;
                } else {
                    result.innerHTML = `<p class="error">Error: ${data.error || "No se pudo chequear"}</p>`;
                }
            } catch (err) {
                result.innerHTML = `<p class="error">Error: ${err.message}</p>`;
            }
        };
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    response = make_response(render_template_string(HTML))
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

@app.route("/create", methods=["POST"])
def create():
    image_url = request.form.get("image_url", "").strip()
    prompt = request.form.get("prompt", "animate this photo naturally")

    if not image_url.startswith("http"):
        return jsonify({"error": "El link tiene que empezar con http o https"}), 400

    payload = {
        "model": "minimax/h3-spicy/image-to-video",
        "input": {
            "image_url": image_url,
            "prompt": prompt,
            "duration_seconds": 15,
            "resolution": "480p"
        }
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "Idempotency-Key": str(uuid.uuid4())
    }

    try:
        r = requests.post(CREATE_URL, json=payload, headers=headers, timeout=30)
        data = r.json()
        if not r.ok:
            return jsonify({"error": f"Error API ({r.status_code}): {data}"}), 500

        task_id = data.get("data", {}).get("taskId") or data.get("taskId")
        if not task_id:
            return jsonify({"error": "No se recibió ID de tarea", "raw": data}), 500

        return jsonify({"task_id": task_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/check")
def check():
    task_id = request.args.get("task_id")
    if not task_id:
        return jsonify({"error": "Falta task_id"}), 400

    headers = {"Authorization": f"Bearer {API_KEY}"}
    try:
        status_r = requests.get(POLL_URL, params={"taskId": task_id}, headers=headers, timeout=20)
        status = status_r.json()
        state = status.get("data", {}).get("state") or status.get("state")

        if state in ("succeeded", "success", "completed"):
            output = status.get("data", {}).get("output") or status.get("output") or {}
            assets = output.get("assets") or []
            if assets and isinstance(assets, list) and len(assets) > 0:
                video_url = assets[0].get("url")
            else:
                video_url = output.get("url") or output.get("video_url")
            if video_url:
                return jsonify({"video_url": video_url, "state": state})
            return jsonify({"error": "Video listo pero sin URL", "state": state, "raw": status}), 500

        return jsonify({"state": state or "unknown", "raw": status})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
