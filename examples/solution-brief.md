# Tạo đơn bán nháp và chuyển ngoại lệ cho người duyệt

**Quyết định đề xuất — Xác minh thêm**

> Bản mẫu chạy lại dữ liệu kèm repo. Thông tin doanh nghiệp và mục tiêu thử là giả thuyết minh họa.

Nhân viên kiểm tra dòng có ngoại lệ trên bản nháp thay cho việc tự gõ toàn bộ chứng từ.

## Câu hỏi và phạm vi

- **Câu hỏi** — Một nhà phân phối linh kiện có PO gửi bằng PDF nên mua giải pháp có sẵn hay thử luồng tạo đơn bán nháp có duyệt ngoại lệ?
- **Phạm vi** — Khảo sát từ lúc nhận PO qua email đến lúc có bản nháp đối chiếu được. Thiết kế pilot ngoại tuyến, dùng dữ liệu đã được phép và giữ hệ thống ERP vận hành ngoài phạm vi thử.
- **Điều kiện dừng nghiên cứu** — Dừng phương án xây nếu công cụ đang dùng đáp ứng tiêu chí nghiệm thu với tổng chi phí thấp hơn. · Hoãn đánh giá khi chưa có người phụ trách, quyền dùng PO mẫu hoặc số đo thao tác hiện tại.

## Năng lực kỹ thuật

### T1 · Trích dòng hàng từ PO PDF

