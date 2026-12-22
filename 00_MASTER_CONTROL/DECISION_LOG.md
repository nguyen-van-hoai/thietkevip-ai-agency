# Decision Log

Trạng thái: **Proposed** = chờ Founder duyệt; **Accepted** = đã duyệt / trong phạm vi kỹ thuật tự quyết (MP §31.7).

| ID | Date | Decision | Context | Alternatives | Impact | Owner | Status |
|---|---|---|---|---|---|---|---|
| DEC-001 | 2026-12-22 | Repo đặt tại `THIETKEVIP-AI-AGENCY/` trong workspace; tài liệu viết tiếng Việt, thuật ngữ kỹ thuật giữ tiếng Anh | Founder giao tiếp tiếng Việt; thị trường VN | Toàn bộ tiếng Anh | Dễ đọc cho Founder & khách | AI Architect | Accepted |
| DEC-002 | 2026-12-22 | Thêm dòng sản phẩm "Website Audit" (1,5–3 tr) làm sản phẩm mở cửa (front-end offer) | Site hiện tại không có dịch vụ audit/redesign; Master Plan coi Audit là đầu phễu | Audit miễn phí; bỏ audit | Thay đổi bảng giá công khai | Founder | Proposed |
| DEC-003 | 2026-12-22 | Niche ưu tiên giai đoạn đầu: (1) Xây dựng/vật liệu XD, (2) Điện mặt trời/năng lượng, (3) Sản xuất B2B/công nghiệp phụ trợ | Site đã có landing cho XD & điện mặt trời → tận dụng; B2B có giá trị hợp đồng cao | Bất động sản, F&B, giáo dục | Định hướng lead gen WF01 | Founder | Proposed |
| DEC-004 | 2026-12-22 | Giữ giá thiết kế mới hiện tại (6,9/12,9/24,9 tr) và thêm gói Redesign riêng (từ 15 / 28 tr) | Giá hiện tại nằm trong khung thị trường | Tăng giá toàn bộ | Không phá vỡ khách hiện tại | Founder | Proposed |
| DEC-005 | 2026-12-22 | Hosting/Email giữ là dịch vụ bổ trợ, không đặt lên đầu định vị | Định vị chính = "Business-driven Website Redesign" (MP §2.1) | Giữ định vị 4 nhóm ngang hàng | Thay đổi hero & menu site | Founder | Proposed |
| DEC-006 | 2026-12-22 | Runtime: Python 3.13 + Google ADK (`2.17.1`) + FastAPI (`0.168.4`) trên Cloud Run; Firestore là source of truth; Sheets chỉ là view | Đã kiểm chứng cài đặt sạch trên Python 3.13.17 (2026-12-22); nguồn `adk.dev` | Node/TypeScript ADK | Sẵn sàng deploy Cloud Run | AI Architect | Accepted (verified local) |
| DEC-007 | 2026-12-22 | Không dùng n8n/Zapier; orchestration bằng ADK + Cloud Tasks + Pub/Sub | MP §6.1 | n8n | Ít công cụ, ít chi phí | AI Architect | Accepted |
| DEC-008 | 2026-12-22 | Website audit tự động dùng PageSpeed Insights API v5 + kiểm tra HTML tĩnh; không khai báo điểm Lighthouse khi không đo được | MP WF03 cấm bịa số liệu | Ước lượng thủ công | Đã kiểm chứng trên 13/13 trang `thietkevip.com` | AI Architect | Accepted |
| DEC-009 | 2026-12-22 | Giữ Node.js audit-engine (zero-dependency) làm công cụ đo đạc kỹ thuật được Python Orchestrator gọi qua `audit_bridge` (có chặn SSRF) | Nhanh, không phụ thuộc gói ngoài, chạy độc lập hoặc gọi từ ADK tool | Viết lại hoàn toàn sang Python | Tái sử dụng ngay, dễ kiểm thử | AI Architect | Accepted |
| DEC-010 | 2026-12-22 | Dùng project GCP `thietkevip` (`asia-southeast1`), ưu tiên Always Free (Firestore `freeTier: true`, PITR tắt, trì hoãn Cloud Tasks tới Phase 3); không gửi dữ liệu bí mật khách hàng lên Gemini Free Tier | Founder đã duyệt 2026-12-22 | Tạo `thietkevip-dev`; bật hết API từ đầu | Giảm độ trễ VN, chi phí 0₫ giai đoạn dev; 4 API (`run`, `secretmanager`, `artifactregistry`, `cloudbuild`) cần gắn Billing Account để kích hoạt | Founder | **Accepted** |
