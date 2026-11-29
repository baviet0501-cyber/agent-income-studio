/**
 * Agent Income Studio — Auto Invoice PDF, Google Drive & Gmail Delivery Script (V8 Runtime)
 *
 * Exports the active Google Sheet as a crisp A4 PDF, archives it into a dedicated
 * Google Drive folder, and prepares a safe-by-default Gmail delivery Draft (or sends
 * only after explicit user confirmation).
 *
 * Notice: Buyers configure their own shop details and optional bank info inside CONFIG below.
 */

var CONFIG = {
  SHOP_NAME: "[Ten Shop / Ho Kinh Doanh cua ban]",
  DRIVE_FOLDER_NAME: "Agent_Income_Studio_Invoices_2026",
  SEND_IMMEDIATELY: false, // Default SAFE mode: creates Gmail Draft for human review
  DEFAULT_PDF_PORTRAIT: true,
  CELL_CLIENT_NAME: "B6",
  CELL_CLIENT_EMAIL: "B7",
  CELL_DOC_CODE: "E5",
  CELL_TOTAL_AMOUNT: "E15",
  BANK_ID: "",        // Optional: e.g., "MB", "VCB", "TCB"
  ACCOUNT_NO: "",     // Optional: enter your own bank account number
  ACCOUNT_NAME: ""    // Optional: enter your own verified account holder name
};

/**
 * Adds custom Agent Income Studio menu to Google Sheets on open.
 */
function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu("Agent Income Studio (PDF & Gmail)")
    .addItem("1. Xuat PDF A4 -> Luu Google Drive", "exportActiveSheetToDrivePdf")
    .addItem("2. Xuat PDF + Tao Gmail Draft (An toan)", "exportAndCreateDeliveryDraft")
    .addSeparator()
    .addItem("3. Xuat PDF + Gui Gmail ngay (Co xac nhan)", "exportAndSendDeliveryEmail")
    .addToUi();
}

/**
 * Pure helper: sanitize filename to ASCII-safe characters for Drive & email attachments.
 */
