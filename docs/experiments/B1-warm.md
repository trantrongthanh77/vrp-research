# B1 khởi tạo · Dựng phương án ban đầu có giúp PyVRP khi cùng tổng thời gian? · 20/12/2026

[Tổng hợp](B1-warm.csv) · [Từng lượt](B1-warm-runs.csv) · [Bài R11 đầy đủ](B1-warm-r11.csv) · [Từng lượt R11](B1-warm-r11-runs.csv) · [Mã chạy](../../experiments/b1_warm.py) · [Các luật dựng](../../experiments/b1_warm_candidates) · [B1 chạy thử](B1-dry.md) · [R9](R9.md)

Chưa gọi mô hình ngôn ngữ nào. Claude (Opus 5.5) viết một lượt 6 luật dựng phương án ban đầu thay cho mô hình. Mỗi lượt chạy có cùng tổng thời gian, gồm cả thời gian dựng. "Cold" là PyVRP tự dựng phương án đầu.

## Kết luận chính

- **Có kết quả dương.** Luật savings (Clarke và Wright) được chọn trên tập phát triển và kiểm định. Trên tập thử cuối, nó thắng PyVRP tự khởi tạo ở 11/12 lượt: trung bình rẻ hơn 3,07% với 3 giây và 1,02% với 10 giây.
- **Vẫn đúng trên bài R11 đầy đủ (500 đơn, đội hỗn hợp R11), cùng ngân sách 20 giây như R11:** rẻ hơn 1,03% ở S4 và 0,70% ở S5, thắng 17/20 cặp seed. Mức lợi lớn hơn lệch chuẩn giữa seed (0,4–0,5%) và lớn hơn R12 ở mọi ngân sách.
- **Lợi giảm khi cho solver chạy lâu hơn:** S4 từ 4,79% ở 2 giây xuống 1,03% ở 20 giây, S5 từ 2,46% xuống 0,70%. Ở S4, khởi tạo savings chạy 5 giây rẻ hơn PyVRP tự khởi tạo chạy 10 giây.
- **Dựng mất 0,07–0,27 giây**, đã tính vào ngân sách.
- **Đây không phải phát hiện mới của AI.** Savings là heuristic kinh điển từ năm 1964. Kết quả cho thấy chỗ đặt luật này đáng thử với B1 thật: PyVRP 0.14.1 tự dựng phương án đầu kém, nên một phương án đầu tốt đáng giá vài giây solver. Còn phải xem mô hình có tìm ra luật tốt hơn savings không.

## Thiết kế

- **Bài:** mỗi ngày lấy 400 trong 500 điểm R10, nhu cầu theo phân bố R11, đội hỗn hợp đủ 125% tải, giá R11, không ca làm. Hai họ S4, S5. Ngày 1–3 để phát triển, ngày 4 để kiểm định, ngày 5 để thử cuối. Seed PyVRP 1–3 ghép cặp giữa các phương pháp. Ngân sách 3 và 10 giây.
- **Quy trình:** chạy mọi luật trên tập phát triển (252 lượt). Lấy 3 luật có lợi trung bình cao nhất so với cold, chạy trên tập kiểm định cùng cold. Khoá luật tốt nhất nếu nó có lợi dương, rồi chạy tập thử cuối một lần.
- **Thất bại được tính:** luật dựng lỗi thì lượt đó chạy như cold với thời gian còn lại, và vẫn nằm trong mẫu số.
- **Kiểm tra độc lập:** mọi phương án PyVRP trả về được chấm lại bằng bộ chấm B0. Chi phí phải khớp từng đồng.
- **Bài R11 đầy đủ:** chạy sau khi đã khoá luật, ngoài các tập dữ liệu, với seed 42–51 và ngân sách 2, 5, 10, 20 giây. Cold và savings chạy cùng đợt để ghép cặp.

## Kết quả

Lợi trung bình so với cold, ghép cặp theo ngày, họ, seed và ngân sách. "Lỗi" là số lượt luật dựng không ra phương án hợp lệ.

