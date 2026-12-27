# Cài đặt Viettoon Studio trên Windows 10/11

Hướng dẫn này dành cho máy Windows có RAM 16GB và đồ họa tích hợp Intel. Bản đầu dùng model ngôn ngữ chạy local qua Ollama, TTS tiếng Việt online, Blender dựng hoạt hình low-poly và FFmpeg ghép video.

## 1. Cài các chương trình nền

Cài theo thứ tự:

1. **Python 3.11 hoặc mới hơn**: https://www.python.org/downloads/windows/
   - Trong trình cài đặt, bật tùy chọn Add Python to PATH.
   - Mở PowerShell mới và chạy: python --version
2. **Ollama for Windows**: https://ollama.com/download/windows
   - Mở PowerShell và chạy: ollama pull qwen3.5:4b
   - Kiểm tra bằng: ollama list
   - Nếu model của mày có tên khác, nhớ tên đó để nhập trong Settings.
3. **Blender**: https://www.blender.org/download/
   - Cài bản Windows 64-bit.
   - Nếu trình cài đặt không thêm Blender vào PATH, sau này nhập đường dẫn đầy đủ tới blender.exe trong Settings.
4. **FFmpeg**: https://ffmpeg.org/download.html
   - Cài một bản build Windows có hỗ trợ H.264 và libass.
   - Thêm thư mục bin chứa ffmpeg.exe vào PATH.
   - Mở PowerShell mới và chạy: ffmpeg -version

## 2. Tải dự án

Mở PowerShell, chuyển tới thư mục muốn lưu dự án rồi chạy:

    git clone https://github.com/beame1245/phimAI18-wow.git
    cd phimAI18-wow

Nếu chưa cài Git, mở trang GitHub của dự án, chọn Code → Download ZIP, giải nén rồi mở PowerShell tại thư mục vừa giải nén.

## 3. Khởi động

Nhấp đúp start_windows.bat.

Lần đầu, chương trình tạo môi trường Python riêng và cài thư viện Edge TTS. Cần có internet cho bước này. Khi server chạy, trình duyệt mở địa chỉ:

    http://127.0.0.1:8765

Không đổi địa chỉ sang 0.0.0.0 và không mở cổng router. Đây là ứng dụng local, chỉ nên dùng trên máy của mày.

## 4. Cấu hình AI

Trong ứng dụng, mở **Cấu hình**:

- Bộ viết truyện: Ollama (local, miễn phí).
- Địa chỉ Ollama: http://127.0.0.1:11434
- Model: tên model đã cài bằng Ollama, mặc định là qwen3.5:4b.
- Giọng: Nam Minh hoặc Hoài Mỹ.
- Blender và FFmpeg: để trống nếu hai lệnh đã có trong PATH; nếu không, nhập đường dẫn exe đầy đủ.
- Chọn Preview làm cấu hình render mặc định.

Nhấn Lưu cấu hình.

Ứng dụng lưu thiết lập trong config.json ở máy cá nhân. File này đã được thêm vào .gitignore, nên API key không bị đẩy lên GitHub.

## 5. Tạo series đầu tiên

1. Mở **Tạo series**.
2. Nhập một ý tưởng ngắn, ví dụ: “Một củ hành thối bị đuổi khỏi khu chợ và phát hiện có một cánh cửa bí mật dưới lòng đất”.
3. Chọn 3–5 tập để thử đầu tiên.
4. Chọn 60 giây và phong cách hoạt hình 3D low-poly.
5. Nhấn **Dựng thế giới phim**.

Nếu Ollama online và model đã tải, Story Engine gửi yêu cầu tới model local. Nếu không kết nối được, app tạo bản phác thảo dự phòng và ghi rõ điều đó; bản dự phòng không có chất lượng sáng tạo tương đương LLM.

## 6. Tạo giọng, phụ đề và video

1. Mở **Đạo diễn tập phim**.
2. Chọn tập.
3. Chỉnh lời dẫn nếu cần rồi bấm **Lưu chỉnh sửa**.
4. Bấm **Tạo giọng Việt + SRT**.
5. Nghe lại MP3 và mở file phụ đề để kiểm tra.
6. Bấm **Render Preview** trước. Khi ổn mới chọn **Render Final**.

File sẽ nằm trong:

    data/projects/<project-id>/episodes/ep-01/

Trong đó có thể có voice.mp3, voice.srt, các cảnh render trong shots/, video tạm và episode_final.mp4.

## 7. Hiểu đúng về cấu hình Intel Graphics

- Viết truyện qua Ollama có thể chạy trên CPU. Model 4B dạng lượng tử hóa có thể chậm; đóng bớt ứng dụng nặng khi sinh nội dung.
- Edge TTS cần internet vì nó gọi dịch vụ giọng đọc online.
- Blender dựng hình low-poly bằng CPU trong bản hiện tại. Vì vậy render có thể rất chậm, đặc biệt ở Final.
- Đây không phải mô hình text-to-video khổng lồ như các dịch vụ video AI điện toán đám mây. Nó chuyển storyboard thành cảnh 3D thủ tục, nhân vật hình khối và chuyển động camera.
- Bắt đầu bằng Preview và 3 tập. Đừng render cả mùa ở Final ngay lần đầu.

## 8. Lỗi thường gặp

### Ollama offline
Mở ứng dụng Ollama. Trong PowerShell chạy ollama list. Nếu model không có, tải model bằng lệnh ollama pull tương ứng. Kiểm tra địa chỉ Ollama trong Settings.

### Model not found
Tên trong Settings phải khớp một model mà lệnh ollama list hiển thị.

### Edge TTS không tạo MP3
Kiểm tra internet, thử lại sau. Đây là dịch vụ online, không được cam kết hoạt động liên tục và không phải mô hình offline.

### Blender không tìm thấy
Điền đường dẫn đầy đủ tới blender.exe trong Settings. Sửa ký hiệu phiên bản thành phiên bản thực tế đang cài.

### FFmpeg không tìm thấy
Điền đường dẫn đầy đủ tới ffmpeg.exe trong Settings hoặc thêm thư mục bin của FFmpeg vào PATH, sau đó khởi động lại studio.

### Render rất chậm
Dùng Preview, giảm số tập/cảnh, đóng ứng dụng khác và thử lại. Một tập 60 giây có thể mất nhiều phút hoặc lâu hơn trên CPU laptop.

### Trình duyệt báo không kết nối được
Đảm bảo cửa sổ server còn chạy. Địa chỉ phải là http://127.0.0.1:8765. Nếu cổng 8765 đang bị dùng, đổi biến môi trường VIETTOON_PORT trước khi chạy server.

## 9. Dữ liệu và riêng tư

- Series và video được lưu cục bộ trong thư mục data.
- Không có đăng tự động lên TikTok/YouTube.
- Không nhập API key vào mã nguồn hoặc issue công khai.
- Không gửi ảnh, giọng hoặc dữ liệu riêng tư của người khác khi chưa được phép.
