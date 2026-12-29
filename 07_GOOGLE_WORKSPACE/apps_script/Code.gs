/**
 * THIETKEVIP — Google Apps Script bound to THIETKEVIP_CRM_Dashboard
 * Mô hình 4 giai đoạn khép kín (DEC-011):
 *   GĐ1 Tìm khách & Redesign Demo -> GĐ2 Triển khai & Bàn giao
 *   -> GĐ3 Quản lý & Bảo trì -> GĐ4 Yêu cầu nâng cấp (vòng lặp quay về GĐ3)
 *
 * Bảo mật (Master Plan §9):
 *   - KHÔNG tự gửi email (chỉ tạo Gmail Draft qua GmailApp.createDraft).
 *   - KHÔNG nhúng API key/secret trong mã nguồn.
 *   - Mọi thao tác phê duyệt Gate ghi dấu thời gian & người duyệt (Founder).
 */

const TKV_CONFIG = {
  GCP_PROJECT: 'thietkevip',
  FOUNDER_EMAIL: 'vanhoai@gmail.com',
  HOURLY_RATE_VND: 500000,
  TABS: {
    DASHBOARD: 'CRM_Dashboard',
    DEMOS: 'Demo_Packs',
    LEADS: 'Leads_CRM',
    PROJECTS: 'Projects_Tracker',
    MAINTENANCE: 'Maintenance',
    CRS: 'Change_Requests',
    APPROVALS: 'Approval_Inbox',
  },
};

/** Tạo menu riêng mỗi khi mở bảng tính */
function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('🚀 THIETKEVIP')
    .addItem('📋 Mở Bảng điều khiển 4 Giai đoạn (Sidebar)', 'openAgencySidebar')
    .addSeparator()
    .addItem('🔍 Quét bảo trì sống ngay (GĐ3 Bảo trì)', 'runMaintenanceScanAll')
    .addItem('➕ Thêm Khách hàng / Website mới (GĐ1)', 'promptAddLead')
    .addItem('🔧 Tạo Yêu cầu nâng cấp mới (GĐ4)', 'promptCreateChangeRequest')
    .addSeparator()
    .addItem('🔄 Đồng bộ Phê duyệt & Yêu cầu lên hệ thống', 'syncApprovalsAndCRsToFirestore')
    .addItem('🏠 Về tab CRM_Dashboard', 'goToDashboardTab')
    .addToUi();
}

function goToDashboardTab() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(TKV_CONFIG.TABS.DASHBOARD);
  if (sh) ss.setActiveSheet(sh);
}

function openAgencySidebar() {
  const html = HtmlService.createHtmlOutputFromFile('Sidebar')
    .setTitle('THIETKEVIP · Điều hành 4 Giai đoạn')
    .setWidth(360);
  SpreadsheetApp.getUi().showSidebar(html);
}

/** Đọc dữ liệu tổng hợp từ tất cả các tab để hiển thị trong Sidebar */
function getSidebarData() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const readTab = (name) => {
    const sh = ss.getSheetByName(name);
    if (!sh || sh.getLastRow() < 2) return [];
    const values = sh.getDataRange().getDisplayValues();
    const headers = values[0].map((h) => String(h).trim());
    return values.slice(1)
      .map((row, idx) => {
        const obj = { _row: idx + 2 };
        headers.forEach((h, i) => { obj[h] = row[i] !== undefined ? String(row[i]).trim() : ''; });
        return obj;
      })
      .filter((r) => Object.values(r).some((v, i) => i > 0 && v !== ''));
  };

  const approvals = readTab(TKV_CONFIG.TABS.APPROVALS);
  const demos = readTab(TKV_CONFIG.TABS.DEMOS);
  const leads = readTab(TKV_CONFIG.TABS.LEADS);
  const projects = readTab(TKV_CONFIG.TABS.PROJECTS);
  const maintenance = readTab(TKV_CONFIG.TABS.MAINTENANCE);
  const crs = readTab(TKV_CONFIG.TABS.CRS);

  return {
    userEmail: TKV_CONFIG.FOUNDER_EMAIL,
    updatedAt: Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'HH:mm dd/MM/yyyy'),
    pendingApprovals: approvals.filter((a) => a.status === 'pending' || a.status === 'in_progress_console'),
    demos: demos,
    leads: leads.filter((l) => l.class !== 'INTERNAL'),
    projects: projects,
    maintenance: maintenance,
    crs: crs,
  };
}

