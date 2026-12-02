# Tech to B2B

Agent nghiên cứu một chủ đề khoa học hoặc công nghệ, tìm một bước nghiệp vụ có thể cải thiện, rồi viết bản thảo giúp nhóm sản phẩm hoặc tư vấn quyết định có nên đề xuất pilot. Mỗi phương án nối **năng lực kỹ thuật → công việc cụ thể → phương án hiện tại → cách kiểm chứng lợi ích**.

Ca mẫu khảo sát chuyển đơn mua hàng PDF thành đơn bán nháp cho nhà phân phối linh kiện. Agent giữ phương án có người duyệt ở mức cần xác minh và loại phương án tự xác nhận đơn hàng vì vượt phạm vi thử ngoại tuyến.

## Chạy ngay với ca mẫu

Cần Python **3.11 trở lên**. Giải nén rồi mở terminal tại thư mục chứa `README.md`. CLI sử dụng thư viện chuẩn Python. Trên Windows, có thể thay `python` bằng `py -3` nếu đã cài Python Launcher.

```powershell
python -m tech_to_b2b validate --case examples/order-intake.json
python -m tech_to_b2b demo --out runs/demo
```

Demo phát lại dữ liệu và kết quả từng pha đã lưu, sau đó chạy kiểm tra tham chiếu, quy tắc quyết định và kết xuất như chế độ nghiên cứu. Demo chạy ngoại tuyến và cho kết quả lặp lại về nội dung. Mỗi lần chạy dùng một đường dẫn `--out` mới.

Có thể đọc ngay [bản thảo đã kết xuất từ ca mẫu](examples/solution-brief.md).

Ca thứ hai khảo sát [gợi ý tuyến giao hàng có khung giờ](examples/dispatch-planning.json). Biến thể giữ người điều phối duyệt được đánh giá để so trên dữ liệu lịch sử. Biến thể tự động ghi tuyến gặp ràng buộc của ca mô phỏng.

```powershell
python -m tech_to_b2b demo --case examples/dispatch-planning.json --out runs/dispatch-demo
```

## So sánh cách hiện tại, mua sẵn và tự xây

Chạy hai ví dụ ngoại tuyến bằng Python. Ví dụ đầu tiên chấm các phương án từ một bộ quan sát giả lập. Ví dụ thứ hai duyệt đúng bốn trạng thái của hai tấm ván dư để tính chi phí kỳ vọng.

```powershell
python -m tech_to_b2b compare --file examples/comparison.json
python examples/offcut_value.py
```

`compare` yêu cầu từng ca có kết quả của mọi phương án. Một ca cần cùng yêu cầu chất lượng, cùng phạm vi chi phí và cùng điều kiện đầu vào. Dùng `cost` cho vật liệu, thời gian quy đổi, phí theo lượt và công làm lại phát sinh trong từng ca. Nếu đưa phí cố định vào `fixed_cost`, dùng `volume` là sản lượng trong cùng kỳ và tránh tính trùng. `passed` ghi có đạt chuẩn đầu ra trên ca đó hay không. Giữ các ca không đạt trong tập đo. Chốt trước số ca tối thiểu, tỷ lệ lỗi tối đa và mức tiết kiệm đủ để đổi cách làm. Kết quả hướng dẫn lựa chọn trên bộ dữ liệu đã đo. Với bộ mô phỏng, kết quả chỉ có giá trị trong giả định.

Tài liệu khảo sát đi vào hai quyết định thật. Một là biết **tấm tích lạnh còn hấp thụ đủ nhiệt hay không** trước khi đóng thùng. Hai là **tấm ván dư nào đáng nhấc ra đo** trước khi báo giá. Mỗi hướng có phép thử trước khi xây, cách làm đang có để đối chứng và dấu hiệu nên dừng. [Hai cơ hội và các nhánh đã loại](docs/huong-dang-thu.md)

### Tệp trong bản thảo nghiên cứu

| Tệp | Nội dung |
|---|---|
| `solution-brief.md` | Bản thảo giải pháp, đối chứng, rủi ro, KPI, điều kiện đạt và dừng, đề xuất hiện tại. |
| `evidence.json` | Danh mục nguồn theo pha, kèm ID, URL, xuất xứ và đoạn trích hoặc tóm lược. |
| `run.json` | Kết quả từng pha, tham chiếu nguồn và quyết định theo từng phương án. |

## Nghiên cứu một chủ đề mới

`research` dùng dịch vụ mô hình hỗ trợ API Chat Completions và đầu ra JSON object. Đặt `OPENAI_API_KEY` trong môi trường shell, rồi chạy ví dụ sau với hai nguồn khởi đầu.

```powershell
python -m tech_to_b2b research `
  --topic "Đọc bảng và dòng hàng từ PO PDF" `
  --industry "Phân phối linh kiện công nghiệp" `
  --tech-url "https://github.com/docling-project/docling" `
  --business-url "https://signup.bizzi.vn/giai-phap-danh-cho-fmcg" `
  --out runs/order-intake-live
