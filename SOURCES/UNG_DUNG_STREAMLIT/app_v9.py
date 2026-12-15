"""MICROMIXER V9: exploratory surrogate and constrained NSGA-II application."""
from pathlib import Path
from html import escape
import base64
import json
import os
import time
from xml.etree import ElementTree

import altair as alt
import joblib
import numpy as np
import pandas as pd
import streamlit as st
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.optimize import minimize
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
from precomputed_designs_v9 import load_saved, select_geometry, meets_targets
import lucian_ui_v9 as lucian_ui
import geometry_view_v9 as geometry

ROOT = Path('D:/MICROMIXER_PROJECT') if os.name == 'nt' else Path('/mnt/d/MICROMIXER_PROJECT')
MODEL_DIR = Path(__file__).resolve().parent
MODEL = MODEL_DIR / 'extra_trees_132_final.pkl'
FINAL_METADATA = MODEL_DIR / 'extra_trees_132_final.metadata.json'
SAVED_DESIGNS = MODEL_DIR / 'precomputed_designs' / 'PHUONG_AN_NSGAII_AI_4_DANG_20261206.csv'
SAVED_METADATA = SAVED_DESIGNS.with_suffix('.metadata.json')
DATA_FILE = MODEL_DIR / 'MICROMIXER_132_MASTER.csv'
if not DATA_FILE.exists():
    DATA_FILE = ROOT / 'MICROMIXER_132_MASTER.csv'

FEATURES = ['shape', 'N_baffles', 'h_mm', 't_mm', 'S_mm']
LABEL = {
    'RECT': 'Chữ nhật',
    'TRI': 'Tam giác',
    'TRAP': 'Hình thang',
    'ROUND': 'Tam giác bo cong',
}
SHAPES = ['RECT', 'TRAP', 'ROUND', 'TRI']

st.set_page_config(page_title='Micromixer', layout='wide')

st.html(lucian_ui.app_styles())

logo_path = MODEL_DIR / 'tdtu_logo.png'
if logo_path.exists():
    logo_data = base64.b64encode(logo_path.read_bytes()).decode('ascii')
    logo_markup = f'<img src="data:image/png;base64,{logo_data}" alt="Logo Trường Đại học Tôn Đức Thắng">'
else:
    logo_markup = (
        '<svg viewBox="0 0 48 48" width="40" height="40" aria-hidden="true">'
        '<circle cx="24" cy="24" r="21" fill="none" stroke="#0066CC" stroke-width="2.4"/>'
        '<path d="M12 19h24M24 19v16M16 14h16" stroke="#0B3B75" stroke-width="2.6" stroke-linecap="round"/>'
        '<circle cx="24" cy="34.5" r="2.2" fill="#0066CC"/></svg>'
    )

st.markdown(
    f'<div class="university-header">'
    f'<div class="university-brand">'
    f'<div class="university-logo">{logo_markup}</div>'
    f'<div>'
    f'<div class="university-title">TRƯỜNG ĐẠI HỌC TÔN ĐỨC THẮNG</div>'
    f'<div class="university-faculty">KHOA ĐIỆN - ĐIỆN TỬ</div>'
    f'</div>'
    f'</div>'
    f'<div class="thesis-meta">'
    f'<strong>NGUYỄN QUỐC VIỆT - 42200505</strong>'
    f'<span class="thesis-major">Ngành Kỹ thuật Cơ - Điện tử</span>'
    f'<span class="thesis-advisor">GVHD: TS. Nguyễn Hoàng Nam</span>'
    f'</div>'
    f'</div>',
    unsafe_allow_html=True,
)

st.html(lucian_ui.hero())


@st.cache_resource
def load_model(path, mtime):
    return joblib.load(path)


@st.cache_data
def load_data(path, mtime):
    return pd.read_csv(path)


@st.cache_data
def load_saved_designs(csv_path, metadata_path, model_path, training_path, version_keys):
    frame, metadata = load_saved(csv_path, metadata_path, model_path, training_path)
    current_model = load_model(model_path, version_keys[2])
    if not np.allclose(current_model.predict(frame[FEATURES]),
                       frame[['MI_pred_percent', 'DeltaP_pred_Pa']].to_numpy(),
                       rtol=1e-12, atol=1e-12):
        raise ValueError('Dự đoán trong bảng không khớp mô hình đang nạp.')
    return frame, metadata


try:
    model = load_model(str(MODEL), MODEL.stat().st_mtime_ns)
    data = load_data(str(DATA_FILE), DATA_FILE.stat().st_mtime_ns)
except Exception as e:
    st.error(f'Không thể nạp mô hình hoặc dữ liệu: {e}')
    st.stop()


def input_frame(shape, n, h, t, s):
    return pd.DataFrame([[shape, int(n), h, t, s]], columns=FEATURES)


def valid(n, t, s):
    return t < s and 15.5 + (n - 1) * s + t / 2 <= 50


def light_table(frame):
    table = ElementTree.fromstring(frame.to_html(
        index=False, escape=True, classes='v7-table', border=0,
        float_format=lambda x: f'{x:.4f}', na_rep='—',
    ))
    numeric_columns = [i for i, dtype in enumerate(frame.dtypes) if pd.api.types.is_numeric_dtype(dtype)]
    for row in table.findall('./thead/tr') + table.findall('./tbody/tr'):
        for i, cell in enumerate(row):
            if i in numeric_columns:
                cell.set('class', 'numeric')
    st.markdown(
        '<div class="v7-table-wrap">'
        + ElementTree.tostring(table, encoding='unicode', method='html')
        + '</div>',
        unsafe_allow_html=True,
    )


