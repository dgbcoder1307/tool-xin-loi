import argparse
import json
import sys
import time
from pathlib import Path
from typing import Optional

from playwright.sync_api import Page, sync_playwright

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
PROFILE_DIR = BASE_DIR / "ig_profile"

# Status labels that Instagram Web shows at the bottom of a thread (not a reply)
IGNORED_STATUS_PREFIXES = (
    "seen",
    "đã xem",
    "sent",
    "đã gửi",
    "sending",
    "đang gửi",
    "delivered",
    "đã nhận",
    "active",
    "đang hoạt động",
)


def load_config() -> dict:
    """Load and validate configuration from config.json."""
    if not CONFIG_PATH.exists():
        print(f"[LỖI] Không tìm thấy file cấu hình: {CONFIG_PATH}")
        sys.exit(1)

    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        config = json.load(f)

    url = config.get("target_thread_url", "").strip()
    if not url or "NHAP_THREAD_ID" in url:
        print("[LỖI] Bạn chưa điền 'target_thread_url' trong file config.json.")
        print("Hãy mở Instagram Web, vào đúng cuộc trò chuyện với bạn gái, copy URL trên thanh địa chỉ")
        print("dạng https://www.instagram.com/direct/t/123456789/ và dán vào config.json.")
        sys.exit(1)

    messages = config.get("messages", [])
    if not messages or not isinstance(messages, list):
        print("[LỖI] Danh sách 'messages' trong config.json không hợp lệ.")
        sys.exit(1)

    return config


def check_security_or_login_block(page: Page) -> Optional[str]:
    """Return an error reason if the page is on login, checkpoint, or captcha."""
    current_url = page.url.lower()
    if "/accounts/login" in current_url:
        return "Phiên đăng nhập đã hết hạn hoặc chưa đăng nhập. Hãy chạy lại với --setup."
    if "/challenge/" in current_url or "/accounts/suspended" in current_url:
        return "Instagram yêu cầu xác minh tài khoản (checkpoint). Tool dừng để đảm bảo an toàn."

    # Check for visible login form or captcha without trying to bypass
    has_login_input = page.locator('input[name="username"]').count() > 0
    if has_login_input:
        return "Chưa đăng nhập Instagram. Hãy chạy: python3 bot.py --setup"

    return None


def dismiss_popups(page: Page) -> None:
    """Dismiss common Instagram Web popups like 'Turn on Notifications'."""
    for label in ("Not Now", "Lúc khác", "Để sau"):
        btn = page.locator(f'button:has-text("{label}")').first
        try:
            if btn.is_visible(timeout=1500):
                btn.click()
                time.sleep(0.5)
        except Exception:
            pass


def find_message_box(page: Page):
    """Locate the DM message input element on Instagram Web."""
    selectors = [
        'div[role="textbox"][contenteditable="true"]',
        'div[aria-label*="Message"][contenteditable="true"]',
        'div[aria-label*="Tin nhắn"][contenteditable="true"]',
        'textarea[placeholder*="Message"]',
        'textarea[placeholder*="Nhắn tin"]',
    ]
    for selector in selectors:
        locator = page.locator(selector).last
        try:
            if locator.is_visible(timeout=3000):
                return locator
        except Exception:
            continue
    return None