/**
 * Founder duyệt / từ chối Gate ngay trên Approval_Inbox
 * Tự động lan truyền sang Demo_Packs, Leads_CRM, Change_Requests (khớp engine.py)
 */
function decideApprovalFromSheet(approvalId, decision, note) {
  const valid = ['approved', 'rejected'];
  if (!valid.includes(decision)) throw new Error('Quyết định chỉ chấp nhận approved hoặc rejected');

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const apSheet = ss.getSheetByName(TKV_CONFIG.TABS.APPROVALS);
  const apRows = apSheet.getDataRange().getValues();
  const nowIso = new Date().toISOString();
  const today = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyy-MM-dd');

  let matchedRow = -1;
  let actionType = '';
  let targetRef = '';
  for (let r = 1; r < apRows.length; r++) {
    if (String(apRows[r][0]).trim() === approvalId) {
      const currentStatus = String(apRows[r][6]).trim();
      if (currentStatus === 'approved' || currentStatus === 'rejected') {
        throw new Error('Gate ' + approvalId + ' đã chốt (' + currentStatus + '), không thể sửa lại (bất biến).');
      }
      matchedRow = r + 1;
      actionType = String(apRows[r][1]).trim();
      targetRef = String(apRows[r][2]).trim();
      const oldImpact = String(apRows[r][3] || '');
      const stamp = '[' + decision.toUpperCase() + ' by Founder ' + today + (note ? ': ' + note : '') + '] ';
      apSheet.getRange(matchedRow, 4).setValue(stamp + oldImpact);
      apSheet.getRange(matchedRow, 7).setValue(decision);
      break;
    }
  }
  if (matchedRow < 0) throw new Error('Không tìm thấy ' + approvalId + ' trong Approval_Inbox');

  // Tự động lan truyền trạng thái sang tab nghiệp vụ liên quan
  const propagated = [];
  if (actionType === 'send_redesign_demo') {
    const dSheet = ss.getSheetByName(TKV_CONFIG.TABS.DEMOS);
    if (dSheet && dSheet.getLastRow() >= 2) {
      const dRows = dSheet.getDataRange().getValues();
      for (let r = 1; r < dRows.length; r++) {
        if (String(dRows[r][11]).trim() === approvalId) {
          const newSt = decision === 'approved' ? 'approved_to_send' : 'rejected';
          dSheet.getRange(r + 1, 11).setValue(newSt);
          propagated.push('Demo_Packs → ' + newSt);
          if (decision === 'approved') {
            _advanceLeadStatusByDomain_(ss, String(dRows[r][2]).trim(), 'proposal', 'Founder đã duyệt Gate 1 — gửi Gmail nháp & theo dõi phản hồi');
            propagated.push('Leads_CRM → proposal');
          }
        }
      }
    }
  } else if (actionType === 'change_request_quote') {
    const cSheet = ss.getSheetByName(TKV_CONFIG.TABS.CRS);
    if (cSheet && cSheet.getLastRow() >= 2) {
      const cRows = cSheet.getDataRange().getValues();
      for (let r = 1; r < cRows.length; r++) {
        if (String(cRows[r][8]).trim() === approvalId) {
          const newSt = decision === 'approved' ? 'approved' : 'rejected';
          cSheet.getRange(r + 1, 8).setValue(newSt);
          propagated.push('Change_Requests → ' + newSt);
        }
      }
    }
  }

  // Tùy chọn đồng bộ ngay lên Firestore nếu người dùng đã cấp quyền datastore
  let firestoreSynced = false;
  if (approvalId.startsWith('APR-')) {
    try {
      _patchFirestoreApproval_(approvalId, decision, note || '', nowIso);
      firestoreSynced = true;
    } catch (e) {
      Logger.log('Firestore sync skipped: ' + e.message);
    }
  }

  SpreadsheetApp.flush();
  return {
    ok: true,
    approvalId: approvalId,
    decision: decision,
    propagated: propagated,
    firestoreSynced: firestoreSynced,
    targetRef: targetRef,
  };
}

