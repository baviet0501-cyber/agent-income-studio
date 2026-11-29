# Bộ Mẫu Email Nháp Bán Hàng & Bàn Giao (Gmail Sales Drafts — F25)

## Chính Sách Zero Cold Spam (Bắt Buộc — Drafts Only)
- **Tất cả 7 mẫu dưới đây chỉ lưu ở trạng thái GMAIL DRAFTS (`Drafts-only`)**, dành riêng cho:
  1. Bàn giao tệp ZIP riêng tư cho khách hàng **đã chuyển khoản thật và đã xác minh** qua MB Bank VietQR.
  2. Trả lời ấm áp cho khách hàng **chủ động liên hệ hỏi mua / yêu cầu báo giá USD** gửi tới `baviet0502@gmail.com`.
  3. Chăm sóc hỗ trợ kỹ thuật sau mua 48 giờ và xác nhận xử lý bảo hành / hoàn tiền 7 ngày.
- **Tuyệt đối KHÔNG dùng để gửi email lạnh (zero cold spam) cho người lạ.**
- Mọi trường `To:` dưới đây đặt an toàn mặc định về hộp thư chủ sở hữu `baviet0502@gmail.com` để M4 tạo bản nháp hàng loạt không bao giờ chạm tới địa chỉ bên ngoài. Khi sử dụng thật, chủ shop thay `To:` bằng địa chỉ email khách hàng đã xác nhận.

### Lệnh M4 Tạo Bản Nháp Tự Động Qua Connected `gmail` CLI
```bash
gmail mutate create-draft \
  --to "baviet0502@gmail.com" \
  --subject "<Subject>" \
  --body-file /tmp/draft_body.md \
  --md
```

---

## Draft 1: Bàn Giao Ứng Dụng Pro Lẻ (99.000 VNĐ)
- **Draft ID:** `DRAFT-01-DELIVERY-SINGLE-PRO`
- **Trigger:** Sau khi xác minh giao dịch ghi có thật `+99.000 VNĐ` (`AIS BILLCRAFT` / `AIS SCOPESHIELD` / `AIS SHOPMARGIN`) trên MB Bank và đã cấp quyền đọc riêng tư trên Google Drive.
- **To:** `baviet0502@gmail.com`
- **Subject:** `[Agent Income Studio] Bàn giao bản Pro Offline (<Tên App>) & Hướng dẫn mở nhanh 30 giây`
- **Body:**

```markdown
Chào <Tên khách hàng>,

Cảm ơn bạn đã tin tưởng ủng hộ **Agent Income Studio**! Mình xác nhận đã nhận đủ thanh toán **99.000 VNĐ** qua `MB Bank · STK: 0343814123` (Mã giao dịch: `<MÃ_GD_MB_BANK>` · Nội dung: `<AIS BILLCRAFT / AIS SCOPESHIELD / AIS SHOPMARGIN>`).

### 1. Liên kết tải bản quyền riêng tư (Private Google Drive)
Mình đã cấp quyền tải riêng cho email của bạn tại đường dẫn sau:
- **Gói sản phẩm:** `<BillCraft Pro v2.0 / Freelance Scope Shield Pro / ShopMargin & HKD Tax Pro 2026>`
- **Link tải tệp ZIP riêng tư:** `<LINK_GOOGLE_DRIVE_RIENG_TU>`

### 2. Hướng dẫn chạy Offline trong 30 giây
1. Tải tệp `.zip` về máy tính và giải nén toàn bộ thư mục.
2. Mở tệp `index.html` trực tiếp bằng trình duyệt Chrome, Edge hoặc Safari (chạy 100% offline không cần mạng Internet, dữ liệu lưu cục bộ trên máy của bạn).
3. Đọc tệp `USER_GUIDE.md` đi kèm để xem nhanh mẹo xuất PDF A4, sao lưu JSON/CSV (riêng `Freelance Scope Shield Pro` có sẵn 2 mẫu hợp đồng Markdown độc lập `contract-vi.md` & `contract-en.md` kèm Phụ lục A Change Order).

### 3. Hỗ trợ kỹ thuật, Bảo hành 7 ngày & Ưu đãi nâng cấp Combo
- **Hỗ trợ & Bảo hành:** Mình hỗ trợ kỹ thuật trực tiếp trong 7 ngày qua Zalo `0343814123` (https://zalo.me/0343814123) hoặc trả lời ngay email này. Cam kết hoàn tiền 100% trong 7 ngày nếu tệp lỗi không chạy được như mô tả.
- **Đặc quyền nâng cấp trong 7 ngày:** Nếu bạn muốn lấy trọn **Combo Tổng Kết 2026 & Tết 2027 (249.000 VNĐ)** gồm đủ cả 3 App Pro + 2 file Excel `S1a/S2a-HKD` & Kế hoạch Tết 2027 + Google Apps Script, bạn được trừ thẳng `99.000 VNĐ` đã trả — chỉ cần bù đúng **`150.000 VNĐ`** (memo `AIS COMBO2026`).

*(Lưu ý: Mọi tính năng ước tính thuế HKD/TNCN chỉ mang tính tham khảo — khi kê khai chính thức vui lòng đối chiếu trực tiếp trên `thuedientu.gdt.gov.vn` / `eTax Mobile`.)*

Chúc bạn làm việc thật hiệu quả!
Trân trọng,
**Agent Income Studio**
Zalo: 0343814123 | Email: baviet0502@gmail.com
Storefront: https://baviet0501-cyber.github.io/agent-income-studio/
```

