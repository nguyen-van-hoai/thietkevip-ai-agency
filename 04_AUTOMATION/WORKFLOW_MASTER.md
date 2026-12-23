# Workflow Master (v1.0 – Mô hình 4 giai đoạn khép kín)

> Quyết định `DEC-011` (2026-12-23): đơn giản hóa vận hành thành **4 giai đoạn** tập trung giá trị cho doanh nghiệp. 10 workflow `WF01–WF10` vẫn giữ nguyên code/đặc tả, nhưng được gom theo giai đoạn. Phần mới: **Redesign Demo + Báo cáo so sánh** (GĐ1) và **Change Request loop** (GĐ4).

```mermaid
flowchart LR
    S1["GĐ1 Tìm khách & Phân tích<br/>Audit → Demo → Báo cáo"] -->|Gate 1 + khách đồng ý| S2["GĐ2 Triển khai & Bàn giao"]
    S2 -->|Gate 3 go-live| S3["GĐ3 Quản lý & Bảo trì"]
    S3 -->|Khách gửi yêu cầu| S4["GĐ4 Yêu cầu mới"]
    S4 -->|Gate 4 + bàn giao| S3
```

## Giai đoạn & workflow

| Giai đoạn | Các bước | WF / Agent | Output | Gate Founder | Trạng thái |
|---|---|---|---|---|---|
| **GĐ1 Tìm khách & Phân tích** | Thu thập domain → Audit toàn diện → **Redesign demo** → **Báo cáo so sánh** | WF01, WF02, WF03, **WF11 Demo**, WF04 · A01–A04, A06 | `leads/`, `audit_reports/`, **`demo_packs/`** (demo URL Firebase preview, noindex, hết hạn 30 ngày), báo cáo so sánh đo thật | **G1 `send_redesign_demo`** (trước khi gửi cho khách) | WF01–04 **Verified**; WF11 **Verified (unit + live pilot)** |
| **GĐ2 Triển khai & Bàn giao** | Khách đồng ý → Chốt phạm vi/báo giá → Phát triển từ demo → QA → Bàn giao | WF04 (báo giá), WF05–WF09 · A05–A10 | `customers/`, `projects/` 7 milestones, Drive, Handover Doc | **G2 `final_quote`/`contract_sign`**, **G3 `prod_deploy`** | **Verified (unit + E2E simulation)** |
| **GĐ3 Quản lý & Bảo trì** | Theo dõi → Vận hành → Hỗ trợ | WF10 · A10, A09 | `maintenance_checks/` (HTTP, SSL, form), báo cáo tháng | — (chỉ cảnh báo) | **Verified (live HTTP/SSL)**; Scheduler: *Not started* |
| **GĐ4 Yêu cầu mới (vòng lặp)** | Tiếp nhận → Phân tích → Báo giá → Khách xác nhận → Triển khai → QA → về GĐ3 | **WF12 Change Request** (`change_request_service.py`) · A00, A07, A09, A10 | `change_requests/` (Firestore + tab `Change_Requests`) | **G4 `change_request_quote`** | **Verified (unit + live sim `CR-5ec74e61c1`)** |

## 4 Approval Gates (thay cho danh sách rời rạc)

| Gate | Action | Khi nào | Tự động lan truyền sau khi duyệt |
|---|---|---|---|
| G1 | `send_redesign_demo` | Demo + báo cáo sẵn sàng | `demo_packs.status = approved_to_send`, lead → `proposal` |
| G2 | `final_quote` / `contract_sign` | Báo giá chính thức | `proposals.status = approved`, lead → `proposal` |
| G3 | `prod_deploy` | Go-live | Project → bàn giao, bật bảo trì |
| G4 | `change_request_quote` | Báo giá yêu cầu mới | `change_requests.status = approved` (hoặc `rejected`); hoàn tất QA → quay lại GĐ3 `maintenance` |

Hệ thống **không bao giờ** tự gửi email ra ngoài hay deploy production; Founder gửi thủ công sau khi duyệt.

## Tham chiếu chi tiết

`WF01_LEAD_GENERATION.md` … `WF10_MAINTENANCE.md` giữ nguyên làm đặc tả kỹ thuật. Demo generator: `services/orchestrator/app/demo_service.py`, Change Request loop: `services/orchestrator/app/change_request_service.py`, đồng bộ 5 tab Sheets: `services/orchestrator/scripts/sync_crm.py`, Apps Script Sidebar: `07_GOOGLE_WORKSPACE/apps_script/`.