/** GĐ1: Thêm nhanh 1 Lead/Website doanh nghiệp mới vào Leads_CRM (chống trùng domain) */
function addLeadToSheet(companyName, rawDomain, niche, province, contact) {
  const domain = String(rawDomain || '')
    .trim()
    .toLowerCase()
    .replace(/^https?:\/\//, '')
    .replace(/^www\./, '')
    .split('/')[0];
  if (!domain || !domain.includes('.')) throw new Error('Domain không hợp lệ (ví dụ: congtyabc.vn)');

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(TKV_CONFIG.TABS.LEADS);
  const rows = sh.getDataRange().getValues();
  for (let r = 1; r < rows.length; r++) {
    if (String(rows[r][2]).trim().toLowerCase() === domain) {
      throw new Error('Domain ' + domain + ' đã tồn tại ở dòng ' + (r + 1) + ' (chống trùng).');
    }
  }

  const today = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyy-MM-dd');
  const leadId = 'lead_sh_' + Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, domain)
    .slice(0, 8).map((b) => ('0' + (b & 0xff).toString(16)).slice(-2)).join('');
  const safeContact = /^0\d{8,}$/.test(String(contact || '').trim()) ? "'" + String(contact).trim() : (contact || '—');

  sh.appendRow([
    leadId,
    companyName || domain,
    domain,
    niche || 'san_xuat_b2b',
    province || 'TP.HCM',
    safeContact,
    '',
    '',
    'new',
    '',
    'https://' + domain + '/',
    today,
    'Chạy GĐ1: Audit + dựng Redesign Demo (scripts/run_stage1_demo.py)',
  ]);
  SpreadsheetApp.flush();
  return { ok: true, leadId: leadId, domain: domain };
}

/** GĐ1: Tạo Gmail Nháp gửi Demo & Báo cáo (DRAFT ONLY — tuyệt đối không tự gửi!) */
function createDemoGmailDraftFromSheet(demoId, recipientEmail) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(TKV_CONFIG.TABS.DEMOS);
  const rows = sh.getDataRange().getDisplayValues();
  let found = null;
  let rowNum = -1;
  for (let r = 1; r < rows.length; r++) {
    if (rows[r][0] === demoId) {
      found = rows[r];
      rowNum = r + 1;
      break;
    }
  }
  if (!found) throw new Error('Không tìm thấy ' + demoId);

  const to = String(recipientEmail || TKV_CONFIG.FOUNDER_EMAIL).trim();
  const company = found[1];
  const domain = found[2];
  const psi = found[4];
  const demoUrl = found[7];
  const docUrl = found[8];
  const subject = '[THIETKEVIP Demo Draft] Bản Redesign Demo & Báo cáo so sánh website ' + domain;
  const body = [
    'Kính gửi Anh/Chị đại diện ' + company + ',',
    '',
    'Em đại diện THIETKEVIP. Sau khi phân tích công khai website https://' + domain + ', bên em đã dựng sẵn 1 bản Redesign Demo riêng tư để Anh/Chị xem trước giá trị cải tiến thực tế:',
    '- Link bản Redesign Demo (riêng tư, noindex, hết hạn sau 30 ngày): ' + demoUrl,
    '- Báo cáo so sánh Website hiện tại vs Demo mới: ' + docUrl,
    '- Kết quả đo thật Google PageSpeed Insights Mobile: ' + psi,
    '',
    'Bản demo hoàn toàn miễn phí và không ràng buộc. Nếu phù hợp, em xin phép trao đổi ngắn 15–20 phút để thống nhất phạm vi triển khai chính thức.',
    '',
    'Trân trọng,',
    'THIETKEVIP · https://thietkevip.com · Hotline/Zalo: 0908 253 547',
    '',
    '(Ghi chú minh bạch: Email gửi tới kênh liên hệ công khai của doanh nghiệp. Phản hồi "Từ chối" nếu Anh/Chị không muốn nhận thông tin tương tự.)',
  ].join('\n');

  const draft = GmailApp.createDraft(to, subject, body);
  sh.getRange(rowNum, 13).setValue(draft.getId());
  SpreadsheetApp.flush();
  return { ok: true, draftId: draft.getId(), to: to };
}

