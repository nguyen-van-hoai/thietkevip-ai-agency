# THIETKEVIP — Nhật ký Tiến độ Triển khai Đặc tả Tự động Hóa Website

> Định dạng theo Mục 19.3–19.4 của tài liệu đặc tả. Chỉ ghi những phần đã kiểm chứng thực tế trên mã nguồn, kiểm thử tự động và Cloud Run.

---

## Bản phát hành `v0.18.0` (2026-12-30 · Commit `189e5d3` · Cloud Run `tkv-orchestrator-00047-jtq`)

- **Giai đoạn:** Giai đoạn 0 (Khảo sát) + Giai đoạn 1 (WebsiteBlueprint, Form 3 nhóm, Cổng duyệt) + Bảo mật & Tối ưu Firestore
- **Đã thực hiện:**
  - `app/audit_bridge.py`: Xây `safe_http_get(...)` kiểm tra SSRF trên URL gốc và **mọi bước HTTP redirect** (thay 7 điểm `follow_redirects=True`); sửa lỗi `except ValueError:` bắt nhầm `AuditInputError`.
  - `app/auth.py` & `app/handover_secret_service.py`: Nâng cấp rate-limit lưu bền vững trên Firestore (`security_config`, IP băm SHA-256), giữ nguyên tác dụng qua Cloud Run cold start.
  - `app/store.py` & `app/main.py`: Xóa lỗi N+1 query `handover_secrets` trong `/dashboard/full`, dùng Firestore projection `.select(...)` bỏ `html_content` nặng khi đọc danh sách `demo_packs`, bật `GZipMiddleware`.
  - `app/blueprint_service.py`: Thêm `WebsiteBlueprint` phiên bản bất biến (`website_blueprints`), Form triển khai 3 nhóm (*Đã tự điền / Cần xác nhận / Cần bổ sung*) và `POST /stage1/demo-packs/{id}/approve-and-configure` chống trùng tự động.
  - `app/handover_package_service.py`: Đóng gói Bộ bàn giao `.zip` có kiểm tra toàn vẹn ZIP, SHA-256 mọi tệp và quét chặn rò rỉ bí mật.
  - `app/scoring.py`, `app/crm_models.py`, `app/lead_service.py`: Tách `website_quality_score` vs `score` (cơ hội) + `POST /leads/{id}/dismiss`.
  - `app/static/index.html`: Thêm thanh *"⚡ Việc cần Giám đốc xử lý hôm nay"*, Modal Form 3 nhóm, khối Bộ bàn giao `.zip` trong Drawer và nút Bỏ qua cơ hội.
- **Kiểm thử và kết quả:** `66/66 pytest` + `10/10 audit-engine` + kiểm tra cú pháp JS **PASS**. Xác minh sống trên Cloud Run `v0.18.0` (`401` cho 5 route mới, `Content-Encoding: gzip`).

---

## Bản phát hành `v0.19.0` (2026-12-30 · Giai đoạn 2, 3, 4 & DevOps)

- **Giai đoạn:**
  - **Giai đoạn 2 (Hoàn thiện Custom Static đa trang):** `app/custom_builder.py` sinh website tĩnh hoàn chỉnh **5 trang B2B liên kết chặt** (`dist/index.html`, `gioi-thieu.html`, `san-pham.html`, `du-an.html`, `lien-he.html`, `assets/styles.css`, `sitemap.xml`, `robots.txt`) trực tiếp từ `WebsiteBlueprint`, kèm kiểm tra toàn bộ liên kết nội bộ trong gói `.zip` (`multipage_internal_links_verified`).
  - **Giai đoạn 3 (Nền tảng WordPress Adapter & WP-CLI):** `app/wp_adapter.py` thêm kiểm tra tương thích môi trường (`POST /workflows/wf08/wp-env-check`, PHP ≥ 8.2, MySQL ≥ 8.0 / MariaDB ≥ 10.6, plugin allowlist), sinh sẵn 2 script WP-CLI không chứa bí mật (`scripts/provision-wp-staging.sh`, `scripts/migrate-domain.sh` dùng `wp search-replace --dry-run` an toàn serialized data) vào Bộ bàn giao WordPress `.zip`, và hỗ trợ đính kèm + kiểm tra rò rỉ bí mật cho SQL dump thật (`POST /projects/{id}/wp-sql-attach` → `database/website.sql`).
  - **Giai đoạn 4 (Vận hành định kỳ & Dọn dẹp):** `app/ops_service.py` thêm `POST /workflows/wf10/scheduled-sweep` (quét sống toàn bộ website đang bảo trì có giới hạn `max_targets<=25`, tổng hợp cảnh báo SSL/HTTP/Form) và `POST /ops/cleanup-expired` (xóa mã hóa link bí mật hết hạn & đóng bản mẫu quá 30 ngày), gắn nút 1-bấm ngay trên CRM.
  - **Tái cấu trúc Frontend & CI/CD:** Tách `app/static/index.html` (4.415 dòng) thành `index.html` (1.271 dòng HTML thuần) + `crm.css` (449 dòng) + `crm.js` (2.693 dòng) phục vụ qua `/static/*` (khóa sau xác thực Giám đốc); thêm `.github/workflows/ci.yml` tự động chạy toàn bộ test mỗi lần push/PR.
