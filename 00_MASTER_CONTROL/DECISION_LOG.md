# Decision Log

Trạng thái: **Proposed** = chờ Founder duyệt; **Accepted** = đã duyệt.

| ID | Date | Decision | Context | Alternatives | Impact | Owner | Status |
|---|---|---|---|---|---|---|---|
| DEC-001 | 2026-12-22 | Repo đặt tại `THIETKEVIP-AI-AGENCY/` trong workspace; tài liệu viết tiếng Việt, thuật ngữ kỹ thuật giữ tiếng Anh | Founder giao tiếp tiếng Việt; thị trường VN | Toàn bộ tiếng Anh | Dễ đọc cho Founder & khách | AI Architect | Accepted (trong phạm vi tự quyết) |
| DEC-002 | 2026-12-22 | Thêm dòng sản phẩm "Website Audit" (1.5–3 tr) làm sản phẩm mở cửa (front-end offer) | Site hiện tại không có dịch vụ audit/redesign; Master Plan coi Audit là đầu phễu | Audit miễn phí; bỏ audit | Thay đổi bảng giá công khai | Founder | Proposed |
| DEC-003 | 2026-12-22 | Niche ưu tiên giai đoạn đầu: (1) Xây dựng/vật liệu XD, (2) Điện mặt trời/năng lượng, (3) Sản xuất B2B/công nghiệp phụ trợ | Site đã có landing cho XD & điện mặt trời → tận dụng; B2B có giá trị hợp đồng cao | Bất động sản, F&B, giáo dục | Định hướng lead gen WF01 | Founder | Proposed |
| DEC-004 | 2026-12-22 | Giữ giá thiết kế mới hiện tại (6.9/12.9/24.9 tr) và thêm gói Redesign riêng | Giá hiện tại nằm trong khung thị trường | Tăng giá toàn bộ | Không phá vỡ khách hiện tại | Founder | Proposed |
| DEC-005 | 2026-12-22 | Hosting/Email giữ là dịch vụ bổ trợ, không đặt lên đầu định vị | Định vị chính = "Business-driven Website Redesign" (MP §2.1) | Giữ định vị 4 nhóm ngang hàng | Thay đổi hero & menu site | Founder | Proposed |
| DEC-006 | 2026-12-22 | Runtime: Python + Google ADK trên Cloud Run; Firestore là source of truth; Sheets chỉ là view | MP §6; ADK hỗ trợ Python tốt nhất | Node/TypeScript ADK | Cần cài Python 3.11+ | AI Architect | Proposed (xác minh lại docs ở Phase 2) |
| DEC-007 | 2026-12-22 | Không dùng n8n/Zapier; orchestration bằng ADK + Cloud Tasks + Pub/Sub | MP §6.1 | n8n | Ít công cụ, ít chi phí | AI Architect | Accepted (theo MP) |
| DEC-008 | 2026-12-22 | Website audit tự động dùng PageSpeed Insights API + kiểm tra HTML tĩnh; không khai báo điểm Lighthouse khi không đo được | MP WF03 cấm bịa số liệu | Ước lượng thủ công | Cần API key | AI Architect | Accepted |
| DEC-009 | 2026-12-22 | Prototype audit engine bằng Node.js thuần (không dependency) trước khi port sang Python/ADK | Máy chưa có Python; Node v26 có sẵn; logic phân tích thuần, dễ port hoặc gọi như tool | Chờ cài Python | Có engine chạy được ngay; có thể giữ làm service Cloud Run riêng | AI Architect | Accepted |
