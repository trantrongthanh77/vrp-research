# Lộ trình nghiên cứu VRP cho giao hàng liên tỉnh

[Trạng thái đến R12](status.md)

Bản đầu ngày 19/12/2026 · [Bối cảnh và ví dụ E00](../README.md)

**Câu hỏi xuyên suốt** — Với cùng đội xe, cùng đơn hàng và cùng thời gian tính, cần biết chi tiết mạng đường đến mức nào để ghép đúng chuyến? Khi đã có dữ liệu đủ tốt, thuật toán và kinh nghiệm con người mỗi bên còn cải thiện được bao nhiêu?

Thời gian 12–18 tháng là dự kiến cho dự án cá nhân làm bán thời gian. Có thể dừng sau bất kỳ chặng nào nếu đã trả lời được câu hỏi. [R0 đã hoàn thành trên dữ liệu giả lập](experiments/R0.md). [R1 đã đo trên bản đồ Việt Nam](experiments/R1.md). [Báo cáo R2–R7](experiments/R2-R7.md) và [lệnh tái lập](reproduce.md) ghi nhận vòng thử đầu tiên. Lịch bên dưới là dự kiến nghiên cứu sâu, không dùng thời gian chạy các ví dụ để thay cho kiểm chứng dài hạn.

### Trạng thái ngày 19/12/2026

| Gói | Đã có | Còn mở |
| --- | --- | --- |
| R2 | Playground chạy ngoại tuyến, hai ca E00, TP.HCM 18 đơn, so sánh E20, chứng minh tối ưu mẫu | Mở rộng bản đồ, nhập tùy ý, mô hình xe tải |
| R3 | Phân công ba cỡ xe, CP-SAT, thiếu xe, đường Pareto | Bảng giá thật và cửa sổ thời gian |
| R4 | Hai bài CVRPLIB, PyVRP, OR-Tools, ba khởi tạo và ALNS, hai seed chạy dài | Lặp lại trên bộ lớn, mô hình nhiều kho và lấy giao xen kẽ |
| R5 | Thử độ nhạy phí mở xe và tự chọn ba tham số | Kiểm tra trên ngày mới, chưa đủ căn cứ E52 |
| R6 | Đã có công cụ chọn ẩn tên và lưu phản hồi E60 | E61 và E62 cần dữ liệu người thật, chưa huấn luyện |
| R7 | Năm tình huống giả lập và gói chạy ngoại tuyến | Đo ngoài thực địa và lặp nhiều bộ độc lập |
| [R8](experiments/R8.md) | So sánh solver ở 200–1.000 điểm | Sáu cụm quá tách biệt |
| [R9](experiments/R9.md) | Kiểm tra ba cách khởi tạo | Các mẫu còn chồng lấn |
| [R10](experiments/R10.md) | Sáu phân bố địa lý và bản đồ vùng bao | Cần thêm mẫu độc lập |
| [R11](experiments/R11.md) | Đội hỗn hợp, tải kg và lít, xem từng xe, ghép một đơn | Đo thêm nhiều mẫu tải |
| [R12](experiments/R12.md) | Ghép nhiều đơn giảm chi phí 5/16 lượt | Hạn chế giờ làm và đo chuyến dài nhất |

## Kế hoạch R13–R18

Các vòng dưới đây chưa triển khai. Giữ lại nghiệm R11 và R12 để so sánh trên cùng bộ đơn. Trước khi mở rộng, cần biết một phương án tiết kiệm được bao nhiêu và tài xế nào phải làm việc lâu hơn.