- **Điểm chưa xác minh / Phụ thuộc bên ngoài còn thiếu:**
  1. **WordPress Staging Server thật (PHP + MySQL + SSH/WP-CLI):** Chưa có VPS/hosting ngoài được cấp quyền, nên kiểm thử khôi phục DB WordPress trực tiếp trên server ngoài chưa chạy được (manifest khai báo trung thực `"database_included": false` khi chưa đính kèm SQL dump thật).
  2. **Lịch Cloud Scheduler GCP tự động (ĐÃ KÍCH HOẠT `v0.19.1`):** Đã bật xác thực Google OIDC tối thiểu quyền (`sa-tkv-orchestrator@thietkevip.iam.gserviceaccount.com`, chỉ gọi được đúng 2 endpoint ops) và cấu hình 2 job miễn phí (2/3 hạn mức Free Tier `0 ₫/tháng`) tại `asia-southeast1` múi giờ `Asia/Ho_Chi_Minh`:
     - `tkv-wf10-daily` (`07:30` hàng ngày) → `POST /workflows/wf10/scheduled-sweep`
     - `tkv-ops-cleanup-daily` (`07:45` hàng ngày) → `POST /ops/cleanup-expired`
  3. **Cloud Tasks / Worker tách riêng & GCS Bucket:** Giữ nguyên kiến trúc đơn dịch vụ Cloud Run gọn nhẹ giai đoạn đầu; chỉ mở rộng khi có >15 khách hàng hoạt động đồng thời và có phê duyệt hạ tầng từ Giám đốc.
- **Bước tiếp theo đề xuất:**
  1. Giám đốc xác nhận bật lịch **Cloud Scheduler miễn phí (2 job/ngày)** để hệ thống tự quét bảo trì GĐ3 & tự dọn dữ liệu hết hạn mỗi sáng.
  2. Khi có máy chủ/VPS Staging WordPress (cấp SSH + WP-CLI), nối trực tiếp vào `app/wp_adapter.py` để tự cài đặt WP và xuất `website.sql` tự động.
  3. Thiết lập GCP Billing Budget Alert (`$1/$5/$10/tháng`) và tối ưu Mobile LCP cho chính `thietkevip.com` (`RISK-009`).

---

## Bản phát hành `v0.20.0` (2026-12-30 · Tích hợp VPS Staging WordPress thật `45.251.114.211` — CyberPanel + lsphp83 + WP-CLI)

- **Đã hoàn thành:**
  - **Khảo sát chỉ đọc VPS `45.251.114.211`:** Xác nhận CyberPanel `v2.3 build 1`, OpenLiteSpeed, PHP `8.3.36` (`lsphp83`), MariaDB `10.5.16`, WP-CLI `2.12.0`, DNS wildcard `*.thietkevip.com -> 45.251.114.211`, đang vận hành 17 website thật (kể cả `thietkevip.com`). Phát hiện cảnh báo nghiêm trọng: `/dev/vda1` đầy `92%` (`1.5 GB` trống) và **Inodes đầy `100%`** (`4.9K / 1.2M` trống) chủ yếu do `829.422` tệp phiên PHP cũ tại `/var/lib/php/session`, bản sao cũ `/usr/local/CyberCP/public/imunifyav.old.*` (`~2.0 GB`) và `/var/cache/yum` (`648 MB`).
  - **Thiết lập SSH Key không dùng mật khẩu:** Sinh cặp khóa `ed25519` riêng (`tkv-crm-orchestrator@thietkevip`), gắn public key lên VPS, xác minh đăng nhập không mật khẩu với dấu vân tay máy chủ ghim cứng (`SHA-256: 5a0f5f87...`), cất private key vào Google Secret Manager (`tkv-vps-ssh-key`), xóa trắng khóa tạm trên máy local.
  - **`app/wp_vps_service.py` + `app/main.py`:** Bổ sung 4 API bảo vệ sau phiên Giám đốc (`GET /vps/status`, `POST /workflows/wf08/wp-provision/{project_id}`, `POST /projects/{project_id}/wp-export-db`, `POST /projects/{project_id}/wp-cleanup-staging`) với khóa cứng tiền tố cô lập `stg-*.thietkevip.com` + DB `stg_*`, chốt chặn tự dừng nếu đĩa `< 1 GB` / Inodes `< 15.000` / RAM `< 250 MB`, truyền bí mật qua stdin (không lộ argv/Firestore) và tự niêm phong mật khẩu `wp-admin` vào Link tự hủy 1 lần.
  - **`app/wp_adapter.py` & Frontend (`index.html`, `crm.js`):** Cập nhật tương thích MariaDB `>= 10.5`, thêm bảng theo dõi sức khỏe VPS (Ổ cứng / Inodes / RAM / PHP / WP-CLI), nút 1-bấm `🚀 Tự dựng WordPress trên VPS`, `🗄️ Xuất DB từ VPS` và `🧹 Dọn Staging VPS`.
- **Kiểm thử tự động:** `75/75 pytest` + `10/10 audit-engine` + `ALL_FRONTEND_CHECKS_OK` (`0` bí mật trong repo).
- **Chờ Giám đốc xác nhận 2 thao tác cuối để kích hoạt sống trên Cloud Run:**
  1. Cấp quyền đọc duy nhất secret `tkv-vps-ssh-key` cho `sa-tkv-orchestrator@thietkevip.iam.gserviceaccount.com` (IAM tối thiểu quyền) để deploy `v0.20.0` lên Cloud Run.
  2. Duyệt dọn 3 nhóm tệp rác an toàn trên VPS (`/var/lib/php/session` cũ >24h, `/usr/local/CyberCP/public/imunifyav.old.*`, `yum clean all`) để giải phóng ~`830.000` inodes và ~`5–6 GB` ổ cứng trước khi dựng bản WordPress Staging đầu tiên.