/**
 * GĐ3: Quét kiểm tra sống HTTP, độ trễ (ms) & phát hiện <form> ngay từ Apps Script
 * Cập nhật trực tiếp tab Maintenance -> CRM_Dashboard tự đổi màu Xanh / Vàng / Đỏ
 */
function runMaintenanceScanAll() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(TKV_CONFIG.TABS.MAINTENANCE);
  if (!sh || sh.getLastRow() < 2) return { checked: 0, results: [] };

  const rows = sh.getDataRange().getValues();
  const today = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyy-MM-dd');
  const results = [];

  for (let r = 1; r < rows.length; r++) {
    const domain = String(rows[r][1] || '').trim();
    if (!domain) continue;
    const url = domain.startsWith('http') ? domain : 'https://' + domain + '/';
    const t0 = Date.now();
    let code = 0;
    let latency = 0;
    let formOk = 'MISSING';
    let status = 'incident';
    let note = '';

    try {
      const resp = UrlFetchApp.fetch(url, {
        muteHttpExceptions: true,
        followRedirects: true,
        validateHttpsCertificates: true,
      });
      latency = Date.now() - t0;
      code = resp.getResponseCode();
      const html = resp.getContentText() || '';
      formOk = /<form\b/i.test(html) ? 'OK' : 'MISSING';
      if (code >= 200 && code < 300) {
        status = latency > 3000 || formOk !== 'OK' ? 'warning' : 'ok';
        note = status === 'ok' ? 'Hoạt động ổn định (quét Apps Script)' : 'Cảnh báo: chậm >3s hoặc thiếu <form>';
      } else {
        status = 'incident';
        note = 'HTTP lỗi ' + code;
      }
    } catch (e) {
      latency = Date.now() - t0;
      status = 'incident';
      note = 'Lỗi kết nối/SSL: ' + String(e.message).slice(0, 120);
    }

    sh.getRange(r + 1, 4).setValue(code || 'ERR');
    sh.getRange(r + 1, 5).setValue(latency);
    sh.getRange(r + 1, 8).setValue(formOk);
    sh.getRange(r + 1, 9).setValue(status);
    sh.getRange(r + 1, 10).setValue(today);
    sh.getRange(r + 1, 11).setValue(note);
    results.push({ domain: domain, code: code, latencyMs: latency, formOk: formOk, status: status });
  }

  SpreadsheetApp.flush();
  return { checked: results.length, results: results };
}

/**
 * GĐ4: Tạo Yêu cầu nâng cấp mới (Change Request) -> tự tính báo giá + mở Gate 4 trên Approval_Inbox
 */