- **Cơ chế** — Dùng cấu trúc bố cục và bảng để tìm dòng hàng. Chuyển trang dạng ảnh qua OCR khi không có lớp chữ đáng tin cậy. [S1](https://github.com/docling-project/docling) [S2](https://github.com/PaddlePaddle/PaddleOCR)
- **Đầu vào và đầu ra** — PO PDF hoặc ảnh scan · Lược đồ trường cần trích → Trường ứng viên có tham chiếu trang hoặc vùng · Lý do cần đối chiếu thủ công
- **Điều kiện áp dụng** — Có tập PO mẫu bao phủ nhiều mẫu bảng · Có chuẩn hóa dấu thập phân, mã hàng và đơn vị tính
- **Lỗi cần thử** — Mất liên kết giữa mã hàng và dòng khi bảng kéo sang trang · Nhầm mã ký tự gần giống hoặc số lượng trên scan mờ
- **Quyền sử dụng** — Kiểm tra điều khoản cụ thể ở phiên bản sẽ dùng, gồm code OCR, weights, dữ liệu mẫu và các dependency.
- **Cách dùng và mức bằng chứng** — Tái sử dụng triển khai. Theo nguồn công bố.

### T2 · Đối chứng nhiều phương án trên cùng tập PO

- **Cơ chế** — Cố định bộ chứng từ, đáp án và cách đo. Đối chiếu chất lượng theo từng loại tài liệu, thời gian và chi phí. [S3](https://github.com/aws-samples/sample-agentic-idp-evaluation-framework)
- **Đầu vào và đầu ra** — Tập PO chuẩn đã được phép dùng · Đáp án do người nhập đơn xác nhận · Các lựa chọn chuẩn hóa để so → Kết quả theo mẫu PO · Thống kê lỗi, chi phí và thời gian
- **Điều kiện áp dụng** — Các phương án xem cùng dữ liệu · Đáp án và tiêu chí nghiệm thu được chốt trước
- **Lỗi cần thử** — Dùng bộ tài liệu đã chỉnh riêng cho một phương án · Chỉ đo độ đúng từng ô và bỏ sót độ đúng toàn đơn
- **Quyền sử dụng** — Vận dụng cách thiết kế phép thử. Nếu dùng phần mềm hoặc dịch vụ tham chiếu, kiểm tra điều khoản của thành phần được chọn.
- **Cách dùng và mức bằng chứng** — Chuyển nguyên lý. Theo nguồn công bố.

- **Còn thiếu** — Chưa đo chất lượng trên PO linh kiện tiếng Việt · Chưa rõ tải tài liệu và mức độ đa dạng mẫu của khách mục tiêu

## Quy trình doanh nghiệp hiện tại

### B1 · Giả thuyết về nhà phân phối linh kiện công nghiệp có giao dịch B2B tại Việt Nam

- **Vấn đề** — Cần kiểm tra số giờ thực tế dành cho mã riêng của khách, quy đổi đơn vị và bản sửa PO. Case công khai cho thấy có quy trình nhập tay tương tự trong phân phối. [S4](https://signup.bizzi.vn/giai-phap-danh-cho-fmcg) [S5](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/edi.html) [S6](https://conexiom.com/case-studies/adi-global-distribution-helps-improve-sales-effectiveness-with-conexiom) `S7`
- **Người mua và người thao tác** — Giả thuyết về trưởng vận hành đơn hàng hoặc người duyệt ngân sách triển khai ERP / Giả thuyết về nhân viên tiếp nhận và đối chiếu đơn
- **Các bước hiện tại** — Nhận PO qua email → Đọc hoặc nhập lại các dòng hàng → Đối chiếu mã, đơn vị và giá với ERP → Xử lý đơn thiếu thông tin hoặc gửi lại
- **Dữ liệu để hỏi** — Chưa có dữ liệu.
- **Mốc so sánh** — Chưa đo. Cần đo thời gian thao tác và tìm tỷ lệ đơn cần sửa trong quy trình hiện tại.
- **Lựa chọn có sẵn** — Nhập tay có danh mục đối chiếu · EDI nếu bên mua hỗ trợ · Giải pháp nhập đơn sẵn có như Bizzi hoặc Conexiom
- **Trạng thái và dữ kiện còn thiếu** — Giả thuyết cần kiểm tra với khách hàng. Ai chịu trách nhiệm và duyệt chi phí tại một doanh nghiệp cụ thể? · Khách có thể cung cấp PO mẫu, danh mục SKU và nhật ký bản sửa không? · Tần suất lỗi nào đủ lớn để đáng thử?

- **Còn thiếu** — Chưa có phỏng vấn, SOP hay log từ khách hàng mục tiêu · Chưa có báo giá hoặc kết quả thử công cụ hiện hữu trên cùng bộ PO

## Phương án và phép thử

### O1 · Tạo đơn bán nháp và chuyển ngoại lệ cho người duyệt · Xác minh thêm

- **Thay đổi nghiệp vụ** — Nhân viên kiểm tra dòng có ngoại lệ trên bản nháp thay cho việc tự gõ toàn bộ chứng từ. [S1](https://github.com/docling-project/docling) [S2](https://github.com/PaddlePaddle/PaddleOCR) [S3](https://github.com/aws-samples/sample-agentic-idp-evaluation-framework) [S4](https://signup.bizzi.vn/giai-phap-danh-cho-fmcg) [S5](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/edi.html) [S6](https://conexiom.com/case-studies/adi-global-distribution-helps-improve-sales-effectiveness-with-conexiom)
- **Căn cứ kỹ thuật và nghiệp vụ** — T1, T2 → B1
- **Luồng đề xuất** — Nhận PO mẫu và nhận biết PO gửi lại → Trích trường và dòng hàng kèm vùng đối chiếu → Áp danh mục khách, SKU, đơn vị quy đổi và giá → Người phụ trách duyệt ngoại lệ → Xuất JSON hoặc CSV nháp để đối chiếu
- **Xử lý ngoại lệ** — Có bản sửa cùng mã PO · SKU chưa có trong bảng mapping · Đơn vị hoặc quy cách thiếu · Giá khác bảng giá cho phép · Dòng hàng bị tách qua nhiều trang
- **Điểm tích hợp** — Pilot xuất bản nháp JSON hoặc CSV. Dùng bản sao danh mục đã được phép và đối chiếu với kết quả nhập chuẩn.
- **So với** — Đo cách nhập hiện tại và cấu hình thử một công cụ mua sẵn trên cùng tập PO.
- **KPI và cách đo** — Phút thao tác trung vị mỗi PO gồm thời gian duyệt · Tỷ lệ đơn đúng tất cả trường trọng yếu · Tỷ lệ bản sửa hoặc trùng được phát hiện · Chi phí xử lý và duy trì trên mỗi PO
- **Giả định chi phí** — Giả định công thức lợi ích tháng = số PO đủ điều kiện × số phút tiết kiệm trung bình mỗi PO ÷ 60 × đơn giá giờ vận hành · Khấu trừ phí OCR hoặc mô hình, công hiệu chỉnh danh mục và chi phí tích hợp · Chưa có số liệu khách hàng để tính thành tiền
- **Thiết kế pilot** — Lấy mẫu đã ẩn thông tin nhạy cảm, chia theo mẫu và phiên bản PO. Dùng đáp án do người nhập đơn xác nhận. Chốt tiêu chí trước khi chạy và để cùng một người duyệt ngoại lệ của các phương án.
- **Điều kiện dừng** — Dừng xây riêng nếu công cụ có sẵn đạt cùng yêu cầu trên dữ liệu thử và có tổng chi phí triển khai, vận hành thấp hơn.
- **Phản biện mạnh nhất** — Bizzi đã mô tả các tính năng đọc PO và khớp SKU. Với khách có XML phù hợp, EDI có thể giải quyết luồng chính đơn giản hơn. [S3](https://github.com/aws-samples/sample-agentic-idp-evaluation-framework) [S4](https://signup.bizzi.vn/giai-phap-danh-cho-fmcg) [S5](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/edi.html) [S6](https://conexiom.com/case-studies/adi-global-distribution-helps-improve-sales-effectiveness-with-conexiom)
- **Lý do đánh giá** — Có tín hiệu công khai về bài toán và giải pháp cùng loại · Chưa có khách, dữ liệu hay số đo xác nhận cơ hội hẹp
- **Dữ kiện có thể đổi quyết định** — Ai có quyền quyết định và cho phép đo? · Bước nghiệp vụ nào gây nhiều thao tác sửa lại nhất? · Công cụ sẵn có xử lý quy đổi đơn vị và bản sửa trên mẫu thực tế tốt đến đâu?
- **Bước xác minh tiếp theo** — Chốt một cuộc trao đổi với trưởng vận hành để xin PO và kết quả nhập mẫu đã được phép. Sau đó bấm giờ cách hiện tại và so hành vi của phương án nháp với một add-on trên cùng tập.
- **Tập ca đối chứng** — PO PDF có bản ghi chuẩn, gồm bản scan, PO sửa và khách dùng mã SKU riêng.
- **Phương án đối chứng** — Cách nhập hiện tại và add-on ERP trên cùng các PO đủ điều kiện.
- **Ngưỡng nghiệm thu đề xuất** — Giảm thời gian thao tác trung vị tính cả duyệt ngoại lệ — ít nhất 30 %.

| Điều kiện | Trạng thái | Căn cứ |
|---|---|---|
| Người phụ trách | Cần xác minh | Cần xác minh điều kiện này. |
| Dữ liệu thử | Cần xác minh | Cần xác minh điều kiện này. |
| Mốc so sánh | Cần xác minh | Cần xác minh điều kiện này. |
| Quyền sử dụng | Cần xác minh | Cần xác minh điều kiện này. |
| Lợi thế so với lựa chọn hiện tại | Cần xác minh | Cần xác minh điều kiện này. |


### O2 · Tự xác nhận toàn bộ đơn ngay sau OCR · Dừng phương án

- **Thay đổi nghiệp vụ** — Dùng đầu ra OCR để tự xác nhận đơn bán, kể cả đơn có trường cần đối chiếu. [S1](https://github.com/docling-project/docling) [S2](https://github.com/PaddlePaddle/PaddleOCR) [S5](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/edi.html)
- **Căn cứ kỹ thuật và nghiệp vụ** — T1 → B1
- **Luồng đề xuất** — Tiếp nhận bản scan → Ghép trường theo giá trị đọc được → Tự xác nhận đơn vào hệ thống bán
- **Xử lý ngoại lệ** — Số lượng hoặc SKU mơ hồ đi tiếp mà chưa có lớp duyệt · Đơn sửa có thể trùng đơn đã xác nhận
- **Điểm tích hợp** — Cần quyền ghi và xác nhận vào ERP. Thiết kế này nằm ngoài phạm vi pilot ngoại tuyến đã đặt.
- **So với** — So với luồng tạo nháp có người duyệt và tùy chọn EDI cho chứng từ chuẩn.
- **KPI và cách đo** — Tỷ lệ đơn xác nhận sai trường trọng yếu · Số sự cố chuyển xuống kho hoặc giao vận · Thời gian điều chỉnh đơn lỗi
- **Giả định chi phí** — Cần ước lượng cả công hoàn tác và xử lý đơn lỗi; chưa có dữ liệu để định lượng
- **Thiết kế pilot** — Chỉ có thể mô phỏng trên bản sao dữ liệu để quan sát hậu quả của việc thiếu bước duyệt.
- **Điều kiện dừng** — Loại khỏi pilot hiện tại vì đặt hành động xác nhận vượt ngoài phạm vi và thiếu đường xử lý sai lệch.
- **Phản biện mạnh nhất** — Xác nhận đơn sau OCR có thể biến một lỗi đọc hoặc quy đổi thành lỗi đặt hàng. Thiết kế không có điểm kiểm tra trước tác động xuống ERP. [S1](https://github.com/docling-project/docling) [S2](https://github.com/PaddlePaddle/PaddleOCR) [S5](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/edi.html) `S7`
- **Lý do đánh giá** — Phạm vi đề bài chỉ cho phép thử ngoại tuyến · Hành động xác nhận trong ERP vượt phạm vi đã đặt
- **Dữ kiện có thể đổi quyết định** — Mức độ lỗi trên tập PO thực tế chưa được đo
- **Bước xác minh tiếp theo** — Khi có quyền dữ liệu, chạy mô phỏng chứng từ trùng, bản sửa và quy cách mơ hồ trên dữ liệu mẫu để định lượng lỗi lọt.
- **Thiết kế phép thử** — Cần thống nhất tập ca, phương án đối chứng, phép đo và ngưỡng trước khi đề xuất pilot.

| Điều kiện | Trạng thái | Căn cứ |
|---|---|---|
| Người phụ trách | Cần xác minh | Cần xác minh điều kiện này. |
| Dữ liệu thử | Cần xác minh | Cần xác minh điều kiện này. |
| Mốc so sánh | Cần xác minh | Cần xác minh điều kiện này. |
| Quyền sử dụng | Không đạt | Có đoạn dẫn từ ràng buộc của vấn đề đang xét. |
| Lợi thế so với lựa chọn hiện tại | Cần xác minh | Cần xác minh điều kiện này. |

- **Quyền sử dụng** — Đoạn nguồn được đánh giá là phản bác — “Tài khoản thử không có quyền xác nhận đơn bán trực tiếp trong ERP.” `S7`

## Nguồn đã lưu

- [S1 · Docling — xử lý tài liệu và cấu trúc bảng](https://github.com/docling-project/docling) — Tóm lược tài liệu dự án công khai được lưu trong demo.
- [S2 · PaddleOCR — OCR ảnh và tài liệu PDF](https://github.com/PaddlePaddle/PaddleOCR) — Tóm lược tài liệu dự án công khai được lưu trong demo.
- [S3 · AWS ONE IDP — framework đánh giá xử lý tài liệu](https://github.com/aws-samples/sample-agentic-idp-evaluation-framework) — Tóm lược tài liệu dự án công khai được lưu trong demo.
- [S4 · Bizzi — tiếp nhận đơn mua hàng trong kênh phân phối FMCG](https://signup.bizzi.vn/giai-phap-danh-cho-fmcg) — Tóm lược trang giải pháp của nhà cung cấp được lưu trong demo.
- [S5 · Odoo 19 — nhập đơn mua vào bán hàng qua EDI](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/edi.html) — Tóm lược tài liệu nhà cung cấp được lưu trong demo.
- [S6 · Conexiom — ca triển khai cho ADI Global Distribution](https://conexiom.com/case-studies/adi-global-distribution-helps-improve-sales-effectiveness-with-conexiom) — Tóm lược case study công khai do nhà cung cấp viết, được lưu trong demo.
- S7 · Ràng buộc thử nghiệm của ca minh họa — Quy định được đặt cho ca mô phỏng, không phải xác nhận của khách hàng thật.

Xem `evidence.json` để đọc đoạn nguồn và `run.json` để kiểm tra kết quả từng bước.