---

## Draft 2: Bàn Giao Hero Combo Tổng Kết 2026 & Tết 2027 (249.000 VNĐ)
- **Draft ID:** `DRAFT-02-DELIVERY-COMBO-2026`
- **Trigger:** Sau khi xác minh giao dịch ghi có thật `+249.000 VNĐ` (hoặc `+150.000 VNĐ` bù nâng cấp) với nội dung `AIS COMBO2026` và đã cấp quyền đọc riêng tư tệp `combo-tong-ket-2026-release.zip`.
- **To:** `baviet0502@gmail.com`
- **Subject:** `[Agent Income Studio] Bàn giao trọn bộ Combo Tổng Kết 2026 & Tết 2027 (AIS COMBO2026)`
- **Body:**

```markdown
Chào <Tên khách hàng>,

Cảm ơn bạn đã chọn **Combo Tổng Kết 2026 & Tết 2027** của Agent Income Studio! Mình xác nhận đã nhận thanh toán **249.000 VNĐ** qua `MB Bank · STK: 0343814123` (Mã giao dịch: `<MÃ_GD_MB_BANK>` · Nội dung: `AIS COMBO2026`).

### 1. Liên kết tải trọn bộ Private Google Drive
- **Tệp phát hành:** `combo-tong-ket-2026-release.zip`
- **Link tải riêng tư cho email của bạn:** `<LINK_GOOGLE_DRIVE_RIENG_TU>`

### 2. Danh mục đầy đủ bên trong gói Combo 2026
1. **3 Ứng dụng Offline HTML5 bản Pro đầy đủ:**
   - `BillCraft Pro v2.0` (Hóa đơn/báo giá A4 PDF, logo riêng, danh bạ khách, Offline EMVCo VietQR 20 ngân hàng).
   - `Freelance Scope Shield Pro` (Hợp đồng SOW song ngữ VI/EN + 2 mẫu hợp đồng `.md` độc lập `contract-vi.md` & `contract-en.md` kèm Phụ lục A Change Order).
   - `ShopMargin & HKD Tax Pro 2026` (8 mẫu phí sàn 2026, bảng Multi-SKU CSV, ước tính ngưỡng HKD 1 tỷ & TNCN 5 bậc).
2. **2 Bảng tính Excel công thức thật (`.xlsx`):**
   - `So_S1a_S2a_HKD_TT152_2025.xlsx` (Sổ doanh thu S1a-HKD / S2a-HKD tổng hợp đa kênh trước hạn 31/01/2027).
   - `Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx` (Phân tích biên lãi, hoàn hàng và dòng tiền nhập hàng Tết Đinh Mùi 06/02/2027).
3. **Tự động hóa Google Workspace:** `AutoInvoiceAndDriveDelivery.gs` (Google Apps Script hỗ trợ tạo PDF → lưu Drive → nháp/gửi Gmail) cùng bộ biểu mẫu Intake 24h.

### 3. Lưu ý pháp lý & Bảo hành
- **Lưu ý tham khảo thuế:** Các công cụ tính thuế HKD, hoàn thuế 1,5%, giảm 30% TNCN và file Excel sổ sách chỉ mang tính ước tính tham khảo và chuẩn bị dữ liệu nội bộ — vui lòng đối chiếu và nộp tờ khai chính thức tại **`thuedientu.gdt.gov.vn`** / **`eTax Mobile`** hoặc tham vấn đại lý thuế có chứng chỉ hành nghề.
- **Quyền lợi đi kèm:** Hỗ trợ kỹ thuật 7 ngày qua Zalo `0343814123` (https://zalo.me/0343814123), bảo hành hoàn tiền 100% trong 7 ngày và nhận miễn phí các bản cập nhật hết Quý 1/2027.

Chúc shop/dự án của bạn tổng kết năm 2026 thật gọn gàng và mùa Tết 2027 bội thu!
Trân trọng,
**Agent Income Studio**
Zalo: 0343814123 | Email: baviet0502@gmail.com
Storefront: https://baviet0501-cyber.github.io/agent-income-studio/#offer-combo-tong-ket-2026
```

