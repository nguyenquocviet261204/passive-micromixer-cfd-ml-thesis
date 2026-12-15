"""Shared technical illustrations only; no changes to prediction or search."""
from html import escape
from math import ceil, isfinite
from xml.etree import ElementTree as ET

# Rounded triangular profile with G1 tangency and exact nominal height.
f = 0.28
h_ctrl = 62.0 / (1.0 - f / 2.0)
py = 70.0 - h_ctrl * (1.0 - f)
ROUND_ICON_PATH = f'<path d="M28 70 L{80-52*f} {py} Q80 {70-h_ctrl} {80+52*f} {py} L132 70 Z"/>'


def shape_label(shape):
    return {"RECT": "Chữ nhật", "TRAP": "Hình thang", "ROUND": "Tam giác bo cong", "TRI": "Tam giác"}[shape]


def shape_profile(shape):
    """All profiles use one nominal 104 by 62 drawing envelope."""
    return {
        "RECT": '<path d="M28 8 H132 V70 H28 Z"/>',
        "TRAP": '<path d="M28 70 L67 8 H93 L132 70 Z"/>',
        "ROUND": ROUND_ICON_PATH,
        "TRI": '<path d="M28 70 L80 8 L132 70 Z"/>',
    }[shape]


def compact_schematic(shape, h_mm, t_mm, S_mm, *, count):
    return expanded_schematic(shape, h_mm, t_mm, S_mm, count=count)


