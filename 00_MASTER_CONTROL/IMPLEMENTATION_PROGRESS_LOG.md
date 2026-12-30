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

## Bản phát hành `v0.20.0` (2026-12-30 · Commit `1e0c716` · Cloud Run `tkv-orchestrator-00050-85g` — ĐÃ KÍCH HOẠT SỐNG)

- **Đã hoàn thành & xác minh sống:**
  - **Khảo sát & dọn an toàn VPS `45.251.114.211`:** Xác nhận CyberPanel `v2.3 build 1`, OpenLiteSpeed, PHP `8.3.36` (`lsphp83`), MariaDB `10.5.16`, WP-CLI `2.12.0`, DNS wildcard `*.thietkevip.com -> 45.251.114.211`, đang vận hành 17 website thật. Sau khi Giám đốc phê duyệt, đã dọn an toàn 3 nhóm rác (`/var/lib/php/session` cũ >24h, `/usr/local/CyberCP/public/imunifyav.old.*`, `yum clean all`):
    - **Inodes:** từ `100%` (`4.9K` trống) xuống **`29%` (`875K` trống — giải phóng `~870.000` inodes)**.
    - **Ổ cứng `/dev/vda1`:** từ `92%` (`1.5 GB` trống) xuống **`78%` (`4.0 GB` trống — giải phóng `2.5 GB`)**.
    - Xác nhận `mariadb`, `lsws`, `lscpd` đang `active` và `https://thietkevip.com` trả `HTTP/1.1 200 OK`.
  - **SSH Key không mật khẩu + Secret Manager + Cloud Run:** Sinh cặp khóa `ed25519` (`bc2eeaa43941bf17`), ghim dấu vân tay máy chủ (`SHA-256: 5a0f5f87...`), lưu vào `tkv-vps-ssh-key`, cấp quyền `roles/secretmanager.secretAccessor` tối thiểu cho `sa-tkv-orchestrator@thietkevip.iam.gserviceaccount.com` và triển khai sống bản `tkv-orchestrator-00050-85g` (`v0.20.0`, xác nhận `/health` 200 và `/vps/status` khóa `401` khi chưa đăng nhập).
  - **`app/wp_vps_service.py` + `app/wp_adapter.py` + `app/main.py` + UI (`index.html`, `crm.js`):** Hoàn tất 4 API & nút 1-bấm trên CRM (`🖥️ Sức khỏe VPS Staging`, `🚀 Tự dựng WordPress trên VPS`, `🗄️ Xuất DB từ VPS`, `🧹 Dọn Staging VPS`), khóa cứng tiền tố cô lập `stg-*.thietkevip.com` & DB `stg_*`, chốt tự dừng khi đĩa `< 1 GB` / Inodes `< 15.000` / RAM `< 250 MB`.
- **Kiểm thử tự động:** `75/75 pytest` + `10/10 audit-engine` + `ALL_FRONTEND_CHECKS_OK` (`0` bí mật trong repo).

---

## Bản phát hành `v0.20.1` (2026-12-30 · Khắc phục tường lửa GeoIP SSH 22 bằng Signed HTTPS VPS Agent cổng 443)

