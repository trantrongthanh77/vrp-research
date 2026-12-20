# B1 chạy thử · Luật xếp hạng chèn có giúp được gì không? · 20/12/2026

[Điểm theo luật](B1-dry.csv) · [So với solver cùng thời gian](B1-dry-solver.csv) · [Độ rộng chùm](B1-dry-width.csv) · [Bài 500 đơn](B1-dry-transfer.csv) · [Mã chạy](../../experiments/b1_dry.py) · [Các luật](../../experiments/b1_candidates) · [B0](B0.md)

Chưa gọi mô hình ngôn ngữ nào. Claude (Opus 5.5) viết một lượt 8 luật mới thay cho mô hình, trước khi chấm luật nào, rồi chạy cùng 2 luật viết tay của B0 và luật mốc qua đúng quy trình B1: chấm trên tập phát triển, chọn trên tập kiểm định, khoá luật, rồi mới mở tập thử cuối một lần.

## Kết luận chính

- **Không luật nào hơn luật mốc trên tập kiểm định.** Trên tập phát triển, hai luật nhỉnh hơn rất ít: shift_reserve 0,511% và diverse 0,508%, so với 0,503% của luật mốc. Cả hai chỉ thắng rõ ở cùng một phương án (S4 ngày 1, xuất phát vừa). diverse còn thua nhẹ ở hai phương án khác. Trên tập kiểm định cả bốn luật vào vòng trong đều bằng nhau 0,441%, nên luật mốc được giữ lại.
- **Tập thử cuối:** luật mốc không giảm được phương án nào (0/9).
- **Một luật hỏng:** cheap_vehicle lấy căn của số mét thêm, có lúc âm, nên trả số phức ở 10/27 phương án. Bộ chấm ghi đó là lỗi luật và tính 0%. Đây là loại lỗi một mô hình cũng sẽ mắc.
- **Solver cùng thời gian thắng rõ.** Luật chạy mất trung vị 0,15 ms. Cho PyVRP thêm đúng 1 vòng lặp (khoảng 0,5 ms, tức ít nhất bằng thời gian của luật) giảm trung bình 1,27% trên cả 45 phương án, so với 0,39% của luật. Solver hơn luật ở 13/45 phương án, luật hơn solver ở 2/45. Trên tập thử cuối: 0,41% so với 0%.
- **Lý do:** luật chỉ đổi thứ tự xét các cách chèn trong chùm 12 nhánh, còn lựa chọn cuối vẫn theo chi phí thật. Tăng độ rộng chùm từ 12 lên 200 chỉ thêm một phương án cải thiện. Không gian tìm kiếm này quá hẹp để một luật xếp hạng tạo khác biệt.

## Kết quả

| Luật | Ý tưởng | Phát triển (27) | Kiểm định (9) | Thử cuối (9) |
|---|---|---:|---:|---:|
| cheapest (mốc) | Chèn rẻ nhất trước, như R12 | 7 giảm · 0,503% | 1 giảm · 0,441% | 0 giảm · 0,000% |
| shift_reserve | Phạt dùng hết ca | 7 · 0,511% | 1 · 0,441% | — |
| diverse | Rẻ nhất cộng nhiễu tất định nhỏ | 7 · 0,508% | 1 · 0,441% | — |
| best_fit | Ưu tiên xe gần đầy | 7 · 0,503% | 1 · 0,441% | — |
| fill_big, few_stops, time_cost, slack_ratio, fixed_share, detour_ratio | Các cách cân chi phí khác | 7 · 0,503% | — | — |
| cheap_vehicle | Ưu tiên loại xe rẻ | 1 · 0,053%, 10 lỗi | — | — |

So với solver được cho thêm thời gian, theo độ mạnh phương án xuất phát, trung bình trên 15 phương án mỗi nhóm:

| Xuất phát | Luật mốc | PyVRP thêm thời gian bằng luật | PyVRP thêm gấp 10 |
|---|---:|---:|---:|
| Yếu (1 vòng lặp) | 1,08% | 3,27% | 5,42% |
| Vừa (10 vòng lặp) | 0,09% | 0,54% | 1,99% |
| Mạnh (100 vòng lặp) | 0,00% | 0,00% | 0,04% |

PyVRP là tất định với cùng seed, nên chạy thêm vòng lặp từ cùng seed chính là chạy tiếp từ phương án xuất phát. Thời gian một vòng lặp được đo trên từng bài. Solver luôn được ít nhất 1 vòng, nên ở các phương án mà luật chạy dưới 0,5 ms, solver được nhiều thời gian hơn luật một chút.

Trên 40 phương án 500 đơn chạy 2 và 5 giây ở [R12 lặp seed](R12-seeds.md), luật mốc của B0 cho đúng mức giảm của R12 (0,36% và 0,14% ở S4, 0,39% và 0,09% ở S5). Vòng tìm kiếm của B0 chậm hơn R12 vì dựng từ điển đặc trưng cho mỗi cách chèn: tới 1,29 giây so với 0,22 giây.

| Độ rộng chùm | Phương án giảm (45) | Giảm TB | Thời gian cả 45 |
|---:|---:|---:|---:|
| 1 | 5 | 0,326% | 0,05 giây |
| 4 | 7 | 0,353% | 0,11 giây |
| 12 | 8 | 0,390% | 0,26 giây |
| 48 | 9 | 0,396% | 0,74 giây |
| 200 | 9 | 0,396% | 2,28 giây |

## Cách thử

```sh
python -m experiments.b1_dry          # khoảng 1 phút, cần pyvrp cho phần so với solver
python -m experiments.b1_dry --width  # chỉ chạy phần độ rộng chùm, không đụng tập thử cuối
```

Mọi lần chấm được ghi trong runs/b1/attempts.jsonl kèm mã băm luật. Luật được khoá ghi ở runs/b1/frozen.json. Cả 11 luật đều tính vào tổng số lần thử. Luật do Claude viết không phải là kết quả của một mô hình được gọi qua API, nên chưa đo chi phí sinh luật.

## Điều thay đổi trong hiểu biết

Kết hợp với R12 lặp seed, câu hỏi B1 như đang đặt ("mô hình xếp hạng các cách chèn khả thi") khó có kết quả dương: cả luật tốt nhất có thể cũng chỉ chạm trần của phép bỏ chuyến, và trần đó thấp hơn việc cho solver chạy thêm. Hai hướng có cơ hội hơn:

1. **Cho mô hình đổi cả phép biến đổi**, không chỉ thứ tự xét. Ví dụ đổi đơn giữa các xe nhận sau khi bỏ chuyến, hoặc bỏ hai chuyến cùng lúc. Vẫn phải so cùng thời gian với solver.
2. **Đặt luật sinh ra vào chỗ solver yếu.** R9 cho thấy khởi tạo tốt giúp PyVRP ở 9/9 bộ ba. Một luật dựng phương án ban đầu cho solver, so cùng tổng thời gian, là phép thử công bằng hơn cho "AI thiết kế heuristic giúp solver mạnh".

Đề xuất làm hướng 2 trước, vì đã có bằng chứng R9 và khớp đúng câu hỏi chính của repo.
