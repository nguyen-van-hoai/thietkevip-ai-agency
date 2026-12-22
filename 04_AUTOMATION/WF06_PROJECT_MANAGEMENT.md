# WF06 – Project Management Specification (v0.1)

- Trạng thái: **Implemented (spec)** · Owner: **A00 Orchestrator + A10 Operations** · Cập nhật: 2026-12-22
- Trigger: Sự kiện cập nhật task/milestone hoặc lịch rà soát hằng ngày.
- Idempotency key: `wf06:{project_id}:{event_id}`.

## Luồng xử lý
1. Theo dõi trạng thái toàn bộ `tasks/` và `project_milestones/` thuộc từng `project_id` trong Firestore.
2. Phát hiện mốc quá hạn (`due < now` và `status != done`) hoặc task bị kẹt ở `blocked` / `failed` quá 24 giờ → tạo cảnh báo cho Founder trong báo cáo ngày và Founder Control Center.
3. Ghi nhận mọi yêu cầu mở rộng phạm vi từ khách hàng dưới dạng `change_request` và khóa **Approval Gate (`scope_change`)** chờ Founder duyệt trước khi giao A05–A07.
4. Giữ đồng bộ giữa Firestore (`projects`, `project_milestones`) và tab `Projects_Tracker` trên `THIETKEVIP_CRM_Dashboard`.

## Xử lý lỗi
- Lỗi đồng bộ Sheets (`403 RATE_LIMIT_EXCEEDED`) → retry 3 lần exponential backoff; Firestore luôn là nguồn sự thật không bị ảnh hưởng.
