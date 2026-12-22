# WF03 – Website Audit Engine Workflow Specification (v0.2)

- Trạng thái: **Implemented & Verified (10/10 Node tests + 13/13 live thietkevip.com + live pilot 3 DN VN)** · Cập nhật: 2026-12-22
- Owner Agent: **A03 Website Audit** (kiểm soát độc lập bởi A09 QA)
- Mã nguồn: `services/audit-engine/` + `services/orchestrator/app/audit_bridge.py` · Endpoint: `POST /workflows/wf03/audit`

## 1. Luồng xử lý
1. Kiểm tra an toàn URL (`validate_public_url`: chặn SSRF, loopback, private IP, metadata `169.254.169.254`, scheme ngoài `http/https`).
2. Tạo task A03 với `idempotency_key = wf03:{url}:{strategy}:{date}`. Nếu đã chạy trong ngày → trả kết quả đã lưu (`deduplicated=true`).
3. Kiểm tra `robots.txt` (nếu `Disallow` → dừng ngay, exit 3).
4. Đo HTML tĩnh (title, description, viewport, H1, alt ảnh, canonical, lang, JSON-LD, form/tel/mailto/Zalo, script/CSS, WordPress stack, copyright) + gọi **PageSpeed Insights API v5** (khi có `PSI_API_KEY`). Nếu không có key hoặc API lỗi → ghi `psi.skipped`, **tuyệt đối không bịa điểm Lighthouse**.
5. Gắn đầy đủ 8 trường bằng chứng cho từng phát hiện (`issue, evidence, severity, impact, recommendation, complexity, confidence, evidence_type`).
6. Lưu vào `audit_reports/`, chuyển task sang `needs_review` (chờ A09 QA / Founder duyệt trước khi gửi khách).