def has_recipient_replied(page: Page, last_sent_text: str) -> bool:
    """
    Check if a new message appeared after our last sent message.
    Never logs or stores any message content from the recipient.
    """
    js_check = """
    (lastSent) => {
        const normalize = (s) => (s || "").replace(/\\s+/g, " ").trim();
        const target = normalize(lastSent);
        const ignored = [
            "seen", "đã xem", "sent", "đã gửi", "sending", "đang gửi",
            "delivered", "đã nhận", "active", "đang hoạt động"
        ];

        const isIgnoredStatus = (txt) => {
            const low = txt.toLowerCase();
            return ignored.some((prefix) => low.startsWith(prefix));
        };

        const main = document.querySelector('div[role="main"]') || document.body;
        const rows = Array.from(main.querySelectorAll('div[role="row"]'));

        if (rows.length > 0) {
            let lastSentRowIdx = -1;
            for (let i = rows.length - 1; i >= 0; i--) {
                const rowText = normalize(rows[i].innerText);
                if (rowText.includes(target)) {
                    lastSentRowIdx = i;
                    break;
                }
            }

            if (lastSentRowIdx === -1) {
                // Our last sent message is no longer visible in the recent rows
                return false;
            }

            // Check if any meaningful row exists AFTER our last sent message row
            for (let j = lastSentRowIdx + 1; j < rows.length; j++) {
                const txt = normalize(rows[j].innerText);
                const hasMedia = rows[j].querySelector('img, video, audio, svg[aria-label]') !== null;
                if (txt && !isIgnoredStatus(txt)) {
                    return true;
                }
                if (!txt && hasMedia) {
                    return true;
                }
            }
            return false;
        }

        // Fallback if role="row" is not present: inspect last text bubble
        const bubbles = Array.from(main.querySelectorAll('div[dir="auto"]'))
            .map((el) => normalize(el.innerText))
            .filter((t) => t.length > 0 && !isIgnoredStatus(t));

        if (bubbles.length === 0) {
            return false;
        }
        return bubbles[bubbles.length - 1] !== target;
    }
    """
    try:
        return bool(page.evaluate(js_check, last_sent_text))
    except Exception:
        return False


def send_message(page: Page, text: str) -> bool:
    """Type and send a single message in the currently open thread."""
    box = find_message_box(page)
    if box is None:
        return False

    box.click()
    time.sleep(0.3)
    page.keyboard.insert_text(text)
    time.sleep(0.4)
    page.keyboard.press("Enter")
    time.sleep(2.0)
    return True


def run_setup(thread_url: str) -> None:
    """Open a visible browser window so the user can log in manually once."""
    print("=== CHẾ ĐỘ THIẾT LẬP ĐĂNG NHẬP ===")
    print("1. Trình duyệt sẽ mở Instagram.")
    print("2. Bạn hãy tự đăng nhập tài khoản Instagram của mình (hỗ trợ 2FA).")
    print("3. Sau khi đăng nhập xong và thấy giao diện tin nhắn, quay lại Terminal nhấn Enter để lưu phiên.")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={"width": 1280, "height": 800},
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(thread_url, wait_until="domcontentloaded")
        input("\n>>> Nhấn Enter tại đây sau khi bạn đã đăng nhập xong trên trình duyệt... ")
        context.close()

    print(f"[OK] Đã lưu phiên đăng nhập cục bộ tại: {PROFILE_DIR}")


