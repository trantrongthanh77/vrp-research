# Chạy lại các thí nghiệm

[Playground](../README.md) · [Kết quả](experiments/R2-R7.md)

## Xem và kiểm tra khi không có mạng

Giải nén nếu đang dùng bản ZIP rồi mở PowerShell tại thư mục chứa README. Python 3.10 trở lên. Lệnh cuối giữ cửa sổ tới khi nhấn Ctrl+C.

~~~powershell
python -m unittest
python -m experiments.city_optimum
python -m experiments.r7_robust
python playground.py
~~~

Lệnh kiểm thử bỏ qua bài cần OR-Tools nếu máy chưa cài. Kiểm chứng độc lập được lưu vào `runs/certificate.json`. Nếu không muốn mở trình duyệt tự động, dùng `python -m vrp.r2` rồi truy cập [trang cục bộ](http://127.0.0.1:8766/). Máy chủ chỉ nghe loopback. Với cổng đang bận có thể dùng `python -m vrp.r2 --port 8777`. Mỗi lần làm mới giao diện, bộ chấm đọc phương án mẫu. Các sửa đổi đã lưu nằm trong **Đã lưu**.

## Tạo lại kết quả nghiên cứu

Đã thử với Python 3.12 trên Windows. [Danh sách phụ thuộc](../requirements-research.txt) ghim thư viện chính. Các phép chạy theo thời gian CPU có thể khác máy. Dùng thư mục bản sao khi muốn so sánh với bản đã lưu. Các lệnh tính lại thay thế tệp đầu ra có cùng tên.

~~~powershell
py -3.12 -m venv .venv
$py = ".venv\Scripts\python.exe"
& $py -m pip install -r requirements-research.txt
& $py -m unittest
& $py -m vrp.r2.bench
& $py -m experiments.city_optimum
& $py -m experiments.r3_fleet
& $py -m experiments.r4_search
foreach ($s in 42,43) {
    & $py -m experiments.r4_benchmark --seed $s
    & $py -m experiments.long_search --seed $s
}
& $py -m experiments.r5_tune
& $py -m experiments.r7_robust
~~~

Hai phép chạy dài mặc định dùng 120 giây mỗi seed. `--seconds 1 --seed 99` dành cho kiểm tra nhanh, giữ nguyên kết quả seed 42 và 43. Benchmark công khai dùng đúng hai file 4.vrp và 5.vrp, có kho 1, năm xe và tải 100. Hàm đọc này chỉ hỗ trợ hai bài đã chọn. Chi phí và quãng đường lưu trong `runs/`. Để cập nhật bộ phương án đi kèm sau khi chạy đủ, dùng `python -m experiments.publish_local` và khởi động lại máy chủ. Lệnh đó cập nhật các tệp minh chứng và `cases/r2/extra.json`. Đối chiếu `runs/certificate.json` với [bản kiểm chứng](experiments/evidence/certificate.json) riêng, bỏ qua trường thời gian.

## Dựng lại dữ liệu lớn nếu cần

Để chạy lại ứng dụng không cần thực hiện phần này. Nếu dựng lại từ đầu, làm theo [R1](experiments/R1.md) tới hết bộ A/B/C. Giữ OSRM chạy cho bước prepare. Cần thư viện osmium và shapely khi vẽ lại nền từ tệp PBF. Dùng cùng bản đồ, bộ seed và hồ sơ ô tô như báo cáo.

~~~powershell
& $py -m vrp.r2.prepare
& $py -m vrp.r2.cartography
& $py -m experiments.package_days
~~~

Chạy lại phần nghiên cứu sau khi thay dữ liệu. Lệnh prepare lấy các điểm từ `urban-50-42`, tạo ma trận mới cho kho giữa TP.HCM, lấy hình học đường có hướng cho từng cặp. Lệnh package_days chỉ đọc bộ đệm của R1 để lưu lát cắt 15 khách mỗi bộ. Không cần gọi dịch vụ định tuyến bên ngoài.

## Nguồn dữ liệu

- [OpenStreetMap](https://www.openstreetmap.org/copyright) © OpenStreetMap contributors, ODbL 1.0, bản Việt Nam lấy từ [Geofabrik](https://download.geofabrik.de/asia/vietnam.html) ngày 18/12/2026. Dữ liệu đường bộ dẫn xuất trong `cases/r2/` dùng cùng giấy phép [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Chưa có lưu lượng trực tiếp.
- [CVRPLIB](https://galgos.inf.puc-rio.br/cvrplib/index.php/en/instances), bộ A của Augerat và cộng sự (1995), [A-n32-k5](https://galgos.inf.puc-rio.br/cvrplib/index.php/en/download/instance/4) và [A-n33-k5](https://galgos.inf.puc-rio.br/cvrplib/index.php/en/download/instance/5).
- R0 và R3 dùng mạng đường và tải tự xây. Giờ, nhu cầu, giá và gián đoạn trong mọi kịch bản là giả định. Gói nhỏ không chứa PBF, dữ liệu khách hàng, tài khoản, nhật ký chỉnh tuyến hay phiếu đánh giá.