---

## Draft 3: Onboarding & Thu Thập Thông Tin Gói Setup May Đo 24h (590k / 890k)
- **Draft ID:** `DRAFT-03-SETUP-24H-INTAKE`
- **Trigger:** Sau khi xác minh cọc 50% (`295.000 VNĐ` cho gói Standard `590.000 VNĐ` — `AIS SETUP590`, hoặc `445.000 VNĐ` cho gói Full Auto Pro `890.000 VNĐ` — `AIS SETUP890`).
- **To:** `baviet0502@gmail.com`
- **Subject:** `[Agent Income Studio] Xác nhận cọc 50% Gói Setup 24h & 6 thông tin cần gửi để bắt đầu ngay`
- **Body:**

```markdown
Chào <Tên khách hàng>,

Cảm ơn bạn đã đặt **Gói Setup May Đo 24h (<Standard 590.000 VNĐ / Full Automation Pro 890.000 VNĐ>)**!
Mình xác nhận đã nhận khoản cọc 50% (**`<295.000 VNĐ / 445.000 VNĐ>`**) qua `MB Bank · STK: 0343814123` (Mã GD: `<MÃ_GD_MB_BANK>` · Memo: `<AIS SETUP590 / AIS SETUP890>`).

### 1. Bàn giao ngay bộ Combo Tổng Kết 2026 đi kèm
Trong lúc đội ngũ tiến hành thiết lập riêng cho bạn, bạn có thể tải và dùng ngay trọn bộ `Combo Tổng Kết 2026 & Tết 2027` tại link Google Drive riêng tư:
- **Link Private Drive:** `<LINK_GOOGLE_DRIVE_RIENG_TU>`

### 2. Vui lòng phản hồi 6 thông tin sau để mình hoàn thiện trong 24 giờ
1. **Tên Shop / Thương hiệu & Logo:** Gửi tệp logo PNG/SVG (nếu có) và màu chủ đạo mong muốn.
2. **Thông tin liên hệ in trên hóa đơn / trang bán hàng:** Số điện thoại / Zalo, email, địa chỉ ngắn (nếu muốn hiển thị).
3. **Thông tin nhận thanh toán VietQR của bạn:** Tên ngân hàng + Số tài khoản + Tên hiển thị (tùy chọn) để gắn sẵn vào hóa đơn BillCraft Pro / trang bán hàng.
4. **Danh sách sản phẩm / gói dịch vụ:** File Excel/CSV hoặc tin nhắn liệt kê tối đa **30 SKU** (gói Standard `590.000 VNĐ`) hoặc **100 SKU** (gói Full Auto Pro `890.000 VNĐ`) kèm giá bán, giá vốn và kênh bán chính.
5. **Email Google Drive của bạn:** Để mình cấu hình và bàn giao quyền sở hữu file Google Sheet `S1a/S2a-HKD` (và cài luồng Google Apps Script PDF → Drive → Gmail nếu bạn dùng gói Pro `890.000 VNĐ`).
6. **Ghi chú đặc thù:** Các chương trình voucher sàn, tỷ lệ KOC hoặc điều khoản hợp đồng riêng bạn muốn tích hợp sẵn.

### 3. Mốc nghiệm thu & Thanh toán 50% còn lại
- Trong vòng **24 giờ** kể từ khi nhận đủ 6 thông tin trên, mình sẽ gửi bản demo chạy thực tế để bạn kiểm tra kỹ mọi công thức và giao diện.
- Chỉ khi bạn duyệt ưng ý bản demo, bạn mới chuyển khoản 50% còn lại (**`<295.000 VNĐ / 445.000 VNĐ>`**) và nhận bàn giao toàn bộ tài sản (kèm hỗ trợ kỹ thuật trực tiếp 7 ngày với gói Standard hoặc 14 ngày với gói Pro).

Bạn có thể trả lời trực tiếp email này hoặc gửi nhanh qua Zalo `0343814123` (https://zalo.me/0343814123) nhé!

Trân trọng,
**Agent Income Studio**
Email: baviet0502@gmail.com | Zalo: 0343814123
```