def v7_ai_chart(frame, mi, dp):
    def domain(series):
        lo, hi = float(series.min()), float(series.max())
        margin = max((hi - lo) * 0.1, abs(lo) * 0.015, 0.1)
        return [lo - margin, hi + margin]

    frame = frame.copy()
    frame['Hình dạng'] = frame['shape'].map(LABEL)
    labels = [LABEL[x] for x in SHAPES]
    xd = domain(frame.DeltaP_pred_Pa)
    yd = domain(frame.MI_pred_percent)

    apple_palette = ['#0066CC', '#D97706', '#0F9D58', '#AF52DE']
    hover = alt.selection_point(name='hover_point', on='pointerover', clear='pointerout', fields=['shape', 'N_baffles', 'h_mm', 't_mm', 'S_mm'], empty=False)
    has_hover = 'isDefined(hover_point.N_baffles) && length(hover_point.N_baffles) > 0'

    cloud = alt.Chart(frame).mark_point(filled=True).encode(
        x=alt.X(
            'DeltaP_pred_Pa:Q',
            title='Sụt áp dự đoán (Pa)',
            scale=alt.Scale(domain=xd, zero=False),
            axis=alt.Axis(tickCount=6, format='.2f', labelPadding=10, titlePadding=18),
        ),
        y=alt.Y(
            'MI_pred_percent:Q',
            title='Chỉ số trộn dự đoán (%)',
            scale=alt.Scale(domain=yd, zero=False),
            axis=alt.Axis(tickCount=6, format='.1f', labelPadding=10, titlePadding=18),
        ),
        color=alt.Color(
            'Hình dạng:N',
            sort=labels,
            scale=alt.Scale(domain=labels, range=apple_palette),
            legend=None,
        ),
        shape=alt.Shape(
            'Hình dạng:N',
            sort=labels,
            scale=alt.Scale(domain=labels, range=['square', 'M-1,1 L-0.5,-1 L0.5,-1 L1,1 Z', 'M-1,1 L-0.28,-0.44 Q0,-1.56 0.28,-0.44 L1,1 Z', 'triangle-up']),
            legend=None,
        ),
        opacity=alt.condition(hover, alt.value(1), alt.value(alt.ExprRef(expr=f'{has_hover} ? 0.45 : 1'))),
        size=alt.condition(hover, alt.value(200), alt.value(110)),
        stroke=alt.condition(hover, alt.value('#1D1D1F'), alt.value('white')),
        strokeWidth=alt.condition(hover, alt.value(2), alt.value(0.5)),
        tooltip=[
            alt.Tooltip('Hình dạng:N', title='Hình dạng'),
            alt.Tooltip('N_baffles:Q', title='Số vách N', format='.0f'),
            alt.Tooltip('h_mm:Q', title='h (mm)', format='.4f'),
            alt.Tooltip('t_mm:Q', title='t (mm)', format='.4f'),
            alt.Tooltip('S_mm:Q', title='S (mm)', format='.4f'),
            alt.Tooltip('MI_pred_percent:Q', title='MI (%)', format='.2f'),
            alt.Tooltip('DeltaP_pred_Pa:Q', title='ΔP (Pa)', format='.2f'),
        ],
    ).add_params(hover)

    layers = [cloud]
    if yd[0] <= mi <= yd[1]:
        layers.append(
            alt.Chart(pd.DataFrame({'target': [mi]}))
            .mark_rule(color='#86868B', strokeDash=[6, 4])
            .encode(y='target:Q')
        )
        layers.append(alt.Chart(pd.DataFrame({'x': [xd[1]], 'y': [mi], 'label': [f'MI mục tiêu ({mi:g}%)']})).mark_text(align='right', baseline='bottom', dx=-5, dy=-4, color='#646970', fontSize=12, fontWeight=500).encode(x='x:Q', y='y:Q', text='label:N'))
    if xd[0] <= dp <= xd[1]:
        layers.append(
            alt.Chart(pd.DataFrame({'limit': [dp]}))
            .mark_rule(color='#86868B', strokeDash=[6, 4])
            .encode(x='limit:Q')
        )
        layers.append(alt.Chart(pd.DataFrame({'x': [dp], 'y': [yd[1]], 'label': [f'ΔP tối đa ({dp:g} Pa)']})).mark_text(align='right', baseline='top', dx=-5, dy=5, color='#646970', fontSize=12, fontWeight=500).encode(x='x:Q', y='y:Q', text='label:N'))

    # Keep the hint and the geometry in one reactive Vega label. Reading the
    # point selection also clears the label as soon as the pointer leaves it.
    hover_shape_label = '(' + ''.join(
        f'hover_point.shape[0] === {json.dumps(shape)} ? {json.dumps(LABEL[shape], ensure_ascii=False)} : '
        for shape in SHAPES
    ) + "'')"
    geometry_label = (
        hover_shape_label
        + " + '  ·   N = ' + format(hover_point.N_baffles[0], '.0f')"
        " + '  ·   h = ' + format(hover_point.h_mm[0], '.4f')"
        " + '  ·   t = ' + format(hover_point.t_mm[0], '.4f')"
        " + '  ·   S = ' + format(hover_point.S_mm[0], '.4f') + ' mm'"
    )
    hover_details = (
        alt.Chart(pd.DataFrame({'header': [0]}))
        .mark_text(
            align='left', baseline='middle', font='Inter', fontSize=12, fontWeight=500,
            limit=alt.ExprRef(expr='max(width - 4, 0)'),
            tooltip=None,
        )
        .encode(
            x=alt.value(0),
            y=alt.value(14),
            text=alt.value(alt.ExprRef(expr=f"{has_hover} ? (width > 620 ? {geometry_label} : {hover_shape_label} + ' · N = ' + format(hover_point.N_baffles[0], '.0f') + ' · Xem thông số trong tooltip') : (width > 400 ? 'Di chuột lên điểm để xem thông số chi tiết' : 'Di chuột lên điểm để xem thông số')")),
            color=alt.value(alt.ExprRef(expr=f"{has_hover} ? '#1D1D1F' : '#505762'")),
        )
    )
    # A fixed-height hover row keeps the plot stable. The wrapping HTML legend
    # above the chart uses the same four symbols and does not rely on pixels.
    separator = alt.Chart(pd.DataFrame({'header': [0]})).mark_rule(
        color='#EBEBF0', tooltip=None,
    ).encode(
        x=alt.value(0), x2=alt.value(alt.ExprRef(expr='width')), y=alt.value(30),
    )
    header = alt.layer(hover_details, separator).properties(height=32)
    plot = alt.layer(*layers).properties(height=450).interactive()
    return (
        alt.vconcat(header, plot, spacing=14)
        .resolve_scale(x='independent', y='independent')
        .properties(background='white', padding={'left': 8, 'top': 8, 'right': 16, 'bottom': 8})
        .configure_view(stroke=None)
        .configure_axis(
            labelFont='Inter',
            titleFont='Inter',
            labelFontWeight=500,
            titleFontWeight=500,
            labelColor='#646970',
            titleColor='#1D1D1F',
            gridColor='#EBEBF0',
            gridOpacity=0.9,
            labelFontSize=14,
            titleFontSize=16,
            domainColor='#D2D2D7',
            tickColor='#D2D2D7',
        )
        .configure_legend(
            labelFont='Inter',
            titleFont='Inter',
            labelFontWeight=600,
            labelColor='#1D1D1F',
            titleColor='#646970',
            labelFontSize=12,
            titleFontSize=12,
            orient='top',
            direction='horizontal',
            columns=4,
        )
    )


def draw(shape, n, h, t, s, *, key):
    specs = lucian_ui.baffle_specs(LABEL[shape], n, h, t, s)
    if key == 'layout_predict':
        with st.container(key='layout_predict_specs'):
            st.subheader('Thông số vách')
            st.markdown(specs, unsafe_allow_html=True)
        with st.container(key='layout_predict_arrangement'):
            st.subheader('Bố trí vách trong kênh')
            st.markdown(geometry.layout_panel(shape, float(h), float(t), float(s), count=int(n)), unsafe_allow_html=True)
            st.caption('Sơ đồ bố trí rút gọn khoảng cách dọc kênh để dễ quan sát.')
        with st.container(key='layout_predict_detail'):
            st.subheader('Chi tiết hình học vách')
            st.markdown(geometry.detail_panel(shape, float(h), float(t)), unsafe_allow_html=True)
        return
    svg = geometry.compact_schematic(shape, float(h), float(t), float(s), count=int(n))
    with st.container(key=key):
        st.subheader('Bố trí và thông số vách')
        st.markdown(specs, unsafe_allow_html=True)
        st.markdown(svg, unsafe_allow_html=True)
        st.caption('Sơ đồ bố trí rút gọn khoảng cách dọc kênh để dễ quan sát.')


def sync_design_value(source_key, target_key):
    value = st.session_state[source_key]
    if value is None:
        st.session_state[source_key] = st.session_state[target_key]
    else:
        st.session_state[target_key] = value


def send_candidate_to_predictor(shape, n, h, t, s):
    n_val = int(n)
    h_val, t_val, s_val = round(float(h), 4), round(float(t), 4), round(float(s), 4)
    st.session_state['v9_design_shape'] = shape
    for prefix, val in (('v9_design_n', n_val), ('v9_design_h', h_val),
                        ('v9_design_t', t_val), ('v9_design_s', s_val)):
        st.session_state[f'{prefix}_slider'] = val
        st.session_state[f'{prefix}_input'] = val
    st.session_state['v9_loaded_from_search'] = (
        f'{LABEL[shape]} · N = {n_val} · h = {h_val:.4f} mm · t = {t_val:.4f} mm · S = {s_val:.4f} mm'
    )


