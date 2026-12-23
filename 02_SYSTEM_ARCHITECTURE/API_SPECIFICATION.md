# API Specification – Orchestrator & Control Center (v0.10.0)

- Trạng thái: **Verified (Live trên Cloud Run `asia-southeast1` + local)** · Cập nhật: 2026-12-23
- Base URL local: `http://127.0.0.1:8080` · Cloud Run (Phase 2): private HTTPS yêu cầu xác thực (`--no-allow-unauthenticated`).
- Content-Type: `application/json; charset=utf-8`

## 1. Xác thực & An toàn
- Mọi endpoint ngoài `/health` yêu cầu xác thực (trên Cloud Run: IAM ID Token / IAP cho Founder; local dev: header `X-Actor` + token nội bộ khi bật auth).
- Mọi thao tác ghi quan trọng hỗ trợ `idempotency_key` để đảm bảo retry không tạo trùng (MP §12).

## 2. Endpoints

### `GET /health`
Kiểm tra sức khỏe dịch vụ (Cloud Run startup/liveness probe).
- Response `200`:
```json
{
  "status": "ok",
  "service": "tkv-orchestrator",
  "version": "0.1.0",
  "storage_backend": "memory|json_file|firestore",
  "timestamp": "2026-12-22T07:45:00Z"
}
```

### `POST /tasks`
Tạo hoặc nhận task theo Agent Communication Protocol (MP §12). Nếu `idempotency_key` đã tồn tại, trả về task cũ (`200`, `deduplicated: true`).
- Request:
```json
{
  "project_id": "PROJECT-001",
  "from_agent": "A00",
  "to_agent": "A03",
  "task_type": "website_audit",
  "priority": "high",
  "input_reference": "https://thietkevip.com",
  "expected_output": "audit_report/v1",
  "acceptance_criteria": ["has_evidence", "no_fabricated_psi"],
  "idempotency_key": "wf03:thietkevip.com:2026-12-22",
  "requires_approval_action": null
}
```
- Trạng thái hợp lệ: `pending | assigned | running | completed | blocked | failed | needs_review | cancelled`.
- Nếu `requires_approval_action` thuộc danh sách nhạy cảm MP §9 (`final_quote`, `contract_sign`, `bulk_outreach`, `customer_data_delete`, `customer_data_export`, `payment`, `iam_change`, `prod_deploy`, `scope_change`, `legal_privacy`, `send_redesign_demo`, `change_request_quote`):
  - Tự động tạo bản ghi `approvals/{approval_id}` trạng thái `pending`.
  - Đặt task sang `blocked` với `blocked_reason = "awaiting_founder_approval"`.

### `GET /tasks` & `GET /tasks/{task_id}`
Lọc theo `status`, `to_agent`, `project_id`. Trả về danh sách task kèm `audit_trail[]`.

### `POST /tasks/{task_id}/transition`
Chuyển trạng thái hợp lệ theo state machine (từ chối chuyển bất hợp lệ với `409 Conflict`, ví dụ từ `blocked` vì approval sang `running` khi approval chưa `approved` → `403 Forbidden`).

### `GET /approvals`
Lấy danh sách Approval Inbox cho Founder (`?status=pending`).

### `POST /approvals/{approval_id}/decide`
Chỉ chấp nhận `actor == "founder"` (trả `403 Forbidden` nếu agent cố tự duyệt!).
- Request: `{ "actor": "founder", "decision": "approved|rejected", "note": "Lý do" }`
- Hiệu ứng:
  - `approved`: cập nhật approval bất biến, mở khoá task liên kết từ `blocked` → `assigned`, đồng thời tự động lan truyền trạng thái sang bản ghi nghiệp vụ liên kết (`final_quote` → `proposals.status = approved` & `lead.status = proposal`; `send_redesign_demo` → `demo_packs.status = approved_to_send` & `lead.status = proposal`; `change_request_quote` → `change_requests.status = approved`).
  - `rejected`: đặt task liên kết sang `cancelled`, cập nhật bản ghi nghiệp vụ liên kết sang `rejected`.