def wait_with_reply_check(page: Page, wait_seconds: int, last_sent_text: str) -> bool:
    """
    Wait for the interval while periodically checking if the recipient replied.
    Returns True if a reply was detected (caller should stop immediately).
    """
    elapsed = 0
    check_every = 20  # seconds
    while elapsed < wait_seconds:
        step = min(check_every, wait_seconds - elapsed)
        time.sleep(step)
        elapsed += step

        if has_recipient_replied(page, last_sent_text):
            return True

        remaining_min = max(0, (wait_seconds - elapsed) // 60)
        if elapsed % 300 == 0 and remaining_min > 0:
            print(f"    ... Còn khoảng {remaining_min} phút nữa tới tin nhắn tiếp theo.")

    return False


def run_bot(dry_run: bool, start_from: int, headless: bool) -> None:
    """Execute the sequential apology message workflow."""
    config = load_config()
    thread_url = config["target_thread_url"]
    interval_seconds = int(config.get("interval_minutes", 30)) * 60
    messages = config["messages"]

    if start_from < 1 or start_from > len(messages):
        print(f"[LỖI] --start-from phải nằm trong khoảng 1 đến {len(messages)}.")
        sys.exit(1)

    if not PROFILE_DIR.exists():
        print("[LỖI] Chưa có phiên đăng nhập. Hãy chạy lệnh sau trước:")
        print("  python3 bot.py --setup")
        sys.exit(1)

    print(f"Khởi động tool (Tổng {len(messages)} câu, bắt đầu từ câu #{start_from}, chu kỳ {interval_seconds // 60} phút).")
    if dry_run:
        print("[DRY-RUN] Chế độ chạy thử: sẽ KHÔNG gửi tin nhắn thật.")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=headless,
            viewport={"width": 1280, "height": 800},
        )
        page = context.pages[0] if context.pages else context.new_page()

        try:
            page.goto(thread_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(4)

            block_reason = check_security_or_login_block(page)
            if block_reason:
                print(f"[DỪNG] {block_reason}")
                return

            dismiss_popups(page)

            last_sent_text: Optional[str] = None
            total = len(messages)

            for idx in range(start_from - 1, total):
                msg = messages[idx]
                msg_num = idx + 1

                # Reload thread before sending subsequent messages to ensure fresh DOM state
                if last_sent_text is not None:
                    page.goto(thread_url, wait_until="domcontentloaded", timeout=30000)
                    time.sleep(4)

                    block_reason = check_security_or_login_block(page)
                    if block_reason:
                        print(f"[DỪNG] {block_reason}")
                        return

                    if has_recipient_replied(page, last_sent_text):
                        print("\n[PHÁT HIỆN PHẢN HỒI] Người nhận đã trả lời tin nhắn!")
                        print("Tool dừng ngay lập tức theo thiết lập.")
                        return

                if dry_run:
                    box = find_message_box(page)
                    if box is None:
                        print("[LỖI] Không tìm thấy ô nhập tin nhắn. Hãy kiểm tra lại URL hoặc đăng nhập.")
                        return
                    print(f"[DRY-RUN {msg_num}/{total}] Sẽ gửi: \"{msg}\"")
                    if msg_num < total:
                        print("[DRY-RUN] Bỏ qua thời gian chờ 30 phút ở chế độ chạy thử.")
                    continue

                print(f"[{time.strftime('%H:%M:%S')}] Đang gửi câu {msg_num}/{total}: \"{msg}\"")
                if not send_message(page, msg):
                    print("[LỖI] Không tìm thấy ô nhập tin nhắn để gửi. Tool dừng lại.")
                    return

                last_sent_text = msg
                print(f"[{time.strftime('%H:%M:%S')}] Đã gửi xong câu {msg_num}/{total}.")

                if msg_num < total:
                    print(f"Đang chờ {interval_seconds // 60} phút trước khi gửi câu tiếp theo (nhấn Ctrl+C để dừng)...")
                    replied = wait_with_reply_check(page, interval_seconds, last_sent_text)
                    if replied:
                        print("\n[PHÁT HIỆN PHẢN HỒI] Người nhận đã trả lời tin nhắn!")
                        print("Tool dừng ngay lập tức theo thiết lập.")
                        return

            print("\n[HOÀN THÀNH] Đã gửi xong toàn bộ 11 câu (hoặc chạy thử xong). Tool tự động kết thúc.")
        except KeyboardInterrupt:
            print("\n[ĐÃ DỪNG] Bạn đã tắt tool bằng Ctrl+C.")
        finally:
            context.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Tool nhắn tin xin lỗi tự động qua Instagram Web.")
    parser.add_argument("--setup", action="store_true", help="Mở trình duyệt để đăng nhập Instagram lần đầu.")
    parser.add_argument("--dry-run", action="store_true", help="Chạy thử kiểm tra kết nối, không gửi tin nhắn thật.")
    parser.add_argument("--start-from", type=int, default=1, help="Bắt đầu gửi từ câu thứ mấy (mặc định: 1).")
    parser.add_argument("--headless", action="store_true", help="Chạy ẩn trình duyệt (mặc định hiện cửa sổ để dễ quan sát).")
    args = parser.parse_args()

    if args.setup:
        config = load_config()
        run_setup(config["target_thread_url"])
    else:
        run_bot(dry_run=args.dry_run, start_from=args.start_from, headless=args.headless)


if __name__ == "__main__":
    main()
