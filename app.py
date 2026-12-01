import os
import uuid
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

SPICY_API_KEY = os.environ.get("SPICY_API_KEY", "TU_API_KEY_AQUI")
CREATE_URL = "https://api.spicyapi.ai/api/v1/jobs/createTask"
POLL_URL = "https://api.spicyapi.ai/api/v1/jobs/recordInfo"

HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Animador Personal</title>
    <style>
        body { font-family: system-ui, sans-serif; max-width: 500px; margin: 40px auto; padding: 20px; background: #111; color: #eee; }
        input, textarea, button { width: 100%; padding: 12px; margin: 8px 0; border-radius: 8px; border: none; font-size: 16px; }
        button { background: #ff2d55; color: white; font-weight: bold; cursor: pointer; }
        button:disabled { opacity: 0.5; }
        #status { margin-top: 20px; }
        video { width: 100%; margin-top: 20px; border-radius: 12px; }
        .download { display: inline-block; margin-top: 12px; background: #0a84ff; color: white; padding: 12px 20px; border-radius: 8px; text-decoration: none; font-weight: bold; }
    </style>
</head>
<body>
    <h2>Animador Personal</h2>
    <input id="image_url" placeholder="URL de la imagen (opcional)">
    <textarea id="prompt" rows="4" placeholder="Escribí lo que querés que pase..."></textarea>
    <button id="btnCreate" onclick="crear()">Animar</button>
    <button id="btnCheck" onclick="chequear()" disabled>Chequear video</button>
    <div id="status"></div>
    <div id="result"></div>

<script>
let taskId = null;

async function crear() {
    const image_url = document.getElementById('image_url').value.trim();
    const prompt = document.getElementById('prompt').value.trim();
    if (!prompt) { alert('Escribí un prompt'); return; }

    document.getElementById('btnCreate').disabled = true;
    document.getElementById('status').innerText = 'Creando tarea...';

    const res = await fetch('/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image_url, prompt })
    });
    const data = await res.json();

    if (data.task_id) {
        taskId = data.task_id;
        document.getElementById('status').innerText = 'Tarea creada. Esperá unos segundos y apretá "Chequear video".';
        document.getElementById('btnCheck').disabled = false;
    } else {
        document.getElementById('status').innerText = 'Error: ' + JSON.stringify(data);
        document.getElementById('btnCreate').disabled = false;
    }
}

async function chequear() {
    if (!taskId) return;
    document.getElementById('status').innerText = 'Chequeando...';

    const res = await fetch('/check?task_id=' + taskId);
    const data = await res.json();

    if (data.video_url) {
        document.getElementById('status').innerText = 'Listo!';
        document.getElementById('result').innerHTML = `
            <video controls src="${data.video_url}"></video>
            <a class="download" href="${data.video_url}" download="video.mp4">Descargar video</a>
        `;
        document.getElementById('btnCheck').disabled = true;
    } else if (data.status === 'processing' || data.status === 'pending') {
        document.getElementById('status').innerText = 'Todavía procesando... esperá un poco más y volvé a chequear.';
    } else {
        document.getElementById('status').innerText = 'Estado: ' + JSON.stringify(data);
    }
}
</script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/create", methods=["POST"])
def create():
    data = request.json
    image_url = data.get("image_url", "").strip()
    prompt = data.get("prompt", "").strip()

    payload = {
        "model": "alibaba/wan-3.0/image-to-video",
        "input": {
            "prompt": prompt,
            "duration_seconds": 15,
            "resolution": "480p",
            "generate_audio": True
        }
    }

    if image_url:
        payload["input"]["image_url"] = image_url

    headers = {
        "Authorization": f"Bearer {SPICY_API_KEY}",
        "Content-Type": "application/json",
        "Idempotency-Key": str(uuid.uuid4())
    }

    try:
        r = requests.post(CREATE_URL, json=payload, headers=headers, timeout=30)
        r.raise_for_status()
        resp = r.json()
        task_id = resp.get("data", {}).get("taskId") or resp.get("taskId")
        if not task_id:
            return jsonify({"error": resp}), 400
        return jsonify({"task_id": task_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/check")
def check():
    task_id = request.args.get("task_id")
    if not task_id:
        return jsonify({"error": "Falta task_id"}), 400

    headers = {"Authorization": f"Bearer {SPICY_API_KEY}"}
    try:
        r = requests.get(f"{POLL_URL}?taskId={task_id}", headers=headers, timeout=20)
        r.raise_for_status()
        data = r.json().get("data", {})

        state = data.get("state") or data.get("status")
        if state in ("succeeded", "completed", "success"):
            # Buscar la URL del video
            assets = data.get("assets") or data.get("output") or data.get("result") or {}
            video_url = None
            if isinstance(assets, dict):
                video_url = assets.get("video_url") or assets.get("url") or assets.get("video")
            if not video_url and isinstance(data.get("output"), list) and data["output"]:
                video_url = data["output"][0].get("url")
            if video_url:
                return jsonify({"video_url": video_url, "status": "done"})
            return jsonify({"status": "done", "raw": data})

        return jsonify({"status": state or "processing", "raw": data})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