def nearest_cfd_anchor(df, shape, n, h, t, s):
    valid_mask = pd.Series(True, index=df.index)
    for col in ('MI_percent', 'DeltaP_Pa'):
        if col in df.columns:
            valid_mask &= np.isfinite(pd.to_numeric(df[col], errors='coerce'))
    sub = df.loc[valid_mask & (df['shape'] == shape)].copy()
    if sub.empty:
        sub = df.loc[valid_mask].copy()
    if sub.empty:
        return '', False
    dist = np.sqrt(
        ((sub['N_baffles'].astype(float) - float(n)) / 6.0) ** 2
        + ((sub['h_mm'].astype(float) - float(h)) / 0.25) ** 2
        + ((sub['t_mm'].astype(float) - float(t)) / 1.20) ** 2
        + ((sub['S_mm'].astype(float) - float(s)) / 4.30) ** 2
    )
    best_idx = dist.idxmin()
    row = sub.loc[best_idx]
    d_min = float(dist.loc[best_idx])
    if d_min < 1e-3:
        badge, sparse = 'Trùng mẫu CFD gốc', False
    elif d_min <= 0.14:
        badge, sparse = 'Gần mẫu CFD gốc', False
    elif d_min <= 0.28:
        badge, sparse = 'Mật độ mẫu trung bình', False
    else:
        badge, sparse = 'Vùng thưa mẫu huấn luyện', True
    badge_cls = 'cfd-anchor-badge is-sparse' if sparse else 'cfd-anchor-badge'
    geom_str = (
        f'{LABEL.get(row["shape"], row["shape"])} · N = {int(row["N_baffles"])} · '
        f'h = {float(row["h_mm"]):.4f} · t = {float(row["t_mm"]):.4f} · S = {float(row["S_mm"]):.4f} mm'
    )
    perf_str = f'MI = {float(row["MI_percent"]):.2f}% · ΔP = {float(row["DeltaP_Pa"]):.2f} Pa'
    markup = (
        '<section class="cfd-anchor-card" aria-label="Cấu hình CFD thực tế gần nhất">'
        f'<div class="cfd-anchor-head"><strong>Mẫu CFD thực tế gần nhất trong tập dữ liệu gốc</strong>'
        f'<span class="{badge_cls}">{escape(badge)}</span></div>'
        '<dl class="cfd-anchor-grid">'
        f'<div><dt>Thông số mẫu CFD</dt><dd>{escape(geom_str)}</dd></div>'
        f'<div><dt>Kết quả OpenFOAM</dt><dd>{escape(perf_str)}</dd></div>'
        f'<div><dt>Khoảng cách chuẩn hóa</dt><dd>{d_min:.3f}</dd></div>'
        '</dl></section>'
    )
    return markup, sparse


PERMUTATION_5X10 = [
    ('Bề dày t', 2.6787, 0.6994, 0.0563, 0.0437),
    ('Hình dạng vách', 2.5307, 1.0509, 0.2526, 0.1031),
    ('Số vách N', 1.7207, 0.6655, 0.5472, 0.1141),
    ('Chiều cao h', 1.2183, 0.4991, 0.5219, 0.1108),
    ('Khoảng cách S', 0.0925, 0.2692, 0.0029, 0.0264),
]


def permutation_importance_chart():
    perm_df = pd.DataFrame(
        PERMUTATION_5X10,
        columns=['Biến', 'MI_mean', 'MI_std', 'DP_mean', 'DP_std'],
    )

    def single_panel(mean_col, std_col, x_title, bar_color, fmt):
        ordered = perm_df.sort_values(mean_col, ascending=False).copy()
        ordered['Nhãn'] = [f'{m:{fmt}} ± {s:{fmt}}' for m, s in zip(ordered[mean_col], ordered[std_col])]
        xmax = float(ordered[mean_col].max()) * 1.42
        base = alt.Chart(ordered).encode(
            y=alt.Y('Biến:N', sort=ordered['Biến'].tolist(), title=None,
                    scale=alt.Scale(paddingInner=0.42, paddingOuter=0.3),
                    axis=alt.Axis(labelFontSize=13, labelPadding=12, labelLimit=170,
                                  domain=False, ticks=False, grid=False)),
            x=alt.X(f'{mean_col}:Q', title=x_title,
                    scale=alt.Scale(domain=[0, xmax]),
                    axis=alt.Axis(labelFontSize=12, titleFontSize=13, titlePadding=12,
                                  labelPadding=6, tickCount=5, tickSize=0, domain=False,
                                  grid=True, gridDash=[3, 5])),
            tooltip=[
                alt.Tooltip('Biến:N', title='Thông số'),
                alt.Tooltip('Nhãn:N', title='ΔMAE (trung bình ± độ lệch chuẩn)'),
            ],
        )
        return (
            base.mark_bar(color=bar_color, cornerRadiusEnd=5, size=22)
            + base.mark_text(align='left', baseline='middle', dx=8, font='Inter',
                             fontSize=12.5, fontWeight=600, color='#1D1D1F').encode(text='Nhãn:N')
        ).properties(height=185)

    mi_panel = single_panel('MI_mean', 'MI_std', 'Mức tăng MAE của MI (điểm %)', '#0066CC', '.2f')
    dp_panel = single_panel('DP_mean', 'DP_std', 'Mức tăng MAE của ΔP (Pa)', '#0F9D58', '.3f')
    return (
        alt.vconcat(mi_panel, dp_panel, spacing=18)
        .resolve_scale(x='independent', y='independent')
        .properties(padding={'top': 8, 'right': 28, 'bottom': 6, 'left': 8}, background='white')
        .configure_view(stroke=None)
        .configure(
            font='Inter',
            axis=alt.AxisConfig(
                labelFont='Inter', titleFont='Inter', labelColor='#1E3448',
                titleFontWeight=600, titleColor='#1E3448', gridColor='#E5E9F0',
                domainColor='#C9CDD4', tickColor='#C9CDD4',
            ),
        )
    )


def design_control(label, minimum, maximum, default, step, key, *, number_format=None):
    """One value, editable by either slider or numeric field across reruns."""
    slider_key, input_key = f'{key}_slider', f'{key}_input'
    st.session_state.setdefault(slider_key, default)
    st.session_state.setdefault(input_key, st.session_state[slider_key])
    st.markdown(f'**{label}**')
    slider_col, input_col = st.columns([1.6, 1], gap='small', vertical_alignment='center')
    with slider_col:
        st.slider(
            f'Điều chỉnh {label}', minimum, maximum, step=step,
            key=slider_key, format=number_format, label_visibility='collapsed',
            on_change=sync_design_value, args=(slider_key, input_key),
        )
    with input_col:
        st.number_input(
            f'Nhập {label}', min_value=minimum, max_value=maximum, step=step,
            key=input_key, format=number_format, label_visibility='collapsed',
            on_change=sync_design_value, args=(input_key, slider_key),
        )
    return st.session_state[slider_key]


class Mixer(Problem):
    def __init__(self, shape, counts, limits):
        nlo = min(counts) if len(counts) > 1 else counts[0] - 0.49
        nhi = max(counts) if len(counts) > 1 else counts[0] + 0.49
        super().__init__(
            n_var=4,
            n_obj=2,
            n_ieq_constr=2,
            xl=np.array([nlo, limits[0][0], limits[1][0], limits[2][0]]),
            xu=np.array([nhi, limits[0][1], limits[1][1], limits[2][1]]),
        )
        self.shape = shape
        self.counts = np.array(counts)

    def _evaluate(self, x, out, *args, **kwargs):
        n = self.counts[np.argmin(abs(x[:, 0, None] - self.counts[None, :]), axis=1)]
        frame = pd.DataFrame({
            'shape': self.shape,
            'N_baffles': n,
            'h_mm': x[:, 1],
            't_mm': x[:, 2],
            'S_mm': x[:, 3],
        })
        pred = model.predict(frame)
        out['F'] = np.column_stack((-pred[:, 0], pred[:, 1]))
        out['G'] = np.column_stack((x[:, 2] - x[:, 3] + 1e-8, 15.5 + (n - 1) * x[:, 3] + x[:, 2] / 2 - 50))