function createChangeRequestFromSheet(projectId, domain, summary, category, estHours, includedInCare) {
  if (!summary || String(summary).trim().length < 5) {
    throw new Error('Mô tả yêu cầu cần tối thiểu 5 ký tự.');
  }
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const crSheet = ss.getSheetByName(TKV_CONFIG.TABS.CRS);
  const apSheet = ss.getSheetByName(TKV_CONFIG.TABS.APPROVALS);

  const hours = Number(estHours) > 0 ? Number(estHours) : 2;
  const covered = Boolean(includedInCare) && (category === 'bug_fix' || category === 'content_edit') && hours <= 1.5;
  const quoteVnd = covered ? 0 : Math.round(hours * TKV_CONFIG.HOURLY_RATE_VND);
  const today = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyy-MM-dd');
  const hash = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, projectId + '|' + summary + '|' + Date.now())
    .slice(0, 5).map((b) => ('0' + (b & 0xff).toString(16)).slice(-2)).join('');
  const crId = 'CR-' + hash;
  const aprId = 'APR-cr' + hash;

  crSheet.appendRow([
    crId,
    projectId || 'PRJ-SIM-9a85e38be5',
    domain || '',
    String(summary).trim(),
    category || 'feature_upgrade',
    hours,
    quoteVnd,
    'awaiting_approval',
    aprId,
    '',
  ]);

  const catMap = {
    feature_upgrade: 'Nâng cấp tính năng',
    seo_perf: 'Tối ưu tốc độ & Google',
    content_edit: 'Chỉnh sửa nội dung',
    bug_fix: 'Sửa lỗi vận hành',
  };
  const catVi = catMap[category || 'feature_upgrade'] || (category || 'Nâng cấp tính năng');
  const quoteLabel = covered ? '0 ₫ (Trong gói bảo trì)' : quoteVnd.toLocaleString('vi-VN') + ' ₫ (' + hours + ' giờ)';
  apSheet.appendRow([
    aprId,
    'change_request_quote',
    'Change_Requests:' + crId,
    '[GĐ4 · ' + catVi + '] ' + (domain || projectId) + ': ' + String(summary).trim() + ' · Báo giá: ' + quoteLabel,
    'A10',
    today,
    'pending',
  ]);

  SpreadsheetApp.flush();
  return { ok: true, crId: crId, approvalId: aprId, quoteVnd: quoteVnd };
}

/** GĐ4 -> GĐ3: Chuyển trạng thái CR (in_progress -> done quay về GĐ3 bảo trì) */
function advanceChangeRequestStatus(crId, newStatus) {
  const allowed = ['in_progress', 'done', 'cancelled'];
  if (!allowed.includes(newStatus)) throw new Error('Trạng thái không hợp lệ: ' + newStatus);

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(TKV_CONFIG.TABS.CRS);
  const rows = sh.getDataRange().getValues();
  const today = Utilities.formatDate(new Date(), 'Asia/Ho_Chi_Minh', 'yyyy-MM-dd');

  for (let r = 1; r < rows.length; r++) {
    if (String(rows[r][0]).trim() === crId) {
      const cur = String(rows[r][7]).trim();
      if (newStatus === 'in_progress' && cur !== 'approved') {
        throw new Error('CR ' + crId + ' chưa được Founder duyệt Gate 4 (trạng thái hiện tại: ' + cur + ').');
      }
      sh.getRange(r + 1, 8).setValue(newStatus);
      if (newStatus === 'done') {
        sh.getRange(r + 1, 10).setValue(today);
      }
      SpreadsheetApp.flush();
      return { ok: true, crId: crId, status: newStatus, returnedToStage3: newStatus === 'done' };
    }
  }
  throw new Error('Không tìm thấy ' + crId);
}

/** Đồng bộ các bản ghi Approval (APR-*) & CR (CR-*) từ Google Sheets lên Firestore (thietkevip) */
function syncApprovalsAndCRsToFirestore() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const apSheet = ss.getSheetByName(TKV_CONFIG.TABS.APPROVALS);
  const crSheet = ss.getSheetByName(TKV_CONFIG.TABS.CRS);
  let synced = 0;

  if (crSheet && crSheet.getLastRow() >= 2) {
    const rows = crSheet.getDataRange().getValues();
    for (let r = 1; r < rows.length; r++) {
      const crId = String(rows[r][0] || '').trim();
      if (!crId.startsWith('CR-')) continue;
      const fields = {
        id: { stringValue: crId },
        project_id: { stringValue: String(rows[r][1] || '') },
        domain: { stringValue: String(rows[r][2] || '') },
        request_summary: { stringValue: String(rows[r][3] || '') },
        category: { stringValue: String(rows[r][4] || 'feature_upgrade') },
        est_hours: { doubleValue: Number(rows[r][5]) || 1 },
        quote_vnd: { integerValue: String(parseInt(String(rows[r][6]).replace(/[^\d]/g, ''), 10) || 0) },
        status: { stringValue: String(rows[r][7] || 'awaiting_approval') },
        approval_id: { stringValue: String(rows[r][8] || '') },
        updated_at: { stringValue: new Date().toISOString() },
        source: { stringValue: 'sheets_apps_script' },
      };
      _firestorePatch_('change_requests/' + crId, fields);
      synced++;
    }
  }

  if (apSheet && apSheet.getLastRow() >= 2) {
    const rows = apSheet.getDataRange().getValues();
    for (let r = 1; r < rows.length; r++) {
      const aid = String(rows[r][0] || '').trim();
      const st = String(rows[r][6] || '').trim();
      if (aid.startsWith('APR-') && (st === 'approved' || st === 'rejected')) {
        _patchFirestoreApproval_(aid, st, 'Synced from Sheets Apps Script', new Date().toISOString());
        synced++;
      }
    }
  }

  return { ok: true, syncedCount: synced };
}