### `POST /workflows/wf03/audit`
Kích hoạt luồng WF03 (Website Audit):
1. Tạo task `A03` với idempotency key `wf03:{normalized_url}:{date}`.
2. Thực thi công cụ audit (tôn trọng `robots.txt`, đo HTML + PSI nếu có `PSI_API_KEY`).
3. Lưu kết quả báo cáo, chuyển task sang `needs_review` (chờ A09 QA và Founder duyệt trước khi gửi khách).
4. Trả về `task_id`, `audit_id`, `opportunity_score`, `findings_count`, `report_path`.

### `GET /dashboard/summary`
Trả về số liệu thật cho Founder Control Center (MP §28): số task theo trạng thái, số approval đang chờ, tỷ lệ hoàn thành workflow, số báo cáo audit đã chạy. **Không bao giờ trả số liệu mẫu/giả lập.**

---

## 3. Endpoints Phase 3 – AI Sales Engine (`v0.2.0`)

### `POST /leads`
Nhập bản ghi doanh nghiệp/lead mới qua A02 (bắt buộc `source_url`, chuẩn hóa domain, chống trùng, lọc liên hệ cá nhân theo Nghị định 13/2023).

### `GET /leads`
Lọc lead theo `niche`, `lead_class` (`A/B/C/D`), `status`, sắp xếp theo điểm giảm dần.

### `POST /leads/{lead_id}/qualify`
Chạy WF02 chấm điểm 0–100 (tùy chọn `run_audit: true` để đo thật bằng A03 + PSI và thu thập kênh liên hệ doanh nghiệp công khai).

### `POST /workflows/wf01/discover`
Chạy trọn chu trình cho 1 website doanh nghiệp công khai: `A02 ingest (dedup) → A03 audit (HTTP + PSI) → WF02 scoring` và lưu Firestore.

### `POST /crm/sync-sheets?spreadsheet_id=<ID>`
Đẩy dữ liệu từ Firestore (`Source of Truth`) lên tab `Leads_CRM` của Google Sheets (sắp theo điểm giảm dần, giữ nguyên định dạng).

### `POST /crm/pull-sheets?spreadsheet_id=<ID>`
Đồng bộ ngược có kiểm soát từ Google Sheets về Firestore: chỉ chấp nhận 4 cột Founder được phép sửa (`status`, `next_action`, `niche`, `province`), tự động bỏ qua và cảnh báo nếu các cột chỉ đọc (`domain`, `score`, `source_url`) bị thay đổi.

### `POST /audits/{audit_id}/approve`
Chỉ cho phép `actor` là `"A09"` (QA độc lập) hoặc `"founder"` phê duyệt báo cáo audit (`A03`/`A04` bị chặn `403`).

### `POST /workflows/wf04/proposal`
Sinh chiến lược + bảng giá chuẩn (`RDS-1/2`, `AUD-1/2`, công thức `SERVICE_PACKAGES.md` §4) + đủ 10 ranh giới dịch vụ (MP §3.2) từ báo cáo audit đã `approved` (từ chối `409` nếu chưa duyệt). Khi `publish_workspace: true`, tạo Google Docs vào `03_PROPOSALS/` + tạo nháp Gmail (không gửi) + khóa cứng **Approval Gate (`final_quote`)**. Idempotent theo `wf04:{audit_id}:v{version}`.

### `GET /proposals` & `GET /proposals/{proposal_id}`
Đọc danh sách và chi tiết các báo giá đề xuất đã lưu trong Firestore `proposals/`.

---

## 4. Founder Control Center Web UI (`v0.4.0`)

### `GET /`
Giao diện web quản trị **Founder Control Center** (HTML/CSS/JS thuần, không phụ thuộc bundler ngoài), bảo vệ bằng Cloud Run IAM (`--no-allow-unauthenticated`). Mở an toàn trên máy Founder qua:
`gcloud.cmd run services proxy tkv-orchestrator --region=asia-southeast1 --project=thietkevip --port=8080` hoặc chạy `services/orchestrator/scripts/open_control_center.ps1`.

### `GET /dashboard/full`
Trả về dữ liệu trực tiếp cho cả 4 khối Master Plan §28 (`business`, `ai_operations`, `production`, `financial`) từ Firestore Native — không có số liệu mẫu giả lập. Hỗ trợ trực tiếp các nút thao tác:
- Duyệt / Từ chối Approval Inbox (`POST /approvals/{id}/decide`, `actor="founder"`).
- Duyệt báo cáo Audit (`POST /audits/{id}/approve`).
- Sinh bản nháp Proposal WF04 (`POST /workflows/wf04/proposal`).