def expanded_schematic(shape, h_mm, t_mm, S_mm, *, count):
    """Compact layout: axial gaps shortened, individual profiles keep h/t."""
    h, t, spacing = map(float, (h_mm, t_mm, S_mm))
    if not all(isfinite(v) and v > 0 for v in (h, t, spacing)) or not 1 <= count <= 8:
        raise ValueError('Invalid schematic dimensions')
    profile = shape_profile(shape).replace('/>', ' vector-effect="non-scaling-stroke"/>')
    gap = max(.025, min(spacing - t, 1.8))
    length = count * t + max(0, count - 1) * gap + 1.
    scale = min(455 / length, 112.)
    left, width = 20., 455.
    top, height = 142 - scale / 2, scale
    axial_left = left + (width - length * scale) / 2
    baffles = []
    for i in range(count):
        sx = t * scale / 104
        sy = h * scale / 62 * (1 if i % 2 == 0 else -1)
        base = top + height if i % 2 == 0 else top
        x = axial_left + (.5 + i * (t + gap)) * scale
        baffles.append(
            f'<g class="baffle" data-center-mm="{15.5+i*spacing:.10g}" '
            f'data-width-px="{t*scale:.10g}" data-height-px="{h*scale:.10g}" '
            f'transform="translate({x-28*sx:.8f} {base-70*sy:.8f}) scale({sx:.10f} {sy:.10f})" '
            f'fill="#0066CC" stroke="#004C99" stroke-width=".8">{profile}</g>'
        )
    detail_scale = min(112 / t, 110 / h)
    dw, dh = t * detail_scale, h * detail_scale
    dx, dy = 615 - dw / 2, 139 - dh / 2
    bottom = dy + dh
    detail = (
        f'<g class="dimensioned-profile" data-width-px="{dw:.10g}" data-height-px="{dh:.10g}" '
        f'transform="translate({dx-28*dw/104:.8f} {dy-8*dh/62:.8f}) scale({dw/104:.10f} {dh/62:.10f})" '
        f'fill="#D8E9FA" stroke="#0066CC" stroke-width="2">{profile}</g>'
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" class="technical-schematic" viewBox="0 0 760 285" role="img" aria-label="{escape(shape_label(shape))}, {count} vách so le, sơ đồ rút gọn khoảng cách, biên dạng đúng tỉ lệ h/t, h {h:g}, t {t:g}, S {spacing:g} milimét" style="display:block;width:100%;height:auto;font-family:Inter,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif;font-weight:500">
      <text x="20" y="22" class="diagram-heading" font-size="16" font-weight="600" fill="#1D1D1F">Bố trí vách · {escape(shape_label(shape))} · So le</text>
      <text x="20" y="48" class="diagram-note" font-size="14" fill="#646970">Chiều dài kênh được rút gọn để dễ quan sát</text>
      <text x="20" y="76" font-size="14" fill="#646970">Đầu vào → (C = 1 / C = 0)</text>
      <text x="475" y="76" text-anchor="end" font-size="14" fill="#646970">→ Đầu ra</text>
      <rect x="{left}" y="{top:.8f}" width="{width}" height="{height:.8f}" rx="4" fill="#F5F5F7" stroke="#C3C8CF" stroke-width="1.2"/>
      <path d="M28 142 H467" stroke="#D2D2D7" stroke-dasharray="4 6"/>
      {''.join(baffles)}
      <text x="247.5" y="222" text-anchor="middle" font-size="14" fill="#646970">S = {spacing:.4f} mm · Tâm vách đầu x = 15,5 mm</text>
      <text x="247.5" y="250" text-anchor="middle" font-size="14" fill="#646970">Kênh L = 50 mm · Rộng 1 mm · Sâu 0,5 mm</text>
      <path d="M495 10 V264" stroke="#E3E8EF"/>
      <text x="516" y="22" class="diagram-heading" font-size="16" font-weight="600" fill="#1D1D1F">Chi tiết vách</text>
      <text x="516" y="48" class="diagram-note" font-size="14" fill="#646970">Đúng tỉ lệ h/t</text>
      {detail}
      <path d="M{dx:.2f} {bottom+14:.2f} H{dx+dw:.2f} M{dx+dw+10:.2f} {dy:.2f} V{bottom:.2f}" stroke="#86868B"/>
      <path d="M{dx:.2f} {bottom+10:.2f} v8 M{dx+dw:.2f} {bottom+10:.2f} v8 M{dx+dw+6:.2f} {dy:.2f} h8 M{dx+dw+6:.2f} {bottom:.2f} h8" stroke="#86868B"/>
      <text x="615" y="{bottom+43:.2f}" text-anchor="middle" font-size="14" fill="#1D1D1F">t = {t:.4f} mm</text>
      <text x="{dx+dw+20:.2f}" y="119" font-size="14" fill="#1D1D1F">h =</text>
      <text x="{dx+dw+20:.2f}" y="141" font-size="14" fill="#1D1D1F">{h:.4f}</text>
      <text x="{dx+dw+20:.2f}" y="163" font-size="14" fill="#1D1D1F">mm</text>
    </svg>'''


def layout_panel(shape, h_mm, t_mm, S_mm, *, count):
    """Reuse exactly the compact channel geometry in a standalone panel."""
    root = ET.fromstring(expanded_schematic(shape, h_mm, t_mm, S_mm, count=count))
    for node in root.iter():
        node.tag = node.tag.rsplit('}', 1)[-1]
    children = []
    for node in list(root)[2:]:
        if node.tag == 'path' and node.get('d') == 'M495 10 V264':
            break
        children.append(ET.tostring(node, encoding='unicode'))
    return ('<svg xmlns="http://www.w3.org/2000/svg" class="technical-schematic" '
            'viewBox="0 60 500 205" role="img" '
            f'aria-label="Bố trí {count} vách {escape(shape_label(shape))} so le" '
            'style="display:block;width:100%;height:auto">' + ''.join(children) + '</svg>')


def detail_panel(shape, h_mm, t_mm):
    """Standalone dimensioned profile; both axes use the same physical scale."""
    h, t = float(h_mm), float(t_mm)
    if not all(isfinite(value) and value > 0 for value in (h, t)):
        raise ValueError('Invalid profile dimensions')
    scale = min(180 / t, 110 / h)
    width, height = t * scale, h * scale
    x, y = 210 - width/2, 160 - height
    profile = shape_profile(shape).replace('/>', ' vector-effect="non-scaling-stroke"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" class="technical-schematic" viewBox="0 0 500 230" role="img" aria-label="Chi tiết vách {escape(shape_label(shape))}, h {h:g}, t {t:g} milimét, hai trục cùng tỉ lệ" style="display:block;width:100%;height:auto">
      <text x="18" y="24" class="diagram-note" font-size="14" fill="#646970">Biên dạng đúng tỉ lệ h/t</text>
      <g class="dimensioned-profile" data-width-px="{width:.10g}" data-height-px="{height:.10g}" transform="translate({x-28*width/104:.8f} {y-8*height/62:.8f}) scale({width/104:.10f} {height/62:.10f})" fill="#D8E9FA" stroke="#0066CC" stroke-width="2">{profile}</g>
      <path d="M{x:.4f} 172 v16 M{x+width:.4f} 172 v16 M{x:.4f} 180 H{x+width:.4f} M{x+width+15:.4f} {y:.4f} h16 M{x+width+15:.4f} 160 h16 M{x+width+23:.4f} {y:.4f} V160" fill="none" stroke="#8A98A8"/>
      <text x="210" y="211" text-anchor="middle" font-size="14" fill="#1D1D1F">t = {t:.4f} mm</text>
      <text x="{x+width+40:.4f}" y="{y+height/2+5:.4f}" font-size="14" fill="#1D1D1F">h = {h:.4f} mm</text>
    </svg>'''


def channel_schematic(shape, h_mm, t_mm, S_mm, *, count=2, position="So le", synthetic=False):
    h, t, spacing = (float(value) for value in (h_mm, t_mm, S_mm))
    if not all(isfinite(value) and value > 0 for value in (h, t, spacing)):
        raise ValueError("Schematic dimensions must be positive finite numbers")
    if not isinstance(count, int) or count < 1 or count > 8:
        raise ValueError("Schematic baffle count must be within 1–8")
    profile = shape_profile(shape)
    rendered_profile = profile.replace('/>', ' vector-effect="non-scaling-stroke"/>')
    symmetric = position == "Đối xứng"
    slots = ceil(count / 2) if symmetric else count
    centers = [15.5 + index * spacing for index in range(slots)]
    # Research retains the frozen 50 mm / 1 mm drawing domain. Synthetic
    # layouts have no calibrated channel dimensions; extend the illustrative
    # canvas instead of hiding, overlapping or dropping requested baffles.
    length = max(50., centers[-1] + t / 2 + (22. if position == "Tập trung đầu kênh" else 8.)) if synthetic else 50.
    channel_height = max(1., 2 * h + .2) if synthetic else 1.
    left, top, width, height = 48., 106., 804., 260.
    # Actual extrema of the quadratic rounded profile, not its control points.
    bx, by, bw, bh = (28., 8., 104., 62.)
    bottom = top + height
    baffles = []
    for index in range(count):
        center = centers[index // 2 if symmetric else index]
        wall = "bottom" if index % 2 == 0 else "top"
        base = bottom if wall == "bottom" else top
        sx = t / length * width / bw
        sy = h / channel_height * height / bh
        if wall == "top":
            sy = -sy
        x = left + (center - t / 2) / length * width
        baffles.append(
            f'<g class="baffle" data-wall="{wall}" data-center-mm="{center:.6f}" '
            f'transform="translate({x-bx*sx:.5f} {base-(by+bh)*sy:.5f}) scale({sx:.6f} {sy:.6f})" '
            f'fill="#0066CC" stroke="#004C99" stroke-width="1.4" stroke-linejoin="round">'
            f'{rendered_profile}</g>'
        )
    dimension = ""
    if len(centers) > 1:
        x1, x2 = (left + center / length * width for center in centers[:2])
        dimension = (
            f'<path d="M{x1:.2f} {bottom+5}v17 M{x2:.2f} {bottom+5}v17 '
            f'M{x1:.2f} {bottom+15}H{x2:.2f}" fill="none" stroke="#68818b" stroke-width="1"/>'
            f'<text x="{(x1+x2)/2:.2f}" y="{bottom+33}" text-anchor="middle" font-size="11" fill="#435e6b">S = {spacing:g} mm</text>'
        )
    layout = "Song song (đối xứng)" if symmetric else position
    origin = "Kết quả ước tính từ mô hình tổng hợp" if synthetic else "Dữ liệu nghiên cứu - Thăm dò"
    note = "Toàn kênh: trục đứng phóng đại - Xem hình đúng tỉ lệ ở bên dưới"
    # Equal physical scale in both directions: the detail changes with h/t.
    detail_scale = min(160 / t, 120 / h)
    dw, dh = t * detail_scale, h * detail_scale
    dx, dy = 260 - dw / 2, 608 - dh
    detail = (
        f'<g class="dimensioned-profile" data-width-px="{dw:.8f}" data-height-px="{dh:.8f}" '
        f'transform="translate({dx-bx*dw/bw:.8f} {dy-by*dh/bh:.8f}) scale({dw/bw:.8f} {dh/bh:.8f})" '
        f'fill="#D8E9FA" stroke="#0066CC" stroke-width="2">{rendered_profile}</g>'
    )
    caption = f"{count} vách - {layout} - h = {h:g} mm - t = {t:g} mm - S = {spacing:g} mm"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 710" role="img" aria-label="{escape(shape+' — '+caption, quote=True)}" style="width:100%;background:#fff;border:1px solid #D2D2D7;border-radius:14px;font-family:Inter,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif">
      <text x="28" y="36" font-size="22" font-weight="700" fill="#173b46">BỐ TRÍ VÁCH - {escape(shape_label(shape))}</text>
      <text x="28" y="66" font-size="17" fill="#435e6b">{escape(note)}</text>
      <rect x="{left}" y="{top}" width="{width}" height="{height}" fill="#F2F7FB" stroke="#0066CC" stroke-width="2"/>
      <text x="{left}" y="{top-10}" font-size="13" fill="#173b46">ĐẦU VÀO</text>
      <text x="{left+width}" y="{top-10}" text-anchor="end" font-size="13" fill="#173b46">ĐẦU RA</text>
      {''.join(baffles)}{dimension}
      <path d="M28 426 H872" stroke="#cedee5"/>
      <text x="28" y="458" font-size="21" font-weight="700" fill="#173b46">CHI TIẾT VÁCH - ĐÚNG TỈ LỆ h/t</text>
      {detail}
      <path d="M{dx} 616 V640 M{dx+dw} 616 V640 M{dx} 630 H{dx+dw}" fill="none" stroke="#435e6b" stroke-width="1.5"/>
      <text x="260" y="660" text-anchor="middle" font-size="19" fill="#173b46">t = {t:g} mm</text>
      <path d="M{dx+dw+12} {dy} H{dx+dw+36} M{dx+dw+12} 608 H{dx+dw+36} M{dx+dw+26} {dy} V608" fill="none" stroke="#435e6b" stroke-width="1.5"/>
      <text x="{dx+dw+40}" y="{dy+dh/2+6}" font-size="19" fill="#173b46">h = {h:g} mm</text>
      <text x="600" y="504" font-size="20" font-weight="700" fill="#173b46">{count} vách</text>
      <text x="600" y="538" font-size="18" fill="#435e6b">{escape(layout)}</text>
      <text x="600" y="572" font-size="18" fill="#435e6b">S = {spacing:g} mm</text>
      <text x="600" y="612" font-size="16" fill="#435e6b">Hai trục cùng tỉ lệ.</text>
      <text x="600" y="640" font-size="16" fill="#435e6b">Hình đổi theo h và t.</text>
      <text x="450" y="689" text-anchor="middle" font-size="15" fill="#527078">{escape(origin)}</text>
    </svg>'''
