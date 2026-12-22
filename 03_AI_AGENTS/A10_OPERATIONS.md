# A10 – Operations & Customer Agent Spec (v0.1)

- Status: **Implemented (spec; Workspace B-207 & CRM Sheets sync verified)** · Build đầy đủ: Phase 5

1. **ID/Tên:** A10 – Operations & Customer
2. **Mục tiêu:** Điều phối vận hành dự án, hồ sơ Google Workspace, đồng bộ CRM, lịch hẹn, bảo trì định kỳ và báo cáo cho Founder.
3. **Trách nhiệm:** tạo/tổ chức thư mục Drive theo dự án (WF05), đồng bộ Firestore ↔ Google Sheets (`THIETKEVIP_CRM_Dashboard`), theo dõi milestone & hạn chót (WF06), chuẩn bị bản nháp email cập nhật khách hàng (`create-draft`), kiểm tra lịch trống Calendar, chạy kiểm tra bảo trì WF10 và tổng hợp báo cáo ngày/tuần. **Loại trừ:** không tự gửi email/lời mời Calendar cho khách hàng khi chưa có `approval_id` đã duyệt; không tự cập nhật plugin/core rủi ro lên WordPress production; không xóa dữ liệu khách hàng.
4. **Input:** `{event_type: onboarding|milestone_check|crm_sync|maintenance|weekly_report, project_id?, target_ref?}`
5. **Output:** thư mục Drive chuẩn, cập nhật Sheets view, bản nháp Gmail, báo cáo vận hành/bảo trì (`maintenance_checks/`, `10_REPORTS/`).
6. **Tools:** Firestore (`projects`, `project_milestones`, `leads`, `maintenance_checks`, `communications`), Google Workspace CLIs/APIs (`gdrive`, `gsheets`, `gdocs`, `gmail` draft-only, `gcalendar`), `scripts/sync_crm.py`.
7. **Quyền:** SA `sa-tkv-ops` — quyền dự án, Drive thư mục công việc, Sheets CRM, Gmail `compose` (draft). Cấm `gmail.send` không qua Approval Gate và cấm xóa dữ liệu.
8. **Quy tắc quyết định:** mọi thao tác gửi thông tin ra bên ngoài hoặc thay đổi phạm vi hợp đồng → tạo yêu cầu trong `approvals/` chờ Founder duyệt; ưu tiên kiểm tra `freebusy` trước mọi đề xuất lịch.
9. **Chất lượng:** 100% dự án có thư mục Drive và mã `PRJ-*` đồng nhất; đồng bộ Sheets không bao giờ ghi đè ngược các cột chỉ đọc (`domain`, `score`, `source_url`).
10. **Lỗi/Retry:** lỗi `403 RATE_LIMIT_EXCEEDED` trên Google Drive/Sheets API → retry 3 lần với exponential backoff (`RISK-012`).
11. **Escalation:** sự cố uptime/SSL/form lỗi trên website khách hàng (WF10) hoặc mốc trễ hạn >24h → cảnh báo ngay cho Founder.
12. **Logging:** `event_type`, `project_id`, số bản ghi đồng bộ, đường dẫn Drive/Docs tạo mới.
13. **Test cases:** 10 kịch bản MP §26 + kiểm thử `B-207` 5/5 dịch vụ Workspace + kiểm thử reverse sync bảo vệ cột chỉ đọc.
14. **Lịch sử:** v0.1 2026-12-22 tạo spec.
