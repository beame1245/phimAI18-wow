# Viettoon Studio — AI Animated Series Studio

A local-first Vietnamese-first studio for turning a single idea into an episodic vertical animated series.

> Current release: **0.1.0 prototype**. It builds a story bible and episode plans with Ollama (local) or Gemini (optional), synthesizes Vietnamese narration, creates timed subtitles, and can render stylized low-poly 3D scenes through Blender before assembling a 9:16 MP4 with FFmpeg.

## What it does

1. **Story Engine** — expands a short idea into a premise, season arc, supporting cast, conflicts and episode hooks.
2. **Character Studio** — creates named characters with appearance, personality, motivation, voice role and continuity notes.
3. **World Builder** — defines locations, visual rules, recurring props, lighting and the series' visual bible.
4. **Continuity Manager** — stores character and world facts in the project so later episodes can reuse them.
5. **Episode Director** — outlines 45–70 second episodes with a hook, rising action, payoff and an ending cliffhanger.
6. **Storyboard Director** — turns each episode into shots with duration, camera angle, action, dialogue, narration and props.
7. **3D Scene Generator** — uses Blender's Python API to make stylized low-poly sets and simple animated characters/props.
8. **Vietnamese Voice Studio** — uses Edge TTS voices vi-VN-NamMinhNeural and vi-VN-HoaiMyNeural.
9. **Subtitle Engine** — asks Edge TTS for timed subtitles; creates a basic SRT fallback if TTS is unavailable.
10. **Sound Studio** — can layer generated narration with a simple procedural ambience/effect bed; user-supplied music can be added in a future pass.
11. **Video Editor** — joins shot renders, voice audio and subtitles into portrait 9:16 MP4 with FFmpeg.
12. **Series Library** — stores a project, all episodes, scripts, voice files, subtitles and renders under data.
13. **TikTok Export** — exports 720x1280 H.264 MP4 suitable for vertical short-video platforms.

## What is free — and what is not

- The application code, Blender, FFmpeg and Ollama are free/open-source.
- Local story generation is free when using a local Ollama model. The default model is qwen3.5:4b; change it in Settings if that model is not installed.
- Edge TTS has no API key field, but it is an online service and availability/terms can change. It is not an offline voice model.
- Gemini is optional. A Google AI Studio API key may have free-tier quotas depending on current account/project eligibility. The app never requires it.
- Blender rendering is local and can be CPU-heavy. Intel integrated graphics are not a dedicated AI video-generation GPU. This project renders a **stylized low-poly 3D animation**, not photorealistic AI video.
- AI video/image services and cloud GPU rendering are intentionally not required for the first local workflow.

## Windows quick start

For the full step-by-step guide, see [docs/SETUP-WINDOWS.md](docs/SETUP-WINDOWS.md). The known limits and next development stages are in [docs/ROADMAP.md](docs/ROADMAP.md).

1. Install **Python 3.11+**.
2. Install **Blender** and **FFmpeg** and ensure both commands are available in PATH. If Blender is not in PATH, set its full path in Settings.
3. Install **Ollama** and pull a small model, for example: ollama pull qwen3.5:4b
4. Download this repository or run: git clone https://github.com/beame1245/phimAI18-wow.git
5. Double-click start_windows.bat.
6. Open http://127.0.0.1:8765 if the browser does not open automatically.

The app creates config.json on first launch. It is ignored by Git because it may contain an API key. Keep the server bound to localhost; do not expose it to the public internet.

## First project

- Enter a seed idea such as “một củ hành thối biết nói bị đuổi khỏi khu chợ và phát hiện bí mật dưới lòng đất”.
- Select the number of episodes, target length and art direction.
- Choose **Generate Series**. The Story Engine creates the story bible, cast, locations, episode summaries and shot lists.
- Open an episode, review/edit its narration and shots, then save.
- Choose **Generate Vietnamese Voice** to create MP3 narration and SRT subtitles.
- Choose **Render 3D Episode** after Blender and FFmpeg are detected.
- Find the result in data/projects/<project-id>/episodes/ep-XX/.

## Rendering profiles

- **Preview**: low resolution and low frame rate; use first to check timing and composition.
- **Final**: 720x1280 portrait render at a moderate frame rate. CPU rendering may take a long time on an integrated-graphics laptop.

Start with Preview. A one-minute episode may take much longer than one minute to render.

## AI settings

- **Ollama**: default local option. Start Ollama before generating a series. Default endpoint: http://127.0.0.1:11434; default model: qwen3.5:4b.
- **Gemini**: optional text-generation provider. Add an API key in Settings and verify your current free-tier eligibility and quotas in Google AI Studio. Do not put API keys into source files or GitHub.
- **Template mode**: fallback story scaffolding if no model is available. It is not a substitute for an LLM and is labelled as a draft.

## Troubleshooting

- **Ollama unavailable**: run ollama serve and check ollama list.
- **Model not found**: run ollama pull qwen3.5:4b, or select a model already installed.
- **Vietnamese voice fails**: check the internet connection; Edge TTS is an online dependency.
- **Blender not detected**: set the Blender executable path in Settings (for example, the full path to blender.exe).
- **FFmpeg not detected**: install FFmpeg and add its bin folder to PATH.
- **Render is slow**: use Preview first; lower the shot duration/resolution; CPU rendering can be slow.
- **No dedicated GPU**: story writing, TTS, subtitles and project management still work. 3D rendering uses Blender CPU mode; do not expect fast generative-video inference.

## Project layout

- server.py — local web server and pipeline API.
- web/index.html — studio interface.
- blender/render_episode.py — procedural low-poly scene generator.
- audio_engine.py — Vietnamese TTS and basic procedural sound helpers.
- start_windows.bat — Windows launcher.
- data/ — generated projects and media (not committed).

## Safety and rights

Create original characters and stories. Review AI-generated scripts, voice audio and rendered scenes before exporting. The first release is a local prototype, not a finished generative-video platform. Do not upload private material or another person's voice/photo without permission. Review each episode before publishing. The app does not auto-publish to social accounts.

## License

MIT. Third-party tools and voice services retain their own licenses and terms.
