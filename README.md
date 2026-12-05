# Website quản lý thư viện

Website hỗ trợ độc giả tìm sách, gửi yêu cầu mượn và theo dõi việc trả sách. Quản trị viên và thủ thư quản lý kho sách, tài khoản, phiếu mượn và các yêu cầu của độc giả trên cùng hệ thống.

## Chức năng chính

- Tra cứu, tìm kiếm và lọc sách; xem thông tin, ảnh bìa và nội dung đọc thử khi có.
- Đăng ký, đăng nhập, liên kết Google và quản lý hồ sơ cá nhân.
- Gửi yêu cầu mượn, theo dõi sách đang mượn, lịch sử và yêu cầu gia hạn.
- Mượn trả bằng mã QR, xác nhận trả sách và theo dõi phí trễ hạn.
- Quản lý sách, số lượng, tài khoản và quyền quản trị viên, thủ thư, độc giả.
- Thông báo trên website, liên hệ quản trị viên, thống kê và xuất báo cáo Excel.

## Công nghệ

| Thành phần | Công nghệ |
| --- | --- |
| Máy chủ | Python 3.12, Flask |
| Cơ sở dữ liệu | SQLAlchemy, SQLite khi chạy local; hỗ trợ PostgreSQL |
| Giao diện | Jinja2, HTML, CSS, JavaScript |
| Mã QR | qrcode, html5-qrcode |
| Kiểm thử | pytest, Node.js |

## Chạy trên Windows

Cài Python 3.12 và mở PowerShell tại thư mục chứa `run.py`.

### 1. Tạo môi trường và cài thư viện

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Khởi động website

```powershell
.\.venv\Scripts\python.exe run.py
```

Truy cập [http://localhost:5000](http://localhost:5000). Giữ cửa sổ PowerShell đang chạy; nhấn `Ctrl+C` để dừng.

Những lần chạy sau chỉ cần thực hiện lệnh khởi động. Cài lại thư viện khi `requirements.txt` thay đổi.

## Chạy trên Linux hoặc macOS

Mở terminal tại thư mục dự án với Python 3.12 đã được cài đặt:

```bash
python3.12 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python run.py
```

Truy cập [http://localhost:5000](http://localhost:5000).

## Tạo quản trị viên đầu tiên

Khi cơ sở dữ liệu chưa có quản trị viên, ứng dụng tạo token khởi tạo trong `instance/setup-token`.

1. Khởi động website theo hướng dẫn trên.
2. Mở một cửa sổ PowerShell khác tại thư mục dự án và đọc token:

   ```powershell
   Get-Content .\instance\setup-token
   ```

   Trên Linux hoặc macOS, dùng `cat instance/setup-token`.

3. Mở `http://localhost:5000/setup?token=TOKEN_CUA_BAN`, thay `TOKEN_CUA_BAN` bằng giá trị vừa đọc.
4. Điền thông tin và tạo tài khoản quản trị viên. Mật khẩu cần từ 8 đến 128 ký tự.

Nếu đã có quản trị viên, đăng nhập bằng tài khoản hiện có; trang `/setup` sẽ trả về 404. Không có tài khoản hay mật khẩu quản trị mặc định.

## Cấu hình Google

Đăng ký độc giả cần xác nhận email bằng Google. Để sử dụng với cấu hình của bạn:

1. Tạo OAuth client loại **Web application** trong Google Cloud Console.
2. Thêm `http://localhost:5000` vào **Authorized JavaScript origins**.
3. Đặt Client ID trước khi chạy ứng dụng:

   ```powershell
   $env:GOOGLE_CLIENT_ID = "CLIENT_ID_CUA_BAN.apps.googleusercontent.com"
   .\.venv\Scripts\python.exe run.py
   ```

   Trên Linux hoặc macOS, dùng `export GOOGLE_CLIENT_ID="CLIENT_ID_CUA_BAN.apps.googleusercontent.com"` rồi khởi động lại website.

Nếu dùng địa chỉ `http://127.0.0.1:5000`, thêm chính địa chỉ đó vào danh sách origin. Tài khoản quản trị viên tạo qua `/setup` có thể đăng nhập bằng mật khẩu.

## Cơ sở dữ liệu và biến môi trường

Mặc định ứng dụng dùng SQLite tại `instance/library.db` và tự tạo các bảng cần thiết khi khởi động. Dữ liệu được giữ lại qua các lần chạy.

| Biến | Cách sử dụng |
| --- | --- |
| `GOOGLE_CLIENT_ID` | Client ID để xác thực Google. |
| `DATABASE_URL` | Chuỗi kết nối PostgreSQL; không đặt khi muốn dùng SQLite local. |
| `POSTGRES_URL` | Biến thay thế khi không có `DATABASE_URL`. |
| `SECRET_KEY` | Khóa phiên cố định, bắt buộc khi dùng PostgreSQL. Với SQLite, mặc định đọc hoặc tạo `instance/session-secret`. |
| `SETUP_TOKEN` | Token khởi tạo tùy chọn, thay cho giá trị trong `instance/setup-token`. |
| `COOKIE_SECURE` | Đặt `1` khi triển khai bằng HTTPS; để trống khi chạy local qua HTTP. |

Lệnh `python run.py` đọc biến môi trường của terminal và không tự nạp file `.env`. Nếu đổi biến, cần dừng và chạy lại ứng dụng.

Sao lưu `instance/` trước khi chuyển máy hoặc thay đổi dữ liệu. Không công khai database, token hay khóa phiên. Khi chuyển database sang PostgreSQL, cần chuyển dữ liệu riêng; việc đặt `DATABASE_URL` không tự sao chép dữ liệu từ SQLite.

## Cấu trúc thư mục

```text
app/                 Mã nguồn Flask, models, templates và tài nguyên giao diện
deploy/              Cấu hình triển khai và công cụ xử lý database
tests/               Bộ kiểm thử Python và JavaScript
instance/            Database, khóa phiên và dữ liệu local; được Git bỏ qua
requirements.txt     Các thư viện Python
pyproject.toml       Thông tin dự án và yêu cầu phiên bản Python
run.py               Điểm khởi động website
Dockerfile           Cấu hình đóng gói Docker
docker-compose.yml   Cấu hình chạy ứng dụng và Jenkins
Jenkinsfile          Pipeline CI/CD
```

## Lỗi thường gặp

- **Không tìm thấy Python 3.12:** cài đúng phiên bản, mở lại terminal rồi kiểm tra bằng `py -3.12 --version` trên Windows hoặc `python3.12 --version` trên Linux/macOS.
- **Thiếu thư viện:** chạy lại bước cài đặt bằng Python trong `.venv`.
- **Cổng 5000 đang được sử dụng:** dừng phiên ứng dụng cũ hoặc chương trình đang chiếm cổng rồi chạy lại.
- **Không đăng nhập Google được:** kiểm tra Client ID, origin đúng giao thức và cổng; khởi động lại ứng dụng sau khi đổi cấu hình.
- **Trang khởi tạo trả về 403:** kiểm tra token trong `instance/setup-token` hoặc biến `SETUP_TOKEN` nếu đã đặt.
- **Không thấy dữ liệu cũ:** kiểm tra thư mục `instance/` và các biến kết nối database; SQLite và PostgreSQL là hai nguồn dữ liệu riêng.