function sanitizeFileName_(raw) {
  var text = String(raw || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D")
    .replace(/\.{2,}/g, "_")
    .replace(/[^A-Za-z0-9._-]+/g, "_")
    .replace(/\.{2,}/g, "_")
    .replace(/_{2,}/g, "_")
    .replace(/^[._-]+|[._-]+$/g, "");
  return text || "invoice";
}

/**
 * Pure helper: basic RFC-style email format validation.
 */
function isValidEmail_(email) {
  var s = String(email || "").trim();
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(s);
}

/**
 * Pure helper: build exact Google Sheets A4 PDF export URL.
 */
function buildSheetPdfExportUrl_(spreadsheetId, sheetId, portrait) {
  var isPortrait = portrait !== false;
  return (
    "https://docs.google.com/spreadsheets/d/" +
    encodeURIComponent(String(spreadsheetId)) +
    "/export?format=pdf" +
    "&gid=" + encodeURIComponent(String(sheetId)) +
    "&size=A4" +
    "&portrait=" + (isPortrait ? "true" : "false") +
    "&fitw=true" +
    "&sheetnames=false" +
    "&printtitle=false" +
    "&pagenumbers=false" +
    "&gridlines=false" +
    "&fzr=false" +
    "&top_margin=0.45&bottom_margin=0.45&left_margin=0.45&right_margin=0.45"
  );
}

/**
 * Pure helper: escape HTML entities for Gmail HTML body safety.
 */
function escapeHtml_(str) {
  return String(str || "").replace(/[&<>"']/g, function (m) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m];
  });
}

/**
 * Pure helper: build bilingual VI/EN email subject, plain text, and HTML payload.
 */
function buildDeliveryEmailPayload_(clientName, docCode, driveUrl, totalAmount) {
  var safeShop = String(CONFIG.SHOP_NAME || "").trim() || "Shop";
  var safeClient = String(clientName || "").trim() || "Quy khach / Customer";
  var safeDoc = String(docCode || "").trim() || "DOC-2026";
  var safeTotal = String(totalAmount || "").trim();
  var safeDriveUrl = String(driveUrl || "").trim();
  var safeBankId = String(CONFIG.BANK_ID || "").trim();
  var safeAccountNo = String(CONFIG.ACCOUNT_NO || "").trim();
  var safeAccountName = String(CONFIG.ACCOUNT_NAME || "").trim();

  var subject = "[" + safeShop + "] Chung tu / Document " + safeDoc;
  var bankLines = [];
  if (safeBankId && safeAccountNo) {
    bankLines.push("Thanh toan / Payment: " + safeBankId + " - STK: " + safeAccountNo);
    if (safeAccountName) {
      bankLines.push("Chu tai khoan / Account Holder: " + safeAccountName);
    }
    bankLines.push("Vui long kiem tra ten nguoi nhan truc tiep tren ung dung ngan hang truoc khi chuyen.");
  }

  var textParts = [
    "Xin chao " + safeClient + ",",
    "",
    "Gui ban file PDF chung tu " + safeDoc + " dinh kem trong email nay.",
    safeTotal ? "Gia tri / Total: " + safeTotal : "",
    safeDriveUrl ? "Link Google Drive du phong: " + safeDriveUrl : "",
    bankLines.length ? "\n" + bankLines.join("\n") : "",
    "",
    "Tran trong / Best regards,",
    safeShop
  ].filter(function (line) { return line !== null && line !== undefined; });

  var htmlBody =
    "<div style=\"font-family:Arial,sans-serif;line-height:1.6;color:#0f172a;\">" +
    "<p>Xin chao <strong>" + escapeHtml_(safeClient) + "</strong>,</p>" +
    "<p>Gui ban file PDF chung tu <strong>" + escapeHtml_(safeDoc) + "</strong> dinh kem trong email nay.</p>" +
    (safeTotal ? "<p>Gia tri / Total: <strong>" + escapeHtml_(safeTotal) + "</strong></p>" : "") +
    (safeDriveUrl ? "<p>Link Google Drive: <a href=\"" + escapeHtml_(safeDriveUrl) + "\">" + escapeHtml_(safeDriveUrl) + "</a></p>" : "") +
    (bankLines.length ? "<p style=\"background:#f8fafc;padding:10px;border-radius:6px;\">" + bankLines.map(escapeHtml_).join("<br/>") + "</p>" : "") +
    "<p>Tran trong / Best regards,<br/><strong>" + escapeHtml_(safeShop) + "</strong></p>" +
    "</div>";

  return {
    subject: subject,
    textBody: textParts.join("\n"),
    htmlBody: htmlBody
  };
}

/**
 * Exports a specific sheet to an A4 PDF Blob using OAuth2 Bearer token.
 */
function exportSheetAsPdfBlob_(spreadsheet, sheet, filename, portrait) {
  SpreadsheetApp.flush();
  var url = buildSheetPdfExportUrl_(spreadsheet.getId(), sheet.getSheetId(), portrait);
  var response = UrlFetchApp.fetch(url, {
    headers: { Authorization: "Bearer " + ScriptApp.getOAuthToken() },
    muteHttpExceptions: true
  });
  var code = response.getResponseCode();
  if (code !== 200) {
    throw new Error("Khong the xuat PDF (HTTP " + code + "). Hay kiem tra quyen truy cap Google Sheets.");
  }
  return response.getBlob().setName(filename);
}

/**
 * Finds or creates the destination Google Drive folder.
 */
function getOrCreateDriveFolder_(folderName) {
  var name = String(folderName || "").trim() || "Agent_Income_Studio_Invoices_2026";
  var iter = DriveApp.getFoldersByName(name);
  if (iter.hasNext()) {
    return iter.next();
  }
  return DriveApp.createFolder(name);
}

/**
 * Saves PDF Blob into Google Drive and returns file metadata.
 */
function savePdfToDrive_(pdfBlob, folderName) {
  var folder = getOrCreateDriveFolder_(folderName);
  var file = folder.createFile(pdfBlob);
  return {
    file: file,
    fileId: file.getId(),
    fileUrl: file.getUrl(),
    folderUrl: folder.getUrl()
  };
}

/**
 * Creates a Gmail Draft (safe default) or sends email when sendNow === true.
 */
function createOrSendDeliveryEmail_(recipientEmail, clientName, docCode, pdfBlob, driveUrl, sendNow, totalAmount) {
  var to = String(recipientEmail || "").trim();
  if (!isValidEmail_(to)) {
    throw new Error("Dia chi email khach hang khong hop le: " + to);
  }
  var payload = buildDeliveryEmailPayload_(clientName, docCode, driveUrl, totalAmount);
  var options = {
    htmlBody: payload.htmlBody,
    attachments: [pdfBlob]
  };
  if (sendNow === true) {
    GmailApp.sendEmail(to, payload.subject, payload.textBody, options);
    return { mode: "sent", recipient: to, subject: payload.subject };
  }
  var draft = GmailApp.createDraft(to, payload.subject, payload.textBody, options);
  return { mode: "draft", draftId: draft.getId(), recipient: to, subject: payload.subject };
}

function readSheetMeta_(sheet) {
  var rawDoc = String(sheet.getRange(CONFIG.CELL_DOC_CODE).getDisplayValue() || "").trim();
  var docCode = rawDoc || String(sheet.getName() || "").trim() || "DOC-2026";
  var clientName = String(sheet.getRange(CONFIG.CELL_CLIENT_NAME).getDisplayValue() || "").trim();
  var clientEmail = String(sheet.getRange(CONFIG.CELL_CLIENT_EMAIL).getDisplayValue() || "").trim();
  var totalAmount = String(sheet.getRange(CONFIG.CELL_TOTAL_AMOUNT).getDisplayValue() || "").trim();
  return { docCode: docCode, clientName: clientName, clientEmail: clientEmail, totalAmount: totalAmount };
}

/**
 * Menu Action 1: Export active sheet as A4 PDF -> Google Drive only.
 */
function exportActiveSheetToDrivePdf() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getActiveSheet();
  var meta = readSheetMeta_(sheet);
  var filename = sanitizeFileName_(meta.docCode) + ".pdf";
  var pdfBlob = exportSheetAsPdfBlob_(ss, sheet, filename, CONFIG.DEFAULT_PDF_PORTRAIT);
  var saved = savePdfToDrive_(pdfBlob, CONFIG.DRIVE_FOLDER_NAME);
  SpreadsheetApp.getUi().alert("Da xuat PDF thanh cong!\nFile: " + filename + "\nGoogle Drive: " + saved.fileUrl);
  return saved;
}

