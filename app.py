from flask import Flask, request, jsonify, render_template_string
import base64
import requests
import time
import uuid
from io import BytesIO
from PIL import Image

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
        .error { color: #f87171; }
    </style>
</head>
<body>
    <h1>Animador Personal</h1>
    <p style="text-align:center; opacity:0.7;">Subí una foto y describí cómo querés que se anime</p>
    <form id="form">
        <input type="file" name="photo" accept="image/*" required>
        <textarea name="prompt" placeholder="Ej: sonríe y mueve la cabeza suavemente" rows="3">anima la foto de forma natural y fluida</textarea>
        <button type="submit">Animar</button>
    </form>
    <div id="result"></div>
    <script>
        document.getElementById("form").onsubmit = async (e) => {
            e.preventDefault();
            const result = document.getElementById("result");
            result.innerHTML = "<p>Animando... puede tardar 30-90 segundos</p>";
            const formData = new FormData(e.target);
            try {
                const res = await fetch("/animate", { method: "POST", body: formData });
                const data = await res.json();
                if (data.video_url) {
                    result.innerHTML = `<video controls autoplay loop src="${data.video_url}"></video><br><a href="${data.video_url}" download>Descargar video</a>`;
                } else {
                    result.innerHTML = `<p class="error">Error: ${data.error || "No se recibió video"}</p>`;
                }
            } catch (err) {
                result.innerHTML = `<p class="error">Error: ${err.message}</p>`;
            }
        };
    </script>
</body>
</html>
"""

def compress_image(image_bytes, max_size=800, quality=70):
    img = Image.open(BytesIO(image_bytes))
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    img.thumbnail((max_size, max_size))
    buffer = BytesIO()
    img.save(buffer, format="JPEG", quality=quality, optimize=True)
    return buffer.getvalue()

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/animate", methods=["POST"])
def animate():
    if "photo" not in request.files:
        return jsonify({"error": "No se subió ninguna foto"}), 400

    photo = request.files["photo"]
    prompt = request.form.get("prompt", "animate this photo naturally")

    try:
        compressed = compress_image(photo.read())
        image_b64 = base64.b64encode(compressed).decode("utf-8")
        image_data = f"data:image/jpeg;base64,{image_b64}"
    except Exception as e:
        return jsonify({"error": f"Error al procesar la imagen: {str(e)}"}), 400

    payload = {
        "model": "alibaba/wan-2.2-spicy/image-to-video",
        "input": {
            "image_url": image_data,
            "prompt": prompt,
            "duration_seconds": 5,
            "resolution": "480p"
        }
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "Idempotency-Key": str(uuid.uuid4())
    }

    try:
        r = requests.post(CREATE_URL, json=payload, headers=headers, timeout=60)
        r.raise_for_status()
        data = r.json()
        task_id = data.get("data", {}).get("taskId") or data.get("taskId")
        if not task_id:
            return jsonify({"error": "No se recibió ID de tarea", "raw": data}), 500

        for _ in range(40):
            time.sleep(3)
            status_r = requests.get(POLL_URL, params={"taskId": task_id}, headers=headers, timeout=30)
            status_r.raise_for_status()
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
                    return jsonify({"video_url": video_url})
                return jsonify({"error": "Video listo pero sin URL", "raw": status}), 500
            if state in ("failed", "error", "expired"):
                return jsonify({"error": "La generación falló", "raw": status}), 500

        return jsonify({"error": "Tiempo de espera agotado"}), 500

    except Exception as e:
        return jsonify({"error": str(e)}), 500