---

## 5. Endpoints Phase 4–5 – Production, Delivery & Maintenance (`v0.5.0`)

- `POST /workflows/wf05/onboard`: Khởi tạo `customers/` + `projects/` + 7 milestones + thư mục Drive 5 cấp + Project Brief Doc + Gmail onboarding draft (idempotent theo `contract_id`).
- `GET /projects` & `GET /projects/{project_id}`: Đọc danh sách & chi tiết dự án (tách rõ `is_simulation`).
- `POST /projects/{project_id}/brief-approve`: Chốt Brief (M1), mở khóa WF07.
- `POST /projects/{project_id}/change-request`: Tạo yêu cầu thay đổi phạm vi (`500.000 ₫/giờ`) + khóa cứng **Approval Gate (`scope_change`)**.
- `POST /workflows/wf07/ux-ui/{project_id}`: Sinh gói UX/UI (chặn `409` nếu chưa duyệt Brief) + xuất Google Doc vào `03_UX_UI_Design/`.
- `POST /projects/{project_id}/design-freeze`: Đóng băng giao diện (M2, M3), mở khóa WF08.
- `POST /workflows/wf08/staging-build/{project_id}`: Ghi nhận bản dựng WordPress Staging (chặn `409` nếu chưa freeze design; chặn `403` nếu trỏ thẳng URL production).
- `POST /workflows/wf09/qa/{project_id}`: Kiểm thử QA độc lập (chỉ cho `actor="A09"`, chặn `A07` bằng `403`); nếu còn lỗi `critical/high` → `fail` trả về `dev`; khi `pass` tự tạo **Approval Gate (`prod_deploy`)**.
- `POST /projects/{project_id}/handover`: Bàn giao & chuyển `maintenance` (chặn `403` nếu `prod_deploy` chưa được Founder duyệt).
- `POST /workflows/wf10/maintenance-check` & `GET /maintenance`: Kiểm tra sống HTTP, hạn SSL TLS thật và biểu mẫu `<form>` (có chặn SSRF), lưu Firestore `maintenance_checks/`.

---

## 6. Google ADK Reasoning (`v0.6.0`) & Stage 1 Redesign Demo (`v0.6.1`)

- `POST /adk/reason`: Chạy suy luận LLM tự do qua Google ADK (`a00_orchestrator → a03_website_audit → audit_website_tool`, mặc định `gemini-3.5-flash-lite`). Trả `503` nếu chưa cấu hình `GEMINI_API_KEY`.
- `GET /stage1/demo-packs` & `GET /stage1/demo-packs/{pack_id}`: Đọc danh sách và chi tiết gói **Redesign Demo + Báo cáo so sánh Cũ vs Mới** lưu trong Firestore `demo_packs/`.
- `GET /stage1/demo-packs/{pack_id}/preview`: Trả về trang HTML xem trước bản Demo (kèm header `X-Robots-Tag: noindex, nofollow, noarchive`, bảo vệ bởi Cloud Run IAM).
- `POST /stage1/demo-packs/{pack_id}/redesign`: Chức năng **yêu cầu thiết kế lại bản Demo đa phương thức (`v0.10.0`)** hỗ trợ `feedback` (tới 20.000 ký tự), `design_mode` (`ai_custom | template`), ảnh giao diện mẫu `reference_image_base64` (dán `Ctrl+V`), `include_source_images` (lấy ảnh sản phẩm/đối tác công khai từ website gốc), và `reference_url` — **tự động giải mã `data-code` của Google Sites `Full-page embed` (`sites.google.com/view/...`)** để sao chép hệ thống thiết kế (Google Fonts, Tailwind config, `.bg-tech-grid`, cấu trúc Hero/Section) sang dữ liệu khách hàng đích. Gồm nút **📋 Copy HTML Google Sites** để dán ngược lại vào Google Sites `Full-page embed`.
- `POST /stage1/demo-packs/{pack_id}/approve` (`v0.11.0`): Cho phép **Founder chọn bất kỳ phiên bản Demo nào (`v1..vN`) để phê duyệt** (kể cả khi đang có bản mới hơn chờ duyệt hoặc muốn đổi sang bản khác). Chỉ `actor="founder"` (`403` cho tác nhân khác, `409` nếu bản đó đã được duyệt). Tự động đóng Gate 1 đang chờ của phiên bản cũ hơn/mới hơn cùng domain (`superseded`), giữ nguyên lịch sử quyết định bất biến, đánh dấu bản được chọn là `approved_to_send` và lan truyền trạng thái sang `leads`. Trên Control Center có cả dropdown chọn phiên bản ngay trong thẻ Gate 1 Approval Inbox lẫn nút `✓ Chọn duyệt v{N}` trên từng thẻ Demo ở cột GĐ1.
- Script thực thi pilot/CLI: `services/orchestrator/scripts/run_stage1_demo.py <url> --niche <niche> [--lead-id ...] [--firestore] [--publish-workspace]` hoặc `--publish-pack <pack_id>` để xuất bản bản v2/v3 lên Firebase Hosting preview channel + đo PSI + Google Doc.