| Luật | Ý tưởng | Phát triển 3 giây | Phát triển 10 giây | Lỗi | Kiểm định 3 / 10 giây | Thử cuối 3 / 10 giây |
|---|---|---:|---:|---:|---:|---:|
| savings | Ghép tuyến theo khoản tiết kiệm, tới tải xe 2 t, rồi gán loại xe nhỏ nhất vừa | **2,55%** (18/18 thắng) | **1,06%** (17/18) | 0 | 2,97% / 1,15% | **3,07% (6/6) / 1,02% (5/6)** |
| savings_r12 | Savings rồi bỏ chuyến kiểu R12 | 2,43% | 1,00% | 0 | 2,73% / 1,12% | — |
| insertion | Kiểu R9: hạt giống xa nhất, chèn rẻ nhất | 0,05% | −0,12% | 12/36 | 0,27% / 0,24% | — |
| insertion_r12 | Insertion rồi bỏ chuyến | −0,24% | 0,00% | 12/36 | — | — |
| nearest | Láng giềng gần nhất, mở xe lớn trước | −0,11% | −0,15% | 0 | — | — |
| sweep | Quét theo góc quanh kho | −0,15% | −0,16% | 18/36 | — | — |

Bài R11 đầy đủ, 10 seed mỗi ô, chi phí trung bình:

| Mẫu | Ngân sách | Cold (₫) | Savings (₫) | Lợi TB | Thắng |
|---|---:|---:|---:|---:|---:|
| S4 | 2 giây | 26.798.275 | 25.511.143 | 4,79% | 10/10 |
| S4 | 5 giây | 26.102.316 | 25.238.262 | 3,30% | 10/10 |
| S4 | 10 giây | 25.337.622 | 24.852.447 | 1,91% | 10/10 |
| S4 | 20 giây | 24.762.013 | 24.506.362 | 1,03% | 9/10 |
| S5 | 2 giây | 39.124.776 | 38.160.333 | 2,46% | 10/10 |
| S5 | 5 giây | 38.029.979 | 37.506.586 | 1,37% | 10/10 |
| S5 | 10 giây | 37.260.909 | 36.913.549 | 0,93% | 10/10 |
| S5 | 20 giây | 36.627.844 | 36.369.114 | 0,70% | 8/10 |

Riêng phương án savings trước khi chạy PyVRP đã gần bằng R11 công bố: 26.175.967 ₫ ở S4 (R11 tốt nhất 26.145.508 ₫) và 39.252.635 ₫ ở S5 (R11 38.217.705 ₫), dựng trong khoảng 0,12 giây.

```sh
python -m experiments.b1_warm         # quy trình đầy đủ, khoảng 12 phút với 3 tiến trình
python -m experiments.b1_warm --r11   # luật đã khoá trên bài R11 đầy đủ, khoảng 8 phút
```

## Giới hạn

- **Luật được sửa lỗi trước khi chấm.** Bản đầu của cả 6 luật hỏng ở ít nhất một bài khi đội xe có nhiều loại: đơn lớn chỉ vừa xe 2 t, hoặc savings tạo nhiều tuyến nặng hơn số xe 2 t. Mình sửa bằng cách chạy riêng phần dựng trên mọi ngày, cả kiểm định và thử cuối, chỉ để xem phương án có hợp lệ không, chưa chạy PyVRP và chưa xem điểm nào. Một mô hình thật sẽ cần vòng sửa lỗi như vậy trên tập phát triển thôi.
- **Toạ độ đặt bằng 0 trong PyVRP**, như R13, cho cả cold và savings. Kiểm nhanh trên ngày 1 cho thấy chi phí cold giống hệt ở 4/6 seed và chênh trong mức nhiễu ở 2 seed còn lại. Một số toán tử PyVRP dùng toạ độ, nên nên chạy lại với toạ độ thật trước khi công bố.
- **Không có ca làm hay cửa sổ giờ.** Savings ở đây chỉ xét tải. Với ca cứng như R13, luật dựng cần thêm kiểm tra thời gian.
- **Chỉ một máy, ba tiến trình song song.** Mức lợi phụ thuộc tốc độ máy, vì nó giảm khi solver có nhiều vòng lặp hơn.
- **Hai họ dùng chung vị trí điểm.** Các ngày khác nhau ở tập điểm con và nhu cầu, chưa phải dữ liệu vận hành độc lập.

## Điều thay đổi trong hiểu biết

B1 nên đặt luật do AI sinh vào bước dựng phương án ban đầu, không phải bước hậu xử lý. Mốc cần thắng giờ là savings, không phải cold: một luật do mô hình sinh chỉ đáng kể nếu nó thắng savings cùng tổng thời gian trên tập kiểm định và thử cuối mới. Bước tiếp theo hợp lý là đóng gói phần này thành bộ thử B0 thứ hai (bài, seed, ngân sách cố định, savings làm mốc), rồi mới gọi mô hình.
