from flask import Flask, request, jsonify, render_template_string, make_response
import requests
import uuid
import time
from PIL import Image
import io

app = Flask(__name__)

API_KEY = "sk-spicy-01c235971ae141eaa0e1f93bbcb7c513e51e85e3d09fe4ce"
CREATE_URL = "https://api.spicyapi.ai/api/v1/jobs/createTask"
POLL_URL = "https://api.spicyapi.ai/api/v1/jobs/recordInfo"
UPLOAD_URL = "https://api.spicyapi.ai/api/v1/common/upload-url"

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
        .section { background: #1a1a1a; padding: 16px; border-radius: 12px; margin-bottom: 16px; }
        input, textarea, button { width: 100%; padding: 12px; margin: 8px 0; border-radius: 8px; border: 1px solid #333; background: #111; color: #fff; box-sizing: border-box; font-size: 16px; }
        button { background: #7c3aed; cursor: pointer; font-weight: bold; }
        #result, #imageResult { margin-top: 10px; text-align: center; }
        video, img { max-width: 100%; border-radius: 12px; }
        .error { color: #f87171; }
        .info { color: #a78bfa; }
        a.download { display: inline-block; margin-top: 10px; padding: 10px 16px; background: #10b981; color: #fff; border-radius: 8px; text-decoration: none; }
    </style>
</head>
<body>
    <h1>Animador Personal</h1>

    <div class="section">
        <h3>1. Editar imagen</h3>
        <input type="file" id="photo" accept="image/*">
        <textarea id="imgPrompt" placeholder="Ej: ponerla en cuatro con amante negro y verga grande" rows="3"></textarea>
        <button id="genImage">Generar imagen</button>
        <button id="checkImage">Chequear imagen</button>
        <div id="imageResult"></div>
    </div>

    <div class="section">
        <h3>2. Animar</h3>
        <input type="text" id="imageUrl" placeholder="Link de la imagen editada" readonly>
        <textarea id="videoPrompt" placeholder="Prompt del video" rows="3">anima la foto de forma natural y fluida</textarea>
        <button id="animate">Animar</button>
        <button id="check">Chequear video</button>
    </div>

    <div id="result"></div>

    <script>
        let lastImageTaskId = null;
        let lastVideoTaskId = null;

        document.getElementById("genImage").onclick = async () => {
            const file = document.getElementById("photo").files[0];
            const prompt = document.getElementById("imgPrompt").value;
            if (!file) { alert("Elegí una foto"); return; }
            const result = document.getElementById("imageResult");
            result.innerHTML = "<p class='info'>Subiendo y creando tarea...</p>";
            const formData = new FormData();
            formData.append("photo", file);
            formData.append("prompt", prompt);
            try {
                const res = await fetch("/generate-image", { method: "POST", body: formData });
                const data = await res.json();
                if (data.task_id) {
                    lastImageTaskId = data.task_id;
                    result.innerHTML = "<p class='info'>Tarea creada. Esperá y tocá Chequear imagen.</p>";
                } else {
                    result.innerHTML = `<p class="error">${data.error || "Error"}</p>`;
                }
            } catch (err) {
                result.innerHTML = `<p class="error">${err.message}</p>`;
            }
        };

        document.getElementById("checkImage").onclick = async () => {
            if (!lastImageTaskId) return;
            const result = document.getElementById("imageResult");
            result.innerHTML = "<p class='info'>Chequeando imagen...</p>";
            try {
                const res = await fetch("/check-image?task_id=" + lastImageTaskId);
                const data = await res.json();
                if (data.image_url) {
                    document.getElementById("imageUrl").value = data.image_url;
                    result.innerHTML = `<img src="${data.image_url}"><p class="info">Lista. Ahora animá.</p>`;
                } else {
                    result.innerHTML = `<p class='info'>Estado: ${data.state || "esperando"}</p>`;
                }
            } catch (err) {
                result.innerHTML = `<p class="error">${err.message}</p>`;
            }
        };

        document.getElementById("animate").onclick = async () => {
            const image_url = document.getElementById("imageUrl").value;
            const prompt = document.getElementById("videoPrompt").value;
            if (!image_url) { alert("Primero generá la imagen"); return; }
            const result = document.getElementById("result");
            result.innerHTML = "<p class='info'>Creando video...</p>";
            try {
                const res = await fetch("/create", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({image_url, prompt})
                });
                const data = await res.json();
                if (data.task_id) {
                    lastVideoTaskId = data.task_id;
                    result.innerHTML = "<p class='info'>Tarea creada. Chequeá en unos segundos.</p>";
                } else {
                    result.innerHTML = `<p class="error">${data.error || "Error"}</p>`;
                }
            } catch (err) {
                result.innerHTML = `<p class="error">${err.message}</p>`;
            }
        };

        document.getElementById("check").onclick = async () => {
            if (!lastVideoTaskId) return;
            const result = document.getElementById("result");
            result.innerHTML = "<p class='info'>Chequeando...</p>";
            try {
                const res = await fetch("/check?task_id=" + lastVideoTaskId);
                const data = await res.json();
                if (data.video_url) {
                    result.innerHTML = `<video controls autoplay loop src="${data.video_url}"></video><br><a class="download" href="${data.video_url}" download>Descargar</a>`;
                } else {
                    result.innerHTML = `<p class='info'>Estado: ${data.state || "esperando"}</p>`;
                }
            } catch (err) {
                result.innerHTML = `<p class="error">${err.message}</p>`;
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
    return response

def resize_image(image_bytes, max_size=1024):
    img = Image.open(io.BytesIO(image_bytes))
    img.thumbnail((max_size, max_size))
    output = io.BytesIO()
    img.save(output, format="JPEG", quality=80)
    return output.getvalue()

def upload_to_spicy(image_bytes):
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    ticket_r = requests.post(UPLOAD_URL, json={"contentType": "image/jpeg", "bytes": len(image_bytes)}, headers=headers, timeout=30)
    ticket = ticket_r.json()
    if not ticket_r.ok:
        raise Exception(f"Ticket error: {ticket}")
    upload_url = ticket["data"]["uploadUrl"]
    file_id = ticket["data"]["fileId"]
    put_headers = ticket["data"].get("headers", {})
    put_headers["Content-Type"] = "image/jpeg"
    put_r = requests.put(upload_url, data=image_bytes, headers=put_headers, timeout=60)
    if not put_r.ok:
        raise Exception(f"PUT error: {put_r.status_code}")
    commit_r = requests.post(f"https://api.spicyapi.ai/api/v1/files/{file_id}/commit", headers=headers, timeout=30)
    commit = commit_r.json()
    if not commit_r.ok:
        raise Exception(f"Commit error: {commit}")
    return commit["data"]["uri"]

@app.route("/generate-image", methods=["POST"])
def generate_image():
    if "photo" not in request.files:
        return jsonify({"error": "Falta la foto"}), 400
    photo = request.files["photo"]
    prompt = request.form.get("prompt", "")
    img_bytes = resize_image(photo.read())
    try:
        spicy_uri = upload_to_spicy(img_bytes)
    except Exception as e:
        return jsonify({"error": f"Error subiendo foto: {str(e)}"}), 500

    payload = {
        "model": "alibaba/qwen-image-2.1-pro/edit",
        "input": {
            "image_urls": [spicy_uri],
            "prompt": prompt,
            "resolution": "1k",
            "num_outputs": 1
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
            return jsonify({"error": str(data)}), 500
        task_id = data.get("data", {}).get("taskId") or data.get("taskId")
        return jsonify({"task_id": task_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/check-image")
def check_image():
    task_id = request.args.get("task_id")
    headers = {"Authorization": f"Bearer {API_KEY}"}
    try:
        status_r = requests.get(POLL_URL, params={"taskId": task_id}, headers=headers, timeout=20)
        status = status_r.json()
        state = status.get("data", {}).get("state") or status.get("state")
        if state in ("succeeded", "success", "completed"):
            output = status.get("data", {}).get("output") or {}
            assets = output.get("assets") or []
            if assets:
                return jsonify({"image_url": assets[0].get("url"), "state": state})
        return jsonify({"state": state or "unknown"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/create", methods=["POST"])
def create():
    data = request.json
    payload = {
        "model": "minimax/h3-spicy/image-to-video",
        "input": {
            "image_url": data.get("image_url"),
            "prompt": data.get("prompt"),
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
            return jsonify({"error": str(data)}), 500
        task_id = data.get("data", {}).get("taskId") or data.get("taskId")
        return jsonify({"task_id": task_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/check")
def check():
    task_id = request.args.get("task_id")
    headers = {"Authorization": f"Bearer {API_KEY}"}
    try:
        status_r = requests.get(POLL_URL, params={"taskId": task_id}, headers=headers, timeout=20)
        status = status_r.json()
        state = status.get("data", {}).get("state") or status.get("state")
        if state in ("succeeded", "success", "completed"):
            output = status.get("data", {}).get("output") or {}
            assets = output.get("assets") or []
            if assets:
                return jsonify({"video_url": assets[0].get("url"), "state": state})
        return jsonify({"state": state or "unknown"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