st.markdown(
    '<div class="qa-status" role="status">KẾT QUẢ CHỈ PHỤC VỤ ĐÁNH GIÁ VÀ THIẾT KẾ, '
    'CẦN KIỂM CHỨNG BẰNG MÔ PHỎNG CFD.</div>',
    unsafe_allow_html=True,
)
tab1, tab2, tab3 = st.tabs(['TÌM THIẾT KẾ', 'DỰ ĐOÁN THIẾT KẾ', 'CƠ SỞ THIẾT KẾ'])

with tab1:
    with st.container(border=True, key='operating_card'):
        st.subheader('1. Điều kiện vận hành')
        st.write(
            'Bộ dữ liệu dùng chất lỏng tham chiếu có tính chất gần nước. '
            'Hai dòng vào có cùng vật tính và các vách được đặt so le dọc theo kênh.'
        )
        st.write(
            '**Re = 3,34** là số Reynolds cố định trong mô phỏng. '
            'Giá trị này đặc trưng cho điều kiện dòng chảy của bộ dữ liệu và không phải thông số cần nhập.'
        )

    with st.container(border=True, key='target_card'):
        st.subheader('2. Mục tiêu thiết kế')
        c1, c2 = st.columns(2)
        mi = c1.number_input(
            'Chỉ số hòa trộn tối thiểu cần đạt (%)',
            min_value=0.0,
            max_value=100.0,
            value=st.session_state.get('v9_targets', (None, None))[0],
            placeholder='Nhập MI mong muốn',
            key='v9_target_mi',
        )
        dp = c2.number_input(
            'Độ chênh lệch áp suất tối đa cho phép (Pa)',
            min_value=0.1,
            max_value=1000.0,
            value=st.session_state.get('v9_targets', (None, None))[1],
            placeholder='Nhập ΔP tối đa',
            key='v9_target_dp',
        )
        condition_labels = {
            'Cân bằng MI–ΔP': 'Sụt áp thấp nhất (ΔP thấp)',
            'MI cao nhất trong giới hạn ΔP': 'Độ trộn cao nhất (MI cao)',
            'Điểm cân bằng Pareto': 'Cân bằng hai mục tiêu (gần điểm lý tưởng)',
        }
        previous_objective = st.session_state.get(
            'v9_priority_order',
            st.session_state.get('v9_condition', 'Cân bằng MI–ΔP'),
        )
        objective_keys = list(condition_labels)
        objective = st.selectbox(
            'Ưu tiên xếp phương án', objective_keys, format_func=condition_labels.get,
            index=objective_keys.index(previous_objective) if previous_objective in condition_labels else 0,
            key='v9_priority_order',
        )
        st.caption('Mọi phương án đều đạt MI tối thiểu và không vượt ΔP tối đa đã nhập. Mục này chỉ đổi thứ tự hiển thị ngay lập tức, không cần chạy tìm kiếm lại.')
        if objective == 'MI cao nhất trong giới hạn ΔP':
            st.caption('Đang ưu tiên: xếp phương án có MI dự đoán cao nhất lên đầu.')
        elif objective == 'Điểm cân bằng Pareto':
            st.caption('Đang ưu tiên: xếp phương án cân bằng nhất giữa MI cao và ΔP thấp lên đầu.')
        else:
            st.caption('Đang ưu tiên: xếp phương án có ΔP dự đoán thấp nhất lên đầu.')
        with st.expander('Tùy chọn hình học vách (không bắt buộc)'):
            custom = st.checkbox('Áp dụng tùy chọn vách')
            st.caption('Không bật: xét toàn miền. Bật: chỉ xét phạm vi vách đã chọn. Nếu bảng chưa có phương án phù hợp, ứng dụng tự chạy NSGA-II.')
            counts = st.multiselect(
                'Số lượng vách được xét',
                list(range(2, 9)),
                default=list(range(2, 9)),
                disabled=not custom,
            )
            lh = st.slider('Phạm vi h (mm)', 0.2, 0.45, (0.2, 0.45), 0.0001, disabled=not custom, format='%.4f')
            lt = st.slider('Phạm vi t (mm)', 0.3, 1.5, (0.3, 1.5), 0.0001, disabled=not custom, format='%.4f')
            ls = st.slider('Phạm vi S (mm)', 1.1, 5.4, (1.1, 5.4), 0.0001, disabled=not custom, format='%.4f')

    if not custom:
        counts = list(range(2, 9))
        lh = (0.2, 0.45)
        lt = (0.3, 1.5)
        ls = (1.1, 5.4)

    search_signature = (mi, dp, custom, tuple(counts), lh, lt, ls)
    if st.button('TÌM THIẾT KẾ', type='primary', use_container_width=True):
        if mi is None or dp is None:
            st.warning('Vui lòng nhập cả MI tối thiểu và ΔP tối đa trước khi tìm thiết kế.')
            st.stop()
        st.session_state['v9_targets'] = search_signature
        start = time.perf_counter()
        runs = []
        if not counts or any(a >= b for a, b in (lh, lt, ls)):
            st.error('Hãy chọn số vách và các khoảng h, t, S có độ rộng lớn hơn 0.')
            st.session_state['v9_front'] = pd.DataFrame()
            st.stop()
        task_ui = st.empty()
        task_ui.markdown(lucian_ui.task_steps(1, message='Tra bảng đã lưu'), unsafe_allow_html=True)
        failed_runs = []
        seeds = (42, 100, 2026)
        saved_rows = pd.DataFrame()
        st.session_state['v9_saved_reason'] = ''
        try:
            version_keys = tuple(p.stat().st_mtime_ns for p in
                                 (SAVED_DESIGNS, SAVED_METADATA, MODEL, FINAL_METADATA))
            saved, _ = load_saved_designs(
                str(SAVED_DESIGNS), str(SAVED_METADATA), str(MODEL), str(FINAL_METADATA), version_keys)
            saved_rows = select_geometry(saved, counts, (lh, lt, ls))
        except (OSError, ValueError, KeyError, TypeError) as error:
            st.session_state['v9_saved_reason'] = str(error)
        if not saved_rows.empty and not meets_targets(saved_rows, mi, dp).empty:
            runs = [saved_rows[FEATURES + ['MI_pred_percent', 'DeltaP_pred_Pa']]]
            st.session_state['v9_search_source'] = 'Bảng phương án đã lưu'
        else:
            st.session_state['v9_search_source'] = 'NSGA-II tính mới'
            with st.container():
                task_ui.markdown(lucian_ui.task_steps(1, message='NSGA-II · 0/12 lượt'), unsafe_allow_html=True)
                for shape in LABEL:
                    for seed in seeds:
                        res = minimize(
                            Mixer(shape, counts, (lh, lt, ls)),
                            NSGA2(pop_size=50),
                            ('n_gen', 100),
                            seed=seed,
                            verbose=False,
                        )
                        if res.X is None:
                            failed_runs.append(f'{LABEL[shape]} (seed {seed})')
                        else:
                            xx = np.atleast_2d(res.X)
                            ff = np.atleast_2d(res.F)
                            ns = np.array(counts)[np.argmin(abs(xx[:, 0, None] - np.array(counts)[None, :]), axis=1)]
                            runs.append(
                                pd.DataFrame({
                                    'shape': shape,
                                    'N_baffles': ns,
                                    'h_mm': xx[:, 1],
                                    't_mm': xx[:, 2],
                                    'S_mm': xx[:, 3],
                                    'MI_pred_percent': -ff[:, 0],
                                    'DeltaP_pred_Pa': ff[:, 1],
                                })
                            )
                        completed = len(runs) + len(failed_runs)
                        task_ui.markdown(lucian_ui.task_steps(1, message=f'NSGA-II · {completed}/12 lượt'), unsafe_allow_html=True)
        task_ui.markdown(lucian_ui.task_steps(2, message=st.session_state['v9_search_source']), unsafe_allow_html=True)
        st.session_state['v9_failed_runs'] = failed_runs
        if runs:
            all_rows = pd.concat(runs, ignore_index=True).drop_duplicates(
                subset=['shape', 'N_baffles', 'h_mm', 't_mm', 'S_mm']
            )
            st.session_state['v9_all'] = all_rows
            feasible = meets_targets(all_rows, mi, dp)
            if not feasible.empty:
                idx = NonDominatedSorting().do(
                    np.column_stack((-feasible.MI_pred_percent, feasible.DeltaP_pred_Pa)),
                    only_non_dominated_front=True,
                    )
                front = feasible.iloc[idx].drop_duplicates().sort_values('DeltaP_pred_Pa')
                st.session_state['v9_front'] = front
            else:
                st.session_state['v9_front'] = pd.DataFrame()
        else:
            st.session_state['v9_all'] = pd.DataFrame()
            st.session_state['v9_front'] = pd.DataFrame()
        task_ui.markdown(lucian_ui.task_steps(3, message=st.session_state['v9_search_source']), unsafe_allow_html=True)
        st.session_state['v9_search_seconds'] = time.perf_counter() - start
        task_ui.empty()

    if 'v9_front' in st.session_state:
        if st.session_state.get('v9_search_source'):
            if st.session_state.get('v9_targets') == search_signature:
                st.markdown(lucian_ui.task_steps(
                    4, source=st.session_state['v9_search_source'],
                    message=st.session_state['v9_search_source'],
                    seconds=st.session_state.get('v9_search_seconds', 0),
                    result_count=len(st.session_state['v9_front']),
                ), unsafe_allow_html=True)
            else:
                st.caption(f'{st.session_state["v9_search_source"]}. Thời gian xử lý: '
                           f'{st.session_state.get("v9_search_seconds", 0):.2f} giây.')
        if st.session_state.get('v9_failed_runs'):
            st.warning('Một số lượt tìm kiếm không trả về nghiệm khả thi: ' + ', '.join(st.session_state['v9_failed_runs']) + '. Kết quả so sánh có thể chưa đầy đủ.')
        front = st.session_state['v9_front']
        if st.session_state.get('v9_targets') != search_signature:
            st.info('Mục tiêu đã thay đổi. Hãy chạy tìm kiếm lại để cập nhật kết quả.')
            front = pd.DataFrame()
        if front.empty:
            st.info('Chưa tìm thấy phương án thỏa mục tiêu trong tập nghiệm đã xét. Hãy điều chỉnh yêu cầu.')
        else:
            with st.container(key='search_summary'):
                k1, k2, k3 = st.columns(3)
                k1.metric('Phương án Pareto đạt chuẩn', len(front))
                k2.metric('MI cao nhất', f'{front.MI_pred_percent.max():.2f}%')
                k3.metric('ΔP thấp nhất', f'{front.DeltaP_pred_Pa.min():.2f} Pa')
            st.subheader('So sánh bốn hình dạng')
            all_rows = st.session_state['v9_all']
            selected = meets_targets(all_rows, mi, dp)
            summary = []
            for shape_key in SHAPES:
                s_df = selected[selected['shape'] == shape_key]
                best = s_df.sort_values(['MI_pred_percent', 'DeltaP_pred_Pa'], ascending=[False, True]).head(1)
                summary.append({
                    'Hình dạng': LABEL[shape_key],
                    'Có kết quả': int((all_rows['shape'] == shape_key).sum()),
                    'Đạt yêu cầu': len(s_df),
                    'MI dự đoán (%)': None if best.empty else float(best.iloc[0].MI_pred_percent),
                    'ΔP dự đoán (Pa)': None if best.empty else float(best.iloc[0].DeltaP_pred_Pa),
                })
            light_table(pd.DataFrame(summary))

            st.subheader('Phương án không bị trội')
            if objective == 'MI cao nhất trong giới hạn ΔP':
                front = front.sort_values(['MI_pred_percent', 'DeltaP_pred_Pa'], ascending=[False, True])
            elif objective == 'Điểm cân bằng Pareto' and len(front) > 1:
                mi_span = max(float(front.MI_pred_percent.max() - front.MI_pred_percent.min()), 1e-9)
                dp_span = max(float(front.DeltaP_pred_Pa.max() - front.DeltaP_pred_Pa.min()), 1e-9)
                utopia_d = (((front.MI_pred_percent.max() - front.MI_pred_percent) / mi_span) ** 2
                            + ((front.DeltaP_pred_Pa - front.DeltaP_pred_Pa.min()) / dp_span) ** 2)
                front = front.assign(_utopia_d=utopia_d).sort_values(['_utopia_d', 'DeltaP_pred_Pa']).drop(columns=['_utopia_d'])
            else:
                front = front.sort_values(['DeltaP_pred_Pa', 'MI_pred_percent'], ascending=[True, False])
            readable = front.rename(
                columns={
                    'shape': 'Hình dạng',
                    'N_baffles': 'Số vách',
                    'h_mm': 'h (mm)',
                    't_mm': 't (mm)',
                    'S_mm': 'S (mm)',
                    'MI_pred_percent': 'MI dự đoán (%)',
                    'DeltaP_pred_Pa': 'ΔP dự đoán (Pa)',
                }
            ).copy()
            readable['Hình dạng'] = readable['Hình dạng'].map(LABEL)
            light_table(readable)

            index = st.selectbox(
                'Xem bố trí phương án',
                range(len(front)),
                format_func=lambda i: (
                    f'Phương án {i + 1} · {LABEL[front.iloc[i]["shape"]]} '
                    f'(N = {int(front.iloc[i].N_baffles)}) — '
                    f'MI {front.iloc[i].MI_pred_percent:.2f}%, ΔP {front.iloc[i].DeltaP_pred_Pa:.2f} Pa'
                ),
            )
            r = front.iloc[index]
            draw(r['shape'], r.N_baffles, r.h_mm, r.t_mm, r.S_mm, key='layout_search')

            act_col1, act_col2 = st.columns(2, gap='small')
            with act_col1:
                st.button(
                    'CHUYỂN SANG DỰ ĐOÁN THIẾT KẾ',
                    use_container_width=True,
                    on_click=send_candidate_to_predictor,
                    args=(r['shape'], int(r.N_baffles), float(r.h_mm), float(r.t_mm), float(r.S_mm)),
                )
            with act_col2:
                st.download_button(
                    'TẢI CÁC PHƯƠNG ÁN AI (.CSV)',
                    readable.to_csv(index=False).encode('utf-8-sig'),
                    file_name='AI_Pareto.csv',
                    mime='text/csv',
                    use_container_width=True,
                )
            current_transfer_desc = (
                f'{LABEL[r["shape"]]} · N = {int(r.N_baffles)} · '
                f'h = {round(float(r.h_mm), 4):.4f} mm · '
                f't = {round(float(r.t_mm), 4):.4f} mm · '
                f'S = {round(float(r.S_mm), 4):.4f} mm'
            )
            if st.session_state.get('v9_loaded_from_search') == current_transfer_desc:
                st.caption('Đã nạp bộ thông số của phương án này sang thẻ DỰ ĐOÁN THIẾT KẾ để khảo sát độ nhạy.')

            with st.container(key='tradeoff_controls'):
                chart_title, chart_choice = st.columns([1.05, 1.7], vertical_alignment='center')
                chart_title.subheader('Đánh đổi giữa độ trộn và sụt áp')
                scope = chart_choice.radio(
                    'Phạm vi biểu đồ',
                    ['Chỉ các phương án Pareto đạt yêu cầu', 'Tất cả các phương án Pareto'],
                    horizontal=True,
                    label_visibility='collapsed',
                    help='Tất cả các phương án Pareto bao gồm Pareto riêng của từng dạng vách, trước khi lọc mục tiêu người dùng và Pareto chung.',
                )
            if scope.startswith('Chỉ'):
                chart_data = front
            else:
                local_fronts = []
                for _, shape_rows in all_rows.groupby('shape', sort=False):
                    indices = NonDominatedSorting().do(
                        np.column_stack((-shape_rows.MI_pred_percent, shape_rows.DeltaP_pred_Pa)),
                        only_non_dominated_front=True,
                    )
                    local_fronts.append(shape_rows.iloc[indices])
                chart_data = pd.concat(local_fronts, ignore_index=True)
            with st.container(key='tradeoff_chart'):
                legend_paths = [
                    'M-1,-1 H1 V1 H-1 Z',
                    'M-1,1 L-0.5,-1 L0.5,-1 L1,1 Z',
                    'M-1,1 L-0.28,-0.44 Q0,-1.56 0.28,-0.44 L1,1 Z',
                    'M-1,1 L0,-1 L1,1 Z',
                ]
                st.markdown(
                    '<div class="tradeoff-legend" aria-label="Chú thích hình dạng">' + ''.join(
                        f'<span><svg viewBox="-1.2 -1.2 2.4 2.4" aria-hidden="true"><path d="{path}" fill="{color}"/></svg>{LABEL[shape_key]}</span>'
                        for shape_key, path, color in zip(SHAPES, legend_paths, ['#0066CC', '#D97706', '#0F9D58', '#AF52DE'])
                    ) + '</div>', unsafe_allow_html=True,
                )
                st.altair_chart(v7_ai_chart(chart_data, mi, dp), width='stretch', theme=None)
            st.caption('Biểu đồ tổng hợp từ các phương án NSGA-II')