---

## Draft 4: Trả Lời Ấm Áp Cho Khách Hàng Chủ Động Hỏi Thông Tin (VN)
- **Draft ID:** `DRAFT-04-WARM-INBOUND-REPLY-VN`
- **Trigger:** Khách hàng chủ động gửi email hỏi về công cụ, bảng giá hoặc cách đặt mua tới `baviet0502@gmail.com`.
- **To:** `baviet0502@gmail.com`
- **Subject:** `Re: Thông tin bộ công cụ miễn phí & Bảng giá Agent Income Studio 2026`
- **Body:**

```markdown
Chào <Tên khách hàng>,

Cảm ơn bạn đã liên hệ với **Agent Income Studio**! Trước khi cân nhắc bất kỳ gói trả phí nào, bạn có thể trải nghiệm ngay **3 công cụ web miễn phí 100%** (không cần đăng nhập, chạy trực tiếp trên trình duyệt):

1. **Máy tính lãi Shopee/TikTok 2026 & Ước tính thuế HKD 1 tỷ / TNCN 5 bậc:**
   https://baviet0501-cyber.github.io/agent-income-studio/tools/shopee-hkd-2026.html
2. **BillCraft Lite — Tạo hóa đơn / báo giá A4 PDF kèm VietQR:**
   https://baviet0501-cyber.github.io/agent-income-studio/tools/billcraft-lite.html
3. **Scope Estimator — Chia mốc thanh toán & tính phí phát sinh (Freelancer):**
   https://baviet0501-cyber.github.io/agent-income-studio/tools/scope-estimator.html

### Bảng giá mua 1 lần (Không phí hàng tháng · Hoàn tiền 100% trong 7 ngày)
| Gói sản phẩm / dịch vụ | Giá VNĐ | Memo chuyển khoản |
|---|---:|---|
| BillCraft Pro v2.0 (Offline A4 PDF + EMVCo VietQR) | **99.000 VNĐ** | `AIS BILLCRAFT` |
| Freelance Scope Shield Pro (App SOW + 2 mẫu `.md` + Phụ lục A) | **99.000 VNĐ** | `AIS SCOPESHIELD` |
| ShopMargin & HKD Tax Pro 2026 (Multi-SKU CSV + HKD & PIT) | **99.000 VNĐ** | `AIS SHOPMARGIN` |
| **Combo Tổng Kết 2026 & Tết 2027** (3 App Pro + 2 `.xlsx` + Apps Script) | **249.000 VNĐ** | `AIS COMBO2026` |
| **Gói Setup May Đo 24h (Standard)** (Cọc 50%: `295.000 VNĐ`) | **590.000 VNĐ** | `AIS SETUP590` |
| **Gói Setup Full Automation 24h (Pro)** (Cọc 50%: `445.000 VNĐ`) | **890.000 VNĐ** | `AIS SETUP890` |

### Hướng dẫn đặt mua nhanh qua VietQR
- **Ngân hàng:** `MB Bank · STK: 0343814123` (quét mã trực tiếp tại https://baviet0501-cyber.github.io/agent-income-studio/#checkout).
- **Lưu ý an toàn:** Vui lòng kiểm tra kỹ **tên chủ tài khoản hiển thị trực tiếp ngay trên ứng dụng ngân hàng của bạn** khi quét mã VietQR trước khi bấm xác nhận chuyển khoản.
- Sau khi chuyển khoản, bạn chỉ cần nhắn Zalo `0343814123` (https://zalo.me/0343814123) hoặc phản hồi email này để nhận link tải Google Drive riêng tư trong vòng 1 phút!

*(Lưu ý: Các tính năng ước tính thuế HKD/TNCN chỉ mang tính tham khảo — vui lòng đối chiếu tờ khai chính thức tại `thuedientu.gdt.gov.vn` / `eTax Mobile`.)*

Trân trọng,
**Agent Income Studio**
Zalo: 0343814123 | Email: baviet0502@gmail.com
```

