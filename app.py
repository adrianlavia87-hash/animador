
import os
import uuid
import requests
import base64
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

SPICY_API_KEY = os.environ.get("SPICY_API_KEY", "TU_API_KEY_AQUI")
CREATE_URL = "https://api.spicyapi.ai/api/v1/jobs/createTask"
POLL_URL = "https://api.spicyapi.ai/api/v1/jobs/recordInfo"

# Imgur client ID (público, sirve para subir anónimo)
IMGUR_CLIENT_ID = "546c25a59c58ad7"

HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Animador Personal</title>
    <style>
        body { font-family: system-ui, sans-serif; max-width: 520px; margin: 30px auto; padding: 16px; background: #111; color: #eee; }
        input, textarea, button { width: 100%; padding: 12px; margin: 6px 0; border-radius: 8px; border: none; font-size: 16px; box-sizing: border-box; }
        button { background: #ff2d55; color: white; font-weight: bold; cursor: pointer; }
        button:disabled { opacity: 0.5; }
        .mode-btns { display: flex; gap: 8px; margin: 10px 0; }
        .mode-btns button { flex: 1; background: #333; }
        .mode-btns button.active { background: #ff2d55; }
        #status { margin-top: 16px; min-height: 24px; }
        video, img { width: 100%; margin-top: 16px; border-radius: 12px; }
        .download { display: inline-block; margin-top: 12px; background: #0a84ff; color: white; padding: 12px 20px; border-radius: 8px; text-decoration: none; font-weight: bold; }
        .file-label { display: block; background: #222; padding: 14px; border-radius: 8px; text-align: center; cursor: pointer; margin: 8px 0; }
        #preview { max-width: 100%; border-radius: 8px; margin-top: 8px; display: none; }
    </style>
</head>
<body>
    <h2>Animador Personal</h2>

    <div class="mode-btns">
        <button id="btnVideo" class="active" onclick="setMode('video')">Animar Video</button>
        <button id="btnEdit" onclick="setMode('edit')">Editar Foto</button>
    </div>

    <label class="file-label">
        Seleccionar foto de la galería
        <input type="file" id="fileInput" accept="image/*" style="display:none" onchange="previewImage(this)">
    </label>
    <img id="preview">

    <textarea id="prompt" rows="4" placeholder="Escribí lo que querés..."></textarea>

    <button id="btnCreate" onclick="crear()">Generar</button>
    <button id="btnCheck" onclick="chequear()" disabled>Chequear</button>

    <div id="status"></div>
    <div id="result"></div>

<script>
let mode = 'video';
let taskId = null;
let selectedFile = null;

function setMode(m) {
    mode = m;
    document.getElementById('btnVideo').classList.toggle('active', m === 'video');
    document.getElementById('btnEdit').classList.toggle('active', m === 'edit');
    document.getElementById('prompt').placeholder = m === 'video' 
        ? 'Qué movimiento / acción querés...' 
        : 'Qué querés cambiar en la foto...';
}

function previewImage(input) {
    if (input.files && input.files[0]) {
        selectedFile = input.files[0];
        const reader = new FileReader();
        reader.onload = e => {
            const img = document.getElementById('preview');
            img.src = e.target.result;
            img.style.display = 'block';
        };
        reader.readAsDataURL(selectedFile);
    }
}

async function crear() {
    const prompt = document.getElementById('prompt').value.trim();
    if (!prompt) { alert('Escribí un prompt'); return; }
    if (!selectedFile) { alert('Seleccioná una foto primero'); return; }

    document.getElementById('btnCreate').disabled = true;
    document.getElementById('status').innerText = 'Subiendo foto...';
    document.getElementById('result').innerHTML = '';

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('mode', mode);
    formData.append('prompt', prompt);

    const res = await fetch('/create', {
        method: 'POST',
        body: formData
    });
    const data = await res.json();

    if (data.task_id) {
        taskId = data.task_id;
        document.getElementById('status').innerText = 'Tarea creada. Esperá y apretá "Chequear".';
        document.getElementById('btnCheck').disabled = false;
    } else {
        document.getElementById('status').innerText = 'Error: ' + JSON.stringify(data);
        document.getElementById('btnCreate').disabled = false;
    }
}

async function chequear() {
    if (!taskId) return;
    document.getElementById('status').innerText = 'Chequeando...';

    const res = await fetch('/check?task_id=' + taskId + '&mode=' + mode);
    const data = await res.json();

    if (data.video_url || data.image_url) {
        document.getElementById('status').innerText = 'Listo!';
        if (data.video_url) {
            document.getElementById('result').innerHTML = `
                <video controls src="${data.video_url}"></video>
                <a class="download" href="${data.video_url}" download="video.mp4">Descargar video</a>
            `;
        } else {
            document.getElementById('result').innerHTML = `
                <img src="${data.image_url}">
                <a class="download" href="${data.image_url}" download="imagen.png">Descargar imagen</a>
            `;
        }
        document.getElementById('btnCheck').disabled = true;
        document.getElementById('btnCreate').disabled = false;
    } else if (data.status === 'processing' || data.status === 'pending' || data.status === 'queued') {
        document.getElementById('status').innerText = 'Todavía procesando... volvé a chequear en unos segundos.';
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

def upload_to_imgur(file_storage):
    """Sube la imagen a Imgur y devuelve la URL pública"""
    try:
        file_storage.seek(0)
        files = {"image": file_storage}
        headers = {"Authorization": f"Client-ID {IMGUR_CLIENT_ID}"}
        r = requests.post("https://api.imgur.com/3/image", files=files, headers=headers, timeout=30)
        r.raise_for_status()
        return r.json()["data"]["link"]
    except Exception as e:
        print("Imgur error:", e)
        return None

@app.route("/create", methods=["POST"])
def create():
    mode = request.form.get("mode", "video")
    prompt = request.form.get("prompt", "").strip()
    file = request.files.get("file")

    if not file or not prompt:
        return jsonify({"error": "Falta archivo o prompt"}), 400

    # Subir a Imgur
    image_url = upload_to_imgur(file)
    if not image_url:
        return jsonify({"error": "No se pudo subir la imagen"}), 500

    if mode == "video":
        model = "alibaba/wan-3.0/image-to-video"
        payload_input = {
            "prompt": prompt,
            "duration_seconds": 15,
            "resolution": "480p",
            "generate_audio": True,
            "image_url": image_url
        }
    else:
        model = "alibaba/qwen-image-spicy-edit/edit"
        payload_input = {
            "prompt": prompt,
            "image_urls": [image_url],
            "resolution": "1k"
        }

    payload = {
        "model": model,
        "input": payload_input
    }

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
    mode = request.args.get("mode", "video")
    if not task_id:
        return jsonify({"error": "Falta task_id"}), 400

    headers = {"Authorization": f"Bearer {SPICY_API_KEY}"}
    try:
        r = requests.get(f"{POLL_URL}?taskId={task_id}", headers=headers, timeout=20)
        r.raise_for_status()
        data = r.json().get("data", {})

        state = data.get("state") or data.get("status")
        if state in ("succeeded", "completed", "success"):
            assets = data.get("assets") or data.get("output") or data.get("result") or {}
            
            if mode == "video":
                video_url = None
                if isinstance(assets, dict):
                    video_url = assets.get("video_url") or assets.get("url") or assets.get("video")
                if not video_url and isinstance(data.get("output"), list) and data["output"]:
                    video_url = data["output"][0].get("url")
                if video_url:
                    return jsonify({"video_url": video_url, "status": "done"})
            else:
                image_url = None
                if isinstance(assets, dict):
                    image_url = assets.get("image_url") or assets.get("url")
                if not image_url and isinstance(data.get("output"), list) and data["output"]:
                    image_url = data["output"][0].get("url")
                if image_url:
                    return jsonify({"image_url": image_url, "status": "done"})

            return jsonify({"status": "done", "raw": data})

        return jsonify({"status": state or "processing", "raw": data})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
