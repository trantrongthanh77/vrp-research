# R12 lặp seed · Khoản lợi của R12 có vượt mức nhiễu không? · 20/12/2026

[120 lượt](R12-seeds.csv) · [Tổng hợp theo nhóm](R12-seeds-summary.csv) · [20 giây + R12 so với 40 giây](R12-seeds-time.csv) · [Mã chạy](../../experiments/r12_seeds.py) · [R12](R12.md) · [R13](R13.md)

## Kết luận chính

Khoản lợi 0,54–0,63% ở R12 có thật trên phương án xuất phát yếu, nhưng nhỏ hơn mức chênh giữa các seed và biến mất khi solver đã chạy đủ lâu. Không nên coi R12 là một cải tiến có ý nghĩa so với solver.

- **Phương án 20 giây trên máy này:** R12 không bỏ được chuyến nào ở cả 40 lượt (S4, S5 × hỗn hợp, đồng loại × 10 seed). Lợi 0,00%.
- **Phương án yếu (2 giây, gần mức R11 công bố):** R12 giảm chi phí ở 15/20 lượt, trung bình 0,36% (S4) và 0,39% (S5). Khoảng tin cậy 95% của trung bình là 0,17–0,56% và 0,21–0,58%, không chứa 0. Vậy khoản lợi là thật, không phải nhiễu.
- **Nhưng nhỏ hơn nhiễu giữa các seed:** cùng ngân sách 2 giây, chi phí giữa 10 seed lệch chuẩn 0,7–0,9%, chênh cao thấp 2,4–2,7%. Chạy hai seed rồi giữ phương án rẻ hơn lợi kỳ vọng 0,42–0,50%, ngang R12.
- **Và nhỏ hơn nhiều so với thêm thời gian solver:** từ 2 lên 5 giây đã giảm 2,3–2,6%. Ở 10 giây R12 gần như hết tác dụng (0/10 lượt S4, 3/10 lượt S5, tối đa 0,19%).
- **Bốn mươi giây không có R12 rẻ hơn 20 giây có R12** ở cả 20/20 cặp seed, trung bình 1,37% (S4) và 1,18% (S5).

R12 chỉ tốn 6–220 ms nên vẫn là bước hậu xử lý rẻ và an toàn. Nó không bao giờ làm tăng chi phí. Câu hỏi "R12 có thắng khi cho solver cùng thời gian?" trên R12.md giờ có câu trả lời: gần như cùng thời gian thì R12 thắng nhẹ trên phương án yếu, nhưng thời gian thêm nhỏ nhất cũng thắng R12.

## Vì sao R12 công bố lợi 0,6% mà ở đây 0%?

Phương án R11 công bố là phương án yếu so với cùng 20 giây trên máy này. S5 hỗn hợp PyVRP 42 ở R11 tốn 38.217.705 ₫ với 46 xe. Chạy lại cùng mã, cùng seed, cùng 20 giây ở đây tốn 36.613.648 ₫ với 41 xe. Mức R11 nằm giữa nhóm 2 giây (38,9 triệu) và 5 giây (38,0 triệu) của máy này. Có thể máy gốc chậm hơn, hoặc ba tiến trình song song tranh CPU. R13 đã thấy lượt không ca trên máy đám mây rẻ hơn R11 tới 2,5%. Với cấu hình R11 gốc, chênh lên 4–6%.

Đã kiểm tra mã: chạy r12.improve trên đúng tuyến R11 trong R11-trucks.csv cho lại tiết kiệm 241.750 ₫ (S5 PyVRP 42) và 141.051 ₫ (S4 PyVRP 43), giống R12.csv từng đồng.

## Kết quả theo nhóm

Mỗi nhóm 10 seed PyVRP 42–51, đội hỗn hợp trừ khi ghi khác. "Lợi R12" là phần trăm giảm của từng lượt so với chính nó trước R12, ghép cặp nên không chịu nhiễu giữa seed. "Hai seed" là mức giảm kỳ vọng khi chạy hai seed và giữ phương án rẻ hơn.

