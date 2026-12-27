from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
BLENDER_SCRIPT = ROOT / "blender" / "render_episode.py"
DATA = ROOT / "data"
PROJECTS = DATA / "projects"
CONFIG_FILE = ROOT / "config.json"
HOST = "127.0.0.1"
PORT = int(os.environ.get("VIETTOON_PORT", "8765"))

DEFAULT_CONFIG = {
    "ai_provider": "ollama",
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "qwen3.5:4b",
    "comfyui_url": "http://127.0.0.1:8188",
    "comfyui_checkpoint": "sd_xl_base_1.0.safetensors",
    "gemini_api_key": "",
    "gemini_model": "gemini-3.8-flash",
    "voice": "vi-VN-NamMinhNeural",
    "blender_path": "",
    "ffmpeg_path": "",
    "render_profile": "preview",
}

JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()


def ensure_dirs():
    PROJECTS.mkdir(parents=True, exist_ok=True)


def load_config() -> dict:
    config = DEFAULT_CONFIG.copy()
    if CONFIG_FILE.exists():
        try:
            stored = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                config.update({k: v for k, v in stored.items() if k in config})
        except Exception:
            pass
    return config


def save_config(data: dict) -> dict:
    config = load_config()
    for key in DEFAULT_CONFIG:
        if key in data:
            incoming = str(data[key])[:500]
            if key == "gemini_api_key" and not incoming.strip():
                continue
            config[key] = incoming
    config["ai_provider"] = config["ai_provider"] if config["ai_provider"] in {"ollama", "gemini", "template"} else "ollama"
    config["voice"] = config["voice"] if config["voice"] in {"vi-VN-NamMinhNeural", "vi-VN-HoaiMyNeural"} else DEFAULT_CONFIG["voice"]
    config["render_profile"] = config["render_profile"] if config["render_profile"] in {"preview", "final"} else "preview"
    CONFIG_FILE.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    return config


def executable(config_key: str, command: str) -> str | None:
    cfg = load_config()
    custom = cfg.get(config_key, "").strip()
    if custom and Path(custom).exists():
        return custom
    return shutil.which(command)


def ollama_status(config: dict) -> dict:
    url = config.get("ollama_url", DEFAULT_CONFIG["ollama_url"]).rstrip("/") + "/api/tags"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=2.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = [m.get("name", "") for m in payload.get("models", [])]
        return {"available": True, "models": models}
    except Exception:
        return {"available": False, "models": []}


def status_payload() -> dict:
    cfg = load_config()
    ffmpeg = executable("ffmpeg_path", "ffmpeg")
    ollama = ollama_status(cfg)
    try:
        import PIL
        image_engine = {"available": True, "version": getattr(PIL, "__version__", "")}
    except Exception:
        image_engine = {"available": False, "version": ""}
    return {
        "python": sys.version.split()[0],
        "ollama": ollama,
        "configured_model": cfg.get("ollama_model"),
        "image_engine": image_engine,
        "ffmpeg": {"available": bool(ffmpeg), "path": ffmpeg or ""},
        "voice": cfg.get("voice"),
        "provider": cfg.get("ai_provider"),
        "comfyui": comfyui_status(cfg),
    }


def clean_slug(text: str) -> str:
    ascii_text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return (ascii_text[:35] or "series") + "-" + uuid.uuid4().hex[:6]


def extract_json(text: str) -> dict:
    text = (text or "").strip()
    tick = chr(96)
    if text.startswith(tick * 3):
        text = text.split("\n", 1)[-1]
        if text.endswith(tick * 3):
            text = text[:-3]
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("AI không trả về JSON hợp lệ.")
    return json.loads(text[start:end + 1])


def make_prompt(idea: str, episode_count: int, style: str, duration: int) -> str:
    schema = {
        "title": "Tên series",
        "tagline": "Câu giới thiệu ngắn",
        "genre": "Thể loại",
        "premise": "Tiền đề hấp dẫn 2-4 câu",
        "season_arc": "Mạch truyện của cả mùa",
        "visual_bible": {
            "style": style,
            "palette": "Bảng màu",
            "lighting": "Ánh sáng chủ đạo",
            "camera_language": "Ngôn ngữ góc máy",
            "world_rules": ["quy tắc thế giới"]
        },
        "locations": [{"name": "Tên địa điểm", "description": "Mô tả dựng cảnh", "mood": "cảm xúc"}],
        "characters": [{
            "id": "char_01", "name": "Tên", "role": "Vai trò",
            "appearance": "Mô tả ngoại hình nhất quán để dựng 3D",
            "personality": "Tính cách", "goal": "Mục tiêu",
            "secret": "Bí mật", "voice": "male hoặc female",
            "continuity": "Chi tiết không được thay đổi"
        }],
        "continuity_rules": ["quy tắc nhất quán xuyên tập"],
        "episodes": [{
            "number": 1, "title": "Tên tập", "logline": "Một câu giới thiệu",
            "summary": "Tóm tắt có mở đầu, xung đột và tiến triển",
            "cliffhanger": "Câu hỏi hoặc cú ngoặt cuối tập khiến muốn xem tiếp",
            "narration": "Lời dẫn tiếng Việt tự nhiên khoảng 110-150 từ",
            "scenes": [{
                "duration_seconds": 8, "location": "Tên địa điểm",
                "camera": "wide, medium, close-up hoặc low-angle",
                "action": "Hành động nhìn thấy được, cụ thể",
                "characters": ["char_01"], "props": ["đạo cụ"],
                "mood": "tâm trạng", "narration": "Lời dẫn cảnh",
                "dialogue": [{"character": "Tên nhân vật", "text": "Câu thoại"}]
            }]
        }]
    }
    return (
        "Bạn là biên kịch trưởng, đạo diễn hoạt hình 3D và biên tập series dọc chuyên nghiệp. "
        "Hãy biến ý tưởng rất ngắn dưới đây thành một series mới lạ, có chiều sâu, hài hước/cảm xúc/kịch tính phù hợp nội dung. "
        "Không được chỉ kể đi kể lại một đồ vật: phải phát triển dàn nhân vật phụ đa dạng, mục tiêu riêng, bí mật, quan hệ, phản diện hoặc lực cản, thế giới có quy luật và các tuyến truyện đan xen. "
        "Mỗi tập khoảng " + str(duration) + " giây, tạo " + str(episode_count) + " tập. "
        "Mỗi tập có 5-8 cảnh ngắn, tổng thời lượng xấp xỉ mục tiêu. Mỗi tập phải có hook mở đầu trong 2 giây đầu, xung đột tăng dần, một điểm payoff, và một cliffhanger riêng ở cuối; không giải quyết hết bí ẩn quá sớm. "
        "Tập sau phải tiếp tục từ hệ quả tập trước, giữ nguyên tên, ngoại hình, quan hệ, đồ vật và quy tắc thế giới. "
        "Lời thoại tiếng Việt tự nhiên, dễ đọc thành giọng nói, không viết chỉ dẫn trong ngoặc vào lời thoại. "
        "Mô tả hành động phải có thể dựng thành hoạt hình low-poly 3D bằng các nhân vật/đạo cụ đơn giản. "
        "Đầu ra CHỈ là JSON hợp lệ, không Markdown, không lời giải thích. Dùng đúng cấu trúc sau, điền đủ dữ liệu và đúng số tập: "
        + json.dumps(schema, ensure_ascii=False)
        + "\nÝ TƯỞNG GỐC: " + idea
        + "\nPHONG CÁCH HÌNH ẢNH: " + style
    )


