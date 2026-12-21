# Trạng thái VRP Playground · 20/12/2026

Đã hoàn thành vòng thử nghiệm đến **R12**. Xem [báo cáo R12](http://127.0.0.1:8767/R12.html) hoặc [bảng tải R11](http://127.0.0.1:8767/R11.html#payload). Chọn S5 rồi bấm “Xem trước và sau khi ghép” để mở lại ví dụ đơn #62.

## Tiếp tục R13

Xem [ba hướng nghiên cứu](roadmap.md#three-tracks) và [kế hoạch R13–R18](roadmap.md#a-applied-optimization). Đã chấm thời lượng các tuyến R11 và R12 trên S4, S5, xem [R13](experiments/R13.md). Đã giải lại với giới hạn ca cứng. Bước tiếp theo là lặp nhiều seed, so sánh cùng thời gian với R12, rồi thêm cửa sổ giờ giao.

Nhánh chính là `master`. Các thư mục `runs/`, `cache/`, `data/` và `.venv/` chỉ có trên máy chạy nghiên cứu. Nếu mới clone, có thể xem ngay báo cáo HTML đã lưu. Để tính lại cần chuẩn bị dữ liệu đầu vào và môi trường theo [hướng dẫn](reproduce.md).

Chạy từ thư mục gốc để mở báo cáo R8, R10, R11 và R12 trên cổng 8767. [Playground R2](http://127.0.0.1:8766/) chạy riêng bằng `python playground.py`.

~~~powershell
python -m http.server 8767 --bind 127.0.0.1 --directory docs/experiments
~~~

## Kết quả và giới hạn

- [R0](experiments/R0.md), [R1](experiments/R1.md), [R2–R7](experiments/R2-R7.md) gồm bộ chấm, OSRM, UI chỉnh tuyến, thử solver và thu phản hồi. Chưa huấn luyện mô hình trên dữ liệu điều phối thật.
- [R8](experiments/R8.md) so sánh PyVRP và OR-Tools trên 200, 500, 1.000 điểm. Khởi tạo từ R1 rồi cải thiện bằng PyVRP cho tổng km thấp nhất ở ba cỡ. Sáu cụm tách biệt, các xe đầy đúng 10 điểm.
- [R9](experiments/R9.md) xác nhận lợi thế khởi tạo R1 ở 9/9 bộ ba hợp lệ. Năm mẫu 700 điểm có chồng lấn.
- [R10](experiments/R10.md) có sáu phân bố, 31/32 lượt hợp lệ. S4 đô thị và S5 hỗn hợp là hai mẫu ưu tiên. Rút ngắn tổng km có thể giảm tỷ lệ khách gần nhất đi cùng xe.
- [R11](experiments/R11.md) giữ vị trí S4/S5, dùng 500 đơn nguyên vẹn, 48.440 kg và 93.663 L. Mỗi đội có 57 tấn và 114.000 L. Đội hỗn hợp 0,5 / 1 / 2 tấn so với 57 xe 1 tấn. Xếp hạng theo chi phí. Cả 16 lượt trong ngân sách 20 giây có nghiệm được xác nhận. S4 tốt nhất là hỗn hợp PyVRP 43, 44 xe, 26.145.508 ₫. S5 là hỗn hợp PyVRP 42, 46 xe, 38.217.705 ₫.
- S5 sau khi ghép riêng đơn #62 từ xe 8 sang xe 45 còn 45 xe và 38.144.726 ₫. Xe nhận đổi số thành 44. Đây là bước bổ sung ngoài xếp hạng. Hàng mixed-merge có trong R11-trucks.csv, tách khỏi R11.csv.
- Đơn, dung tích và giá đều giả lập. Dùng chung OSRM car cho các xe. Chưa có cấm tải, cửa sổ thời gian, ca làm việc, thời gian phục vụ hay xếp hàng ba chiều.

## Tái lập và kiểm tra

Mã chính ở experiments/r11.py, r11_report.py, r11_view.html và r11_package.py. UI dùng chung experiments/r8_explorer.js và r8_explorer.html. Khi sửa phần chung cần kiểm tra cả R8, R10, R11. Đã kiểm tra 61 bài Python, kiểm tra JS và thao tác trình duyệt. Gói runs/VRP-R11.zip đã được giải nén và tái tạo HTML, CSV benchmark và CSV xe giống từng byte.

~~~powershell
.venv\Scripts\python -m experiments.r11_report
.venv\Scripts\python -m unittest
node experiments/r8_check.cjs --r11
~~~

Báo cáo dùng runs/r10/S4/500.npz, runs/r10/S5/500.npz và runs/r11. Lệnh python -m experiments.r11 ghi đè 16 lượt nên giữ bản gốc khi làm thử nghiệm mới. OSRM 5500 đã dừng. Để lấy hình học chặng mới, chạy python -m vrp.r1.setup serve với Docker và đồ thị R1 đã lưu.

## R12 đã triển khai

[Xem phương pháp](experiments/R12.md). Chạy .venv\Scripts\python -m experiments.r12 để tạo lại runs/r12 và HTML, CSV. Giữ nguyên runs/r11. Cả 16 lượt hợp lệ, 5 lượt giảm chi phí. S4 PyVRP 43 còn 42 xe, 26.004.457 ₫. S5 PyVRP 42 còn 44 xe, 37.975.955 ₫. Hướng tiếp theo là giới hạn giờ làm và đo chuyến dài nhất.

## R13 đã kiểm tra ca làm

[Xem phương pháp](experiments/R13.md). Chạy python -m experiments.r13 ngay sau khi clone, chỉ cần thư viện chuẩn. Với ca 10 giờ, R12 không làm xe nào mới vượt ca. Với ca 8 giờ và 10 phút mỗi điểm, chỉ bước 1 của S5 PyVRP 42 hỗn hợp làm xe 45 vượt ca, 8,15 giờ. Cả 8 phương án R11 trên S5 đã có xe lái quá 8 giờ trước khi gom. S4 PyVRP 43 hỗn hợp sau R12 có ca dài nhất 8,14 giờ ở mức 10 phút mỗi điểm. Giải lại với ca cứng (experiments/r13_solve.py, 112 lượt, [R13-solve.csv](experiments/R13-solve.csv)) giao đủ 500 đơn ở mọi lượt. S4 gần như không tốn thêm. S5 với ca 8 giờ tốn thêm 1,8% / 2,7% / 5,7% ở 5 / 10 / 15 phút mỗi điểm, so với lượt không có ca trên cùng máy. Lượt không có ca trên máy đám mây rẻ hơn R11 công bố tới 2,5%, nên chỉ so trong cùng máy.

## R12 lặp seed và B0

[R12 lặp seed](experiments/R12-seeds.md): 120 lượt PyVRP, seed 42–51, ngân sách 2–40 giây. Trên máy đám mây, R12 không bỏ được chuyến nào ở mọi phương án 20 giây. Trên phương án 2 giây, R12 giảm trung bình 0,36–0,39%, có thật nhưng nhỏ hơn chênh lệch giữa seed, và thua việc cho solver thêm 3 giây.

[B0](experiments/B0.md): bộ thử cases/b0 gồm 15 bài 80 đơn, 45 phương án xuất phát, chia phát triển, kiểm định, thử cuối theo họ và ngày. Chạy `python -m experiments.b0 check` sau khi clone, chỉ cần thư viện chuẩn. Luật đề xuất là tệp Python có `rank(f)`, chấm bằng `python -m experiments.b0 score`. Bước tiếp theo là B1: gọi mô hình để sinh luật, cần khoá API và cô lập ở mức hệ điều hành.

## B1 chạy thử và C0

[B1 chạy thử](experiments/B1-dry.md): 11 luật (8 luật mới do Claude viết thay mô hình) qua quy trình phát triển, kiểm định, thử cuối. Không luật nào hơn luật mốc trên tập kiểm định. Cho PyVRP thêm 1 vòng lặp, cùng cỡ thời gian với luật, giảm 1,27% so với 0,39% của luật. Đề xuất chuyển B1 sang luật dựng phương án ban đầu cho solver, so cùng tổng thời gian.

[C0](experiments/C0.md): có bộ đọc định dạng Solomon, bộ chấm có cửa sổ giờ và mốc PyVRP. Chưa có tệp bộ thử vì máy đám mây không vào được trang gốc. Cần tải trên máy chạy nghiên cứu rồi chạy `python -m experiments.c0 manifest` và `solve`.

## B1 khởi tạo

[B1 khởi tạo](experiments/B1-warm.md): 6 luật dựng phương án ban đầu cho PyVRP, cùng tổng thời gian. Savings được chọn và thắng PyVRP tự khởi tạo ở 11/12 lượt thử cuối. Trên bài R11 đầy đủ với 20 giây: rẻ hơn 1,03% (S4) và 0,70% (S5). Bước tiếp theo là đóng gói bộ thử khởi tạo với savings làm mốc, rồi mới gọi mô hình.

## W0

[W0](experiments/W0.md): bộ thử khởi tạo với savings làm mốc, ngày mới 6–10, toạ độ thật. Luật money_oropt (savings theo tiền rồi or-opt) thắng savings ở 10/12 lượt thử cuối và 16/20 cặp trên R11 ở 20 giây, lợi 0,2–0,7%. Với ca 8 giờ, khởi tạo vẫn giúp S4 nhưng gần như không giúp S5. Bước tiếp theo là gọi mô hình thật trên W0, với ngày thử cuối mới.

## W1 và hướng dẫn review

[W1](experiments/W1.md): thử 6 luật dựng có tính ca 8 giờ cho S5. Luật chỉ tính ca không giúp. money_oropt từ W0 lại được chọn, rẻ hơn savings 0,80% trên 20 cặp thử cuối. [Hướng dẫn review](review-2026-12-20.md) tóm tắt các nhánh ngày 20/12 theo thứ tự và chỉ ra kết luận nào chắc.

## W2 · 21/12/2026

[W2](experiments/W2.md) dùng Qwen 2.5 0.5B chạy tại máy để sinh 20 công thức ghép tuyến cho S5. Sau 232 lượt, cả ba ứng viên vào kiểm định đều thua money_oropt. Ứng viên gần nhất tốn thêm 0,12%. Giữ money_oropt làm mốc và giữ kín ngày 23–24.

## W3 · 21/12/2026

[W3](experiments/W3.md) so 20 công thức AI của W2 với 20 công thức ngẫu nhiên trên ngày 25–32. Sau 516 lượt, công thức AI được chọn tốn hơn công thức ngẫu nhiên 0,057% trên tập thử cuối. Khoảng tin cậy chứa 0. Cả hai đều tốn hơn money_oropt, nên giữ mốc này. Ngày 23–24 vẫn chưa mở.

## W4 · 21/12/2026

[W4](experiments/W4.md) thử 20 chiến lược do Qwen chọn và 20 chiến lược ngẫu nhiên trên ngày 33–40. Cả hai ứng viên cuối đều dùng savings, phân xe theo chi phí, chuyển đơn và or-opt. Trên 20 cặp thử cuối, AI tốn hơn nhóm ngẫu nhiên 0,007% (KTC mức tiết kiệm −0,347% đến +0,333%). Cả hai chưa đạt mức tiết kiệm 0,5% so với money_oropt. Giữ mốc này.

## W5 · 21/12/2026

[W5](experiments/W5.md) tách từng bước dựng tuyến trong 240 lượt trên ngày 41–43. Sau 20 giây, ai06 tiết kiệm 0,116% so với money_oropt, chưa đạt 0,5%. Lợi thế trung bình của or-opt giảm từ 0,744% xuống −0,059%. Phân xe theo chi phí thấp nhất cho cùng phương án đầu khi bật và tắt trên cả ba ngày. [Biểu đồ](experiments/W5.html) tách tổng thời gian và thời gian riêng của PyVRP.
