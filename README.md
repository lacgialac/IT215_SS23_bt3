# Bài 3 — Learning Resource API

REST API quản lý tài nguyên học tập, dùng JWT HS256 và dữ liệu giả trong bộ nhớ.

## Chạy chương trình

```bash
python -m pip install -r requirements.txt
uvicorn main:app --reload
```

Mở Swagger tại `http://127.0.0.1:8000/docs`.

Tài khoản mẫu:

| Username | Password | Role | Trạng thái |
| --- | --- | --- | --- |
| `admin01` | `123456` | admin | active |
| `student01` | `123456` | user | active |
| `student02` | `123456` | user | locked |

## A1. Phân tích Input/Output

| API | Input | Kiểu dữ liệu | Thành công | Lỗi chính |
| --- | --- | --- | --- | --- |
| `POST /auth/login` | `username`, `password` | JSON string | JWT `access_token` | 401 sai/tài khoản không tồn tại; 403 bị khóa |
| `GET /users/me` | Bearer token | Header string | username, role, is_active | 401 token sai/hết hạn; 403 bị khóa |
| `GET /resources` | Bearer token | Header string | Mảng tài nguyên theo quyền | 401, 403 |
| `GET /resources/{resource_id}` | `resource_id`, Bearer token | path integer, header string | Một tài nguyên | 401, 403, 404; user xem draft nhận 404 |
| `POST /resources` | title, description, url, Bearer token | JSON string, header string | Tài nguyên mới, HTTP 201 | 401, 403, 422 |
| `PATCH /resources/{resource_id}/publish` | `resource_id`, `is_published`, Bearer token | path integer, JSON boolean, header string | Tài nguyên đã đổi trạng thái | 401, 403, 404, 422 |
| `DELETE /resources/{resource_id}` | `resource_id`, Bearer token | path integer, header string | Thông báo xóa | 401, 403, 404 |
| `GET /health` | Không có | — | `{"status":"UP"}` | — |

## A2. Thiết kế bảo mật

- Khi đăng nhập thành công, `create_access_token()` ký JWT HS256 gồm `sub`, `role` và `exp` (30 phút).
- `get_current_user()` dùng `jwt.decode()` với khóa bí mật và danh sách thuật toán cố định. Hàm bắt lỗi chữ ký/hạn token, bắt buộc có `exp`, kiểm tra `sub` và `role`.
- Sau khi giải mã, API lấy lại user từ `USERS`. Quyền được lấy từ dữ liệu hệ thống, không lấy từ `role` trong token; nhờ đó token ghi `role: super_admin` không thể tăng quyền.
- User bị khóa bị trả `403` ở mỗi request, kể cả khi token trước đó vẫn hợp lệ.
- `require_admin()` là dependency tái sử dụng cho create, publish và delete. Thiếu quyền trả `403`.
- Middleware chỉ tạo request ID, đo thời gian và ghi log; không tự xác thực nên không chặn `/health`, `/auth/login` hay `OPTIONS`.
- CORS chỉ nhận hai origin được yêu cầu, chỉ cấp `Authorization` và `Content-Type`, và để `CORSMiddleware` xử lý preflight.

Phân biệt mã lỗi:

- `401 Unauthorized`: không có token, token sai chữ ký/hết hạn/thiếu claim, hoặc tài khoản trong token không còn tồn tại.
- `403 Forbidden`: đã xác thực nhưng tài khoản bị khóa hoặc không đủ quyền admin.
- `404 Not Found`: tài nguyên không tồn tại; cũng dùng cho user cố xem tài nguyên chưa publish để không lộ tài nguyên nội bộ.

> Trong production, đặt `SECRET_KEY` trong biến môi trường và lưu mật khẩu dưới dạng hash thay vì plain text.

## A3. Luồng xử lý

### Đăng nhập

1. Nhận JSON username/password tại `/auth/login`.
2. Kiểm tra user tồn tại và mật khẩu đúng; sai trả 401.
3. Kiểm tra `is_active`; bị khóa trả 403.
4. Ký JWT có `sub`, `role`, `exp` và trả token Bearer.

### Current user và phân quyền admin

1. `OAuth2PasswordBearer` lấy Bearer token.
2. `get_current_user()` xác minh chữ ký, thuật toán, hạn và claim bắt buộc.
3. Tra `USERS` bằng `sub`, kiểm tra còn tồn tại và active.
4. `require_admin()` chỉ cho đi tiếp khi role trong dữ liệu hệ thống là `admin`; ngược lại trả 403.

### Middleware và CORS preflight

1. Mọi request nhận UUID và mốc thời gian trước khi xử lý.
2. `CORSMiddleware` kiểm tra origin và tự trả lời preflight `OPTIONS` hợp lệ, không cần JWT.
3. Endpoint/dependency xử lý request thường.
4. Middleware thêm `X-Request-ID`, `X-Process-Time` và ghi method, path, status, thời gian xử lý.

## Ví dụ sử dụng

```bash
# Đăng nhập admin
curl -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin01","password":"123456"}'

# Dùng access_token trả về để gọi API
curl http://127.0.0.1:8000/resources \
  -H "Authorization: Bearer <access_token>"
```

Xem danh sách kiểm thử trong [TEST_CASES.md](TEST_CASES.md).
