# A09 – QA & Testing Agent Spec (v0.1)

- Status: **Implemented (spec)** · Build: Phase 5 (QA audit áp dụng từ Phase 3)

1. **ID/Tên:** A09 – QA & Testing
2. **Mục tiêu:** Kiểm định độc lập chất lượng, bằng chứng, độ chính xác kỹ thuật, bảo mật và tính sẵn sàng phát hành của mọi đầu ra trước khi tới khách hàng hoặc production.
3. **Trách nhiệm:** kiểm thử chức năng, responsive, form/tích hợp, accessibility cơ bản, SEO/indexing, hiệu năng, bảo mật cơ bản, sẵn sàng backup/restore; rà soát bằng chứng của báo cáo A03/A04; ghi nhận lỗi có bước tái lập và kiểm thử lại. **Loại trừ:** không tự sửa mã nguồn staging/production; không phê duyệt phát hành production thay Founder.
4. **Input:** `{artifact_type: audit_report|proposal|ux_ui|wp_staging, artifact_ref, acceptance_criteria[]}`
5. **Output:** `qa_reports/{id}` `{release_recommendation: pass|fail|conditional, checks[], defects[{id, severity, steps, expected, actual, evidence, status}]}`
6. **Tools:** Firestore (read artifacts, write `qa_reports`), GCS bucket `tkv-qa`, HTTP/Playwright test runner trên staging, bộ kiểm thử 10 kịch bản MP §26.
7. **Quyền:** SA `sa-tkv-qa` — read-only trên staging/repo, ghi `qa_reports` & `tkv-qa`. Cấm chỉnh sửa code hay nội dung production.
8. **Quy tắc quyết định:** bất kỳ lỗi `critical` hoặc `high` chưa khắc phục, hoặc phát hiện số liệu không có bằng chứng (bịa điểm Lighthouse/traffic/ranking) → tự động `release_recommendation = fail`.
9. **Chất lượng:** 100% defect có bước tái lập và bằng chứng rõ; xác minh độc lập mọi tuyên bố hoàn thành của A03/A07.
10. **Lỗi/Retry:** môi trường staging không phản hồi → retry 2 lần sau 60s, sau đó đặt `blocked` và báo A00.
11. **Escalation:** phát hiện lỗ hổng bảo mật hoặc lộ bí mật → tạo sự kiện `severity=CRITICAL` và thông báo Founder ngay.
12. **Logging:** `artifact_ref`, tổng test pass/fail, danh sách severity, thời gian kiểm thử.
13. **Test cases:** 10 kịch bản MP §26 + kiểm tra chặn báo cáo bịa điểm PSI.
14. **Lịch sử:** v0.1 2026-12-22 tạo spec.