| Mẫu | Ngân sách | Chi phí TB trước R12 (₫) | Lệch chuẩn giữa seed | Lượt R12 giảm | Lợi R12 TB | KTC 95% | Hai seed |
|---|---:|---:|---:|---:|---:|---:|---:|
| S4 | 2 giây | 26.558.362 | 0,88% | 7/10 | 0,36% | 0,17–0,56% | 0,50% |
| S4 | 5 giây | 25.875.749 | 0,59% | 4/10 | 0,14% | 0,02–0,29% | 0,34% |
| S4 | 10 giây | 25.258.311 | 0,36% | 0/10 | 0,00% | — | 0,21% |
| S4 | 20 giây | 24.673.103 | 0,39% | 0/10 | 0,00% | — | 0,23% |
| S4 | 40 giây | 24.339.990 | 0,52% | 0/10 | 0,00% | — | 0,30% |
| S4 đồng loại | 20 giây | 26.526.370 | 0,19% | 0/10 | 0,00% | — | 0,11% |
| S5 | 2 giây | 38.887.764 | 0,72% | 8/10 | 0,39% | 0,21–0,58% | 0,42% |
| S5 | 5 giây | 37.986.365 | 0,44% | 5/10 | 0,09% | 0,02–0,16% | 0,25% |
| S5 | 10 giây | 37.199.395 | 0,38% | 3/10 | 0,04% | 0,00–0,09% | 0,21% |
| S5 | 20 giây | 36.484.780 | 0,47% | 0/10 | 0,00% | — | 0,28% |
| S5 | 40 giây | 36.061.226 | 0,50% | 0/10 | 0,00% | — | 0,29% |
| S5 đồng loại | 20 giây | 38.324.516 | 0,30% | 0/10 | 0,00% | — | 0,18% |

Cả 120 lượt có nghiệm hợp lệ, giao đủ 500 đơn, đúng tải hai chiều và đúng số xe. Mọi phương án sau R12 được chấm lại bằng replay của R11.

## Cách thử

- **Giả thuyết:** khoản lợi của R12 lớn hơn mức dao động giữa các lần chạy solver.
- **Cấu hình:** dữ liệu, đội xe, giá và mã giải giống R11 (ma trận runs/r10, 500 đơn, PyVRP 0.14.1, không ca làm). Chỉ đổi seed (42–51) và ngân sách (2, 5, 10, 20, 40 giây). R12 giữ nguyên mã, độ rộng 12.
- **Máy:** máy đám mây 4 lõi, Python 3.13, ba tiến trình song song như R11. Chỉ so trong cùng máy. Trong khi chạy nhóm 40 giây, lõi thứ tư có lúc chạy kiểm tra B0, có thể làm nhóm này chậm đi một chút.
- **Thống kê:** khoảng tin cậy 95% của trung bình lợi ghép cặp theo bootstrap 10.000 lần, hạt giống cố định. Mười seed là mẫu nhỏ, nên xem thêm từng lượt trong CSV.
- **Chưa thử:** OR-Tools (chỉ có một cấu hình mỗi lượt, khó lặp seed), ca làm cứng của R13, và nhiều mẫu đơn khác nhau. S4 và S5 vẫn dùng chung một mẫu nhu cầu.

```sh
python -m experiments.r12_seeds            # 120 lượt, khoảng 12 phút với 3 tiến trình
python -m experiments.r12_seeds --report   # dựng lại CSV từ runs/r12-seeds
```

## Điều thay đổi trong hiểu biết

R12 là thước đo hữu ích cho câu hỏi "phương án này còn dư chuyến không", không phải là đối thủ của solver. Nếu một luật do AI sinh ra chỉ thắng R12 trên phương án yếu, nó cũng sẽ thua việc cho solver thêm vài giây. Vì vậy B0 ghi rõ độ mạnh của phương án xuất phát và B1 phải so với cả solver chạy thêm thời gian, như lộ trình đã đặt ra.