```

Thêm nhiều `--tech-url` hoặc `--business-url` để có nguồn độc lập. Có thể cấp `TAVILY_API_KEY` cho agent tìm thêm nguồn theo câu hỏi nghiên cứu. Các URL vẫn dùng được khi đã bật tìm kiếm. Khi chạy bằng `--case examples/order-intake.json`, ca đó cung cấp đề bài, tài liệu mồi và ghi chú. Mô hình tạo kết quả nghiên cứu mới cho từng pha.

Có thể lặp lại đợt tìm hiểu ván dư từ hai nguồn mồi dùng trong khảo sát.

```powershell
python -m tech_to_b2b research `
  --topic "Giá trị của phép đo khi quyết định dùng ván dư hay mua tấm mới" `
  --industry "Xưởng nội thất gia công theo đơn" `
  --tech-url "https://github.com/fontanf/packingsolver" `
  --business-url "https://docs.homag.cloud/docs/en/productionassist-cutting-tutorial-handling-of-offcuts" `
  --out runs/offcut-research
```

Lần lập kế hoạch thứ hai thu hẹp truy vấn doanh nghiệp dựa trên hồ sơ công nghệ. Với kết quả tìm kiếm, agent thử đọc nguồn gốc cho tối đa ba ứng viên đầu tiên mỗi pha và ghi rõ khi dùng đoạn trích tìm kiếm. GitHub hỗ trợ URL repo và URL file `/blob/`. Khi đọc được file qua API, kết quả gắn commit cụ thể. Dùng `--max-sources` để đổi giới hạn mặc định sáu nguồn mỗi pha.

Sau khi có căn cứ kỹ thuật và nghiệp vụ công khai, ba lượt gọi độc lập thử chuyển một nguyên lý từ lĩnh vực khác, dùng tín hiệu gián tiếp hoặc tận dụng tài nguyên bị bỏ đi. Mỗi lượt thấy cùng bộ tài liệu mồi và có thể bỏ qua đề xuất. Một lượt riêng đối chiếu giải pháp gần nhất theo quyết định, tín hiệu và cơ chế. Chỉ chuyển giả thuyết thành phương án mới khi có đoạn trích từ tài liệu gốc và một khác biệt có thể kiểm thử. Kết quả chưa đủ căn cứ vẫn xuất hiện trong bản thảo, cùng trường hợp đã có giải pháp tương tự. Các phương án thông thường tiếp tục được đánh giá ngay cả khi vòng này chưa tìm ra hướng mới.

`research` mặc định bật vòng tìm hướng. Với Tavily, mặc định thu tối đa hai tài liệu cho mỗi giả thuyết từ tối đa hai truy vấn. Dùng `--prior-art-sources 0` để chỉ phác thảo giả thuyết và giữ trạng thái chờ đối chiếu. Dùng `--no-discovery` để chạy luồng v0.2. Lượt tìm hướng chỉ dùng đề bài và nguồn được ghi là công khai. Khi có tìm kiếm, hãy giữ `topic`, `industry`, `market` và nội dung nguồn công khai ở mức được phép xuất hiện trong truy vấn. Đây là khảo sát có giới hạn về giải pháp gần nhất đã tìm thấy. Giá trị doanh nghiệp được đo riêng bằng `compare`, với phương án đang có, mua sẵn hoặc tự xây.

