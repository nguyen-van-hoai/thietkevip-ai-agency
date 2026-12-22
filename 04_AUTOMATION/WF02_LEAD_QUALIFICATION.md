# WF02 – Lead Qualification & Scoring Workflow Specification (v0.1)

- Trạng thái: **Implemented & Verified (unit tests + live Firestore pilot)** · Cập nhật: 2026-12-22
- Owner Agent: **A02 / A00** · Mã nguồn: `services/orchestrator/app/scoring.py` · Endpoint: `POST /leads/{lead_id}/qualify`

## 1. Bảng điểm nội bộ (0–100, theo `05_DATA_AND_CRM/LEAD_SCORING.md`)
| Tiêu chí | Điểm tối đa | Quy tắc tính tất định |
|---|---:|---|
| Business fit | 25 | Ngách ưu tiên (`xay_dung`, `dien_mat_troi`, `san_xuat_b2b`) = 15, B2B lân cận = 8; pháp nhân xác minh / MST = +5; dấu hiệu quy mô SME = +5 |
| Website opportunity | 30 | Lấy trực tiếp từ `opportunity_score` đo thật của A03 (`0..30` theo số phát hiện High/Critical, gồm Core Web Vitals Poor) |
| Commercial potential | 20 | Danh mục sản phẩm/dự án B2B (+10) + nhiều chi nhánh/nhà xưởng (+10) |
| Contact availability | 15 | Email doanh nghiệp công khai (+8) + điện thoại/Zalo OA doanh nghiệp (+7) — chỉ kênh `is_personal=false` |
| Project readiness | 10 | Website/copyright cũ ≥2–3 năm (+5) + hoạt động marketing/tuyển dụng (+5) |

## 2. Phân loại & Hành động kế tiếp
- **A (80–100):** `qualified` → ưu tiên rà soát báo cáo audit & chuẩn bị nháp outreach (chờ Founder duyệt).
- **B (60–79):** `qualified` → chạy audit đa trang đầy đủ & gửi Founder review.
- **C (40–59):** `qualified` → lưu danh sách theo dõi.
- **D (<40):** `disqualified` → không ưu tiên.

> **Ràng buộc chống suy diễn (MP §2.3 & WF02):** Điểm số chỉ là tín hiệu ưu tiên nội bộ, **không** đại diện cho ngân sách hay ý định mua hàng đã xác minh.
