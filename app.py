import os
import uuid
import requests
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

API_KEY = os.environ.get("SPICY_API_KEY", "")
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
        body { font-family: Arial, sans-serif; max-width: 600px; margin: 40px auto; padding: 20px; background: #111; color: #eee; }
        h1 { text-align: center; color: #ff4d4d; }
        label { display: block; margin-top: 15px; font-weight: bold; }
        input, textarea, select { width: 100%; padding: 10px; margin-top: 5px; border-radius: 6px; border: 1px solid #444; background: #222; color: #eee; }
        button { margin-top: 20px; padding: 12px 20px; background: #ff4d4d; color: white; border: none; border-radius: 6px; cursor: pointer; font-size: 16px; width: 100%; }
        button:disabled { background: #666; }
        #status { margin-top: 20px; min-height: 40px; }
        video { width: 100%; margin-top: 20px; border-radius: 8px; }
        .download { display: inline-block; margin-top: 10px; padding: 10px 20px; background: #28a745; color: white; text-decoration: none; border-radius: 6px; }
        .mode { margin: 10px 0; }
    </style>
</head>
<body>
    <h1>Animador Personal</h1>

    <div class="mode">
        <label><input type="radio" name="mode" value="image" checked> Con foto (Image-to-Video)</label>
        <label><input type="radio" name="mode" value="text"> Solo texto (Text-to-Video)</label>
    </div>

    <form id="form">
        <div id="imageFields">
            <label>URL de la imagen:</label>
            <input type="url" id="image_url" placeholder="https://ejemplo.com/foto.jpg">
        </div>

        <label>Prompt:</label>
        <textarea id="prompt" rows="4" placeholder="Describe el movimiento, diálogo y acción..."></textarea>

        <label>Duración (segundos):</label>
        <select id="duration">
            <option value="5">5</option>
            <option value="10">10</option>
            <option value="15" selected>15</option>
        </select>

        <button type="submit" id="btnAnimar">Animar</button>
    </form>

    <div id="status"></div>
    <div id="result"></div>

    <script>
        const form = document.getElementById("form");
        const status = document.getElementById("status");
        const result = document.getElementById("result");
        const imageFields = document.getElementById("imageFields");
        let currentTask = null;

        document.querySelectorAll('input[name="mode"]').forEach(radio => {
            radio.addEventListener("change", () => {
                imageFields.style.display = radio.value === "image" ? "block" : "none";
            });
        });

        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const mode = document.querySelector('input[name="mode"]:checked').value;
            const prompt = document.getElementById("prompt").value.trim();
            const duration = document.getElementById("duration").value;
            const image_url = document.getElementById("image_url").value.trim();

            if (!prompt) return alert("Escribí un prompt");
            if (mode === "image" && !image_url) return alert("Pegá la URL de la imagen");

            status.innerHTML = "Creando tarea...";
            result.innerHTML = "";
            document.getElementById("btnAnimar").disabled = true;

            try {
                const res = await fetch("/create", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ mode, prompt, duration, image_url })
                });
                const data = await res.json();
                if (data.task_id) {
                    currentTask = data.task_id;
                    status.innerHTML = `Tarea creada: ${currentTask}<br><button onclick="check()">Chequear video</button>`;
                } else {
                    status.innerHTML = "Error: " + JSON.stringify(data);
                }
            } catch (err) {
                status.innerHTML = "Error de red: " + err.message;
            }
            document.getElementById("btnAnimar").disabled = false;
        });

        async function check() {
            if (!currentTask) return;
            status.innerHTML = "Chequeando...";
            try {
                const res = await fetch("/check?task_id=" + currentTask);
                const data = await res.json();
                if (data.video_url) {
                    status.innerHTML = "¡Listo!";
                    result.innerHTML = `
                        <video controls src="${data.video_url}"></video>
                        <br><a class="download" href="${data.video_url}" download="video.mp4">Descargar video</a>
                    `;
                } else if (data.status) {
                    status.innerHTML = "Estado: " + data.status + " <button onclick='check()'>Chequear de nuevo</button>";
                } else {
                    status.innerHTML = "Respuesta: " + JSON.stringify(data);
                }
            } catch (err) {
                status.innerHTML = "Error: " + err.message;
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
    data = request.get_json()
    mode = data.get("mode", "image")
    prompt = data.get("prompt", "")
    duration = int(data.get("duration", 15))
    image_url = data.get("image_url", "")

    if not API_KEY:
        return jsonify({"error": "API key no configurada"}), 500

    payload = {
        "input": {
            "prompt": prompt,
            "duration_seconds": duration,
            "resolution": "480p",
            "generate_audio": True
        }
    }

    if mode == "image":
        payload["model"] = "alibaba/wan-3.0/image-to-video"
        payload["input"]["image_url"] = image_url
    else:
        payload["model"] = "alibaba/wan-3.0/text-to-video"

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "Idempotency-Key": str(uuid.uuid4())
    }

    try:
        r = requests.post(CREATE_URL, json=payload, headers=headers, timeout=30)
        r.raise_for_status()
        task_id = r.json().get("taskId") or r.json().get("data", {}).get("taskId")
        if task_id:
            return jsonify({"task_id": task_id})
        return jsonify({"error": "No se obtuvo taskId", "response": r.text}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/check")
def check():
    task_id = request.args.get("task_id")
    if not task_id:
        return jsonify({"error": "Falta task_id"}), 400

    headers = {"Authorization": f"Bearer {API_KEY}"}
    try:
        r = requests.get(f"{POLL_URL}?taskId={task_id}", headers=headers, timeout=30)
        r.raise_for_status()
        info = r.json()
        state = info.get("state") or info.get("data", {}).get("state")
        if state in ("succeeded", "completed"):
            assets = info.get("output", {}).get("assets") or info.get("data", {}).get("output", {}).get("assets") or []
            if assets:
                return jsonify({"video_url": assets[0].get("url"), "status": state})
        return jsonify({"status": state or "pending"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