with tab2:
    st.caption('Nhập thông số hình học để dự đoán nhanh hiệu suất bằng mô hình ExtraTrees và đối chiếu với mẫu CFD gần nhất.')
    if st.session_state.get('v9_loaded_from_search'):
        st.caption(f'Đang nạp từ mục Tìm thiết kế: {st.session_state["v9_loaded_from_search"]}.')
    with st.container(key='prediction_workspace'):
        left_col, right_col = st.columns([1, 1.7], gap='large')
        with left_col, st.container(key='design_input'):
            st.subheader('Dự đoán từ thiết kế')
            st.markdown(
                '<div class="reference-specs"><span>L = 50 mm</span><span>W = 1 mm</span>'
                '<span>H = 0,5 mm</span><span>Re = 3,34</span></div>', unsafe_allow_html=True,
            )
            shape = st.selectbox('Hình dạng', list(LABEL), format_func=LABEL.get, key='v9_design_shape')
            st.caption('Kéo hoặc nhập giá trị.')
            n = design_control('Số vách', 2, 8, 4, 1, 'v9_design_n')
            h = design_control('h (mm)', 0.20, 0.45, 0.30, 0.0001, 'v9_design_h', number_format='%.4f')
            t = design_control('t (mm)', 0.30, 1.50, 0.50, 0.0001, 'v9_design_t', number_format='%.4f')
            s = design_control('S (mm)', 1.10, 5.40, 3.00, 0.0001, 'v9_design_s', number_format='%.4f')

        with right_col:
            if not valid(n, t, s):
                st.error('Hình học không hợp lệ: cần t < S và vách cuối nằm trong kênh 50 mm.')
            else:
                pred = model.predict(input_frame(shape, n, h, t, s))[0]
                a, b = st.columns(2)
                a.metric('MI dự đoán', f'{pred[0]:.3f}%')
                b.metric('ΔP dự đoán', f'{pred[1]:.3f} Pa')
                draw(shape, n, h, t, s, key='layout_predict')
                anchor_markup, is_sparse = nearest_cfd_anchor(data, shape, n, h, t, s)
                if anchor_markup:
                    st.markdown(anchor_markup, unsafe_allow_html=True)
                single_export = pd.DataFrame([{
                    'Hình dạng': LABEL[shape],
                    'Số vách': int(n),
                    'h (mm)': round(float(h), 4),
                    't (mm)': round(float(t), 4),
                    'S (mm)': round(float(s), 4),
                    'MI dự đoán (%)': round(float(pred[0]), 4),
                    'ΔP dự đoán (Pa)': round(float(pred[1]), 4),
                }])
                st.download_button(
                    'TẢI HỒ SƠ CẤU HÌNH ĐANG XÉT (.CSV)',
                    single_export.to_csv(index=False).encode('utf-8-sig'),
                    file_name=f'Cau_hinh_{shape}_N{int(n)}.csv',
                    mime='text/csv',
                )
                if (n < 4 and h < 0.25) or is_sparse:
                    st.warning(
                        'Cấu hình nằm ở vùng ít vách hoặc mật độ mẫu huấn luyện thưa hơn. '
                        'Kết quả dự đoán dùng để sàng lọc sơ bộ và cần đối chiếu bằng mô phỏng CFD trước khi chốt kích thước.'
                    )

