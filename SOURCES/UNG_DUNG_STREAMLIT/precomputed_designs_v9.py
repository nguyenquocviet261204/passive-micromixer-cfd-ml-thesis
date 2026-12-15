"""Validate the optional saved search set; never use it as training data."""
from pathlib import Path
import hashlib
import io
import json

import numpy as np
import pandas as pd

FEATURES = ['shape', 'N_baffles', 'h_mm', 't_mm', 'S_mm']
TARGETS = ['MI_pred_percent', 'DeltaP_pred_Pa']
BOUNDS = {'N_baffles': [2, 8], 'h_mm': [.2, .45],
          't_mm': [.3, 1.5], 'S_mm': [1.1, 5.4]}


def load_saved(csv_path, metadata_path, model_path, training_metadata_path):
    csv_bytes = Path(csv_path).read_bytes()
    metadata = json.loads(Path(metadata_path).read_text(encoding='utf8'))
    model_bytes = Path(model_path).read_bytes()
    training = json.loads(Path(training_metadata_path).read_text(encoding='utf8'))
    if hashlib.sha256(csv_bytes).hexdigest() != metadata.get('csv_sha256'):
        raise ValueError('Checksum bảng phương án không khớp.')
    if hashlib.sha256(model_bytes).hexdigest() != metadata.get('model_sha256'):
        raise ValueError('Bảng phương án thuộc phiên bản mô hình khác.')
    if training != metadata.get('model_training_metadata') or training.get('n_samples') != 131:
        raise ValueError('Metadata huấn luyện không khớp.')
    if (metadata.get('bounds') != BOUNDS or metadata.get('algorithm') != 'NSGA-II'
            or metadata.get('population') != 50 or metadata.get('generations') != 100
            or metadata.get('seeds') != [42, 100, 2026]
            or metadata.get('Re') != 3.34):
        raise ValueError('Thiết lập bảng phương án không tương thích.')
    frame = pd.read_csv(io.BytesIO(csv_bytes), float_precision='round_trip')
    required = ['case_id'] + FEATURES + TARGETS + ['seed']
    if list(frame.columns) != required or frame.empty or not frame.case_id.is_unique:
        raise ValueError('Cấu trúc bảng phương án không hợp lệ.')
    if len(frame) != metadata.get('export_counts', {}).get('Tat_ca_phuong_an'):
        raise ValueError('Số dòng không khớp hồ sơ xuất.')
    if not np.isfinite(frame[FEATURES[1:] + TARGETS + ['seed']].to_numpy()).all():
        raise ValueError('Bảng chứa giá trị thiếu hoặc không hữu hạn.')
    if set(frame['shape']) != {'RECT', 'TRI', 'TRAP', 'ROUND'}:
        raise ValueError('Thiếu hình dạng hoặc hình dạng không hợp lệ.')
    if set(zip(frame['shape'], frame.seed)) != {
            (shape, seed) for shape in ('RECT', 'TRI', 'TRAP', 'ROUND')
            for seed in (42, 100, 2026)}:
        raise ValueError('Thiếu lượt tìm kiếm.')
    if not frame.N_baffles.eq(frame.N_baffles.round()).all():
        raise ValueError('Số vách phải là số nguyên.')
    if not all(frame[k].between(lo, hi).all() for k, (lo, hi) in BOUNDS.items()):
        raise ValueError('Có phương án nằm ngoài miền đã lưu.')
    if not ((frame.t_mm - frame.S_mm + 1e-8 <= 0)
            & (15.5 + (frame.N_baffles - 1)*frame.S_mm + frame.t_mm/2 <= 50 + 1e-9)).all():
        raise ValueError('Có phương án không thỏa ràng buộc hình học.')
    return frame, metadata


def select_geometry(frame, counts, limits):
    """Filter before dominance ranking, including rows dominated in a wider set."""
    mask = frame.N_baffles.isin(counts)
    for name, (low, high) in zip(('h_mm', 't_mm', 'S_mm'), limits):
        mask &= frame[name].between(low, high)
    return frame.loc[mask].copy()


def meets_targets(frame, mi, dp):
    return frame.loc[(frame.MI_pred_percent >= mi) & (frame.DeltaP_pred_Pa <= dp)].copy()
