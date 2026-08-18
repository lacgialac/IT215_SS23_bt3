# Danh sách test case

| # | Tình huống | Request/kỳ vọng |
| --- | --- | --- |
| 1 | Login admin hợp lệ | `POST /auth/login` với `admin01/123456` → 200, Bearer JWT có `sub`, `role`, `exp` |
| 2 | User không tồn tại | Login username bất kỳ không có trong `USERS` → 401 |
| 3 | Sai mật khẩu | Login `admin01` với mật khẩu sai → 401 |
| 4 | User bị khóa login | Login `student02/123456` → 403 |
| 5 | `/health` công khai | `GET /health` không Authorization → 200 |
| 6 | User xem danh sách | `GET /resources` bằng token student01 → 200, chỉ gồm resource publish |
| 7 | User xem draft | `GET /resources/2` bằng token student01 → 404 |
| 8 | User tạo resource | `POST /resources` bằng token student01 → 403 |
| 9 | User publish/delete | `PATCH .../publish` hoặc `DELETE ...` bằng token student01 → 403 |
| 10 | Admin CRUD | Admin tạo resource → 201; publish/unpublish → 200; xóa → 200 |
| 11 | Token hết hạn | Bearer token có `exp` quá khứ → 401 |
| 12 | Token bị sửa/chữ ký sai | Sửa payload, giữ chữ ký cũ → 401 |
| 13 | Role token giả | Token hợp lệ có `sub=student01`, `role=super_admin` → không có quyền admin, 403 |
| 14 | User bị khóa sau login | Cấp token, đổi `USERS[username]["is_active"]` thành `False`, rồi gọi API → 403 |
| 15 | CORS preflight hợp lệ | `OPTIONS /resources`, Origin `http://localhost:5173`, ACR method `GET` → 200 + `Access-Control-Allow-Origin` |
| 16 | CORS origin lạ | Cùng preflight từ `https://unknown-website.com` → không có `Access-Control-Allow-Origin` |
| 17 | Headers middleware | Request bất kỳ → có `X-Request-ID` và `X-Process-Time` |
