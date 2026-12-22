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
