# Workflow & Integration Test Cases

## B-207 – Google Workspace End-to-End Integration (2026-12-22)

| ID | Dịch vụ | Kịch bản kiểm thử | Kết quả thực tế | Status | Bằng chứng |
|---|---|---|---|---|---|
| WT-WS-01 | Google Drive | Tìm kiếm `readonly search` (idempotency check) + tạo cây thư mục `THIETKEVIP_AI_AGENCY` và 4 thư mục con + di chuyển file + `readonly tree` | Tạo đủ 5 thư mục, di chuyển 2 tài liệu đúng chỗ; gặp lỗi `403 RATE_LIMIT_EXCEEDED` tạm thời và phục hồi thành công khi retry | **Verified** | Root ID `1wCAhQxs6Wf5NvRrsmcap6roTyquj43Ln` (`DRIVE_STRUCTURE.md`) |
| WT-WS-02 | Google Sheets | Tạo `THIETKEVIP_CRM_Dashboard`, đổi/thêm 3 tab (`Leads_CRM`, `Projects_Tracker`, `Approval_Inbox`), đặt múi giờ `Asia/Ho_Chi_Minh`, ghi dữ liệu bằng `batch`, định dạng tiêu đề + đóng băng hàng 1, đọc lại `Approval_Inbox!A1:G5` | Ghi/định dạng/đọc lại khớp 100%, không dùng số liệu giả | **Verified** | Sheet ID `1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw` (`SHEETS_DASHBOARD.md`) |
| WT-WS-03 | Google Docs | Chuyển báo cáo Audit 13 trang Markdown thành Google Doc (`import-md --auto-fit-tables`) và đặt vào `02_AUDIT_REPORTS` | Tạo thành công chế độ Pageless, tự căn 2 bảng (9 cột & 4 cột) | **Verified** | Doc ID `1uUgx6gGxmmydMG7upMr-zm1-PGHLFeeyO5jVnUL_DLA` |
| WT-WS-04 | Gmail | Đọc danh sách nháp (`readonly drafts`) + tạo bản nháp Markdown (`create-draft`, không gửi) | Tạo nháp `r-6077777170020629737` đúng chính sách draft-only MP §9 | **Verified** | `GMAIL_AUTOMATION.md` |
| WT-WS-05 | Google Calendar | Đọc cấu hình múi giờ (`readonly working-hours`) và danh sách lịch (`readonly calendars`) | Xác nhận múi giờ `Asia/Ho_Chi_Minh` và quyền đọc lịch chính `vanhoai@gmail.com` | **Verified** | `CALENDAR_AUTOMATION.md` |

## WF03 – Website Audit Engine (2026-12-22)
- Xem chi tiết trong `08_TESTING/AGENT_TEST_CASES.md` (10/10 Node unit tests + 13/13 live sitemap PSI + 11/11 Python Orchestrator tests + live E2E `/workflows/wf03/audit`).

---

## Phase 3 – A02 Lead Generation, WF02 Scoring & Firestore ↔ Sheets Sync (2026-12-22)

| ID | Thành phần | Kịch bản kiểm thử | Kết quả thực tế | Status | Bằng chứng |
|---|---|---|---|---|---|
| WT-P3-01 | A02 + WF01 | Chuẩn hóa domain, chống trùng `www.ABC.vn` vs `http://abc.vn/`, bắt buộc `source_url`, lọc email cá nhân Nghị định 13 | Pass (7/7 unit test trong `test_sales_engine.py`) | **Verified** | `pytest::test_a02_01..03` |
| WT-P3-02 | WF02 | Chấm điểm 0–100, biên phân loại A/B/C/D, tích hợp A03 audit, cảnh báo lỗi `502` | Pass | **Verified** | `pytest::test_wf02_04`, `test_wf01_05..06` |
| WT-P3-03 | Firestore ↔ Sheets | Push projection sắp theo điểm giảm dần + Pull ngược bảo vệ cột chỉ đọc (`domain`, `score`) + giữ số `0` đầu SĐT Việt Nam | Pass (unit + live sync) | **Verified** | `pytest::test_crm_07`, `scripts/sync_crm.py` |
| WT-P3-04 | Pilot 3 ngành B2B thật | `cokhitantai.com` (Cơ khí – Score 55/C, CLS 0.798, thiếu viewport), `lithaco.vn` (Điện mặt trời – Score 50/C, Perf 88), `sandecks.vn` (Vật liệu XD – Score 42/C, thiếu H1) lưu Firestore & sync lên `Leads_CRM` | 3/3 pass, 0 outreach tự động | **Verified** | `10_REPORTS/evidence/audits/{cokhitantai.com,lithaco.vn,sandecks.vn}_home_mobile_2026-12-22.md` |
| WT-P3-05 | WF04 + A04 | Chặn audit chưa duyệt (`409`), chặn A03/A04 tự duyệt (`403`), định giá + 10 ranh giới MP §3.2, tạo Google Docs `03_PROPOSALS/` + Gmail draft + Approval Gate `final_quote` + chống trùng | Pass (3/3 pytest + live `cokhitantai.com`: `PROP-34bc41225e04`, Docs `15UOVYC0HMOooAKQhmhLIAm4ItJa8gGD65PXUTrRg5_I`, Draft `r-4842552334680251895`, `APR-34bc41225e04`) | **Verified** | `pytest::test_wf04_01..03`, `scripts/run_wf04_pilot.py` |

---

## Phase 4–5 – WF05–WF10 & End-to-End Project Simulation (2026-12-22)

| ID | Thành phần | Kịch bản kiểm thử | Kết quả thực tế | Status | Bằng chứng |
|---|---|---|---|---|---|
| WT-P45-01 | WF05–WF09 Gates | Idempotency `contract_id`, chặn WF07 trước Brief (`409`), chặn WF08 trước Design Freeze (`409`) & chặn URL prod (`403`), chặn `A07` tự QA (`403`), `A09` Fail → Retest Pass → `prod_deploy` Gate, chặn Handover trước Founder duyệt (`403`) | Pass (`pytest::test_e2e_wf05_to_wf09_all_hard_gates_and_defect_retest`) | **Verified** | `tests/test_delivery_and_maintenance.py` |
| WT-P45-02 | WF10 Maintenance | Kiểm tra HTTP + TLS SSL + `<form>`, phát hiện `incident` (503 / SSL < 14 ngày), chặn SSRF (`400`) + đo sống `thietkevip.com` & `cokhitantai.com` | Pass (unit + live: `thietkevip.com` 91 ms / SSL 56 ngày; `cokhitantai.com` 710 ms / SSL 37 ngày) | **Verified** | `MNT-e4d69cb75f2d`, `MNT-bde34f272e77` |
| WT-P45-03 | Full E2E Simulation | `PRJ-SIM-9a85e38be5` chạy trọn 7/7 milestones trên Firestore + Drive 5 cấp + 3 Google Docs + Gmail draft + Cloud Run `v0.5.0` | Pass (doanh thu thương mại thật vẫn giữ nguyên `0 ₫`, tách rõ `[SIMULATION]`) | **Verified** | `10_REPORTS/E2E_SIMULATION_REPORT.md` |
