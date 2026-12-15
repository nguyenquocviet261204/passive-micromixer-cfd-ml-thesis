# Passive Micromixer Design Optimization (OpenFOAM CFD + ExtraTrees + NSGA-II + Streamlit)

Đồ án Tốt nghiệp — **Nguyễn Quốc Việt** (MSSV: `42200505`, Trường Đại học Tôn Đức Thắng).

## Tổng quan đề tài
- **Đối tượng nghiên cứu**: Kênh trộn vi lưu thụ động (passive micromixer) với 4 dạng vách cản bố trí so le (hình chữ nhật, hình tam giác, tam giác bo cong, hình thang) ở chế độ dòng chảy tầng (`Re = 3.34`).
- **Quy trình số**:
  1. **Mô phỏng CFD (OpenFOAM 14)**: Bộ dữ liệu cơ sở 132 cấu hình (`MICROMIXER_132_MASTER.csv`) gồm 32 điểm DOE cơ sở + 100 điểm Latin Hypercube Sampling (LHS).
  2. **Mô hình thay thế (Surrogate Modeling)**: Huấn luyện mô hình **ExtraTrees** dự đoán đồng thời chỉ số hòa trộn (`MI`) và độ sụt áp (`ΔP`).
  3. **Tối ưu hóa đa mục tiêu (NSGA-II)**: Tìm biên Pareto cân bằng giữa tối đa hóa `MI` và tối thiểu hóa `ΔP`.
  4. **Kiểm chứng độc lập ngoài tập huấn luyện**: 50 cấu hình hoàn toàn mới (25 ca biên Pareto + 25 ca dự đoán thiết kế) mô phỏng kiểm chứng độc lập bằng OpenFOAM.
  5. **Ứng dụng hỗ trợ thiết kế**: Giao diện web **Streamlit** (`SOURCES/UNG_DUNG_STREAMLIT/app_v9.py`) cho phép dự đoán nhanh hiệu suất và gợi ý cấu hình theo yêu cầu thiết kế.

## Cấu trúc kho lưu trữ
```text
├── PDF/                             # Báo cáo đồ án bản PDF hoàn chỉnh (DATN_IN_2.pdf)
├── WORD/                            # Báo cáo đồ án bản Word (DATN_IN.docx)
├── OTHERS/                          # Slide bảo vệ (PPT.pptx), Poster A1, ảnh bảo vệ
├── RESOURCES/                       # Danh mục 34 tài liệu tham khảo (APA) & phần mềm sử dụng
└── SOURCES/
    ├── OPENFOAM_CFD_SCRIPTS/        # Pipeline tạo DOE/LHS, sinh lưới, chạy CFD & xuất bảng biểu
    ├── ML_EXTRATREES_NSGAII/        # Dữ liệu 132 ca, mô hình ExtraTrees (.pkl) & biên Pareto NSGA-II
    ├── KIEM_CHUNG_50_CA_DOC_LAP/    # Script, bảng tổng hợp & biểu đồ sai số kiểm chứng 50 ca CFD
    ├── UNG_DUNG_STREAMLIT/          # Ứng dụng web Streamlit (app_v9.py) & mô hình tích hợp
    └── HINH_ANH_MO_PHONG_VA_BIEU_DO/# Hình ảnh trường dòng, lưới, đồ thị kiểm chứng & tối ưu
```

## Chạy ứng dụng Streamlit
```bash
cd SOURCES/UNG_DUNG_STREAMLIT
pip install streamlit scikit-learn pandas numpy plotly joblib
streamlit run app_v9.py
```

## Dữ liệu CFD thô & Video minh họa (Google Drive)
Do dung lượng trường lưu chất OpenFOAM thô (~750 GiB) và video minh họa vượt giới hạn lưu trữ trực tiếp của GitHub, toàn bộ dữ liệu gốc được lưu trữ tại Google Drive:
- Gói nộp đồ án đầy đủ (gồm `VIDEO.mp4`): https://drive.google.com/drive/folders/1hTO_H4eKIX9XYV3Cu2zdJf3c12nQNXRh
- Dữ liệu trường CFD thô (`VALIDATION_50`, `DOE_LHS50`, `D:\MICROMIXER_PROJECT`, `WSL`): https://drive.google.com/drive/folders/1x0xxdPa9QXj4ZfvgIecADCU-YZJZDixf