/* ---- Menu quick prompts ---- */
function promptAddLead() {
  const ui = SpreadsheetApp.getUi();
  const res = ui.prompt('GĐ1 · Thêm Website doanh nghiệp', 'Nhập theo mẫu: Tên công ty | domain.vn | ngành (tùy chọn)', ui.ButtonSet.OK_CANCEL);
  if (res.getSelectedButton() !== ui.Button.OK) return;
  const parts = res.getResponseText().split('|').map((s) => s.trim());
  const out = addLeadToSheet(parts[0], parts[1] || parts[0], parts[2] || 'san_xuat_b2b', 'TP.HCM', '');
  ui.alert('Đã thêm ' + out.domain + ' (' + out.leadId + ') vào tab Leads_CRM.');
}

function promptCreateChangeRequest() {
  const ui = SpreadsheetApp.getUi();
  const res = ui.prompt('GĐ4 · Tạo Yêu cầu nâng cấp', 'Nhập theo mẫu: domain | Mô tả yêu cầu | số giờ (mặc định 2)', ui.ButtonSet.OK_CANCEL);
  if (res.getSelectedButton() !== ui.Button.OK) return;
  const parts = res.getResponseText().split('|').map((s) => s.trim());
  const out = createChangeRequestFromSheet('PRJ-SIM-9a85e38be5', parts[0], parts[1] || parts[0], 'feature_upgrade', Number(parts[2]) || 2, false);
  ui.alert('Đã tạo ' + out.crId + ' · Báo giá ' + out.quoteVnd.toLocaleString('vi-VN') + ' ₫ · Gate ' + out.approvalId + ' đang chờ duyệt.');
}

/* ---- Internal helpers ---- */
function _advanceLeadStatusByDomain_(ss, domain, newStatus, nextAction) {
  const sh = ss.getSheetByName(TKV_CONFIG.TABS.LEADS);
  if (!sh || sh.getLastRow() < 2) return;
  const rows = sh.getDataRange().getValues();
  for (let r = 1; r < rows.length; r++) {
    if (String(rows[r][2]).trim().toLowerCase() === domain.toLowerCase()) {
      sh.getRange(r + 1, 9).setValue(newStatus);
      if (nextAction) sh.getRange(r + 1, 13).setValue(nextAction);
      break;
    }
  }
}

function _patchFirestoreApproval_(approvalId, decision, note, nowIso) {
  _firestorePatch_('approvals/' + approvalId, {
    status: { stringValue: decision },
    decided_by: { stringValue: 'founder' },
    decided_at: { stringValue: nowIso },
    updated_at: { stringValue: nowIso },
    note: { stringValue: note },
  });
}

function _firestorePatch_(docPath, fields) {
  const mask = Object.keys(fields).map((k) => 'updateMask.fieldPaths=' + encodeURIComponent(k)).join('&');
  const url = 'https://firestore.googleapis.com/v1/projects/' + TKV_CONFIG.GCP_PROJECT +
    '/databases/(default)/documents/' + docPath + '?' + mask;
  const resp = UrlFetchApp.fetch(url, {
    method: 'patch',
    contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken() },
    payload: JSON.stringify({ fields: fields }),
    muteHttpExceptions: true,
  });
  if (resp.getResponseCode() >= 300) {
    throw new Error('Firestore HTTP ' + resp.getResponseCode() + ': ' + resp.getContentText().slice(0, 200));
  }
}