with tab3:
    st.caption('Cơ sở mô phỏng, hình học và mô hình thay thế đang được sử dụng trong ứng dụng.')
    if FINAL_METADATA.exists():
        basis_metadata = json.loads(FINAL_METADATA.read_text(encoding='utf8'))
    else:
        basis_metadata = {}
    model_samples = basis_metadata.get('n_samples', 'chưa xác minh')

    with st.container(key='basis_physics'):
        st.subheader('1. Điều kiện vận hành & Vật lý')
        # Derived only for this reference datasheet, never supplied to the model.
        reference_width_mm, reference_depth_mm = 1.0, 0.5
        reference_nu, reference_diffusivity, reference_velocity = 1e-6, 1e-9, 0.00501
        hydraulic_mm = 2 * reference_width_mm * reference_depth_mm / (reference_width_mm + reference_depth_mm)
        reference_re = reference_velocity * (hydraulic_mm / 1000) / reference_nu
        reference_sc = reference_nu / reference_diffusivity
        reference_pe = reference_re * reference_sc
        physics_kpis = [
            ('Số Reynolds (Re)', f'{reference_re:.2f}'.replace('.', ','), 'Dòng chảy tầng'),
            ('Đường kính thủy lực (Dₕ)', f'{hydraulic_mm:.4f}'.replace('.', ',') + ' mm', ''),
            ('Số Schmidt (Sc)', f'{reference_sc:,.0f}'.replace(',', '.'), ''),
            ('Số Péclet (Pe)', f'{reference_pe:,.0f}'.replace(',', '.'), 'Đối lưu chiếm ưu thế'),
        ]
        st.markdown(
            '<dl class="basis-kpi-grid">' + ''.join(
                f'<div class="basis-kpi"><dt>{escape(label)}</dt><dd>{escape(value)}</dd>'
                + (f'<small>{escape(note)}</small>' if note else '') + '</div>'
                for label, value, note in physics_kpis
            ) + '</dl>', unsafe_allow_html=True,
        )
        spec_groups = [
            ('Kênh cơ sở & Điều kiện biên', [
                (('Kích thước kênh', '(L × W × H)'), ('50 × 1 × 0,5 mm',)),
                ('Bố trí vách cản', ('So le', 'Tâm vách đầu tại x = 15,5 mm')),
                ('Chế độ dòng chảy', ('Chảy tầng', 'Chất lỏng không nén được')),
                ('Nồng độ vào hai nhánh', ('C = 1 và C = 0', '(cùng vật tính)')),
                ('Thành kênh & vách cản', 'Không trượt'),
            ]),
            ('Vật tính chất lỏng & Vận hành', [
                ('Khối lượng riêng (ρ)', '1.000 kg/m³'),
                (('Độ nhớt động học', '(ν)'), '10⁻⁶ m²/s'),
                (('Độ nhớt động lực', '(μ = ρν)'), '1 mPa·s'),
                (('Hệ số khuếch tán', 'chất đánh dấu (D)'), '10⁻⁹ m²/s'),
                (('Vận tốc vào hai nhánh', '(U)'), '0,00501 m/s'),
            ]),
        ]
        st.markdown(
            '<div class="spec-sheet-grid">' + ''.join(
                f'<section class="spec-sheet-card"><h4>{escape(title)}</h4><dl>' + ''.join(
                    f'<div class="spec-sheet-row"><dt>{lucian_ui.spec_text(label)}</dt><dd>{lucian_ui.spec_text(value)}</dd></div>'
                    for label, value in rows
                ) + '</dl></section>' for title, rows in spec_groups
            ) + '</div>', unsafe_allow_html=True,
        )
        st.caption('Chất lỏng tham chiếu thiết lập dựa trên tính chất tham chiếu của nước ở điều kiện nhiệt độ phòng.')

    with st.container(key='basis_shapes'):
        st.subheader('2. Trực quan hóa 4 dạng vách cản')
        st.write('Bốn biên dạng được dùng cùng hệ tham số: chiều cao h, bề dày chân t và khoảng cách tâm vách S.')
        shape_notes = {
            'RECT': 'Hai cạnh bên thẳng, bề rộng không đổi.',
            'TRAP': 'Chân rộng, đỉnh phẳng và thu hẹp.',
            'ROUND': 'Biên dạng tam giác có phần đỉnh bo cong.',
            'TRI': 'Hai cạnh nghiêng gặp nhau tại đỉnh nhọn.',
        }
        shape_sample_mask = pd.Series(True, index=data.index)
        for target in ['MI_percent', 'DeltaP_Pa']:
            if target in data.columns:
                shape_sample_mask &= np.isfinite(pd.to_numeric(data[target], errors='coerce'))
        shape_sample_counts = {
            shape_key: int(((data['shape'] == shape_key) & shape_sample_mask).sum())
            for shape_key in SHAPES
        } if 'shape' in data.columns else {}
        st.markdown(lucian_ui.shape_tiles([
            (s, LABEL[s], shape_sample_counts.get(s, 0), shape_notes[s], geometry.shape_profile(s))
            for s in SHAPES
        ]), unsafe_allow_html=True)
        st.markdown(
            '<dl class="domain-strip" aria-label="Miền tham số và ràng buộc hình học">'
            '<div><dt>Số vách N</dt><dd>2 – 8 (số nguyên)</dd></div>'
            '<div><dt>Chiều cao h</dt><dd>0,20 – 0,45 mm</dd></div>'
            '<div><dt>Bề dày chân t</dt><dd>0,30 – 1,50 mm</dd></div>'
            '<div><dt>Khoảng cách S</dt><dd>1,10 – 5,40 mm</dd></div>'
            '<div class="domain-constraints"><dt>Ràng buộc hình học</dt><dd>t &lt; S · 15,5 + (N − 1)S + t/2 ≤ 50 mm</dd></div>'
            '</dl>', unsafe_allow_html=True,
        )

    with st.container(key='basis_ai'):
        st.subheader('3. Kiến trúc mô hình')
        estimator = model.named_steps['model']
        preprocess = model.named_steps['preprocess']
        parameters = estimator.get_params()
        st.markdown(
            '<div class="ai-pipeline">'
            f'<div class="ai-stage"><small>01 · ĐẦU VÀO</small><strong>{len(FEATURES)} thông số hình học</strong><p>Hình dạng, số vách, chiều cao, bề dày và khoảng cách giữa các vách.</p></div>'
            f'<div class="ai-stage"><small>02 · MÔ HÌNH THAY THẾ</small><strong>ExtraTrees</strong><p>Kết hợp dự đoán từ {parameters["n_estimators"]} cây để ước lượng chỉ số hòa trộn và độ chênh lệch áp suất.</p></div>'
            '<div class="ai-stage"><small>03 · ĐẦU RA & TỐI ƯU</small><strong>MI (%) & ΔP (Pa)</strong><p>Kết quả dùng để đánh giá và thiết kế, không phải kết quả CFD.</p></div>'
            '</div>', unsafe_allow_html=True,
        )
        importance_labels = {
            'shape': 'Hình dạng vách', 'N_baffles': 'Số vách N',
            'h_mm': 'Chiều cao h', 't_mm': 'Bề dày t', 'S_mm': 'Khoảng cách S',
        }
        feature_names = preprocess.get_feature_names_out()
        importances = np.asarray(estimator.feature_importances_)
        grouped = dict.fromkeys(FEATURES, 0.0)
        for name, importance in zip(feature_names, importances):
            original = 'shape' if name.startswith('shape__') else name.split('__', 1)[-1]
            if original not in grouped:
                raise ValueError(f'Không nhận diện được biến mô hình: {name}')
            grouped[original] += float(importance)
        importance_frame = pd.DataFrame([
            {'Biến': importance_labels[name], 'Mức quan trọng (%)': score * 100}
            for name, score in grouped.items()
        ]).sort_values('Mức quan trọng (%)', ascending=False)
        importance_base = alt.Chart(importance_frame).encode(
            y=alt.Y('Biến:N', sort=importance_frame['Biến'].tolist(), title=None,
                    scale=alt.Scale(paddingInner=0.5, paddingOuter=0.35),
                    axis=alt.Axis(labelFontSize=14, labelPadding=14, labelLimit=180,
                                  domain=False, ticks=False, grid=False)),
            x=alt.X('Mức quan trọng (%):Q', title='Mức quan trọng (%)',
                    scale=alt.Scale(domain=[0, max(importance_frame['Mức quan trọng (%)']) * 1.22]),
                    axis=alt.Axis(labelFontSize=12, titleFontSize=13, titlePadding=16,
                                  labelPadding=8, tickCount=5, tickSize=0, domain=False,
                                  grid=True, gridDash=[3, 5])),
            tooltip=[alt.Tooltip('Biến:N'), alt.Tooltip('Mức quan trọng (%):Q', format='.2f')],
        )
        importance_chart = (
            importance_base.mark_bar(color='#0066CC', cornerRadiusEnd=5, size=26)
            + importance_base.transform_calculate(
                value_label="format(datum['Mức quan trọng (%)'], '.1f') + '%'",
            ).mark_text(align='left', baseline='middle', dx=10, font='Inter', fontSize=14, fontWeight=600, color='#1D1D1F').encode(
                text=alt.Text('value_label:N'))
        ).properties(height=310, padding={'top': 12, 'right': 28, 'bottom': 8, 'left': 8},
                     background='white').configure_view(stroke=None).configure(
            font='Inter', axis=alt.AxisConfig(
                labelFont='Inter', titleFont='Inter', labelColor='#1E3448',
                titleColor='#1E3448', gridColor='#E5E9F0', domainColor='#C9CDD4',
                tickColor='#C9CDD4'),
        )
        top_feature = importance_frame.iloc[0]
        with st.container(key='basis_analysis'):
            left_ai, right_ai = st.columns([1.3, 1.0], gap='large')
            with left_ai:
                st.markdown('**Độ quan trọng của các biến đầu vào**')
                importance_mode = st.radio(
                    'Phương pháp đánh giá độ quan trọng biến',
                    ['Độ quan trọng hoán vị (ΔMAE)', 'Tỷ trọng phân nhánh trong cây (MDI %)'],
                    horizontal=True,
                    label_visibility='collapsed',
                    key='v9_importance_mode',
                )
                if importance_mode.startswith('Độ quan trọng hoán vị'):
                    st.altair_chart(permutation_importance_chart(), width='stretch', theme=None)
                    st.caption('Mức tăng MAE trung bình ± độ lệch chuẩn qua 5 phần kiểm định chéo × 10 lần lặp hoán vị (50 lượt đánh giá).')
                else:
                    st.altair_chart(importance_chart, width='stretch', theme=None)
                    st.caption('Tỷ trọng giảm độ không thuần nhất nội tại của ExtraTrees trên hai đầu ra gộp chung (tổng bằng 100%).')
            with right_ai:
                if importance_mode.startswith('Độ quan trọng hoán vị'):
                    reading_note = (
                        'Bề dày chân vách t (2,68 ± 0,70 điểm %) và dạng vách (2,53 ± 1,05 điểm %) ảnh hưởng lớn nhất tới dự đoán MI, '
                        'trong khi số vách N (0,547 ± 0,114 Pa) và chiều cao vách h (0,522 ± 0,111 Pa) chi phối chủ yếu ΔP.'
                    )
                else:
                    reading_note = (
                        f'{top_feature["Biến"]} chiếm tỷ trọng phân nhánh cao nhất ({top_feature["Mức quan trọng (%)"]:.2f}%). '
                        'Chỉ số MDI phản ánh tần suất và mức giảm phương sai gộp trong cây, không tách riêng từng đầu ra.'
                    )
                ai_notes = [
                    ('Dữ liệu huấn luyện & Kiểm định chéo',
                     f'Huấn luyện trên {model_samples} cấu hình CFD hợp lệ. Kiểm định chéo 5 phần đạt MAE = 2,531 điểm % đối với MI (R² = 0,697) và MAE = 0,405 Pa đối với ΔP (R² = 0,857).'),
                    ('Nhận xét vai trò thông số', reading_note),
                    ('Phạm vi áp dụng & Kiểm chứng CFD',
                     'Áp dụng trong miền tham số khảo sát tại Re = 3,34. Phương án được chọn cần đối chiếu lại bằng mô phỏng CFD trước khi chốt thiết kế.'),
                ]
                st.markdown('<div class="ai-notes-grid">' + ''.join(
                    f'<section class="ai-note-card"><h4>{escape(title)}</h4><p>{escape(body)}</p></section>'
                    for title, body in ai_notes
                ) + '</div>', unsafe_allow_html=True)
        with st.expander('Cơ chế tìm kiếm đa mục tiêu (NSGA-II) & Phương pháp đánh giá biến'):
            st.write('Mô hình triển khai được huấn luyện trên toàn bộ 131 cấu hình CFD hợp lệ nhằm khai thác tối đa thông tin hình học trong miền khảo sát. Độ chính xác tổng quát được đánh giá bằng kiểm định chéo 5 phần và đối chiếu trực tiếp trên các cấu hình CFD kiểm chứng độc lập.')
            st.write('Đường kính thủy lực Dₕ tính theo tiết diện kênh cơ sở (L × W × H = 50 × 1 × 0,5 mm) tại chế độ dòng tầng cố định Re = 3,34 với vật tính tham chiếu của nước ở nhiệt độ phòng.')
            st.markdown('**Tìm kiếm thiết kế đa mục tiêu**')
            st.write('Ứng dụng tra cứu trước trên tập phương án Pareto đã tính sẵn bằng NSGA-II độc lập cho 4 dạng vách (mỗi dạng 3 lượt với seed 42, 100 và 2026, quần thể 50, 100 thế hệ). Khi người dùng thu hẹp miền hình học tùy chọn chưa có nghiệm lưu sẵn, ứng dụng tự động kích hoạt 12 lượt NSGA-II mới với cùng ngân sách tính toán và trích xuất biên không bị trội.')
            st.write('Mọi phương án đều thỏa mãn ràng buộc không chồng lấn vách (t < S) và nằm gọn trong chiều dài kênh 50 mm (15,5 + (N − 1)S + t/2 ≤ 50 mm).')
            st.markdown('**Hai góc nhìn về độ quan trọng biến**')
            st.write('Độ quan trọng hoán vị (ΔMAE) đo trực tiếp mức suy giảm độ chính xác dự đoán trên tập kiểm định khi xáo trộn từng biến đầu vào, nhờ đó tách riêng được mức đóng góp đối với MI (điểm %) và ΔP (Pa) khớp với Bảng 4.13 trong báo cáo. Tỷ trọng phân nhánh (MDI) phản ánh mức giảm phương sai gộp tại các nút chia trong rừng cây ExtraTrees.')
        with st.expander(f'Hồ sơ mô hình & Tập dữ liệu mô phỏng gốc ({len(data)} cấu hình)'):
            st.markdown('**Tóm tắt hồ sơ mô hình**')
            metadata_summary = pd.DataFrame([
                {'Hạng mục': 'Tổng số cấu hình khảo sát', 'Thông tin': f'{basis_metadata.get("master_rows", len(data))} cấu hình (32 ca cơ sở + 100 ca bổ sung LHS)'},
                {'Hạng mục': 'Số cấu hình hợp lệ huấn luyện', 'Thông tin': f'{model_samples} cấu hình đạt kiểm tra lưới'},
                {'Hạng mục': 'Cấu hình loại bỏ trước giải số', 'Thông tin': f'{basis_metadata.get("barrier_rows", 1)} cấu hình không đạt kiểm tra chất lượng lưới (checkMesh)'},
                {'Hạng mục': 'Biến đầu vào (5 biến)', 'Thông tin': 'Hình dạng vách, Số vách N, Chiều cao h (mm), Bề dày chân t (mm), Khoảng cách S (mm)'},
                {'Hạng mục': 'Đại lượng dự đoán (2 đầu ra)', 'Thông tin': 'Chỉ số hòa trộn MI (%) và Độ chênh lệch áp suất ΔP (Pa)'},
                {'Hạng mục': 'Thuật toán & Phiên bản thư viện', 'Thông tin': f'ExtraTreesRegressor ({parameters["n_estimators"]} cây) · scikit-learn {basis_metadata.get("sklearn_version", "1.9.1")}'},
            ], columns=['Hạng mục', 'Thông tin'])
            with st.container(key='basis_metadata_summary'):
                light_table(metadata_summary)
            filtered_data = data
            if 'shape' in data.columns:
                available_shapes = [shape_key for shape_key in SHAPES if data['shape'].eq(shape_key).any()]
                available_shapes += [str(value) for value in data['shape'].dropna().unique() if value not in available_shapes]
                selected_shapes = st.multiselect(
                    'Hình dạng', available_shapes, default=available_shapes,
                    format_func=lambda value: LABEL.get(value, value), key='v9_basis_data_filter',
                )
                filtered_data = data[data['shape'].isin(selected_shapes)]
            st.caption(f'Đang hiển thị {len(filtered_data)} / {len(data)} dòng. Bộ lọc chỉ đổi bảng xem, không thay đổi dữ liệu hay mô hình.')
            viewer = pd.DataFrame()
            if 'case_id' in filtered_data.columns:
                viewer['Mã cấu hình'] = filtered_data['case_id']
            if 'shape' in filtered_data.columns:
                viewer['Hình dạng'] = filtered_data['shape'].map(lambda v: LABEL.get(v, v))
            col_rename = [
                ('N_baffles', 'Số vách N'),
                ('h_mm', 'h (mm)'),
                ('t_mm', 't (mm)'),
                ('S_mm', 'S (mm)'),
                ('MI_percent', 'MI (%)'),
                ('DeltaP_Pa', 'ΔP (Pa)'),
            ]
            for src_col, dst_col in col_rename:
                if src_col in filtered_data.columns:
                    viewer[dst_col] = filtered_data[src_col]
            if 'MI_percent' in filtered_data.columns and 'DeltaP_Pa' in filtered_data.columns:
                valid_row = (
                    np.isfinite(pd.to_numeric(filtered_data['MI_percent'], errors='coerce'))
                    & np.isfinite(pd.to_numeric(filtered_data['DeltaP_Pa'], errors='coerce'))
                )
                viewer['Trạng thái dữ liệu'] = np.where(
                    valid_row, 'Hợp lệ (đưa vào huấn luyện)', 'Loại bỏ (không đạt chất lượng lưới)'
                )
            light_table(viewer if not viewer.empty else filtered_data)

