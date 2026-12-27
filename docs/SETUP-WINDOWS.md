# Cài đặt Viettoon Studio trên Windows 10/11

Bản này dùng **ảnh nhân vật PNG nền trong suốt + ảnh bối cảnh + chuyển động 2.5D**. Không cần cài Blender. RAM 16GB và Intel Graphics có thể chạy phần ghép ảnh; tạo ảnh AI nặng nên dùng một image generator riêng hoặc máy khác có GPU.

## 1. Cài các chương trình nền

1. **Python 3.11+**: https://www.python.org/downloads/windows/
   - Trong cài đặt bật Add Python to PATH.
   - Mở PowerShell mới và kiểm tra: python --version.
2. **Ollama for Windows**: https://ollama.com/download/windows
   - Tải model nhỏ, ví dụ: ollama pull qwen3.5:4b.
   - Kiểm tra bằng: ollama list.
3. **FFmpeg**: https://ffmpeg.org/download.html
   - Cài build Windows có H.264 và libass.
   - Thêm thư mục bin chứa ffmpeg.exe vào PATH.
   - Kiểm tra: ffmpeg -version.

Không cần Blender cho đường dựng video ảnh hiện tại.

Nếu có một máy khác có GPU chạy ComfyUI, có thể kết nối để studio tự tạo ảnh nhân vật và địa điểm. Máy Vivobook Intel Graphics không phải máy chạy diffusion local phù hợp.

## 2. Tải dự án

Mở PowerShell tại thư mục muốn lưu dự án:

    git clone https://github.com/beame1245/phimAI18-wow.git
    cd phimAI18-wow

Nếu không có Git, tải ZIP từ trang GitHub và giải nén.

## 3. Khởi động

Nhấp đúp start_windows.bat.

Ứng dụng tạo virtual environment, cài Pillow và Edge TTS, sau đó mở:

    http://127.0.0.1:8765

Nếu trình duyệt không tự mở, nhập địa chỉ trên bằng tay. Giữ cửa sổ terminal chạy để backend tiếp tục hoạt động.

## 4. Tạo series

1. Mở Tạo series.
2. Nhập ý tưởng. Ví dụ: “Một củ hành thối bị đuổi khỏi khu chợ, rồi phát hiện cánh cửa bí mật dưới lòng đất.”
3. Chọn số tập và khoảng 60 giây/tập.
4. Chọn phong cách 2.5D/hoạt hình.
5. Nhấn Dựng thế giới phim.

Ollama tạo story bible, nhân vật, địa điểm, tập phim và storyboard. Nếu model không kết nối, app có thể tạo template dự phòng nhưng chất lượng sáng tạo sẽ đơn giản hơn.

## 5. Tạo hình nhân vật và bối cảnh

Trong Thế giới & nhân vật:

### Nhân vật
1. Copy prompt nhân vật.
2. Dùng image generator để tạo một nhân vật toàn thân, đứng riêng, nền trong suốt, xuất PNG RGBA.
3. Giữ ảnh tham chiếu này cho những ảnh tiếp theo để tránh thay đổi thiết kế nhân vật.
4. Tải PNG lên đúng thẻ nhân vật.

Nếu chỉ tạo được ảnh có nền, có thể cài công cụ tách nền tùy chọn. Mở terminal trong thư mục dự án và chạy:

    .venv\Scripts\activate
    pip install rembg[cpu]

Khởi động lại studio, tải ảnh nhân vật JPG/PNG lên rồi nhấn Tách nền. Lần đầu rembg có thể cần tải model nền.

### Bối cảnh
1. Copy prompt của từng địa điểm.
2. Tạo ảnh môi trường dọc 9:16.
3. Prompt yêu cầu không có người/nhân vật, để nhân vật PNG được ghép riêng.
4. Tải ảnh lên địa điểm tương ứng.

### Ảnh nền riêng từng cảnh
Trong Đạo diễn tập phim, copy prompt ở phần “Ảnh nền riêng cho từng cảnh”. Tạo background plate không có nhân vật và tải vào đúng cảnh. Nếu không có ảnh riêng, renderer dùng ảnh của địa điểm.

## 6. Tạo giọng, phụ đề và render