/**
 * Menu Action 2 (Safe Default): Export PDF -> Drive + Create Gmail Draft.
 */
function exportAndCreateDeliveryDraft() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getActiveSheet();
  var meta = readSheetMeta_(sheet);
  if (!isValidEmail_(meta.clientEmail)) {
    throw new Error("Dia chi email khach hang khong hop le: " + meta.clientEmail);
  }
  var filename = sanitizeFileName_(meta.docCode) + ".pdf";
  var pdfBlob = exportSheetAsPdfBlob_(ss, sheet, filename, CONFIG.DEFAULT_PDF_PORTRAIT);
  var saved = savePdfToDrive_(pdfBlob, CONFIG.DRIVE_FOLDER_NAME);
  var mail = createOrSendDeliveryEmail_(
    meta.clientEmail,
    meta.clientName,
    meta.docCode,
    pdfBlob,
    saved.fileUrl,
    false,
    meta.totalAmount
  );
  SpreadsheetApp.getUi().alert(
    "Da luu PDF vao Drive va tao Gmail Draft thanh cong!\nNguoi nhan: " + mail.recipient + "\nDrive: " + saved.fileUrl
  );
  return { saved: saved, mail: mail };
}

/**
 * Menu Action 3: Export PDF -> Drive + Send Gmail immediately after explicit YES confirmation.
 */
function exportAndSendDeliveryEmail() {
  var ui = SpreadsheetApp.getUi();
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getActiveSheet();
  var meta = readSheetMeta_(sheet);
  if (!isValidEmail_(meta.clientEmail)) {
    throw new Error("Dia chi email khach hang khong hop le: " + meta.clientEmail);
  }
  var confirm = ui.alert(
    "Xac nhan gui Gmail ngay?",
    "Ban co chac muon gui file PDF chung tu " + meta.docCode + " truc tiep den " + meta.clientEmail + "?",
    ui.ButtonSet.YES_NO
  );
  if (confirm !== ui.Button.YES) {
    ui.alert("Da huy gui email. Ban co the dung chuc nang tao Gmail Draft an toan.");
    return null;
  }
  var filename = sanitizeFileName_(meta.docCode) + ".pdf";
  var pdfBlob = exportSheetAsPdfBlob_(ss, sheet, filename, CONFIG.DEFAULT_PDF_PORTRAIT);
  var saved = savePdfToDrive_(pdfBlob, CONFIG.DRIVE_FOLDER_NAME);
  var mail = createOrSendDeliveryEmail_(
    meta.clientEmail,
    meta.clientName,
    meta.docCode,
    pdfBlob,
    saved.fileUrl,
    true,
    meta.totalAmount
  );
  ui.alert("Da gui email thanh cong den " + mail.recipient + "!\nDrive: " + saved.fileUrl);
  return { saved: saved, mail: mail };
}

/**
 * Unified helper respecting CONFIG.SEND_IMMEDIATELY:
 * - false (default safe mode): runs exportAndCreateDeliveryDraft().
 * - true: runs exportAndSendDeliveryEmail() (with explicit YES/NO confirmation).
 */
function exportAndDeliverByConfig() {
  if (CONFIG.SEND_IMMEDIATELY === true) {
    return exportAndSendDeliveryEmail();
  }
  return exportAndCreateDeliveryDraft();
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    CONFIG: CONFIG,
    sanitizeFileName_: sanitizeFileName_,
    isValidEmail_: isValidEmail_,
    buildSheetPdfExportUrl_: buildSheetPdfExportUrl_,
    buildDeliveryEmailPayload_: buildDeliveryEmailPayload_,
    readSheetMeta_: readSheetMeta_,
    createOrSendDeliveryEmail_: createOrSendDeliveryEmail_,
    exportActiveSheetToDrivePdf: exportActiveSheetToDrivePdf,
    exportAndCreateDeliveryDraft: exportAndCreateDeliveryDraft,
    exportAndSendDeliveryEmail: exportAndSendDeliveryEmail,
    exportAndDeliverByConfig: exportAndDeliverByConfig
  };
}
