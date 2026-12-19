# VRP Playground

[Trạng thái đến R12](docs/status.md) · [Kế hoạch R13–R18](docs/roadmap.md#kế-hoạch-r13r18)

> Hai xe cùng chạy 150 km từ kho đến một ngã rẽ. Điều gì quyết định xe nào nên rẽ trái, xe nào nên rẽ phải, và khi nào đáng để một xe chạy cả hai nhánh?

Ghi chú khởi đầu · 19/12/2026 · [Lộ trình nghiên cứu 12–18 tháng](docs/roadmap.md)

Đây là dự án cá nhân để nghiên cứu bài toán lập tuyến xe giao hàng (Vehicle Routing Problem, VRP) tại Việt Nam. Đích đầu tiên là giải thích được một chuyến trông vô lý trên bản đồ. Đích dài hạn là đề xuất được cách sửa, tính được cái giá của thay đổi và học từ những lần con người sửa tốt hơn máy.

## Mở Playground

Chạy `python playground.py` từ thư mục repo hoặc mở trực tiếp tệp [playground.py](playground.py). Nếu đã có máy chủ, mở [127.0.0.1:8766](http://127.0.0.1:8766/). Dùng `python -m vrp.r2` để chỉ bật máy chủ. Python 3.10 trở lên, không cần Docker, khóa API hay gói ngoài để xem và chỉnh các phương án mẫu.

- **Bắt đầu ở TP.HCM.** So sánh hai tuyến trên cùng bản đồ, chọn đơn để xem giờ đến và ba vị trí chèn rẻ nhất, kéo thả hoặc bấm mũi tên để chỉnh xe. Có thể hoàn tác, lưu trên máy và xuất CSV. Chọn E00 để thử đổi AR với BL.
- **Đội xe** hiển thị ví dụ sáu đơn có giới hạn cân, thể tích và pallet. **Đánh giá ẩn** ghi lựa chọn vào máy, chưa có mô hình học từ điều phối viên.
- [Báo cáo kết quả R2–R7](docs/experiments/R2-R7.md) · [Cách chạy lại nghiên cứu](docs/reproduce.md) · [Bằng chứng tối ưu 18 điểm](docs/experiments/evidence/certificate.json).
- Đơn, giá, sức chở và giờ giao là giả lập. Bản đồ và đường đi theo [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) trên dữ liệu ngày 18/12/2026, xử lý bằng OSRM theo cấu hình ô tô. Phạm vi hiển thị là vùng nhỏ quanh các đơn mẫu.

## Benchmark liên tỉnh

[Xem kết quả R8](docs/experiments/R8.md) · [So sánh theo mốc thời gian và chuyến dài nhất](docs/experiments/R8.html) · [CSV](docs/experiments/R8.csv). Thử PyVRP và các cấu hình OR-Tools trên 200, 500 và 1.000 điểm giao của R1, có và không cấp trước phương án khởi đầu.

## Các phép thử nền

- [R0 · Kiểm tra bộ chấm](docs/experiments/R0.md) dùng 10 biến thể từ bốn bài toán nhỏ, chạy ngoại tuyến bằng Python.
- [R1 · Thí nghiệm đường bộ Việt Nam](docs/experiments/R1.md) dùng OSRM trên Docker và các đơn giả lập. Chạy `python -m vrp.r1` sau khi dựng mạng đường theo hướng dẫn. Dữ liệu từ [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

Để chạy R0 và toàn bộ kiểm thử tại thư mục gốc, dùng Python 3.10 trở lên, không cần cài gói, Docker hay bản đồ.

```powershell
python -m vrp
python -m unittest -v
```

Lệnh đầu in bảng dự toán và kết quả chấm lại, lưu tất cả phương án đồng hạng vào `runs/r0.json`. Lệnh sau chạy kiểm thử. Muốn tự đổi đơn giữa các xe, xem [ví dụ chấm một phương án](docs/experiments/R0.md#chấm-thử-một-phương-án).

## 1. Câu chuyện từ 2023–2024

Trong dự án lập chuyến trước đây, các đơn thường đi xa. Việc thu thập khoảng cách đường bộ rất tốn công. Chọn một điểm đại diện cho mỗi phường giúp giảm số cặp cần tính. Sai số vài kilomet trên đường từ kho đến tỉnh có thể chấp nhận được.

Khi xem kết quả OR-Tools, đôi lúc có xe đi rất kỳ. Điều phối viên thường gom theo phường hoặc quận để xử lý nhanh. Thử làm giống họ là một cách tìm các đơn gần nhau. **Ranh giới phường chỉ là một tín hiệu.** Hai cửa hàng đối diện nhau qua đường có thể thuộc hai phường. Hai điểm cách nhau hàng chục kilomet lại có thể cùng nằm trên đường xe bắt buộc đi qua.

Các câu hỏi còn dang dở là cách chọn xe vừa tải, hạn chế tuyến vòng vèo, hiểu tác động của từng tham số và tận dụng kinh nghiệm điều phối. Hiện không có ma trận khoảng cách hay lịch sử điều phối cũ. Dự án này dùng dữ liệu công khai và tình huống tự tạo, tách biệt với mã nguồn, thông tin khách hàng và hạ tầng của công ty cũ.

## 2. Sai số nhỏ vẫn có thể đổi cách ghép xe

**E00 · Ví dụ tổng hợp, đơn vị km.** Đường hai chiều, chỉ có các đoạn vẽ dưới đây. Mỗi xe xuất phát từ kho K và quay lại K. Có hai xe 1.000 kg, bốn đơn nguyên kiện 500 kg, không có giới hạn nào khác. A và B là hai phường giả định, L và R chỉ hai nhánh.

```text
                     4 km       1 km
                 ┌──────── A-L ───── B-L
K ─── 150 km ─── J
                 └──────── A-R ───── B-R
                     4 km       1 km
```

Ma trận chi tiết dùng đường thật trên sơ đồ. Ma trận theo phường thay cả hai điểm A bằng A-L, cả hai điểm B bằng B-L. Cách chọn đại diện này là giả định của ví dụ. Mỗi xe phải giao đúng hai đơn nên chỉ có ba cách chia nếu bỏ qua tên xe. Đảo thứ tự hai điểm cho cùng quãng đường trong ví dụ đối xứng này.

| Hai cặp đơn | Dự toán theo phường | Chấm lại trên sơ đồ | Tổng km vượt phương án tốt nhất |
| --- | ---: | ---: | ---: |
| A-L với A-R, B-L với B-R | **618** | 316 + 320 = 636 | 16 |
| A-L với B-L, A-R với B-R | 620 | **310 + 310 = 620** | 0 |
| A-L với B-R, A-R với B-L | 620 | 318 + 318 = 636 | 16 |

Ví dụ, chuyến ghép hai đơn A phải đi 300 km đường chung và 2 × (4 + 4) km trên hai nhánh. Nếu chỉ dùng điểm đại diện, máy dự tính 300 + 2 × 4 km. Với cả đội, dự toán tiết kiệm 2 km lại khiến xe chạy thêm 16 km. Tính riêng phần sau ngã rẽ, hai xe chạy 36 km thay vì 20 km.

**Đổi một điều kiện.** Tăng A-L lên 550 kg và giảm A-R còn 450 kg. Hai cách ghép khác phường đều tạo một xe 1.050 kg. Lúc này đi cả hai nhánh là phương án hợp lệ duy nhất. Một tuyến trông xấu trên bản đồ có thể là quyết định đúng.

Ví dụ này minh họa một cơ chế gây sai lệch. Muốn biết nó xuất hiện thường xuyên đến đâu cần đo trên nhiều bộ đơn. Khi đánh giá hai thuật toán, luôn chấm lại cả hai trên cùng mạng đường chi tiết.

## 3. Điều rút ra khi đọc lại cách làm cũ

Các quan sát dưới đây đến từ việc đọc mã của luồng lập chuyến thủ công giai đoạn 2024. Chưa chạy lại với dữ liệu ngày đó, nên chưa thể quy nguyên nhân cho một chuyến cụ thể.

| Quan sát | Hệ quả cần thử lại |
| --- | --- |
| Chia xe theo ma trận phường, sau đó mới dùng tọa độ để sắp thứ tự giao trong từng xe | Tách lỗi **giao đơn cho sai xe** khỏi lỗi **đi sai thứ tự**. Cho phép đổi đơn giữa xe khi đã có chi phí chi tiết. |
| Trên 200 đơn, có bước gộp trước theo cặp phường lấy và giao | So 199, 200, 201 đơn, đảo thứ tự đầu vào và đo phần chất lượng mất đi khi khóa cụm. |
| Bước sắp thứ tự tính km dạng số thực rồi trả chi phí số nguyên | Hai chặng 50 m và 950 m đều có thể thành 0. Chuẩn hóa đơn vị trước khi làm tròn. |
| Có chỗ cộng thể tích khác thang đo và hệ số CBM truyền xuống chưa được đọc trong nhánh đã xem | Kiểm tra tổng trước và sau gộp. Đổi từng tham số trên ca có đáp án biết trước, ghi lại chi phí thực sự thay đổi. |
| Với tải tích lũy bắt đầu từ 0, phạt global span của tải làm tăng chi phí theo tải lớn nhất trên một xe | Có thể khuyến khích dàn hàng. Đo riêng tiền mở chuyến, mức sử dụng xe và giới hạn tải. |
| Chế độ gom cụm có tính chặng dài nhất và dùng finalizer. Trọng số truyền vào phần này chưa tham gia trực tiếp hàm mục tiêu | Kiểm tra mỗi thành phần chi phí bằng hai phương án đối chứng. Phân biệt chặng đường dài từ kho với chặng vòng giữa các khách. |

Tra cứu ngữ nghĩa [RoutingDimension](https://or-tools.github.io/docs/cpp/classoperations__research_1_1RoutingDimension.html) và [RoutingModel](https://or-tools.github.io/docs/cpp/classoperations__research_1_1RoutingModel.html). Phạt tách phường bằng `AddSoftSameVehicleConstraint` là một phương án đối chứng đáng thử ở E00.

## 4. Mô hình muốn kiểm chứng

- **Điều kiện bắt buộc.** Mỗi đơn bắt buộc được giao đúng một lần. Kiểm tra riêng kg, thể tích, pallet, số điểm dừng, giờ nhận và đường xe được phép đi khi có dữ liệu. Báo rõ đơn chưa xếp và nguyên nhân đã xác minh. Hết thời gian tìm kiếm chưa chứng minh bài toán vô nghiệm.
- **Chi phí kinh doanh.** Tách tiền mở từng loại xe, quãng đường, thời gian làm việc và phụ phí. Khi thiếu bảng giá, công bố giả định rồi so độ nhạy. Xe đầy thùng ở 60% tải kg vẫn có thể được dùng tốt.
- **Thuận đường.** Chèn B giữa A và C làm tăng quãng đường `d(A,B) + d(B,C) − d(A,C)`. Tìm vị trí chèn tốt nhất còn hợp lệ. Khi chuyển đơn, trừ cả phần tiết kiệm bên xe nhả đơn và tính lại tiền mở xe, thời gian phục vụ, giờ đến. Với xe kết thúc tự do, thêm điểm cuối chỉ phát sinh chặng đi tới đó.
- **Địa bàn.** Đếm số xe cùng ghé một vùng và đo các đơn ở xa phần còn lại của chuyến. Cho phép dùng chung đường trục. Đánh giá tác động của từng tiêu chí lên chi phí trước khi đưa vào hàm mục tiêu.
- **Phản hồi.** Cho điều phối viên kéo thả đơn, xem ngay chênh lệch và lưu lý do. Phân biệt kinh nghiệm về giờ nhận hàng, đường cấm, khách khó giao với thao tác gom nhanh theo thói quen.

## 5. Làm lại dữ liệu khoảng cách

1. Sinh các địa chỉ giả lập có tọa độ, kho, đơn và đội xe theo hạt giống cố định. Thử cả đường dài, nội thành và hỗn hợp. Nhiều đơn một địa chỉ có thể dùng chung hàng trong ma trận nhưng vẫn giữ từng đơn để xét tải và điều kiện giao.
2. Tải [dữ liệu Việt Nam từ Geofabrik](https://download.geofabrik.de/asia/vietnam.html), ghi phiên bản và mã kiểm tra tệp. Có thể chọn bản năm 2024 để nghiên cứu lịch sử. Bản đồ đó không phục dựng được vận tốc và tình trạng giao thông ngày cũ. Ghi công [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) trên sản phẩm dùng dữ liệu.
3. Chạy [OSRM cục bộ](https://github.com/Project-OSRM/osrm-backend#quick-start). Dùng [Table](https://project-osrm.org/docs/v5.24.0/api/#table-service) cho các điểm trong đợt, chia khối nguồn và đích khi cần. Lưu mét và giây theo từng chiều của tuyến nhanh nhất theo cấu hình. Dùng Route để xem đường xe chạy. Kiểm tra điểm bị gắn nhầm đường, cặp không đến được và lối qua sông. Không đổi giá trị thiếu thành 0.
4. Đo thời gian tính ma trận đầy đủ trước. Nếu đây là nút thắt, thử ô H3 hoặc điểm đại diện để tìm ứng viên rồi tính lại các chặng có thể đổi quyết định. Khóa bộ nhớ đệm gồm phiên bản bản đồ, cấu hình xe, điểm đi và điểm đến có thứ tự. Đo cả khi bộ nhớ đệm trống và khi dùng lại.
5. Đối chiếu riêng đường chim bay, phường, đường bộ chi tiết và cách kết hợp. Cấu hình ô tô ban đầu chỉ phục vụ mô phỏng. Đường cấm tải theo giờ, giới hạn cầu và thời gian kẹt xe cần nguồn kiểm chứng riêng.

## 6. Khi nào mới cần AI?

Hãy thử trả lời được câu “Chuyển đơn này sang xe bên cạnh có lợi gì, và vì sao máy chưa làm?” bằng cách tính lại hai tuyến. Nếu một quy tắc đã biết giải thích được quyết định, đưa nó vào mô hình. Khi còn những lựa chọn lặp lại khó giải thích, mới thử học từ cặp phương án trước và sau chỉnh sửa.

Tối ưu tham số, học sở thích điều phối và dùng mô hình ngôn ngữ giải thích kết quả là ba thí nghiệm riêng. [Roadmap](docs/roadmap.md) nêu dữ liệu cần có, cách so sánh và điều kiện dừng từng hướng.

[R9 · So sánh ba cách khởi tạo PyVRP trên 5 mẫu liên tỉnh](docs/experiments/R9.md)

[R10 · Sáu phân bố địa lý, vùng bao và chặng giữa khách](docs/experiments/R10.md) · [Bản đồ ngoại tuyến](docs/experiments/R10.html)

[R11 · Tải từng xe và thử ghép đơn](docs/experiments/R11.md) · [Bản đồ](docs/experiments/R11.html)

[R12 · Ghép nhiều đơn](docs/experiments/R12.md) · [So sánh trước và sau](docs/experiments/R12.html)
