# Viettoon Studio — AI Image-Based Animated Series

A Vietnamese-first, local-first studio that turns a short idea into an episodic vertical animated series.

> **Current prototype: one-click series production with an image-based 2.5D pipeline.** After one-time setup of Ollama, ComfyUI (with a GPU-backed server) and FFmpeg, the main action takes one idea and automatically writes the season, creates character/location/scene images, creates reference-guided character poses, removes backgrounds, synthesizes Vietnamese narration, builds subtitles, and renders every episode to vertical MP4.

## The pipeline

1. **Story Engine** — turns one seed idea into a season arc, supporting cast, conflicts, mysteries and cliffhangers.
2. **Character Studio** — creates stable character descriptions and image-generation prompts.
3. **World Builder** — creates locations, art direction, palettes and background prompts.
4. **Continuity Manager** — stores character/location/shot assets in the project library.
5. **Episode Director** — plans episodes around 45–90 seconds with a hook, escalation, payoff and cliffhanger.
6. **Storyboard Director** — writes shot-by-shot actions, camera language, narration and dialogue.
7. **Automatic Image Studio** — sends prompts to the configured ComfyUI API to generate character masters, location environments and scene backgrounds.
8. **Character Pose Engine** — generates a different reference-guided image pose for each character in each storyboard scene, then removes its background.
9. **2.5D Image Animation Engine** — layers the scene-specific character sprites over image backgrounds; animates camera zoom/pan, drift, bob and rotation; creates hundreds of frames from interpolated motion.
10. **Vietnamese Voice Studio** — Edge TTS voices vi-VN-NamMinhNeural and vi-VN-HoaiMyNeural.
11. **Subtitle Engine** — uses Edge TTS timed subtitle output, with an estimated SRT fallback.
12. **Sound Studio** — generates simple procedural ambience and transition sounds; supports voice mixing.
13. **Video Editor & TikTok Export** — FFmpeg produces portrait 9:16 H.264 MP4 with subtitles and mixed audio.
14. **Series Library** — stores series bibles, episodes, prompts, uploaded images, audio, subtitles and videos locally.

## How the image workflow works

- Generate one **full-body character image** with a transparent background (PNG). Keep the same reference image and visual description when creating later poses.
- Generate a **location background plate** in vertical 9:16, without people or characters.
- Optionally generate a **separate background plate for each shot** using its shot prompt for closer visual storytelling.
- Upload images in **World & Characters** and **Episode Director**.
- Render. The app composes the character PNGs over backgrounds and creates video frames using smooth interpolation and camera movement.

A 60-second episode at 10 fps preview is 600 frames; final mode is 15 fps (900 frames). The application does not ask an image model to generate millions of separate frames. It animates a smaller set of images efficiently.

## One-click production and its limits

- The main production button is the primary workflow: it creates the story, visual assets, character poses, voices, subtitles and every episode render in one queued job.
- This one-click flow requires a working ComfyUI API endpoint with a compatible checkpoint installed. Configure the endpoint and checkpoint once in Settings.
- If ComfyUI is not reachable, the app stops the production job and explains the missing dependency; it does not pretend the series is finished. Manual image upload remains a fallback.
- With Intel integrated graphics, run ComfyUI on another GPU computer or a suitable hosted machine and point the studio to that server. Hosted compute may cost money; no unlimited free GPU is promised.
- Character consistency is improved by img2img pose generation from a saved character reference and a lower denoise strength, but generative models can still vary details between poses.
- Current pose sprites animate as scene-specific cut-outs with pan/zoom/drift/bob. Independent limb rigging, mouth phonemes and automatic lip-sync remain future work.
- This is a stylized image-based/2.5D animation workflow, not a photorealistic diffusion text-to-video generator.

## Free components and optional services

- The app code, Python, Pillow, FFmpeg and Ollama are free/open-source.
- Ollama runs the story model locally. Install a small model supported by your computer; the default configured model is qwen3.5:4b.
- Edge TTS requires an internet connection. It has no API key field in this app, but it is an online service, not an offline model.
- rembg[cpu] is installed with the app dependencies to remove backgrounds from generated character and pose images.
- ComfyUI and a compatible image checkpoint are required for the one-click automatic image-production stage. ComfyUI software is open-source, but a GPU-backed machine or hosted compute is needed for practical generation.
- Any hosted image/video generation service may have limits or charges. No paid service is required for the local compositing, story, subtitle and export pipeline.

## Windows quick start

See docs/SETUP-WINDOWS.md for the detailed installation and image workflow. Development stages are in docs/ROADMAP.md.

1. Install Python 3.11+, Ollama and FFmpeg.
2. Install Ollama model: ollama pull qwen3.5:4b (or choose another installed model in Settings).
3. Set up ComfyUI on a GPU-backed computer/server, install a compatible checkpoint, and keep its API reachable.
4. Download this repository and double-click start_windows.bat.
5. In Settings, enter the ComfyUI API URL and exact checkpoint filename.
6. Enter one idea and click **Sản xuất trọn bộ series**. The app generates images, poses, Vietnamese voice, subtitles and every episode automatically.

The app writes generated data under data/projects/. config.json and generated media are ignored by Git. The local server binds to 127.0.0.1; do not expose it to the public internet.

## Upstream open-source tools explored

- ComfyUI — https://github.com/comfyanonymous/ComfyUI — node-based image-generation workflows and optional image-generation API.
- ComfyUI LayerDiffuse — https://github.com/huchenlei/ComfyUI-layerdiffuse — can generate foregrounds with alpha/transparent backgrounds in supported workflows.
- ComfyUI IPAdapter Plus — https://github.com/cubiq/ComfyUI_IPAdapter_plus — reference-image conditioning for subject/style consistency; upstream README notes maintenance-only status.
- rembg — https://github.com/danielgatis/rembg — optional background removal from a character image.
- OpenToonz — https://github.com/opentoonz/opentoonz — optional 2D animation application for manual frame/scene finishing.

These external projects are separate and retain their own licenses, model licenses and installation requirements.

## Troubleshooting

- Ollama offline: start Ollama and check ollama list.
- Image engine missing: run python -m pip install -r requirements.txt from the project environment.
- Render says no character image: upload a transparent PNG for each character used in the episode.
- Character has a solid rectangle behind it: use transparent PNG or install optional rembg with pip install rembg[cpu], then use Tách nền.
- Render says no background: upload a location image or a specific shot background.
- FFmpeg missing: add the folder containing ffmpeg.exe to PATH, or set its path in Settings.
- Rendering is slow: start with Preview. Final mode generates 900 frames per minute at 15 fps on a CPU-friendly Pillow pipeline; export time depends on image sizes and CPU.
- Vietnamese voice unavailable: check the internet connection and try again later.

## License

MIT for this project's own code. Third-party software, models and voice services retain their own licenses and terms.