Thiết kế dùng cách tìm ý tưởng theo các khía cạnh khác nhau và đối chiếu tài liệu tương tự của Scideator. Nghiên cứu trên chuyên gia của AI-Researcher chỉ ra giới hạn về mức đa dạng và khả năng tự đánh giá của mô hình. Do đó repo giữ nguyên trích dẫn, trạng thái thiếu dữ kiện và phép thử đối chứng để người đọc kiểm tra được. [Scideator](https://arxiv.org/abs/2409.14634) · [AI-Researcher](https://github.com/NoviScl/AI-Researcher)

Khi có Tavily, sau phản biện đầu tiên agent tìm thêm tối đa hai nguồn về phương án có sẵn và hạn chế triển khai. Nó lưu truy vấn, nguồn mới và đánh giá trước đó trong bộ kết quả. `--challenge-sources 0` tắt lượt bổ sung. Có thể chọn 1–3 nguồn nếu muốn thay mức mặc định.

| Biến môi trường | Dùng để |
|---|---|
| `OPENAI_API_KEY` | Xác thực với dịch vụ mô hình tương thích. |
| `OPENAI_MODEL` | Chọn model. Giá trị mặc định là `gpt-4.1-mini`. |
| `OPENAI_BASE_URL` | Đổi địa chỉ gốc API mô hình. Giá trị mặc định là `https://api.openai.com/v1`. |
| `TAVILY_API_KEY` | Tìm nguồn web. Có thể bỏ qua nếu đã cung cấp nguồn cho cả hai pha. |
| `GITHUB_TOKEN` | Xác thực khi đọc dữ liệu GitHub qua API. Có thể bỏ qua với nguồn công khai trong hạn mức. |

Chế độ nghiên cứu gửi đề bài, trích đoạn nguồn, nội dung các pha và ghi chú khách hàng mà bạn cung cấp tới dịch vụ mô hình đã cấu hình. Chỉ đưa vào dữ liệu được phép chia sẻ với dịch vụ đó. Với paper hoặc tài liệu ở dạng PDF, ưu tiên URL trang tóm tắt, bản HTML, hoặc trích đoạn đã xác minh trong ca JSON.

## Quy trình và tiêu chí quyết định

| Pha | Bàn giao |
|---|---|
| Lập kế hoạch | Câu hỏi nghiên cứu, phạm vi, truy vấn theo pha và điều kiện dừng. |
| Nghiên cứu công nghệ | Cơ chế, đầu vào và đầu ra, điều kiện áp dụng, ca thất bại, quyền sử dụng và căn cứ. Agent đánh dấu phương án tái sử dụng triển khai hay chuyển nguyên lý. |
| Nghiên cứu doanh nghiệp | Phân khúc, người mua, người thao tác, các bước hiện tại, điểm nghẽn, dữ liệu sẵn có và công cụ thay thế. |
| Tạo phương án | Các bước mới, ngoại lệ, tích hợp, đối chứng, KPI, công thức chi phí và cách chạy thử. |
| Phản biện | Lập luận mạnh nhất chống lại từng phương án, yếu tố còn thiếu và bước kiểm chứng nên làm tiếp. |
| Kết xuất | Bản thảo dẫn về nguồn theo ID và kết luận bằng quy tắc rõ ràng. |

Mỗi phương án đi qua năm điều kiện gồm **người phụ trách**, **dữ liệu**, **baseline**, **quyền sử dụng** và **lợi thế cần kiểm chứng**. Dựa trên kết quả phản biện và thông tin khách hàng có cấu trúc, hệ thống đề xuất một trong ba hướng sau.

- **Đề xuất pilot** khi năm điều kiện có đoạn dẫn phù hợp, đánh giá và xác nhận gắn với đúng phiên bản phương án, cùng một phép thử có tập ca, đối chứng, đơn vị và ngưỡng số.
- **Xác minh thêm** khi nguồn thiếu, bằng chứng mâu thuẫn, phép thử chưa đủ hoặc các phương án có cùng mức căn cứ. Bản thảo ghi phép kiểm chứng tiếp theo.
- **Dừng** khi có xác nhận thất bại cho đúng phương án hoặc đoạn phản bác từ ràng buộc của chính dự án. Ví dụ, phạm vi thử chỉ cho phép đọc bản sao dữ liệu.

Khi tạo ca của mình, dùng `examples/order-intake.json` làm mẫu. `customer_inputs` cũ là bối cảnh nghiên cứu. Quyết định dùng `customer_scope` và `customer_attestations`. Ghi chú nghiên cứu có thể nằm trong `customer_notes`. Bằng chứng từ khách hoặc ràng buộc của dự án có thể để `url` rỗng, với `excerpt` và `provenance` ghi rõ nội dung và xuất xứ.

### Đánh giá lại một hồ sơ

1. Đặt `customer_scope` là mã ẩn danh của hồ sơ ngay từ phiên đầu. Mã này tham gia nhận dạng phương án.
2. Lưu `stages` từ `run.json` vào tệp ca. Dùng các nhóm nguồn từ `evidence.json`. Gộp `prior_art_sources` và `challenge_sources` nếu có vào nguồn doanh nghiệp và giữ nguyên ID.
3. Thêm nguồn loại `customer` vào `business_sources`. Với từng điều kiện cần xác nhận, thêm một mục vào `customer_attestations` gồm `proposal_sha256` từ `run.json`, `gate`, `state` là `confirmed` hoặc `failed`, `source_id`, và `quote` từ chính nguồn đó. Giữ nguyên nội dung phương án. Đổi nội dung hoặc mã khách sẽ cần xác nhận cho mã phương án mới.
4. Ghi quan hệ của nguồn với điều kiện trong `stages.review` khi có đánh giá từ người phụ trách. Dùng `grounding` như trong ca mẫu và giữ các đoạn phản bác nếu nguồn mâu thuẫn. Chạy lệnh sau để tính lại quyết định từ hồ sơ.

```powershell
python -m tech_to_b2b assess --case examples/order-intake.json --out runs/assessment
```

Bộ kiểm tra đối chiếu đoạn trích với nội dung đã lưu và kiểm tra phạm vi của xác nhận. Người đọc vẫn cần xem đoạn trích có đủ sức chứng minh kết luận trong thực tế hay không.

## Kiểm tra và tham khảo

```powershell
python -m unittest discover -s tests -v
```

Đọc [đối chiếu thiết kế với các repo tham chiếu](docs/research-references.md) và [kiểm toán bản đầu](docs/audit.md) để truy lại nguồn và ca tái hiện lỗi. Repo thu thập, phân tích và kết xuất bản thảo. Phần OCR, ERP và benchmark của ca mẫu là thiết kế phép thử trong bản thảo.
