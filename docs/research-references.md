# Nguồn tham chiếu thiết kế

Tech to B2B dùng quy trình và cấu trúc bằng chứng của các dự án dưới đây làm nguồn thiết kế. Các repo tham chiếu có giấy phép và điều kiện riêng. Ca mẫu dùng tóm lược tài liệu công khai để khảo sát một thị trường giả định.

| Tham chiếu | Cơ chế tham khảo | Cách dùng trong repo này |
|---|---|---|
| [agent-planning-patent](https://github.com/Dan-T24n/agent-planning-patent) | Chia nghiên cứu công nghệ, nghiên cứu thị trường, tạo concept và đánh giá concept. | Tách hồ sơ năng lực khỏi hồ sơ doanh nghiệp rồi ghép chúng bằng tham chiếu có cấu trúc. |
| [Trinno](https://github.com/open1s/trinno) | Dùng TRIZ và vòng giả thuyết → thực hiện → đánh giá trong nghiên cứu công nghệ. | Ghi cơ chế và điều kiện áp dụng để phân biệt dùng công cụ sẵn với chuyển nguyên lý sang lĩnh vực mới. |
| [ARA Labs — artifact compiler](https://github.com/ARA-Labs/Agent-Native-Research-Artifact/blob/main/skills/compiler/SKILL.md) | Tổ chức paper, mã, log và ghi chú theo mệnh đề, phương pháp và bằng chứng. | Gắn hồ sơ năng lực, vấn đề, phương án và phản biện vào danh mục nguồn ổn định bằng ID. |
| [Open Deep Research — điều phối viên](https://github.com/langchain-ai/open_deep_research/blob/main/src/open_deep_research/deep_researcher.py) | Lập brief, chia câu hỏi nghiên cứu rồi tổng hợp. | Sinh truy vấn theo pha và bàn giao kết quả cấu trúc cho bước kế tiếp. |
| [Opportunity Radar — mã chấm điểm](https://github.com/wushidiguo/opportunity-radar/blob/main/src/score.mjs) | Khai thác tín hiệu repo và vấn đề báo cáo để phát hiện cơ hội. | Dùng tín hiệu công khai để hình thành câu hỏi. Điều kiện đề xuất pilot cần thông tin trực tiếp của khách. |
| [Business Idea Multi-Agent](https://github.com/rhofkens/business-idea-multi-agent) | Tìm đối thủ, phản biện và tổng hợp thành đề xuất. | Bắt buộc có phương án hiện tại hoặc mua sẵn và lập luận mạnh nhất chống lại mỗi phương án. |
| [ideate-skill — định dạng bản thảo](https://github.com/nelsonwerd/ideate-skill/blob/main/ideate/SKILL.md) | Kết tinh một concept với tiêu chí thành công và điều kiện dừng. | Bản thảo thống nhất format, ghi điều kiện dừng và khuyến nghị có trạng thái. |
| [AWS ONE IDP](https://github.com/aws-samples/sample-agentic-idp-evaluation-framework) | Đối chiếu nhiều cách xử lý tài liệu dựa trên đầu ra, chi phí và độ trễ. | Ca PO dùng cùng bộ tài liệu, đáp án chốt trước và chi phí trên từng thao tác để thiết kế phép thử. |

Phương pháp thiết kế theo tương đồng hỗ trợ bước chuyển nguyên lý. Thang đánh giá khả năng tiếp nhận hỗ trợ bước thẩm định phương án với khách hàng. [Function-Based Design-by-Analogy](https://dspace.mit.edu/entities/publication/fb9994e2-5cc1-4045-81f4-b4f65105950a) · [Adoption Readiness Levels của Bộ Năng lượng Hoa Kỳ](https://www.energy.gov/technologycommercialization/adoption-readiness-levels-arl-framework)

## Nguồn cho ca PO thành đơn bán nháp

- Công cụ đọc cấu trúc PDF và OCR để đề xuất bước trích dòng hàng. [Docling](https://github.com/docling-project/docling) · [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR)
- Sản phẩm đã có luồng liên quan tại Việt Nam để đối chiếu với phương án xây riêng. [Bizzi](https://signup.bizzi.vn/giai-phap-danh-cho-fmcg)
- Luồng nhập đơn chuẩn XML sẵn có để đối chiếu khi bên mua và bên bán có thể trao đổi EDI. [Odoo 19 EDI](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/edi.html)
- Ca triển khai trong ngành phân phối để phát triển câu hỏi phỏng vấn. Đây là case do nhà cung cấp công bố. [Conexiom và ADI Global Distribution](https://conexiom.com/case-studies/adi-global-distribution-helps-improve-sales-effectiveness-with-conexiom)