---

## Draft 5: Hỏi Thăm Hữu Ích Sau 48 Giờ Mua Hàng (Post-Purchase Check-In)
- **Draft ID:** `DRAFT-05-POST-PURCHASE-48H-CHECKIN`
- **Trigger:** Gửi sau 48 giờ kể từ khi bàn giao tệp cho khách hàng đã mua bản Pro / Combo để đảm bảo khách dùng mượt và hỗ trợ kỹ thuật kịp thời.
- **To:** `baviet0502@gmail.com`
- **Subject:** `[Agent Income Studio] Hỏi thăm nhanh sau 48 giờ sử dụng <Tên gói> — Bạn có cần hỗ trợ gì không?`
- **Body:**

```markdown
Chào <Tên khách hàng>,

Đã 48 giờ kể từ khi bạn nhận gói **<Tên gói>** từ Agent Income Studio, mình gửi email hỏi thăm nhanh xem bạn trải nghiệm có thuận tiện không:

1. Tệp ứng dụng HTML offline (`index.html`) mở trên máy tính của bạn và thao tác xuất PDF A4 / CSV có trơn tru hết không?
2. Nếu bạn mua gói Combo có 2 tệp Excel (`So_S1a_S2a_HKD_TT152_2025.xlsx` và `Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx`), bạn đã nhập thử doanh thu các kênh của shop chưa? Nếu cần mình giải thích thêm về công thức hoặc cách đối chiếu trước khi nộp trên `thuedientu.gdt.gov.vn` / `eTax Mobile`, cứ trả lời ngay email này nhé — hoàn toàn miễn phí trong gói hỗ trợ 7 ngày của bạn.

Nếu trong quá trình dùng bạn thấy bận và muốn đội ngũ hỗ trợ **Setup May Đo 24h** (gắn logo, VietQR riêng, nhập sẵn 30–100 SKU và cấu hình Google Sheet / Apps Script trên Drive của bạn), bên mình luôn khấu trừ 100% số tiền Combo `249.000 VNĐ` (hoặc `99.000 VNĐ`) bạn đã thanh toán trong vòng 7 ngày đầu.

Chúc bạn một tuần bán hàng và làm việc thật suôn sẻ!
Trân trọng,
**Agent Income Studio**
Zalo: 0343814123 (https://zalo.me/0343814123) | Email: baviet0502@gmail.com
```

---

## Draft 6: Phản Hồi Yêu Cầu Hóa Đơn / Đặt Mua Quốc Tế (International English USD Response)
- **Draft ID:** `DRAFT-06-INTL-USD-INVOICE-RESPONSE`
- **Trigger:** Responding to an international English inquiry or USD invoice request received via `mailto:baviet0502@gmail.com` from the storefront.
- **To:** `baviet0502@gmail.com`
- **Subject:** `Re: Agent Income Studio — English Pro Offline Toolkit & International Order Options (USD)`
- **Body:**