---

## 7. Stage 4 Change Request Loop (`WF12`), Multi-Tab Sync & Kanban Control Center (`v0.7.0`)

- `POST /stage4/change-requests`: Tạo yêu cầu nâng cấp/bảo trì GĐ4 trên 1 dự án đã tồn tại, tự tính báo giá (`0 ₫` trong gói bảo trì cho lỗi/sửa nhỏ ≤ 1.5h hoặc `500.000 ₫/giờ`), đề xuất phương án thực hiện và khóa cứng **Gate 4 (`change_request_quote`)**. Idempotent theo `project_id + summary + date`.
- `GET /stage4/change-requests`: Liệt kê CR theo `project_id`, `status`.
- `POST /stage4/change-requests/{cr_id}/start`: Bắt đầu triển khai (chặn `403` nếu Gate 4 chưa được Founder duyệt).
- `POST /stage4/change-requests/{cr_id}/complete`: Xác nhận QA độc lập (`A09` hoặc `founder`, chặn `A07` bằng `403`), chốt `status = done` và đưa dự án quay về giai đoạn GĐ3 `maintenance`.
- `POST /crm/sync-all?spreadsheet_id=<ID>`: Đồng bộ toàn bộ 5 tab (`Leads_CRM`, `Demo_Packs`, `Maintenance`, `Change_Requests`, `Approval_Inbox` bảo toàn các dòng `BLK-*`/`DEC-*`) lên `THIETKEVIP_CRM_Dashboard`.
- `PATCH /leads/{lead_id}` (`v0.12.0`): Cập nhật hồ sơ chăm sóc khách hàng B2B (`status`, `contact_person`, `primary_contact`, `province`, `niche`, `estimated_value_vnd`, `follow_up_date`, `next_action`, `notes`) và ghi nhận nhật ký tương tác (`log_channel`: `call|zalo|email|meeting|demo|note`, `log_note`) trực tiếp vào `activity_log` + Firestore.
- `POST /stage1/demo-packs/build-from-lead` (`v0.12.0`): Dựng bản Redesign Demo GĐ1 trực tiếp từ 1 Lead đã có trong CRM (`ai_custom` hoặc `template`), tự trích xuất ảnh thật từ web gốc, mở Gate 1 và đồng bộ lại `next_action` + `primary_contact` trên Lead.
- `GET /` (`v0.12.0`): Nâng cấp toàn diện **Trung tâm Điều hành CRM**: gom các phiên bản Demo theo từng domain (giảm chiều cao cột GĐ1 từ ~4.900 px xuống gọn 1 thẻ có bộ chuyển phiên bản), thanh tìm kiếm & lọc phạm vi (`Tất cả | Chỉ dữ liệu thật | Chỉ mô phỏng`), xuất CSV Leads (UTF-8 BOM), hộp thoại **Chăm sóc Lead & Nhật ký tương tác**, **Chốt HĐ → Khởi tạo Dự án GĐ2**, **Mẫu Email/Zalo copy 1 chạm**, nút chuyển mốc trực tiếp trên Dự án GĐ2, lọc ẩn tác vụ đã hủy và Việt hóa 100% giao diện + nhật ký hệ thống.
