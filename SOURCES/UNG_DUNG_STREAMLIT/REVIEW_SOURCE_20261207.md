# Rà soát và tinh gọn Micromixer

Ngày 07/12/2026.

## Phạm vi

Rà soát mã nguồn ứng dụng hiện hành trong `MICROMIXER_APP`: tệp ứng dụng, các mô-đun UI, hình học và bảng phương án, hai trình khởi động, cấu hình Streamlit và script huấn luyện hybrid lưu lại từ phiên bản trước. Không sửa các bản nghiên cứu lịch sử, dữ liệu CFD, thư viện trong môi trường ảo hoặc tệp mô hình.

## Thay đổi

- Tách CSS nền khỏi `app_v9.py` sang `app_styles_v9.css`.
- Giữ thứ tự CSS nền → thành phần → animation. Cache phần CSS tĩnh và chỉ gửi một khối style cho mỗi lần render.
- Loại kiểu thẻ hình học cũ, kiểu module dự đoán chưa tách, biến màu không dùng và khai báo CSS chắc chắn bị ghi đè bởi cùng selector phía sau.
- Import mô-đun hình học một lần thay vì thực thi động tệp đó ở mỗi nơi hiển thị.
- Dùng chung hàm dựng thẻ thông số và hàm xuống dòng nhãn. Giữ nguyên số liệu, đơn vị và thứ tự L × W × H.
- Tái sử dụng hàm lọc mục tiêu đã có, bỏ biến metadata không sử dụng và alias đường dẫn thừa.
- Giảm letter-spacing dòng “ĐỒ ÁN TỐT NGHIỆP” từ 0,10em xuống 0,025em.
- Bỏ gradient chữ “ĐỘNG”. Toàn bộ tiêu đề dùng màu mực đen của trang, vẫn giữ animation từng từ.

## Không thay đổi

- Tệp mô hình ExtraTrees, metadata huấn luyện và tập dữ liệu.
- Thuật toán, seed, quần thể 50, 100 thế hệ và 12 lượt tìm NSGA-II.
- Mã hình học và tỉ lệ h/t.
- Kiểm tra checksum và tính tương thích của bảng phương án đã lưu.
- Giới hạn nhập, callback đồng bộ slider với ô số, cảnh báo khoa học và cơ chế giảm chuyển động.
- Script huấn luyện hybrid và các bản sao lưu lịch sử. Script không thuộc luồng chạy hiện tại nên không chạy hoặc xóa nó.

## Kiểm thử

Chạy `work/source_cleanup_20261207/verify_cleanup.py` trong workspace bằng môi trường Python của ứng dụng. Kiểm tra AST các hàm mô hình, optimizer, điều khiển và biểu đồ quan trọng với bản trước khi sửa. Kiểm tra checksum của dữ liệu, hình học, mô hình và helper bảng phương án.

AppTest kiểm tra ba tab, dự đoán mặc định, đồng bộ ô số với slider, đầu vào thiếu, tra bảng thành công, kết quả cũ, tìm kiếm không có nghiệm, giới hạn tùy chọn, hình học không hợp lệ và bảng dữ liệu có bộ lọc rỗng.

Kiểm tra 84 tổ hợp thẻ thông số/hình học và escape HTML. Kiểm tra bảng phương án bị thay đổi phải bị từ chối. Nhánh NSGA-II dùng fixture để xác minh 12 lần gọi và các giới hạn đầu vào. Đây không phải phép đánh giá lại chất lượng tối ưu hoặc kiểm chứng CFD.

Kết quả: toàn bộ kiểm thử trên đạt. Đối chiếu CSS tính toán của ba tab ở cùng viewport 833px không phát hiện khác biệt bố cục. Cả ba tab có scrollWidth bằng clientWidth ở 375px. Tab cơ sở cũng không tràn ngang ở 812 × 375px. Kiểm tra Enter mở mục mở rộng thành công. Nhánh giảm chuyển động tắt animation và transition nhưng giữ nguyên transform tỉ lệ hình học SVG. Màu của cả 11 từ tiêu đề là rgb(29, 29, 31), animation từng từ vẫn được giữ.

## Khôi phục

Hai tệp Python trước khi cập nhật được sao lưu ngay cạnh bản chạy với hậu tố `.before_source_cleanup_20261207.bak`. Khi khôi phục hai tệp Python, tệp CSS mới không còn được gọi. Không xóa các bản sao lưu cũ.