| Vòng | Câu hỏi | Thử nghiệm và đầu ra |
|---|---|---|
| **R13 · Ca làm việc** | Có bao nhiêu tuyến chạy kịp ca? | Cộng thời gian lái, phục vụ và chờ. Đo tỷ lệ vượt ca, số phút vượt, p95 và chuyến dài nhất. So sánh trước và sau khi áp giới hạn ca. |
| **R14 · Độ gom cụm** | Xe nào đi vòng hoặc giao xen kẽ với xe khác? | Đo tỷ lệ điểm gần nhất đi cùng xe, giao cắt và độ chồng lấn địa bàn. Hiển thị ví dụ trên bản đồ, kiểm tra các ngoại lệ do sông và cầu. |
| **R15 · Đa mục tiêu** | Cần chi thêm bao nhiêu để tuyến dễ chạy hơn? | So sánh các phương án Pareto theo chi phí, thời lượng chuyến dài nhất và độ gom cụm. Giữ các ràng buộc tải và ca làm việc. |
| **R16 · Nhiều ngày độc lập** | Kết quả có ổn định khi đổi ngày giao? | Sinh mới vị trí và tải theo từng ngày. Chạy nhiều seed với cùng ngân sách, báo chênh lệch theo cặp, trung vị, p95 và tỷ lệ thất bại. |
| **R17 · Điều phối tương tác** | Con người sửa tuyến nào, vì sao? | Mở rộng đánh giá ẩn của R2. Lưu phương án trước và sau, thao tác chuyển đơn, lý do và chi phí thay đổi. Tách phản hồi thật đã ẩn danh khỏi dữ liệu mô phỏng. |
| **R18 · Học xếp hạng** | Có dự đoán được phương án điều phối sẽ chọn? | Khi đủ phản hồi, thử Learning to Rank trên các nghiệm hợp lệ. Tách ngày huấn luyện và kiểm thử, so với chọn theo chi phí, đo tỷ lệ được chọn và số lần cần sửa. |

### Bắt đầu buổi sau với R13

1. Đọc [kết quả R12](experiments/R12.md) và kiểm tra các tệp trong mục [trạng thái](status.md). Giữ nguyên 16 nghiệm R11 và kết quả R12.
2. Chấm lại từng chuyến S4 và S5 bằng thời gian OSRM, gồm chặng về kho. Thử các giả định phục vụ 5, 10 và 15 phút mỗi điểm với ca 8 và 10 giờ. Đây là tham số mô phỏng có thể thay đổi.
3. Hiển thị thời gian lái, phục vụ, chờ và vượt ca theo ID xe. Khi chưa có khung giờ giao thì thời gian chờ bằng 0. Kiểm tra xem ghép chuyến ở R12 có làm phát sinh xe vượt ca hay không.
4. Sau khi có mốc so sánh, chạy lại solver có giới hạn ca với cùng ngân sách. Chấm độc lập số đơn giao đủ, tải kg và lít, thời lượng và chi phí. Báo riêng trường hợp không tìm được nghiệm.


| Chặng | Thời gian dự kiến | Quyết định cần đưa ra | Bằng chứng để chuyển bước |
| --- | --- | --- | --- |
| R0 | Tuần 1–2 | Bộ chấm có đáng tin? | Đáp án chính xác, kiểm tra phương án sai |
| R1 | Tuần 3–6 | Nên dùng ma trận nào? | Chi phí sai quyết định và tài nguyên chạy |
| R2 | Tháng 2–3 | Vì sao xe đi kỳ? | Xem lại được từng chuyến và phép đổi đơn |
| R3 | Tháng 4–5 | Tối ưu tải và giá xe ra sao? | Đường đánh đổi chi phí, dịch vụ và địa bàn |
| R4 | Tháng 6–8 | Tìm kiếm sâu hơn có đáng không? | So sánh thuật toán cùng ngân sách |
| R5 | Tháng 9–10 | Có thể tự chọn tham số? | Kết quả trên ngày và vùng chưa dùng để chọn |
| R6 | Tháng 11–14 | Học được gì từ người sửa tuyến? | Thử nghiệm có đối chứng hoặc kết luận thiếu dữ liệu |
| R7 | Tháng 15–18 | Kết luận nào còn đúng khi điều kiện đổi? | Gói tái lập và báo cáo giới hạn |

## R0 · Một bài toán đủ nhỏ để biết chắc đáp án

**Hoàn thành ngày 19/12/2026.** Chạy `python -m vrp` tại gốc repo và kiểm tra bằng `python -m unittest -v`. [Báo cáo R0](experiments/R0.md) ghi phép tính tay, đối chứng độc lập và giới hạn.