1. Chọn tập và sửa lời dẫn.
2. Nhấn Tạo giọng Việt + SRT.
3. Nghe file MP3, xem phụ đề SRT.
4. Tải ảnh nền riêng cho những cảnh quan trọng nếu cần.
5. Nhấn Render Preview.
6. Kiểm tra ảnh, vị trí nhân vật và nhịp cảnh.
7. Khi ổn, chọn Render Final.

Ảnh và kết quả được lưu tại:

    data/projects/<project-id>/

Trong thư mục tập sẽ có file giọng, SRT, video ảnh chuyển động và video MP4 cuối.

## 7. Image generator nên dùng

- ComfyUI: https://github.com/comfyanonymous/ComfyUI — công cụ mã nguồn mở để tạo ảnh bằng workflow node. Máy chỉ có Intel Graphics không phải môi trường phù hợp để chạy diffusion model lớn; có thể dùng máy khác có GPU hoặc máy chủ phù hợp.
- LayerDiffuse cho ComfyUI: https://github.com/huchenlei/ComfyUI-layerdiffuse — workflow hỗ trợ tạo foreground có alpha/transparent.
- IPAdapter Plus: https://github.com/cubiq/ComfyUI_IPAdapter_plus — dùng ảnh tham chiếu để giữ chủ thể/phong cách; upstream hiện ghi trạng thái maintenance-only.
- rembg: https://github.com/danielgatis/rembg — tách nền ảnh nhân vật chạy cục bộ.
- OpenToonz: https://github.com/opentoonz/opentoonz — tùy chọn nếu muốn chỉnh tay cảnh 2D/khung hình.

Studio có nút tự tạo ảnh nhân vật và bối cảnh qua ComfyUI API nếu máy chủ ComfyUI truy cập được. Trong Cấu hình, nhập ComfyUI API URL (ví dụ http://192.168.1.20:8188) và tên checkpoint chính xác đang có trên máy chủ (mặc định sd_xl_base_1.0.safetensors). Sau đó vào Thế giới & nhân vật, chọn có tạo ảnh nền riêng cho từng cảnh hay không, rồi bấm “Tạo ảnh tự động bằng ComfyUI”. Máy chủ phải có checkpoint tương thích trong models/checkpoints.

Để dùng máy khác trong mạng riêng, ComfyUI cần bật chế độ lắng nghe địa chỉ mạng phù hợp. Chỉ cho phép máy tin cậy truy cập, không mở ComfyUI trực tiếp ra Internet. Nếu bỏ chọn ảnh theo từng cảnh, renderer sẽ tái sử dụng ảnh nền địa điểm cho các cảnh tương ứng.

Nếu rembg[cpu] chưa được cài, ảnh nhân vật ComfyUI có thể vẫn còn nền. Cài rembg rồi dùng nút Tách nền ở từng nhân vật. Không phải mọi dịch vụ tạo ảnh hoặc máy chủ GPU trên mạng đều miễn phí hoặc không giới hạn.

## 8. Hiểu về số lượng frame

Một tập 60 giây ở 10 fps Preview tạo khoảng 600 frame. Final ở 15 fps tạo khoảng 900 frame. Đây là các frame được tạo bằng cách nội suy chuyển động giữa một số ảnh gốc; không phải AI phải sinh riêng hàng trăm/hàng nghìn ảnh khác nhau.

## 9. Lỗi thường gặp

- Không thấy Ollama: mở Ollama, kiểm tra ollama list.
- Không có ảnh nhân vật: upload PNG nhân vật; tốt nhất phải có alpha trong suốt.
- Nhân vật có nền vuông: dùng PNG nền trong suốt hoặc cài rembg.
- Không có ảnh nền: tải ảnh vào từng địa điểm hoặc từng cảnh.
- Không thấy FFmpeg: kiểm tra PATH hoặc nhập đường dẫn ffmpeg.exe trong Settings.
- Render lâu: dùng Preview, giảm số cảnh hoặc resize ảnh đầu vào trước khi tải.
- Giọng Việt không hoạt động: Edge TTS cần internet; thử lại sau.

## 10. Lưu ý riêng tư

Ứng dụng chỉ mở trên 127.0.0.1. Không mở cổng router, không chia sẻ config.json và không đưa API key lên GitHub. Dự án không tự đăng lên TikTok.