```markdown
Hi <Customer Name>,

Thank you for reaching out to **Agent Income Studio**!

First, you are welcome to test our live, zero-login browser tools right away (100% client-side, bilingual EN/VI, zero third-party tracking):
- **BillCraft Lite** (A4 PDF Invoice & Quotation Builder): https://baviet0501-cyber.github.io/agent-income-studio/tools/billcraft-lite.html
- **Scope Estimator** (Milestone Split & Change-Request Calculator): https://baviet0501-cyber.github.io/agent-income-studio/tools/scope-estimator.html
- **E-Commerce Margin & Return-Loss Calculator**: https://baviet0501-cyber.github.io/agent-income-studio/tools/shopee-hkd-2026.html

### Transparent One-Time Global Pricing (USD)
- **Single Offline Pro App — $9 USD global** *(Vietnam domestic tier: 99.000 VNĐ / ~$3.80)*:
  - `BillCraft Pro v2.0` (A4 PDF, logo upload, client book, 5 currencies, offline QR, CSV/JSON backup)
  - `Freelance Scope Shield Pro` (EN/VI/Bilingual SOW generator + 2 standalone `.md` contract templates `contract-en.md` & `contract-vi.md` with Appendix A Change Order)
  - `ShopMargin & HKD Tax Pro 2026` (Multi-SKU local CSV table, return-loss math, Break-even ROAS & reverse pricing)
- **Complete 2026 Bundle — $19 USD global** *(Vietnam domestic tier: 249.000 VNĐ / ~$9.60)*: All 3 Offline Pro Apps + 2 live-formula `.xlsx` workbooks + Google Apps Script PDF-to-Drive-to-Gmail automation + free updates through Q1 2027.
- **24h Custom Branded Setup — $49 USD (Standard) / $79 USD (Full Automation Pro) global** *(Vietnam domestic tier: 590.000 VNĐ / ~$22.80 & 890.000 VNĐ / ~$34.40)*: 50% deposit upfront, 50% upon live preview approval.

### How to Complete Your International Order
Reply to this email (`baviet0502@gmail.com`) with:
1. The exact tier/product you want, and
2. Your preferred payment rail (**Payhip / Ko-fi checkout link, PayPal invoice, Wise transfer, or local Vietnam MB Bank VietQR `STK: 0343814123`** — please verify the account holder name directly inside your banking app if paying via VietQR).

Once confirmed, I will grant private Google Drive access to your bilingual EN/VI release ZIP within minutes (backed by our **7-day 100% refund guarantee**).

Best regards,
**Agent Income Studio**
Email: baviet0502@gmail.com
Storefront: https://baviet0501-cyber.github.io/agent-income-studio/#pricing
```

---

## Draft 7: Xác Nhận Khắc Phục Kỹ Thuật Hoặc Hoàn Tiền 100% Trong 7 Ngày
- **Draft ID:** `DRAFT-07-SUPPORT-AND-REFUND-RESOLUTION`
- **Trigger:** Gửi cho khách hàng sau khi đã xử lý xong sự cố kỹ thuật hoặc hoàn tất chuyển khoản hoàn tiền 100% trong vòng 7 ngày theo cam kết.
- **To:** `baviet0502@gmail.com`
- **Subject:** `[Agent Income Studio] Xác nhận hỗ trợ kỹ thuật / Hoàn tiền 100% đơn hàng (<MÃ_ĐƠN>)`
- **Body:**

```markdown
Chào <Tên khách hàng>,

Cảm ơn bạn đã phản hồi thẳng thắn cho **Agent Income Studio** về đơn hàng **<Tên gói>** (Mã giao dịch gốc: `<MÃ_GD_MB_BANK>`).

- **[Tùy chọn A — Đã khắc phục lỗi kỹ thuật]:** Mình vừa cập nhật và mở lại quyền tải bản mới nhất cho email của bạn tại `<LINK_GOOGLE_DRIVE_RIENG_TU>`. Bạn kiểm tra lại thao tác `<Mô tả thao tác>` xem đã hoạt động đúng ý chưa nhé.
- **[Tùy chọn B — Xác nhận hoàn tiền 100% theo cam kết 7 ngày]:** Mình đã thực hiện chuyển khoản hoàn lại đủ 100% số tiền **`<Số tiền> VNĐ`** về tài khoản `<Ngân hàng / 4 số cuối STK>` của bạn (Mã giao dịch hoàn tiền: `<MÃ_GD_HOÀN_TIỀN>`).

*(English summary: Your support fix / 100% 7-day refund of `<Amount>` for `<Product>` has been completed under reference `<REF_ID>`.)*

Bất kỳ lúc nào bạn vẫn có thể sử dụng miễn phí 3 công cụ web tại https://baviet0501-cyber.github.io/agent-income-studio/. Cảm ơn bạn đã góp ý giúp sản phẩm hoàn thiện hơn!

Trân trọng,
**Agent Income Studio**
Zalo: 0343814123 (https://zalo.me/0343814123) | Email: baviet0502@gmail.com
```
