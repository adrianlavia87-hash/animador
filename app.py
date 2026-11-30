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
        form, .section { background: #1a1a1a; padding: 16px; border-radius: 12px; margin-bottom: 16px; }
        input, textarea, button { width: 100%; padding: 12px; margin: 8px 0; border-radius: 8px; border: 1px solid #333; background: #111; color: #fff; box-sizing: border-box; font-size: 16px; }
        button { background: #7c3aed; cursor: pointer; font-weight: bold; }
        #result { margin-top: 20px; text-align: center; }
        video, img { max-width: 100%; border-radius: 12px; }
        .error { color: #f87171; white-space: pre-wrap; }
        .info { color: #a78bfa; }
        a.download { display: inline-block; margin-top: 10px; padding: 10px 16px; background: #10b981; color: #fff; border-radius: 8px; text-decoration: none; font-weight: bold; }
    </style>
</head>
<body>
    <h1>Animador Personal</h1>

    <div class="section">
        <h3>1. Generar imagen</h3>
        <textarea id="imgPrompt" placeholder="Ej: ella en lencería en cuatro, amante negro con verga grande" rows="3"></textarea>
        <button id="genImage">Generar imagen</button>
        <div id="imageResult"></div>
    </div>

    <div class="section">
        <h3>2. Animar</h3>
        <input type="url" id="imageUrl" placeholder="Link de la imagen (se llena automático)" readonly>
        <textarea id="videoPrompt" placeholder="Ej: se la mete fuerte por el culo" rows="3">anima la foto de forma natural y fluida</textarea>
        <button id="animate">Animar</button>
        <button id="check">Chequear video</button>
    </div>

    <div id="result"></div>

    <script>
        let lastTaskId = null;
        let currentImageUrl = null;

        document.getElementById("genImage").onclick = async () => {
            const prompt = document.getElementById("imgPrompt").value;
            const result = document.getElementById("imageResult");
            result.innerHTML = "<p class='info'>Generando imagen...</p>";
            try {
                const res = await fetch("/generate-image", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({prompt})
                });
                const data = await res.json();
                if (data.image_url) {
                    currentImageUrl = data.image_url;
                    document.getElementById("imageUrl").value = data.image_url;
                    result.innerHTML = `<img src="${data.image_url}"><br><p class="info">Imagen lista. Ahora podés animarla.</p>`;
                } else {
                    result.innerHTML = `<p class="error">Error: ${data.error || "No se generó imagen"}</p>`;
                }
            } catch (err) {
                result.innerHTML = `<p class="error">Error: ${err.message}</p>`;
            }
        };

        document.getElementById("animate").onclick = async () => {
            const image_url = document.getElementById("imageUrl").value;
            const prompt = document.getElementById("videoPrompt").value;
            if (!image_url) {
                document.getElementById("result").innerHTML = "<p class='error'>Primero generá una imagen.</p>";
                return;
            }
            const result = document.getElementById("result");
            result.innerHTML = "<p class='info'>Creando tarea de video...</p>";
            try {
                const res = await fetch("/create", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({image_url, prompt})
                });
                const data = await res.json();
                if (data.task_id) {
                    lastTaskId = data.task_id;
                    result.innerHTML = `<p class='info'>Tarea creada. Esperá y tocá Chequear video.</p>`;
                } else {
                    result.innerHTML = `<p class="error">Error: ${data.error || "No se creó la tarea"}</p>`;
                }
            } catch (err) {
                result.innerHTML = `<p class="error">Error: ${err.message}</p>`;
            }
        };

        document.getElementById("check").onclick = async () => {
            if (!lastTaskId) {
                document.getElementById("result").innerHTML = "<p class='error'>Primero animá.</p>";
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
                    result.innerHTML = `<p class='info'>Estado: ${data.state}. Esperá y volvé a chequear.</p>`;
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
    return response

@app.route("/generate-image", methods=["POST"])
def generate_image():
    data = request.json
    prompt = data.get("prompt", "")
    payload = {
        "model": "alibaba/z-image-spicy-pro/text-to-image",
        "input": {
            "prompt": prompt,
            "width": 1024,
            "height": 1024
        }
    }
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "Idempotency-Key": str(uuid.uuid4())
    }
    try:
        r = requests.post(CREATE_URL, json=payload, headers=headers, timeout=60)
        data = r.json()
        if not r.ok:
            return jsonify({"error": f"Error API: {data}"}), 500
        task_id = data.get("data", {}).get("taskId") or data.get("taskId")
        # Simple poll for image (images are faster)
        for _ in range(15):
            time.sleep(3)
            status_r = requests.get(POLL_URL, params={"taskId": task_id}, headers=headers, timeout=20)
            status = status_r.json()
            state = status.get("data", {}).get("state") or status.get("state")
            if state in ("succeeded", "success", "completed"):
                output = status.get("data", {}).get("output") or {}
                assets = output.get("assets") or []
                if assets:
                    return jsonify({"image_url": assets[0].get("url")})
                return jsonify({"error": "Imagen lista pero sin URL"}), 500
        return jsonify({"error": "Timeout generando imagen"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/create", methods=["POST"])
def create():
    data = request.json
    image_url = data.get("image_url")
    prompt = data.get("prompt")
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
            return jsonify({"error": f"Error API: {data}"}), 500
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
