# WF04 – Sales Proposal Generator Specification (v0.1)

- Trạng thái: **Verified (Visual-First Executive Proposal + unit tests + live pilot trên `cokhitantai.com`: Google Docs `15UOVYC0HMOooAKQhmhLIAm4ItJa8gGD65PXUTrRg5_I` + Gmail draft `r-4842552334680251895` + Firestore Approval Gate `APR-34bc41225e04`)** · Cập nhật: 2026-12-29
- Mã nguồn: `services/orchestrator/app/proposal_service.py`, `app/proposal_templates.py`, `app/doc_visuals.py`, `app/workspace_bridge.py` · Mẫu SOP: `06_OPERATIONS_SOP/TEMPLATES/PROPOSAL_WF04_TEMPLATE.md` · Endpoint: `POST /audits/{id}/approve`, `POST /workflows/wf04/proposal`, `GET /proposals`
- Owner Agents: **A04 Business Strategy** + **A10 Operations**
- Trigger: Sự kiện `audit.approved` (hoặc yêu cầu từ Founder sau khi rà soát lead hạng A/B)

## 1. Luồng xử lý
1. Đọc báo cáo audit đã duyệt (`audit_reports/{id}`) và hồ sơ doanh nghiệp (`companies/{id}`).
2. A04 tóm tắt top 3–5 vấn đề tác động kinh doanh kèm bằng chứng đo thật (LCP, mobile, thiếu form, SEO…).
3. Chọn gói đề xuất (`AUD-1/2`, `RDS-1/2`, `CARE`) và tính khung giá dự kiến theo công thức `SERVICE_PACKAGES.md` §4.
4. Liệt kê bắt buộc đủ 10 ranh giới dịch vụ theo Master Plan §3.2 (số template, migrate nội dung, số vòng sửa, tích hợp, SEO, hosting/domain, tài liệu khách cung cấp, tiến độ, bảo hành, change request).
5. Sinh tài liệu Google Docs vào `THIETKEVIP_AI_AGENCY/03_PROPOSALS/` (`PROPOSAL_<domain>_v1`).
6. Tạo **bản nháp Gmail** (`gmail mutate create-draft`, tuyệt đối không gửi).
7. Tạo bản ghi `approvals/` với `action_type="final_quote"` và đặt task sang `blocked`.
8. Chỉ sau khi Founder đặt `status=approved`, mới chuyển bước gửi báo giá và cập nhật `leads.status = "proposal"`.

## 2. Idempotency & Xử lý lỗi
- Idempotency key: `wf04:{audit_id}:v{version}`.
- Lỗi tạo Docs/Gmail → retry tối đa 3 lần (exponential backoff, lưu ý `RISK-012`).
- Không bao giờ gửi báo giá có số liệu ước đoán khi chưa có bản audit nguồn.