- **Nguyên nhân đã chẩn đoán:** Nhà mạng Cloud VPS tại Việt Nam bật tường lửa GeoIP chặn cổng SSH `22` từ IP nước ngoài (gói tin từ Cloud Run Singapore `asia-southeast1` bị chặn trước khi tới VPS → `timed out` 15s), trong khi cổng HTTPS `443` mở toàn cầu. Đồng thời phát hiện đồng hồ hệ điều hành CentOS 7 trên VPS bị lệch 5h48m so với đồng hồ phần cứng RTC (đã đồng bộ lại bằng `hwclock --hctosys --utc` về đúng UTC chuẩn).
- **Giải pháp triển khai:**
  - Cài daemon `tkv-vps-agent.service` ([tkv_vps_agent.py](file:///d:/Internal%20Project/thietkevip.com/THIETKEVIP-AI-AGENCY/services/orchestrator/scripts/tkv_vps_agent.py)) chỉ nghe cục bộ `127.0.0.1:9443`, đi qua OpenLiteSpeed HTTPS `https://vps-agent.thietkevip.com` (chứng chỉ Let's Encrypt chuẩn).
  - Xác thực mọi yêu cầu bằng **chữ ký số Ed25519 + dấu thời gian (60s) + chống phát lại nonce** sử dụng lại đúng khóa bí mật `tkv-vps-ssh-key` đã lưu trên Secret Manager (`0 ₫` chi phí thêm), kèm cơ chế tự đồng bộ bù lệch đồng hồ `X-TKV-Server-Time`. Không có endpoint chạy shell tùy ý — chỉ mở đúng 4 tác vụ cố định khóa cứng tiền tố `stg-*.thietkevip.com` & DB `stg_*`.
  - Bổ sung `HttpsAgentVpsClient` vào `app/wp_vps_service.py` (ưu tiên `TKV_VPS_AGENT_URL`, giữ `ParamikoVpsRunner` làm dự phòng), `76/76 pytest` PASS.

---

## Bản phát hành `v0.21.0` (2026-12-30 · Xử lý trọn gói toàn bộ P0 + P1 từ kiểm thử Admin Full Flow)

- **P0 — Khắc phục triệt để VPS Agent MariaDB Auth & UX lỗi:**
  - `scripts/tkv_vps_agent.py` (đã triển khai sống lên `45.251.114.211`): đọc `/etc/cyberpanel/mysqlPassword` truyền qua `MYSQL_PWD` (không lộ lên argv/log), kiểm tra kết nối MariaDB `SELECT 1` ngay trong `/v1/health` (`db_root_ok`), và tự động hoàn tác (xóa vhost + DB rỗng) nếu quá trình dựng WordPress lỗi giữa chừng.
  - Chuyển `#toast` lên góc **trên-phải** (`top: 66px`) tránh che nút bấm cuối Modal; bổ sung khung báo lỗi đỏ `#stg-vps-err` ngay trong Modal Bước 4.
- **P1 — Hoàn thiện Tài liệu gửi khách, Nhãn vận hành & Công cụ Giám đốc:**
  - Sửa bộ chuyển đổi Markdown (`crm_doc_viewer.py`): xử lý `**...**` trước auto-link URL (hết lộ `**`), tự biến đường dẫn `/projects/.../docs/...` thành link bấm mở được.
  - Chuẩn hóa `/docs/ux-ui` & `/docs/handover`: thêm banner `MÔ PHỎNG` cho `/docs/ux-ui`, viết hoa chuẩn mục 03–04, bỏ thuật ngữ kỹ thuật CSS (`local WOFF2, font-display: swap`).
  - Sửa 7 nhãn UX (`Chưa thể bàn giao`, `"HTTP null"` → `"Không kết nối được / Lỗi DNS"`, KPI GĐ3 báo cam khi có sự cố, QA/CR trung thực khi bỏ qua quét mô phỏng, làm rõ `"Ổ cứng còn trống ... (đã dùng X%)"`, bỏ số cứng `"17 web"`, không hiện lỗi đỏ URL trước khi nhập, điền sẵn `quantri_tkv` trong Modal tạo link bí mật, hiển thị tên miền trong thẻ *"Việc cần xử lý hôm nay"*).
  - Thêm nút **`➕ Tạo dự án`** ngay đầu cột GĐ2 và công cụ **`🧪 Dọn sạch dữ liệu MÔ PHỎNG`** (`POST /ops/purge-simulations`, chỉ xóa bản ghi `is_simulation=true`, giữ nguyên 100% dữ liệu thật).
- **Kiểm thử tự động:** `77/77 pytest` + `10/10 audit-engine` + `ALL_CHECKS_AND_SECRET_SCAN_OK`.
