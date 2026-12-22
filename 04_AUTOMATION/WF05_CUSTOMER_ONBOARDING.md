# WF05 – Customer Onboarding Specification (v0.1)

- Trạng thái: **Implemented (spec)** · Planned build: Phase 4–5 (B-501)
- Owner Agent: **A10 Operations & Customer**
- Trigger: Hợp đồng/báo giá được khách hàng xác nhận và Founder chốt triển khai (`proposal.status == "accepted"`).

## Luồng xử lý (idempotent theo `contract_id`)
1. Tạo `customers/{customer_id}` và `projects/{project_id}` trong Firestore Native (`thietkevip`).
2. Tạo bộ thư mục chuẩn trong `THIETKEVIP_AI_AGENCY/04_CLIENT_PROJECTS/<PRJ-ID>_<TenCongTy>/` (`01_Brief_and_Contract`, `02_Audit_and_Research`, `03_UX_UI_Design`, `04_Development_Staging`, `05_QA_and_Handover`).
3. Sinh tài liệu `Project Brief` ghi đầy đủ phạm vi, giá, điều khoản loại trừ và danh sách tài liệu khách cần cung cấp.
4. Khởi tạo các mốc `project_milestones/` (Brief approved → UX approved → UI frozen → Staging build → QA pass → Production approval → Handover) và checklist tác vụ cho A05–A09.
5. Kiểm tra lịch trống (`gcalendar readonly freebusy`) đề xuất lịch họp Kick-off và tạo **bản nháp email Onboarding** (chỉ gửi khi Founder duyệt).
6. Đồng bộ dự án mới lên tab `Projects_Tracker` của `THIETKEVIP_CRM_Dashboard` và hiển thị trên Founder Control Center.
