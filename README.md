# Tool Nhắn Tin Xin Lỗi Tự Động (Instagram Web - macOS)

Tool tự động gửi lần lượt **11 câu xin lỗi** qua Instagram Web, mỗi câu cách nhau **30 phút** (không lặp lại).
- **Bảo vệ quyền riêng tư:** Bạn tự đăng nhập thủ công trên trình duyệt, tool không lưu mật khẩu, không đọc hay lưu tin nhắn của người nhận, chạy 100% cục bộ trên MacBook.
- **Tự động dừng khi có phản hồi:** Nếu bạn gái nhắn lại (hoặc gửi sticker/ảnh/icon), tool dừng ngay lập tức để tránh lộ việc dùng tool.

---

## Bước 1: Hướng dẫn Setup môi trường trên MacBook

Mở ứng dụng **Terminal** trên MacBook (nhấn `Command + Space`, gõ `Terminal`, nhấn Enter) và làm lần lượt các bước sau:

### 1.1. Kiểm tra / Cài đặt Python 3
Kiểm tra xem MacBook đã có Python 3 chưa:
```bash
python3 --version
```
- Nếu thấy hiện `Python 3.x.x` (từ `3.9` trở lên) là đạt.
- Nếu chưa có hoặc máy báo chưa cài Command Line Tools, cài qua Homebrew:
  1. Cài Homebrew (nếu chưa có):
     ```bash
     /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
     ```
  2. Cài Python 3:
     ```bash
     brew install python
     ```

### 1.2. Di chuyển vào thư mục dự án
```bash
cd "/duong/dan/toi/Tool xin loi"
```
*(Mẹo: gõ `cd ` rồi kéo thả thư mục dự án vào cửa sổ Terminal, sau đó nhấn Enter).*

### 1.3. Tạo môi trường ảo (Virtual Environment) và cài thư viện
Chạy lần lượt 3 lệnh sau:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 1.4. Cài đặt trình duyệt Chromium cho Playwright
```bash
playwright install chromium
```

### 1.5. Cấp quyền chạy cho script `run.sh` (Phương án A - chống Sleep)
```bash
chmod +x run.sh
```

---

## Bước 2: Lấy link cuộc trò chuyện & Cấu hình

1. Mở trình duyệt trên MacBook, vào **Instagram Web** (`https://www.instagram.com`) và mở đúng đoạn chat với bạn gái.
2. Copy đường dẫn trên thanh địa chỉ, có dạng:
   `https://www.instagram.com/direct/t/123456789012345/`
3. Mở file `config.json` và dán đường dẫn đó vào mục `"target_thread_url"`.

---

## Bước 3: Đăng nhập lần đầu (`--setup`)

Chạy lệnh:
```bash
source .venv/bin/activate
python3 bot.py --setup
```
1. Cửa sổ trình duyệt sẽ mở ra. Bạn tự đăng nhập Instagram như bình thường (hỗ trợ xác thực 2 bước 2FA).
2. Khi đã thấy giao diện đoạn chat hiện lên, quay lại Terminal và nhấn **Enter** để lưu phiên đăng nhập vào thư mục `ig_profile/` trên máy.

---

## Bước 4: Kiểm thử (`--dry-run`) & Chạy thật

### Chạy thử (không gửi tin nhắn thật)
```bash
./run.sh --dry-run
```
Nếu thấy in đủ `[DRY-RUN 1/11]` đến `[DRY-RUN 11/11]` nghĩa là đã nhận diện đúng ô nhập tin nhắn.

### Chạy thật (Phương án A: kèm `caffeinate` chống ngủ máy)
```bash
./run.sh
```
- Để dừng tool bất cứ lúc nào: nhấn `Ctrl + C` trong Terminal.
- Nếu muốn chạy từ câu số mấy (ví dụ câu 4): `./run.sh --start-from 4`
- Nếu muốn chạy ẩn cửa sổ trình duyệt: `./run.sh --headless`