- [x] Mô tả kho, điểm giao, mã đơn, kg, lít, mã xe, tải cho phép, quy định quay về kho và ma trận có hướng. Tách mã đơn khỏi mã địa điểm. Chốt cách làm tròn trước và sau phép cộng.
- [x] Viết bộ kiểm tra phương án độc lập với thuật toán. Trả lỗi kèm xe, đơn, chặng và lượng vượt giới hạn. Thử thiếu đơn, lặp đơn, quá tải thể tích dù còn kg, cặp bị ngắt đường và xe rỗng.
- [x] Duyệt mọi cách chia và thứ tự giao cho ca nhỏ. So sánh tổng tiền, km và các hạng mục riêng với kết quả tính tay. Lưu tất cả phương án đồng hạng.
- [x] Với E00, xác nhận ma trận phường chọn 618 km, chấm lại thành 636 km, tối ưu chi tiết 620 km. Với tải 550/450/500/500 kg theo thứ tự A-L, A-R, B-L, B-R, chỉ còn cách chia 636 km nếu bỏ qua tên xe.
- [x] Thêm E01 gồm đường một chiều và xe kết thúc tự do, E02 có hai điểm gần nhau cách sông, E03 có đơn đầy thùng nhưng nhẹ. Thử đổi thứ tự nhập liệu và đổi nhãn phường. Giá trị tối ưu chi tiết phải bất biến nếu mọi thông tin khác giữ nguyên.

**Bàn giao** — Bộ dữ liệu nhỏ, kiểm thử tự động, một lệnh chạy lại và bảng dự đoán so với kết quả. Nếu E00 sai, truy từng thành phần chi phí trước khi chạm đến thuật toán tìm kiếm.

## R1 · Đo cái giá của việc rút gọn bản đồ

**Hoàn thành ngày 19/12/2026.** [Báo cáo R1](experiments/R1.md) và [CSV](experiments/R1.csv) ghi nhận 13 đợt E10/E11, ba nhánh A/B/C và hai phép thử D ở 500 và 1.000 điểm. Giữ C làm bộ chấm cho R2. Sau khi chạy bộ thử, kiểm lại ngoại tuyến bằng `python -m experiments.verify_r1`.

Dựng OSRM theo [kế hoạch dữ liệu](../README.md). Bắt đầu với một kho giả lập ở Bình Dương, các điểm dọc trục miền Tây và một nhóm theo hướng Đồng Nai. Có thêm đối chứng nội thành đông điểm. Với bản đồ không có ranh giới phường phù hợp, dùng vùng giả lập có nhãn rõ ràng. Không suy kết quả về địa giới thật từ vùng tự tạo.

**E10.** Tạo các bộ 50, 200, 500 và 1.000 điểm, giữ cả số đơn lẫn số tọa độ duy nhất. Đo riêng thời gian chuẩn bị mạng đường một lần, tạo ma trận mỗi đợt, giải và chấm lại. Ghi RAM đỉnh, dung lượng lưu, số cặp không có đường và khoảng cách từ tọa độ đến điểm bám đường. Lưu phiên bản để chạy lại khi dữ liệu nguồn thay đổi.

**E11.** Giữ cố định thuật toán và ngân sách. Chỉ đổi thông tin khoảng cách cấp cho thuật toán.

| Nhánh | Đầu vào khi lập chuyến | Mục đích |
| --- | --- | --- |
| A | Đường chim bay theo mét | Mốc đơn giản |
| B | Một điểm đại diện đã công bố cho mỗi phường | Đo mất mát do gộp địa lý |
| C | Ma trận OSRM đầy đủ có hướng | Mốc đường bộ |
| D | Chọn ứng viên bằng ô địa lý, tính đường chi tiết trước khi quyết định | Chỉ thử khi C tốn tài nguyên đáng kể |

Chấm mọi đầu ra bằng C, kể cả A và B. C là mô hình tham chiếu, không đại diện tuyệt đối cho thời gian thực địa và không bảo đảm tìm được tuyến tối ưu. So sánh hai nhóm chuyến có cùng độ dài từ kho nhưng khác mật độ điểm cuối. Báo cả sai số trên đường trục và chi phí đổi quyết định sau ngã rẽ.