def call_ollama(prompt: str, config: dict) -> dict:
    url = config.get("ollama_url", DEFAULT_CONFIG["ollama_url"]).rstrip("/") + "/api/generate"
    payload = {
        "model": config.get("ollama_model", DEFAULT_CONFIG["ollama_model"]),
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.85, "num_ctx": 8192}
    }
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=360) as response:
        raw = json.loads(response.read().decode("utf-8"))
    return extract_json(raw.get("response", ""))


def call_gemini(prompt: str, config: dict) -> dict:
    api_key = config.get("gemini_api_key", "").strip()
    if not api_key:
        raise RuntimeError("Chưa nhập Gemini API key. Có thể chuyển về Ollama để chạy local.")
    model = config.get("gemini_model", DEFAULT_CONFIG["gemini_model"]).strip()
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + urllib.parse.quote(model) + ":generateContent"
    request = urllib.request.Request(
        url,
        data=json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.85}
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST"
    )
    with urllib.request.urlopen(request, timeout=240) as response:
        raw = json.loads(response.read().decode("utf-8"))
    text = raw["candidates"][0]["content"]["parts"][0]["text"]
    return extract_json(text)


def fallback_project(idea: str, episode_count: int, style: str, duration: int) -> dict:
    seed = idea.strip().rstrip(".!?") or "một bí mật kỳ lạ"
    cast = [
        {"id": "char_01", "name": "Nhân vật chính", "role": "Người mở đầu câu chuyện",
         "appearance": "Nhân vật hoạt hình 3D cách điệu, hình dáng dễ nhận biết, màu sắc chủ đạo riêng",
         "personality": "Tò mò, gan lì nhưng đôi lúc hấp tấp", "goal": "Tìm lời giải cho biến cố liên quan đến " + seed,
         "secret": "Đang che giấu một lựa chọn trong quá khứ", "voice": "male",
         "continuity": "Giữ nguyên màu sắc, phụ kiện và tỷ lệ cơ thể qua mọi tập."},
        {"id": "char_02", "name": "Người bạn bất đắc dĩ", "role": "Đồng minh có mục tiêu riêng",
         "appearance": "Sinh vật/nhân vật 3D nhỏ hơn, màu tương phản, có phụ kiện đặc trưng",
         "personality": "Thông minh, nói nhanh, hay hoài nghi", "goal": "Bảo vệ điều mình trân trọng",
         "secret": "Biết nhiều hơn những gì đã kể", "voice": "female",
         "continuity": "Không thay đổi giọng, trang phục hoặc dấu hiệu nhận diện."},
        {"id": "char_03", "name": "Kẻ giữ bí mật", "role": "Đối thủ có lý do riêng",
         "appearance": "Nhân vật 3D có dáng cao, màu tối và một dấu hiệu nhận dạng dễ nhớ",
         "personality": "Điềm tĩnh, khó đoán, không hoàn toàn xấu", "goal": "Ngăn bí mật bị phơi bày",
         "secret": "Có liên hệ với biến cố đầu tiên", "voice": "male",
         "continuity": "Giữ nguyên hình bóng, phụ kiện và động cơ cốt lõi."}
    ]
    locations = [
        {"name": "Khu phố kỳ lạ", "description": "Một khu phố hoạt hình 3D với quầy hàng, mái nhà thấp và con hẻm dẫn tới bí mật", "mood": "ấm áp nhưng bí ẩn"},
        {"name": "Căn phòng bị khóa", "description": "Căn phòng nhỏ, cửa gỗ, bụi và một vật phát sáng", "mood": "căng thẳng"}
    ]
    episodes = []
    for n in range(1, episode_count + 1):
        title = ["Mùi hương không thuộc về nơi này", "Người bạn ở cuối con hẻm", "Bản đồ dưới lớp bụi", "Lời hứa bị lãng quên"][((n - 1) % 4)]
        beats = [
            ("Hook", "Một dấu hiệu kỳ lạ xuất hiện ngay khi mọi người tưởng mọi chuyện đã bình thường."),
            ("Khám phá", "Nhân vật chính tìm đến " + locations[(n - 1) % 2]["name"] + " và gặp người không ngờ tới."),
            ("Mâu thuẫn", "Một lựa chọn khó khăn khiến nhóm bất đồng, trong khi kẻ giữ bí mật âm thầm theo dõi."),
            ("Payoff", "Một manh mối giải thích một phần câu hỏi nhưng mở ra một bí ẩn lớn hơn."),
            ("Cliffhanger", "Một tín hiệu bất ngờ vang lên: có ai đó đã ở đây từ trước và biết tên nhân vật chính.")
        ]
        scenes = []
        for i, (beat, action) in enumerate(beats, 1):
            scenes.append({
                "duration_seconds": max(5, duration // 5),
                "location": locations[(i + n) % len(locations)]["name"],
                "camera": ["wide", "medium", "close-up", "low-angle", "close-up"][i - 1],
                "action": beat + ": " + action,
                "characters": ["char_01", "char_02"] if i < 5 else ["char_01", "char_03"],
                "props": [seed, "mảnh bản đồ", "chiếc đèn"],
                "mood": ["tò mò", "hy vọng", "căng thẳng", "ngạc nhiên", "bí ẩn"][i - 1],
                "narration": action,
                "dialogue": [{"character": "Nhân vật chính", "text": "Có điều gì đó không ổn. Chúng ta phải tìm hiểu."}]
            })
        episodes.append({
            "number": n, "title": title + " — Phần " + str(n),
            "logline": "Một manh mối mới buộc nhóm phải nhìn lại " + seed + ".",
            "summary": "Nhóm nhân vật theo dấu " + seed + ", gặp một đồng minh mới, đối mặt với lựa chọn khó và phát hiện manh mối làm thay đổi cách họ hiểu thế giới.",
            "cliffhanger": beats[-1][1],
            "narration": "Ở nơi ai cũng nghĩ mình đã hiểu rõ mọi chuyện, " + seed + " lại kéo theo một bí mật chưa từng được kể. Nhân vật chính cùng những người bạn mới lần theo dấu vết, nhưng mỗi câu trả lời lại tạo ra một câu hỏi lớn hơn. Đến cuối hành trình, một tín hiệu bất ngờ xuất hiện. Có vẻ như câu chuyện này đã bắt đầu từ rất lâu trước khi họ nhận ra.",
            "scenes": scenes
        })
    return {
        "title": "Hồ sơ " + seed.title(),
        "tagline": "Mỗi bí mật mở ra một thế giới khác.",
        "genre": "Phiêu lưu, bí ẩn, hài hước",
        "premise": "Một ý tưởng tưởng chừng nhỏ bé về " + seed + " bất ngờ làm đảo lộn cuộc sống của nhiều nhân vật. Khi họ cùng tìm câu trả lời, một thế giới rộng lớn với những bí mật, tình bạn và lựa chọn khó khăn dần hiện ra.",
        "season_arc": "Từ một biến cố nhỏ, nhóm nhân vật khám phá mạng lưới bí mật phía sau thế giới của họ. Mỗi tập hé lộ một phần, đồng thời đặt ra thử thách mới.",
        "visual_bible": {
            "style": style, "palette": "Màu bão hòa vừa phải, tương phản ấm/lạnh theo cảm xúc",
            "lighting": "Ánh sáng mềm, viền sáng nhân vật, ánh sáng thể tích nhẹ",
            "camera_language": "Khung dọc, toàn cảnh để định vị, trung cảnh cho hành động, cận cảnh cho cảm xúc",
            "world_rules": ["Nhân vật giữ nguyên màu sắc và phụ kiện", "Mỗi địa điểm có bảng màu riêng", "Manh mối đã xuất hiện phải được ghi nhớ"]
        },
        "locations": locations, "characters": cast,
        "continuity_rules": ["Không đổi tên và ngoại hình nhân vật", "Đạo cụ quan trọng giữ vị trí trong cốt truyện", "Tập sau tiếp nối hậu quả tập trước"],
        "episodes": episodes,
        "generation_mode": "template",
        "generation_note": "Đây là bản phác thảo dự phòng. Kết nối Ollama hoặc Gemini để có kịch bản sáng tạo đầy đủ hơn."
    }


def normalize_project(data: dict, idea: str, style: str, duration: int, episode_count: int) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Dữ liệu series không hợp lệ.")
    data.setdefault("title", "Series mới")
    data.setdefault("tagline", "")
    data.setdefault("genre", "Hoạt hình phiêu lưu")
    data.setdefault("premise", "")
    data.setdefault("season_arc", "")
    data.setdefault("visual_bible", {})
    if not isinstance(data["visual_bible"], dict):
        data["visual_bible"] = {}
    data.setdefault("locations", [])
    data.setdefault("characters", [])
    data.setdefault("continuity_rules", [])
    if not isinstance(data.get("episodes"), list):
        data["episodes"] = []
    if not data["characters"]:
        data["characters"] = fallback_project(idea, episode_count, style, duration)["characters"]
    data["episodes"] = data["episodes"][:episode_count]
    while len(data["episodes"]) < episode_count:
        template = fallback_project(idea, episode_count, style, duration)["episodes"][len(data["episodes"])]
        data["episodes"].append(template)
    for i, ep in enumerate(data["episodes"], 1):
        ep["number"] = i
        ep.setdefault("title", "Tập " + str(i))
        ep.setdefault("logline", "")
        ep.setdefault("summary", "")
        ep.setdefault("cliffhanger", "Một bí mật mới xuất hiện.")
        ep["narration"] = str(ep.get("narration") or "")
        if not isinstance(ep.get("scenes"), list) or not ep["scenes"]:
            ep["scenes"] = fallback_project(idea, 1, style, duration)["episodes"][0]["scenes"]
        for scene in ep["scenes"]:
            scene.setdefault("duration_seconds", max(4, duration // max(1, len(ep["scenes"]))))
            scene.setdefault("location", "Khu phố kỳ lạ")
            scene.setdefault("camera", "medium")
            scene.setdefault("action", "Nhân vật quan sát xung quanh.")
            scene.setdefault("characters", [])
            scene.setdefault("props", [])
            scene.setdefault("mood", "tò mò")
            scene.setdefault("narration", "")
            scene.setdefault("dialogue", [])
        if not ep["narration"].strip():
            parts = [s.get("narration", "") for s in ep["scenes"] if s.get("narration")]
            ep["narration"] = " ".join(parts)
    data["visual_bible"]["style"] = style
    data["idea"] = idea
    data["target_duration_seconds"] = duration
    data["episode_count"] = episode_count
    return data


def generate_series(payload: dict) -> dict:
    idea = str(payload.get("idea", "")).strip()
    if len(idea) < 2:
        raise ValueError("Hãy nhập ít nhất một ý tưởng.")
    episode_count = max(1, min(12, int(payload.get("episode_count", 5))))
    duration = max(35, min(90, int(payload.get("duration", 60))))
    style = str(payload.get("style", "Hoạt hình 3D low-poly, điện ảnh, màu sắc sống động"))[:180]
    config = load_config()
    prompt = make_prompt(idea, episode_count, style, duration)
    if config["ai_provider"] == "ollama":
        try:
            data = call_ollama(prompt, config)
            data["generation_mode"] = "ollama"
            data["generation_note"] = "Kịch bản được tạo bằng model Ollama local."
        except Exception as exc:
            data = fallback_project(idea, episode_count, style, duration)
            data["generation_note"] += " Ollama lỗi: " + str(exc)[:250]
    elif config["ai_provider"] == "gemini":
        try:
            data = call_gemini(prompt, config)
            data["generation_mode"] = "gemini"
            data["generation_note"] = "Kịch bản được tạo bằng Gemini API."
        except Exception as exc:
            data = fallback_project(idea, episode_count, style, duration)
            data["generation_note"] += " Gemini lỗi: " + str(exc)[:250]
    else:
        data = fallback_project(idea, episode_count, style, duration)
    data = normalize_project(data, idea, style, duration, episode_count)
    data["id"] = clean_slug(data.get("title", idea))
    data["created_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    data["updated_at"] = data["created_at"]
    data["episode_status"] = {}
    save_project(data)
    return data


def project_path(project_id: str) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{2,70}", project_id or ""):
        raise ValueError("Mã project không hợp lệ.")
    return PROJECTS / project_id / "project.json"


def save_project(project: dict):
    ensure_dirs()
    project_id = project.get("id") or clean_slug(project.get("title", "series"))
    project["id"] = project_id
    project["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    path = project_path(project_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_project(project_id: str) -> dict:
    path = project_path(project_id)
    if not path.exists():
        raise FileNotFoundError("Không tìm thấy series này.")
    return json.loads(path.read_text(encoding="utf-8"))


def safe_episode_dir(project_id: str, episode_number: int) -> Path:
    base = (PROJECTS / project_id / "episodes" / ("ep-" + str(episode_number).zfill(2))).resolve()
    if not base.is_relative_to(PROJECTS.resolve()):
        raise ValueError("Đường dẫn tập phim không hợp lệ.")
    base.mkdir(parents=True, exist_ok=True)
    return base


def episode_narration(episode: dict) -> str:
    text = str(episode.get("narration", "")).strip()
    if text:
        return text
    lines = []
    for scene in episode.get("scenes", []):
        if scene.get("narration"):
            lines.append(str(scene["narration"]))
        for line in scene.get("dialogue", []):
            if isinstance(line, dict) and line.get("text"):
                lines.append(str(line["text"]))
    return " ".join(lines)


def render_worker(job_id: str, project_id: str, episode_index: int, profile: str):
    def update(**kwargs):
        with JOBS_LOCK:
            JOBS[job_id].update(kwargs)
    try:
        update(status="running", progress=5, message="Đang chuẩn bị ảnh nhân vật và bối cảnh...")
        project = load_project(project_id)
        if episode_index < 0 or episode_index >= len(project.get("episodes", [])):
            raise ValueError("Không tìm thấy tập được chọn.")
        outdir = safe_episode_dir(project_id, episode_index + 1)
        ffmpeg = executable("ffmpeg_path", "ffmpeg")
        if not ffmpeg:
            raise RuntimeError("Không tìm thấy FFmpeg. Cài FFmpeg và thêm thư mục bin vào PATH.")

        from image_animation import render_episode_images
        silent_video = outdir / "image_animation.mp4"
        update(progress=12, message="Đang nội suy chuyển động ảnh, camera và các lớp nhân vật...")
        render_info = render_episode_images(
            project, episode_index, PROJECTS / project_id, silent_video, ffmpeg, profile
        )

        from audio_engine import create_ambience, create_sfx_track, build_srt
        episode = project["episodes"][episode_index]
        total_duration = max(10, sum(int(s.get("duration_seconds", 8)) for s in episode.get("scenes", [])))
        mood = "mystery"
        if episode.get("scenes"):
            mood = str(episode["scenes"][0].get("mood", "mystery"))
        ambience = outdir / "ambience.wav"
        sfx_file = outdir / "sfx.wav"
        markers, cursor = [], 0.0
        for scene in episode.get("scenes", [])[:-1]:
            cursor += int(scene.get("duration_seconds", 8))
            markers.append(cursor)
        create_ambience(ambience, duration=total_duration, mood=mood)
        create_sfx_track(sfx_file, total_duration, markers, mood)

        voice_file = outdir / "voice.mp3"
        subtitle_file = outdir / "voice.srt"
        if not subtitle_file.exists():
            subtitle_file.write_text(build_srt(episode_narration(episode)), encoding="utf-8")
        final_video = outdir / "episode_final.mp4"
        subpath = subtitle_file.resolve().as_posix().replace(":", r"\:").replace("'", r"\'")
        subtitle_filter = ",subtitles=filename='" + subpath + "':force_style='FontName=Arial,FontSize=20,Outline=2,Shadow=1,Alignment=2,MarginV=100'"
        vf = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280" + subtitle_filter

        update(progress=78, message="Đang ghép giọng Việt, ambience, hiệu ứng và phụ đề...")
        if voice_file.exists():
            mux_cmd = [
                ffmpeg, "-y", "-i", str(silent_video), "-i", str(voice_file), "-i", str(ambience), "-i", str(sfx_file),
                "-filter_complex", "[1:a]volume=1.0[v];[2:a]volume=0.12[b];[3:a]volume=0.35[s];[v][b][s]amix=inputs=3:duration=longest:dropout_transition=2[a]",
                "-vf", vf, "-map", "0:v:0", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "25", "-c:a", "aac", "-b:a", "160k", "-shortest", str(final_video)
            ]
        else:
            mux_cmd = [
                ffmpeg, "-y", "-i", str(silent_video), "-i", str(ambience), "-i", str(sfx_file),
                "-filter_complex", "[1:a]volume=0.12[b];[2:a]volume=0.35[s];[b][s]amix=inputs=2:duration=longest[a]",
                "-vf", vf, "-map", "0:v:0", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "25", "-c:a", "aac", "-shortest", str(final_video)
            ]
        update(progress=90, message="Đang xuất video dọc 9:16...")
        mux = subprocess.run(mux_cmd, capture_output=True, text=True, timeout=2400)
        if mux.returncode != 0:
            raise RuntimeError("FFmpeg xuất video lỗi: " + (mux.stderr or "")[-3000:])
        rel = final_video.relative_to(PROJECTS / project_id).as_posix()
        project.setdefault("episode_status", {})[str(episode_index + 1)] = "rendered"
        project.setdefault("render_info", {})[str(episode_index + 1)] = render_info
        save_project(project)
        update(status="done", progress=100, message="Xuất phim từ ảnh hoàn tất.", video_url="/media/" + project_id + "/" + rel)
    except Exception as exc:
        update(status="error", progress=100, message=str(exc))

def comfyui_status(config: dict) -> dict:
    url = config.get("comfyui_url", DEFAULT_CONFIG["comfyui_url"]).rstrip("/") + "/system_stats"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=2.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return {"available": True, "device_count": len(payload.get("devices", []))}
    except Exception:
        return {"available": False, "device_count": 0}



def comfyui_upload_reference(image_path: Path, config: dict) -> str:
    """Upload a local reference image to the configured ComfyUI input folder."""
    import mimetypes
    base = config.get("comfyui_url", DEFAULT_CONFIG["comfyui_url"]).rstrip("/")
    boundary = "----Viettoon" + uuid.uuid4().hex
    filename = image_path.name
    mime = mimetypes.guess_type(filename)[0] or "image/png"
    content = image_path.read_bytes()
    body = (
        b"--" + boundary.encode() + b"\r\n"
        + b'Content-Disposition: form-data; name="image"; filename="' + filename.encode("utf-8") + b'"\r\n'
        + b"Content-Type: " + mime.encode() + b"\r\n\r\n"
        + content + b"\r\n"
        + b"--" + boundary.encode() + b"\r\n"
        + b'Content-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n'
        + b"--" + boundary.encode() + b"--\r\n"
    )
    request = urllib.request.Request(
        base + "/upload/image", data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary},
        method="POST"
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.loads(response.read().decode("utf-8"))
    name = result.get("name")
    subfolder = result.get("subfolder", "")
    if not name:
        raise RuntimeError("ComfyUI không nhận được ảnh tham chiếu.")
    return (subfolder + "/" if subfolder else "") + name


def comfyui_make_reference_opaque(image_path: Path, output_path: Path):
    from PIL import Image
    image = Image.open(image_path).convert("RGBA")
    background = Image.new("RGBA", image.size, (245, 242, 236, 255))
    background.alpha_composite(image)
    background.convert("RGB").save(output_path, "JPEG", quality=94)
    return output_path

def comfyui_generate_image(prompt: str, config: dict, seed: int, reference_path: Path | None = None, denoise: float = 1.0) -> bytes:
    """Generate a portrait SDXL image, optionally guided by an uploaded reference frame."""
    base = config.get("comfyui_url", DEFAULT_CONFIG["comfyui_url"]).rstrip("/")
    checkpoint = config.get("comfyui_checkpoint", DEFAULT_CONFIG["comfyui_checkpoint"]).strip()
    if reference_path:
        reference_name = comfyui_upload_reference(reference_path, config)
        latent_node = {
            "8": {"class_type": "LoadImage", "inputs": {"image": reference_name}},
            "2": {"class_type": "VAEEncode", "inputs": {"pixels": ["8", 0], "vae": ["1", 2]}}
        }
        sampler_denoise = max(0.25, min(0.8, float(denoise)))
    else:
        latent_node = {
            "2": {"class_type": "EmptyLatentImage", "inputs": {"width": 768, "height": 1344, "batch_size": 1}}
        }
        sampler_denoise = 1.0
    workflow = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": checkpoint}},
        **latent_node,
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["1", 1]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {
            "text": "blurry, low quality, deformed anatomy, extra limbs, duplicate characters, text, watermark, logo, frame, border",
            "clip": ["1", 1]
        }},
        "5": {"class_type": "KSampler", "inputs": {
            "seed": int(seed) % 2147483647, "steps": 24, "cfg": 7.0,
            "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": sampler_denoise,
            "model": ["1", 0], "positive": ["3", 0], "negative": ["4", 0], "latent_image": ["2", 0]
        }},
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
        "7": {"class_type": "SaveImage", "inputs": {"filename_prefix": "viettoon", "images": ["6", 0]}}
    }
    request = urllib.request.Request(
        base + "/prompt",
        data=json.dumps({"prompt": workflow, "client_id": uuid.uuid4().hex}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            queued = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError("Không gửi được job tới ComfyUI: " + str(exc))
    prompt_id = queued.get("prompt_id")
    if not prompt_id:
        detail = queued.get("error") or queued.get("node_errors") or queued
        raise RuntimeError("ComfyUI từ chối workflow. Kiểm tra checkpoint, node types và custom nodes: " + json.dumps(detail, ensure_ascii=False)[:1800])
    deadline = time.time() + 900
    while time.time() < deadline:
        time.sleep(2)
        history_url = base + "/history/" + urllib.parse.quote(str(prompt_id))
        try:
            with urllib.request.urlopen(history_url, timeout=20) as response:
                history = json.loads(response.read().decode("utf-8"))
        except Exception:
            continue
        record = history.get(prompt_id)
        if not record:
            continue
        outputs = record.get("outputs", {})
        image_items = outputs.get("7", {}).get("images", [])
        if image_items:
            item = image_items[0]
            query = urllib.parse.urlencode({
                "filename": item.get("filename", ""),
                "subfolder": item.get("subfolder", ""),
                "type": item.get("type", "output")
            })
            with urllib.request.urlopen(base + "/view?" + query, timeout=60) as response:
                return response.read()
        status = record.get("status", {})
        if status.get("status_str") == "error" or status.get("completed") is False and status.get("messages"):
            raise RuntimeError("ComfyUI báo lỗi khi tạo ảnh. Kiểm tra log của ComfyUI và checkpoint.")
    raise TimeoutError("ComfyUI chưa tạo xong ảnh sau 15 phút.")


def create_project_images(
    project_id: str,
    include_shots: bool = True,
    include_poses: bool = True,
    progress_callback=None
) -> dict:
    """Generate the complete visual asset pack using a configured ComfyUI server."""
    project = load_project(project_id)
    prompts = get_image_prompts(project_id)
    config = load_config()
    if not comfyui_status(config)["available"]:
        raise RuntimeError("Không kết nối được ComfyUI. Hãy cấu hình ComfyUI API server trước khi sản xuất phim.")
    try:
        from rembg import remove
    except Exception:
        raise RuntimeError("Thiếu rembg để tách nền nhân vật. Cài dependencies của Viettoon Studio rồi chạy lại.")
    from image_animation import character_pose_prompt

    assets = []
    for character in prompts["characters"]:
        assets.append(("character", character["id"], character["prompt"], None))
    for location in prompts["locations"]:
        assets.append(("location", location["name"], location["prompt"], None))
    if include_shots:
        for episode in prompts["shots"]:
            for shot in episode.get("shots", []):
                assets.append(("shot", shot["id"], shot["prompt"], None))

    pose_tasks = []
    if include_poses:
        for ep_index, episode in enumerate(project.get("episodes", []), 1):
            for scene_index, scene in enumerate(episode.get("scenes", []), 1):
                refs = scene.get("characters") or []
                chosen = []
                for ref in refs:
                    match = next((c for c in project.get("characters", []) if c.get("id") == ref or c.get("name") == ref), None)
                    if match and match not in chosen:
                        chosen.append(match)
                if not chosen:
                    chosen = project.get("characters", [])[:1]
                for character in chosen[:2]:
                    pose_id = "ep" + str(ep_index).zfill(2) + "_scene" + str(scene_index).zfill(2) + "_" + str(character.get("id"))
                    pose_prompt = character_pose_prompt(character, scene, project.get("visual_bible", {}))
                    pose_tasks.append(("pose", pose_id, pose_prompt, {
                        "character_id": character.get("id"),
                        "scene": scene,
                    }))
    tasks = assets + pose_tasks
    if not tasks:
        raise RuntimeError("Series chưa có nhân vật, bối cảnh hoặc cảnh quay.")
    total = len(tasks)
    base_folder = PROJECTS / project_id
    temp_folder = base_folder / "tmp"
    temp_folder.mkdir(parents=True, exist_ok=True)

    for index, (asset_type, asset_id, prompt, metadata) in enumerate(tasks, 1):
        if progress_callback:
            progress_callback(
                progress=int((index - 1) / total * 42) + 15,
                message="Tạo hình " + str(index) + "/" + str(total) + ": " + str(asset_id)
            )
        reference_path = None
        denoise = 1.0
        if asset_type == "pose":
            character_id = metadata["character_id"]
            relative = load_project(project_id).get("assets", {}).get("characters", {}).get(character_id)
            if not relative:
                raise RuntimeError("Chưa tạo ảnh gốc cho nhân vật " + character_id)
            source_path = (base_folder / relative).resolve()
            if not source_path.is_relative_to(base_folder.resolve()) or not source_path.is_file():
                raise RuntimeError("Không tìm thấy ảnh tham chiếu nhân vật " + character_id)
            # ComfyUI img2img uses RGB pixels; composite transparent cut-outs over neutral grey.
            reference_path = temp_folder / ("reference_" + re.sub(r"[^A-Za-z0-9_-]", "_", character_id) + ".jpg")
            comfyui_make_reference_opaque(source_path, reference_path)
            denoise = 0.56

        image_bytes = comfyui_generate_image(
            prompt, config, seed=260000 + index,
            reference_path=reference_path, denoise=denoise
        )
        data_url = "data:image/png;base64," + base64.b64encode(image_bytes).decode("ascii")
        store_image_asset({
            "project_id": project_id,
            "asset_type": asset_type,
            "asset_id": asset_id,
            "data_url": data_url
        })

        if asset_type in {"character", "pose"}:
            remove_asset_background(project_id, asset_type, asset_id)

    try:
        import shutil as _shutil
        _shutil.rmtree(temp_folder, ignore_errors=True)
    except Exception:
        pass

    result_project = load_project(project_id)
    return {
        "project": result_project,
        "assets_created": len(tasks),
        "characters": len(result_project.get("assets", {}).get("characters", {})),
        "locations": len(result_project.get("assets", {}).get("locations", {})),
        "shot_backgrounds": len(result_project.get("assets", {}).get("shots", {})),
        "character_poses": len(result_project.get("assets", {}).get("poses", {})),
    }


def generate_project_images(job_id: str, project_id: str, include_shots: bool = True, include_poses: bool = True):
    def update(**kwargs):
        with JOBS_LOCK:
            JOBS[job_id].update(kwargs)
    try:
        result = create_project_images(
            project_id, include_shots=include_shots, include_poses=include_poses,
            progress_callback=update
        )
        update(status="done", progress=60, message="Đã tạo xong ảnh nhân vật, pose và bối cảnh.", **result)
    except Exception as exc:
        update(status="error", progress=100, message=str(exc))

def store_image_asset(payload: dict) -> dict:
    project_id = str(payload.get("project_id", ""))
    project = load_project(project_id)
    asset_type = str(payload.get("asset_type", ""))
    asset_id = str(payload.get("asset_id", "")).strip()
    data_url = str(payload.get("data_url", ""))
    if asset_type not in {"character", "location", "shot", "pose"}:
        raise ValueError("Loại ảnh không hợp lệ.")
    if not asset_id or len(asset_id) > 100:
        raise ValueError("Thiếu mã nhân vật hoặc tên bối cảnh.")
    if asset_type == "character":
        if not any(c.get("id") == asset_id for c in project.get("characters", [])):
            raise ValueError("Không tìm thấy nhân vật trong series.")
    elif asset_type == "location":
        if not any(str(loc.get("name", "")) == asset_id for loc in project.get("locations", [])):
            raise ValueError("Không tìm thấy bối cảnh trong series.")
    elif asset_type == "shot":
        shot_match = re.fullmatch(r"ep(\d{2})_scene(\d{2})", asset_id)
        if not shot_match:
            raise ValueError("Mã cảnh phải có dạng ep01_scene01.")
        ep_index, shot_index = int(shot_match.group(1)) - 1, int(shot_match.group(2)) - 1
        episodes = project.get("episodes", [])
        if ep_index < 0 or ep_index >= len(episodes) or shot_index < 0 or shot_index >= len(episodes[ep_index].get("scenes", [])):
            raise ValueError("Không tìm thấy cảnh trong storyboard.")
    else:
        pose_match = re.fullmatch(r"ep(\d{2})_scene(\d{2})_(.+)", asset_id)
        if not pose_match:
            raise ValueError("Mã pose phải có dạng ep01_scene01_char_01.")
        ep_index, shot_index, character_id = int(pose_match.group(1)) - 1, int(pose_match.group(2)) - 1, pose_match.group(3)
        episodes = project.get("episodes", [])
        if (ep_index < 0 or ep_index >= len(episodes) or shot_index < 0
                or shot_index >= len(episodes[ep_index].get("scenes", []))
                or not any(c.get("id") == character_id for c in project.get("characters", []))):
            raise ValueError("Không tìm thấy cảnh hoặc nhân vật cho pose này.")
    match = re.fullmatch(r"data:image/(png|jpeg|jpg|webp);base64,([A-Za-z0-9+/=]+)", data_url)
    if not match:
        raise ValueError("Ảnh phải là PNG, JPG hoặc WEBP.")
    extension = "jpg" if match.group(1) in {"jpeg", "jpg"} else match.group(1)
    try:
        binary = base64.b64decode(match.group(2), validate=True)
    except Exception:
        raise ValueError("Dữ liệu ảnh bị lỗi.")
    if len(binary) > 18 * 1024 * 1024:
        raise ValueError("Mỗi ảnh tối đa 18 MB.")
    from PIL import Image
    try:
        import io
        image = Image.open(io.BytesIO(binary))
        image.verify()
    except Exception:
        raise ValueError("Không đọc được ảnh. Hãy thử xuất lại thành PNG hoặc JPG.")
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "-", asset_id).strip("-_")[:55] or "asset"
    folder = "characters" if asset_type == "character" else "locations" if asset_type == "location" else "shots" if asset_type == "shot" else "poses"
    relative = Path("assets") / folder / (safe_name + "." + extension)
    target = (PROJECTS / project_id / relative).resolve()
    if not target.is_relative_to((PROJECTS / project_id).resolve()):
        raise ValueError("Đường dẫn ảnh không hợp lệ.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(binary)
    map_name = "characters" if asset_type == "character" else "locations" if asset_type == "location" else "shots" if asset_type == "shot" else "poses"
    asset_map = project.setdefault("assets", {}).setdefault(map_name, {})
    asset_map[asset_id] = relative.as_posix()
    save_project(project)
    return {"project": project, "asset_path": relative.as_posix()}


def remove_asset_background(project_id: str, asset_type: str, asset_id: str) -> dict:
    project = load_project(project_id)
    map_name = "characters" if asset_type == "character" else "poses" if asset_type == "pose" else ""
    if not map_name:
        raise ValueError("Loại ảnh không hỗ trợ tách nền.")
    current = project.get("assets", {}).get(map_name, {}).get(asset_id)
    if not current:
        raise ValueError("Ảnh chưa được lưu trong thư viện.")
    try:
        from rembg import remove
    except Exception:
        raise RuntimeError("Chưa cài rembg. Chạy pip install rembg[cpu] rồi khởi động lại studio.")
    source_path = (PROJECTS / project_id / current).resolve()
    if not source_path.is_relative_to((PROJECTS / project_id).resolve()) or not source_path.is_file():
        raise ValueError("Không tìm thấy file ảnh.")
    import io
    from PIL import Image
    result = remove(source_path.read_bytes())
    image = Image.open(io.BytesIO(result)).convert("RGBA")
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "-", asset_id).strip("-_")[:55] or "asset"
    folder = "characters" if asset_type == "character" else "poses"
    relative = Path("assets") / folder / (safe_name + ".png")
    target = (PROJECTS / project_id / relative).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, "PNG")
    project.setdefault("assets", {}).setdefault(map_name, {})[asset_id] = relative.as_posix()
    save_project(project)
    return {"project": project, "asset_path": relative.as_posix()}


def remove_character_background(project_id: str, character_id: str) -> dict:
    return remove_asset_background(project_id, "character", character_id)


def remove_pose_background(project_id: str, pose_id: str) -> dict:
    return remove_asset_background(project_id, "pose", pose_id)

def get_image_prompts(project_id: str) -> dict:
    project = load_project(project_id)
    from image_animation import character_art_prompt, background_art_prompt, shot_art_prompt
    vb = project.get("visual_bible", {})
    return {
        "characters": [
            {"id": c.get("id"), "name": c.get("name"),
             "prompt": character_art_prompt(c, vb),
             "uploaded": c.get("id") in project.get("assets", {}).get("characters", {})}
            for c in project.get("characters", [])
        ],
        "locations": [
            {"name": loc.get("name"), "prompt": background_art_prompt(loc, vb),
             "uploaded": loc.get("name") in project.get("assets", {}).get("locations", {})}
            for loc in project.get("locations", [])
        ],
        "shots": [
            {"episode": ep.get("number"), "episode_title": ep.get("title"),
             "shots": [
                 {"number": i + 1, "id": "ep" + str(ei + 1).zfill(2) + "_scene" + str(i + 1).zfill(2),
                  "location": shot.get("location"), "prompt": shot_art_prompt(shot, project),
                  "uploaded": ("ep" + str(ei + 1).zfill(2) + "_scene" + str(i + 1).zfill(2)) in project.get("assets", {}).get("shots", {})}
                 for i, shot in enumerate(ep.get("scenes", []))
             ]}
            for ei, ep in enumerate(project.get("episodes", []))
        ]
    }


def full_production_worker(job_id: str, payload: dict):
    def update(**kwargs):
        with JOBS_LOCK:
            JOBS[job_id].update(kwargs)
    try:
        update(status="running", progress=2, message="Đang phát triển ý tưởng thành cả mùa phim...")
        project = generate_series(payload)
        project_id = project["id"]
        update(project_id=project_id, project_title=project.get("title"), progress=12,
               message="Đã có kịch bản. Đang chuẩn bị tạo toàn bộ hình ảnh...")

        include_shots = bool(payload.get("include_shots", True))
        include_poses = bool(payload.get("include_poses", True))
        def image_progress(**kwargs):
            raw = int(kwargs.get("progress", 0))
            update(progress=min(58, 12 + int(raw * 0.8)), message=kwargs.get("message", "Đang tạo ảnh AI..."))
        asset_result = create_project_images(
            project_id, include_shots=include_shots, include_poses=include_poses,
            progress_callback=image_progress
        )
        update(progress=60, message="Đã tạo " + str(asset_result["assets_created"]) + " tài sản hình ảnh. Đang dựng các tập...")

        config = load_config()
        from audio_engine import generate_voice, build_srt
        episodes = project.get("episodes", [])
        profile = str(payload.get("profile", config.get("render_profile", "preview")))
        if profile not in {"preview", "final"}:
            profile = "preview"
        videos = []
        warnings = []

        for index, episode in enumerate(episodes):
            episode_number = index + 1
            outdir = safe_episode_dir(project_id, episode_number)
            narration = episode_narration(episode)
            update(
                progress=60 + int(index / max(1, len(episodes)) * 38),
                message="Tập " + str(episode_number) + "/" + str(len(episodes)) + ": tạo giọng Việt và phụ đề..."
            )
            try:
                generate_voice(narration, outdir / "voice.mp3", config.get("voice", "vi-VN-NamMinhNeural"))
            except Exception as voice_error:
                (outdir / "voice.srt").write_text(build_srt(narration), encoding="utf-8")
                warnings.append("Tập " + str(episode_number) + " chưa tạo được giọng đọc: " + str(voice_error)[:180])

            child_id = uuid.uuid4().hex[:12]
            with JOBS_LOCK:
                JOBS[child_id] = {"status": "queued", "progress": 0, "message": "Đang xếp hàng render tập " + str(episode_number)}
            thread = threading.Thread(
                target=render_worker,
                args=(child_id, project_id, index, profile),
                daemon=True
            )
            thread.start()
            while thread.is_alive():
                with JOBS_LOCK:
                    child = dict(JOBS.get(child_id, {}))
                child_progress = int(child.get("progress", 0))
                overall = 60 + int(((index + child_progress / 100.0) / max(1, len(episodes))) * 38)
                update(
                    progress=min(98, overall),
                    message="Đang dựng tập " + str(episode_number) + "/" + str(len(episodes)) + ": " + str(child.get("message", "Đang render..."))
                )
                time.sleep(1.0)
            thread.join()
            with JOBS_LOCK:
                child = dict(JOBS.get(child_id, {}))
            if child.get("status") != "done":
                raise RuntimeError("Không thể dựng tập " + str(episode_number) + ": " + str(child.get("message", "Lỗi không xác định")))
            videos.append({
                "episode": episode_number,
                "title": episode.get("title", "Tập " + str(episode_number)),
                "url": child.get("video_url")
            })

        project = load_project(project_id)
        project["production_status"] = "complete"
        project["production_warnings"] = warnings
        project["videos"] = videos
        save_project(project)
        update(
            status="done", progress=100,
            message="Đã sản xuất xong " + str(len(videos)) + " tập phim.",
            project_id=project_id, project_title=project.get("title"),
            videos=videos, warnings=warnings,
            assets_created=asset_result["assets_created"]
        )
    except Exception as exc:
        update(status="error", progress=100, message=str(exc))


class Handler(BaseHTTPRequestHandler):
    server_version = "ViettoonStudio/0.1"

    def log_message(self, fmt, *args):
        print("[studio] " + (fmt % args))

    def send_bytes(self, body: bytes, content_type: str, status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data: dict, status: int = 200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_bytes(body, "application/json; charset=utf-8", status)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 26_000_000:
            raise ValueError("Dữ liệu gửi lên quá lớn.")
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/api/status":
            return self.send_json(status_payload())
        if path == "/api/settings":
            cfg = load_config()
            return self.send_json({"settings": {
                "ai_provider": cfg["ai_provider"], "ollama_url": cfg["ollama_url"],
                "ollama_model": cfg["ollama_model"], "gemini_model": cfg["gemini_model"],
                "has_gemini_key": bool(cfg["gemini_api_key"]), "voice": cfg["voice"],
                "ffmpeg_path": cfg["ffmpeg_path"],
                "render_profile": cfg["render_profile"],
                "comfyui_url": cfg["comfyui_url"],
                "comfyui_checkpoint": cfg["comfyui_checkpoint"]
            }})
        if path == "/api/projects":
            ensure_dirs()
            entries = []
            for file in PROJECTS.glob("*/project.json"):
                try:
                    p = json.loads(file.read_text(encoding="utf-8"))
                    entries.append({
                        "id": p.get("id"), "title": p.get("title"),
                        "tagline": p.get("tagline"), "updated_at": p.get("updated_at"),
                        "episode_count": len(p.get("episodes", [])),
                        "video_count": len(p.get("videos", []))
                    })
                except Exception:
                    continue
            entries.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
            return self.send_json({"projects": entries})
        if path == "/api/project":
            project_id = urllib.parse.parse_qs(parsed.query).get("id", [""])[0]
            try:
                return self.send_json({"project": load_project(project_id)})
            except Exception as exc:
                return self.send_json({"error": str(exc)}, 404)
        if path == "/api/prompts":
            project_id = urllib.parse.parse_qs(parsed.query).get("id", [""])[0]
            try:
                return self.send_json({"prompts": get_image_prompts(project_id)})
            except Exception as exc:
                return self.send_json({"error": str(exc)}, 400)
        if path.startswith("/api/job/"):
            job_id = path.rsplit("/", 1)[-1]
            with JOBS_LOCK:
                job = JOBS.get(job_id)
            if not job:
                return self.send_json({"error": "Không tìm thấy tác vụ."}, 404)
            return self.send_json({"job": job})
        if path.startswith("/media/"):
            return self.serve_media(path[len("/media/"):])
        if path in {"/", "/index.html"}:
            file = WEB / "index.html"
            if file.exists():
                return self.send_bytes(file.read_bytes(), "text/html; charset=utf-8")
            return self.send_json({"error": "Thiếu web/index.html"}, 404)
        return self.send_json({"error": "Không tìm thấy đường dẫn."}, 404)

    def serve_media(self, requested: str):
        path = (PROJECTS / requested).resolve()
        if not path.is_relative_to(PROJECTS.resolve()) or not path.is_file():
            return self.send_json({"error": "Không tìm thấy tệp."}, 404)
        mime_map = {".mp4": "video/mp4", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".srt": "text/plain; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
        mime = mime_map.get(path.suffix.lower(), "application/octet-stream")
        return self.send_bytes(path.read_bytes(), mime)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        try:
            payload = self.read_json()
            if path == "/api/settings":
                config = save_config(payload)
                return self.send_json({"ok": True, "settings": {
                    "ai_provider": config["ai_provider"], "ollama_url": config["ollama_url"],
                    "ollama_model": config["ollama_model"], "gemini_model": config["gemini_model"],
                    "has_gemini_key": bool(config["gemini_api_key"]), "voice": config["voice"],
                    "blender_path": config["blender_path"], "ffmpeg_path": config["ffmpeg_path"],
                    "render_profile": config["render_profile"]
                }})
            if path == "/api/generate":
                project = generate_series(payload)
                return self.send_json({"ok": True, "project": project})
            if path == "/api/production/start":
                config = load_config()
                if not comfyui_status(config)["available"]:
                    raise ValueError("Chưa kết nối ComfyUI. Cần cấu hình một ComfyUI API server có GPU trong mục Cấu hình trước khi sản xuất tự động.")
                if not executable("ffmpeg_path", "ffmpeg"):
                    raise ValueError("Chưa tìm thấy FFmpeg. Cài FFmpeg rồi cấu hình đường dẫn trước khi sản xuất.")
                job_id = uuid.uuid4().hex[:12]
                with JOBS_LOCK:
                    JOBS[job_id] = {"status": "queued", "progress": 0, "message": "Đang xếp hàng sản xuất cả series."}
                threading.Thread(target=full_production_worker, args=(job_id, payload), daemon=True).start()
                return self.send_json({"ok": True, "job_id": job_id})
            if path == "/api/comfyui/generate-assets":
                project_id = str(payload.get("project_id", ""))
                load_project(project_id)
                job_id = uuid.uuid4().hex[:12]
                with JOBS_LOCK:
                    JOBS[job_id] = {"status": "queued", "progress": 0, "message": "Đang xếp hàng tạo ảnh bằng ComfyUI."}
                include_shots = bool(payload.get("include_shots", False))
                threading.Thread(target=generate_project_images, args=(job_id, project_id, include_shots), daemon=True).start()
                return self.send_json({"ok": True, "job_id": job_id})
            if path == "/api/assets/upload":
                result = store_image_asset(payload)
                return self.send_json({"ok": True, **result})
            if path == "/api/assets/remove-background":
                result = remove_character_background(str(payload.get("project_id", "")), str(payload.get("character_id", "")))
                return self.send_json({"ok": True, **result})
            if path == "/api/save":
                project = payload.get("project")
                if not isinstance(project, dict) or not project.get("id"):
                    raise ValueError("Project không hợp lệ.")
                saved = save_project(project)
                return self.send_json({"ok": True, "path": str(saved)})
            if path == "/api/tts":
                from audio_engine import generate_voice
                project_id = str(payload.get("project_id", ""))
                index = int(payload.get("episode_index", 0))
                project = load_project(project_id)
                episode = project["episodes"][index]
                text = episode_narration(episode)
                if not text:
                    raise ValueError("Tập này chưa có lời dẫn.")
                outdir = safe_episode_dir(project_id, index + 1)
                config = load_config()
                voice = str(payload.get("voice") or config.get("voice"))
                audio, subtitle = generate_voice(text, outdir / "voice.mp3", voice)
                return self.send_json({
                    "ok": True, "audio_url": "/media/" + project_id + "/" + audio.relative_to(PROJECTS / project_id).as_posix(),
                    "subtitle_url": "/media/" + project_id + "/" + subtitle.relative_to(PROJECTS / project_id).as_posix()
                })
            if path == "/api/render":
                project_id = str(payload.get("project_id", ""))
                episode_index = int(payload.get("episode_index", 0))
                profile = str(payload.get("profile", load_config().get("render_profile", "preview")))
                if profile not in {"preview", "final"}:
                    profile = "preview"
                job_id = uuid.uuid4().hex[:12]
                with JOBS_LOCK:
                    JOBS[job_id] = {"status": "queued", "progress": 0, "message": "Đang xếp hàng render."}
                thread = threading.Thread(target=render_worker, args=(job_id, project_id, episode_index, profile), daemon=True)
                thread.start()
                return self.send_json({"ok": True, "job_id": job_id})
            return self.send_json({"error": "API không tồn tại."}, 404)
        except Exception as exc:
            return self.send_json({"error": str(exc)}, 400)


def main():
    ensure_dirs()
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Viettoon Studio running at http://" + HOST + ":" + str(PORT))
    print("Local only. Do not expose this server to the public internet.")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
