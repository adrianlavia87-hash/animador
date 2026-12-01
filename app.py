
from flask import Flask, request, jsonify, render_template_string
import requests
import uuid
import os

app = Flask(__name__)

SPICY_API_KEY = os.environ.get("SPICY_API_KEY")
CREATE_URL = "https://api.spicyapi.ai/api/v1/jobs/createTask"
POLL_URL = "https://api.spicyapi.ai/api/v1/jobs/recordInfo"

HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Animador Personal</title>
    <style>
        body { font-family: Arial, sans-serif; background: #111; color: #eee; padding: 20px; max-width: 500px; margin: auto; }
        input, textarea, button { width: 100%; padding: 12px; margin: 8px 0; border-radius: 8px; border: none; font-size: 16px; box-sizing: border-box; }
        button { background: #e74c3c; color: white; font-weight: bold; cursor: pointer; }
        button:disabled { background: #555; }
        #status { margin-top: 15px; white-space: pre-wrap; font-size: 14px; }
        video { width: 100%; margin-top: 15px; border-radius: 8px; }
        a.download { display: block; text-align: center; background: #2ecc71; color: white; padding: 12px; border-radius: 8px; text-decoration: none; margin-top: 10px; }
    </style>
</head>
<body>
    <h2>Animador Personal</h2>
    <form id="form">
        <input type="text" id="image_url" placeholder="URL de la imagen" required>
        <textarea id="prompt" placeholder="Prompt..." rows="5" required></textarea>
        <button type="submit" id="btn">Generar</button>
    </form>
    <button id="checkBtn" style="display:none; background:#8e44ad; margin-top:10px;">Chequear video</button>
    <div id="status"></div>
    <div id="result"></div>

    <script>
        let taskId = null;
        const form = document.getElementById("form");
        const statusDiv = document.getElementById("status");
        const resultDiv = document.getElementById("result");
        const checkBtn = document.getElementById("checkBtn");

        form.onsubmit = async (e) => {
            e.preventDefault();
            statusDiv.textContent = "Creando tarea...";
            resultDiv.innerHTML = "";
            checkBtn.style.display = "none";
            taskId = null;

            const image_url = document.getElementById("image_url").value;
            const prompt = document.getElementById("prompt").value;

            try {
                const res = await fetch("/create", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({ image_url, prompt })
                });

                const data = await res.json();
                statusDiv.textContent = "Respuesta:\\n" + JSON.stringify(data, null, 2);

                if (data.task_id) {
                    taskId = data.task_id;
                    statusDiv.textContent = "Tarea creada: " + taskId + "\\nEsperá 20-30 segundos y apretá Chequear video.";
                    checkBtn.style.display = "block";
                } else {
                    statusDiv.textContent = "No se creó la tarea:\\n" + JSON.stringify(data, null, 2);
                }
            } catch (err) {
                statusDiv.textContent = "Error de conexión: " + err.message;
            }
        };

        checkBtn.onclick = async () => {
            if (!taskId) return;
            statusDiv.textContent = "Chequeando...";
            try {
                const res = await fetch("/check?task_id=" + taskId);
                const data = await res.json();

                if (data.video_url) {
                    statusDiv.textContent = "¡Listo!";
                    resultDiv.innerHTML = `
                        <video controls src="${data.video_url}"></video>
                        <a class="download" href="${data.video_url}" download="video.mp4">Descargar video</a>
                    `;
                } else {
                    statusDiv.textContent = "Estado: " + (data.status || "procesando") + "\\n\\n" + JSON.stringify(data, null, 2);
                }
            } catch (err) {
                statusDiv.textContent = "Error: " + err.message;
            }
        };
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/create", methods=["POST"])
def create():
    try:
        data = request.json
        image_url = data.get("image_url")
        prompt = data.get("prompt")

        if not image_url or not prompt:
            return jsonify({"error": "Falta image_url o prompt"}), 400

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
            "Authorization": f"Bearer {SPICY_API_KEY}",
            "Content-Type": "application/json",
            "Idempotency-Key": str(uuid.uuid4())
        }

        r = requests.post(CREATE_URL, json=payload, headers=headers, timeout=60)
        resp = r.json()

        task_id = None
        if isinstance(resp, dict):
            task_id = (resp.get("data") or {}).get("taskId") or resp.get("taskId")

        if task_id:
            return jsonify({"task_id": task_id, "raw": resp})
        else:
            return jsonify({"error": "No se encontró taskId", "raw": resp}), 400

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/check")
def check():
    try:
        task_id = request.args.get("task_id")
        if not task_id:
            return jsonify({"error": "Falta task_id"}), 400

        headers = {"Authorization": f"Bearer {SPICY_API_KEY}"}
        r = requests.get(f"{POLL_URL}?taskId={task_id}", headers=headers, timeout=30)
        resp = r.json()

        data = resp.get("data", {}) if isinstance(resp, dict) else {}
        state = str(data.get("state", "")).lower()

        if state in ["succeeded", "completed", "success"]:
            output = data.get("output") or data.get("assets") or {}
            video_url = None
            if isinstance(output, dict):
                video_url = output.get("video_url") or output.get("url")
                if not video_url and output.get("videos"):
                    video_url = output["videos"][0].get("url")
            elif isinstance(output, list) and output:
                video_url = output[0].get("url") or output[0].get("video_url")
            if not video_url:
                video_url = data.get("videoUrl") or data.get("resultUrl")
            return jsonify({"video_url": video_url, "status": state, "raw": resp})
        else:
            return jsonify({"status": state or "processing", "raw": resp})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