**Khi nào dừng** — Nếu C chạy vừa tài nguyên và thời gian mục tiêu, giữ C. Chỉ phát triển D khi tiết kiệm đo được đủ bù sai lệch và chi phí bảo trì. Nếu OSRM chọn đường sai qua cầu hoặc gắn điểm sai bờ sông, sửa dữ liệu thử trước khi đánh giá thuật toán.

## R2 · Mổ xẻ một chuyến trông bất thường

Dùng Python với [OR-Tools Routing](https://developers.google.com/optimization/routing/vrp) và một thuật toán đơn giản tự viết, chèn lần lượt vào vị trí ít phát sinh chi phí nhất. Cố định một kho, giao hàng thuần túy và cùng loại xe trong vòng đầu. Đối chiếu với vét cạn ở R0.

**E20.** Giữ cùng bộ đơn rồi mở dần quyền thay đổi. Đầu tiên tính lại tuyến hiện tại. Sau đó chỉ đổi thứ tự trong xe, tiếp đến cho chuyển một đơn, hoán đổi hai đơn, cuối cùng cho mở hoặc bỏ chuyến. Ghi mức cải thiện của từng bước và điều kiện nào cản trở. Cải thiện theo thứ tự này phụ thuộc điểm xuất phát, nên thử lại từ cả hai thuật toán.

**Playground đầu tiên.** Hiển thị hai phương án cạnh nhau trên bản đồ, vẽ đường từ dịch vụ Route, tô màu theo xe. Chọn một đơn để thấy ba vị trí chèn rẻ nhất, tải còn trống, thời gian đến và lý do vị trí khác không hợp lệ. Cho phép kéo thả, hoàn tác và lưu lần sửa. Đánh dấu đoạn dùng chung gần kho riêng với phần giao cuối tuyến.

**Nghiệm thu** — Tái hiện được E00 và ca đảo tải trên cùng giao diện. Với một chuyến bị nghi ngờ, xuất được bảng trước và sau, kể cả trường hợp “chưa tìm thấy cách sửa tốt hơn trong các phép đổi đã thử”.

## R3 · Tải trọng, đội xe và giá của một chuyến

**E30.** Thêm xe nhiều cỡ, thể tích, pallet và chi phí cố định. Thử đội xe dư, vừa đủ và thiếu. Tạo hai lô cùng tổng kg nhưng phân bố thể tích khác nhau. Kiểm tra chi phí mở xe độc lập với thứ tự xe đầu vào. Tách bài toán phân đơn bằng CP-SAT trên ca nhỏ để tìm giới hạn dưới số xe cần dùng khi tạm bỏ qua đường đi.

**E31.** Lập hai nhánh. Nhánh thứ nhất yêu cầu giao đủ, tìm tổng chi phí nhỏ nhất. Nhánh thứ hai cho phép báo đơn tồn khi không đủ nguồn lực, ưu tiên mức phục vụ đã công bố trước rồi mới xét tiền. So các phương án cùng mức phục vụ. Đo mức sử dụng từng xe theo kg, lít và pallet riêng, ghi cả phân bố thay vì chỉ báo trung bình.

**E32.** Với cùng mức phục vụ, cho phép chi phí cao hơn mốc tốt nhất tìm được lần lượt 0%, 1%, 3% và 5%. Các mức này chỉ dùng để khảo sát. Đo xem đổi lại giảm được bao nhiêu chuyến vòng, bao nhiêu lần chia vùng và bao nhiêu phút ở tuyến dài nhất. Thử phạt tách phường, phạt tách các điểm gần nhau theo thời gian đường bộ và không phạt. Một điểm ở xa nhưng nằm đúng đường phải là ca đối chứng.

**Bàn giao** — Một biểu đồ các phương án không bị phương án khác vượt trên mọi tiêu chí (Pareto), kèm ba chuyến minh họa đánh đổi. Chưa gộp thành một điểm số duy nhất nếu chưa giải thích được mỗi hệ số mua được gì.

## R4 · Tìm kiếm và phân rã bài toán

**E40.** So mốc R2 với [PyVRP](https://pyvrp.org/) trên phần ràng buộc cả hai cùng hỗ trợ. Dùng thêm các bộ CVRP công khai có nghiệm tốt đã công bố, kiểm tra quy tắc làm tròn, số xe và hàm mục tiêu trước khi so. Với nghiệm tốt đã biết, ghi khoảng cách tới mốc đó, chỉ ghi sai số tối ưu khi có chứng minh tối ưu.

**E41.** So ba cách khởi tạo cùng một bộ cải thiện tuyến, gồm chèn tham lam, gom cụm có giới hạn tải và ghép đơn thuận đường dựa trên chi phí đi vòng. Giữ một nhánh khóa cụm để đo giá trị của việc cho phép đổi xe.

**E42.** Tự triển khai [Adaptive Large Neighborhood Search](https://alns.readthedocs.io/en/latest/examples/capacitated_vehicle_routing_problem.html). Thử lấy ra các điểm ngẫu nhiên, điểm có chi phí tháo cao, đơn ở biên cụm hoặc cả một chuyến. Chèn lại theo giá rẻ nhất hoặc ưu tiên đơn có ít lựa chọn tốt. So chọn phép biến đổi ngẫu nhiên với chọn thích nghi. Tắt từng thành phần để đo đóng góp.

**Quyết định** — So chất lượng theo thời gian tại 1, 10, 30 và 120 giây, tính cả thời gian khởi tạo. Nếu một thư viện sẵn có tốt ngang bản tự viết, giữ thư viện cho ứng dụng và lưu bản tự viết như thí nghiệm. Chỉ mở rộng sang nhiều kho, nhiều điểm lấy và khung giờ lần lượt sau khi có ca kiểm riêng cho mỗi ràng buộc. Với lấy và giao xen kẽ, kiểm tra tải trên từng chặng.

## R5 · Tự chọn tham số

**E50.** Kiểm tra mỗi nút chỉnh bằng ca nhỏ mà nghiệm sẽ đổi khi vượt một giá trị đã biết. Tách chi phí kinh doanh khỏi tham số tìm kiếm. Đóng băng tiêu chí chấm trước khi thử tối ưu tự động.

**E51.** So mặc định, tìm ngẫu nhiên và Optuna với cùng tổng thời gian CPU. Tách theo ngày mô phỏng và vùng giao trước khi chọn tham số. Giữ riêng một vùng hoặc một hướng đường chưa thấy. Không chọn lại cấu hình dựa trên tập kiểm tra cuối.

**E52.** Chỉ thử mô hình chọn thuật toán theo mật độ điểm, tỷ lệ tải và độ phân tán hướng đi nếu từng nhóm thật sự có cấu hình thắng khác nhau. Tính cả chi phí chọn và trường hợp chọn nhầm. Giữ mặc định đơn giản nếu kết quả không ổn định.

## R6 · Học từ điều phối khi có bằng chứng

Từ R2, mỗi lần sửa có thể lưu mã tình huống, phương án được xem, thay đổi, lý do, ràng buộc bị thiếu, chênh lệch chi phí và lựa chọn cuối. Tách riêng phản hồi tự mô phỏng, phản hồi của người xây công cụ và phản hồi của điều phối viên có quyền chia sẻ dữ liệu. Dữ liệu mô phỏng chỉ giúp kiểm tra quy trình học.

**E60.** Cho người đánh giá xem hai phương án ẩn tên solver, đảo thứ tự ngẫu nhiên và cho phép chọn ngang nhau hoặc không đủ thông tin. Ghi cả đề xuất bị từ chối. Phân loại lỗi dữ liệu, quy tắc bắt buộc còn thiếu, sở thích mềm và lựa chọn do làm nhanh. Bổ sung các quy tắc rõ ràng vào mốc so sánh trước.

**E61.** Nếu còn đủ ví dụ độc lập, thử dự đoán hai điểm có nên đi cùng xe hoặc xếp hạng hai phương án bằng mô hình đơn giản rồi CatBoost. Chia tập theo nguyên ngày, tránh lấy cặp từ cùng chuyến cho cả huấn luyện và kiểm tra. So với quy tắc thuận đường và solver R4. Đọc [Learn-n-Route](https://arxiv.org/abs/2101.03936) để đối chiếu học thứ tự ghé điểm với giả thuyết học ghép xe.

**E62.** Dùng điểm học được để gợi ý phép đổi, bộ chấm kiểm lại tính hợp lệ. Đo thời gian chỉnh, số lần sửa, tỷ lệ chọn mù và chi phí sau chỉnh. Nếu thiếu dữ liệu người thật, ghi câu hỏi còn mở và chuyển sang R7. Có thể thử trợ lý ngôn ngữ giải thích kết quả từ số đo của bộ chấm, kiểm tra từng phát biểu bằng phép tính có thể chạy lại.

## R7 · Độ bền của kết luận và công bố kết quả

- Thử trên hướng đường mới, ngày cao điểm, thay đổi cơ cấu xe, cầu bị gián đoạn và thời gian phục vụ bất định. So lập lại toàn bộ với chỉ sửa vùng bị ảnh hưởng. Đo số khách bị đổi xe và độ trễ phát sinh.
- Chạy lại các kết luận chính từ môi trường sạch. Cung cấp bộ nhỏ chạy ngoại tuyến, danh sách nguồn, cách dựng dữ liệu lớn, cấu hình, giới hạn và kết quả âm. Không đưa địa chỉ riêng, lịch sử khách hàng hay dữ liệu nội bộ vào gói chia sẻ.
- Viết báo cáo theo ba câu hỏi đầu tài liệu. Với mỗi kết luận, chỉ rõ phạm vi dữ liệu, bằng chứng ngược lại và điều kiện cần kiểm tra lại. Quyết định khi đó nên tiếp tục nghiên cứu, phát triển công cụ điều phối hay dừng ở bộ benchmark.

## Quy ước cho mỗi lần thử

1. Ghi trước quyết định cần đưa ra, giả thuyết, phương án đối chứng, mức cải thiện đáng quan tâm và giới hạn tài nguyên. Thay một yếu tố mỗi lần nếu mục đích là tìm nguyên nhân.
2. Lưu mã phiên bản, trạng thái thay đổi cục bộ, môi trường, cấu hình xe và bản đồ, dữ liệu đầu vào, hạt giống, số luồng và thời gian. Dùng cùng bộ đơn cho các nhánh. Chạy lặp với thuật toán ngẫu nhiên, báo số mẫu, trung vị, p95 và chênh lệch theo từng bộ đơn. Với ít mẫu, đưa cả số liệu từng lần.
3. Chấm độc lập theo thứ tự tính hợp lệ, mức phục vụ, chi phí, rồi các chỉ số chẩn đoán. Báo riêng lỗi chạy, hết giờ, không tìm thấy nghiệm và trường hợp đã chứng minh vô nghiệm. Không bỏ các ca thất bại khỏi mẫu số.
4. Lưu đầu ra lớn tại `runs/` trên máy. Khi có kết quả đầu tiên, thêm bản tóm tắt đã loại thông tin riêng vào `docs/experiments/` và liên kết từ chặng tương ứng. Tách nhận định đo được khỏi diễn giải.

### Mẫu bàn giao một thí nghiệm

```markdown
# E__ · Câu hỏi và ngày chạy
- Quyết định cần đưa ra, giả thuyết và điều có thể bác bỏ nó
- Dữ liệu, số ca, phiên bản, lệnh tái lập và vị trí kết quả
- Mốc so sánh, biến duy nhất thay đổi và ngân sách
- Dự đoán trước khi chạy
- Kết quả đo, số ca lỗi, ngoại lệ và phản ví dụ
- Điều vẫn chưa biết
- Quyết định giữ, bỏ hoặc hoãn và điều kiện mở lại
- Việc nhỏ nhất cần làm tiếp
```
