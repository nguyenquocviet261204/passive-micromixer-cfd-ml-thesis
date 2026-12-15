# Lucian UX/UI Prompt #419 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#419
# Lucian UX/UI Prompt #420 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#420
# Lucian UX/UI Prompt #424 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#424
# Lucian UX/UI Prompt #454 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#454
"""Scoped presentation components. No prediction or optimization code."""
from html import escape
from functools import lru_cache
from pathlib import Path


TITLE = 'ĐÁNH GIÁ VÀ THIẾT KẾ BỘ TRỘN VI LƯU THỤ ĐỘNG'
STEPS = ('Kiểm tra đầu vào', 'Tìm phương án', 'Lọc ràng buộc và Pareto', 'Tổng hợp kết quả')


@lru_cache(maxsize=2)
def app_styles(*, reduced=False):
    """Load the static theme once, preserving base → components → motion order."""
    base = Path(__file__).with_name('app_styles_v9.css').read_text(encoding='utf-8')
    return f'<style>{base}</style>' + styles() + project_motion_styles(reduced=reduced)


def styles():
    return '''<style>
.mm-ui { --ux-page:var(--apple-bg,#F4F7FB); --ux-surface:var(--apple-surface,#FFF);
  --ux-surface-2:var(--ui-tint,#F2F7FD);
  --ux-ink:var(--apple-text,#1D1D1F); --ux-ink-2:var(--apple-muted,#646970);
  --ux-ink-3:#596B7E; --ux-line:var(--ui-border,#E0E8F1); --ux-line-2:#C4D6E8;
  --ux-accent:var(--apple-blue,#0066CC);
  --ux-accent-soft:rgba(0,102,204,.12); --ux-mint:#12785C;
  --ux-shadow:rgba(11,59,117,.08); --ux-shadow-strong:rgba(11,59,117,.18);
  --ux-ease:cubic-bezier(.2,.8,.2,1);
  font-family:var(--apple-font-text,Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif);
  color:var(--ux-ink); box-sizing:border-box; -webkit-font-smoothing:antialiased;
}
.mm-ui *, .mm-ui *::before, .mm-ui *::after { box-sizing:border-box; }
.mm-ui[data-theme="dark"] { color-scheme:dark; background:var(--ux-page); --ux-page:#10151D; --ux-surface:#182230;
  --ux-surface-2:#202E40; --ux-ink:#F1F6FC;
  --ux-ink-2:#BBC9DA; --ux-ink-3:#A8BCD3; --ux-line:#34465D; --ux-line-2:#4B6380;
  --ux-accent:#83BEFF; --ux-accent-soft:rgba(131,190,255,.15);
  --ux-mint:#83DEBF; --ux-shadow:rgba(0,0,0,.3); --ux-shadow-strong:rgba(0,0,0,.5);
}
.mm-ui button { font:inherit; color:inherit; cursor:pointer; }
.mm-ui :focus-visible { outline:3px solid var(--ux-accent); outline-offset:3px; }
.mm-ui [hidden] { display:none!important; }
.mm-ui .mm-sr { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
.u419 { position:relative; width:100%; text-align:center; }
.u419 .hero-kicker { animation:u419-up .8s cubic-bezier(.2,.8,.2,1) both; animation-delay:.05s; }
@keyframes u419-up { from { opacity:0; transform:translateY(10px); } to { opacity:1; transform:none; } }
.u419 .u419-w { display:inline-block; overflow:visible; padding:.12em .02em .16em; margin-top:-.12em; margin-bottom:-.16em; vertical-align:top; }
.u419 .u419-w>span { display:inline-block; transform:translateY(105%) rotate(4deg); transform-origin:0 100%;
  animation:u419-word .9s cubic-bezier(.25,1.35,.45,1) forwards; animation-delay:calc(.15s + var(--i)*80ms); }
@keyframes u419-word { to { transform:none; } }
.u419 h1 { color:var(--ux-ink)!important; }
.u419[data-theme="dark"] { background:var(--ux-page)!important; }
.u419[data-theme="dark"] .hero-kicker { color:var(--ux-accent)!important; }
.u420 { width:100%; margin:12px 0 24px; }
.u420 .u420-gr { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:16px; margin:0; padding:0; list-style:none; }
.u420 .u420-t { display:flex; flex-direction:column; align-items:center; min-width:0; height:100%; min-height:230px;
  margin:0; padding:18px 14px; border-radius:18px; background:var(--ux-surface);
  box-shadow:0 0 0 1px var(--ux-line),0 1px 2px var(--ux-shadow); color:var(--ux-ink); text-align:center;
  transition:transform .5s cubic-bezier(.3,1.5,.5,1),box-shadow .35s var(--ux-ease); }
.u420 .u420-t:hover { transform:translateY(-4px); box-shadow:0 0 0 1px var(--ux-line-2),0 18px 32px -18px var(--ux-shadow-strong); }
.u420 .u420-ic { display:grid; place-items:center; width:100%; height:94px; margin-bottom:14px; border-radius:12px;
  background:var(--ux-surface-2); color:var(--ux-accent); }
.u420 .u420-ic svg { width:160px; max-width:100%; height:82px; overflow:visible; }
.u420 .u420-ic g { fill:var(--ux-accent-soft); stroke:var(--ux-accent); stroke-width:2; stroke-linejoin:round; }
.u420 .u420-t b { display:block; font-size:15px; font-weight:700; line-height:1.5; }
.u420 .u420-t small { display:block; margin-top:7px; font-size:12px; font-weight:600; color:var(--ux-accent); }
.u420 .u420-t p { margin:10px 0 0; font-size:13px; line-height:1.65; color:var(--ux-ink-2); }
.u454 { width:100%; margin:14px 0 18px; }
.u454 .u454-c { position:relative; border-radius:18px; background:var(--ux-surface);
  box-shadow:0 0 0 1px var(--ux-line-2),0 16px 34px -20px var(--ux-shadow-strong),0 2px 6px -3px var(--ux-shadow); }
.u454 .u454-l { position:relative; margin:0; padding:10px 20px; list-style:none; }
.u454 .u454-s { position:relative; display:flex; align-items:center; gap:12px; min-height:40px; }
.u454 .u454-s:not(:last-child)::after { content:""; position:absolute; top:31px; bottom:-9px; left:10px; width:1.5px; background:var(--ux-line-2); }
.u454 .u454-s[data-s="done"]::after { background:var(--ux-mint); }
.u454 .u454-ic { position:relative; flex:none; width:21px; height:21px; border-radius:50%; background:var(--ux-surface); }
.u454 .u454-ic>* { position:absolute; left:50%; top:50%; border-radius:50%; transition:opacity .25s var(--ux-ease),transform .5s cubic-bezier(.34,1.7,.5,1); }
.u454 .u454-d { width:9px; height:9px; margin:-4.5px; box-shadow:inset 0 0 0 1.5px var(--ux-ink-3); opacity:.7; }
.u454 .u454-sp { width:17px; height:17px; margin:-8.5px; border:2px solid var(--ux-accent-soft); border-top-color:var(--ux-accent);
  opacity:0; transform:scale(.4); }
@keyframes u454-spin { to { rotate:360deg; } }
.u454 .u454-ck { width:21px; height:21px; margin:-10.5px; display:grid; place-items:center; background:var(--ux-mint);
  color:var(--ux-surface); opacity:0; transform:scale(.3); }
.u454 .u454-ck svg { width:12px; height:12px; fill:none; stroke:currentColor; stroke-width:3; stroke-linecap:round; stroke-linejoin:round; }
.u454 .u454-s[data-s="run"] .u454-d,.u454 .u454-s[data-s="done"] .u454-d { opacity:0; transform:scale(.3); }
.u454 .u454-s[data-s="run"] .u454-sp { opacity:1; transform:none; animation:u454-spin .7s linear infinite; }
.u454 .u454-s[data-s="done"] .u454-ck { opacity:1; transform:none; }
.u454 .u454-t { flex:1; min-width:0; font-size:14px; font-weight:500; color:var(--ux-ink-3); line-height:1.5; }
.u454 .u454-s[data-s="run"] .u454-t { color:var(--ux-ink-3);
  background:linear-gradient(100deg,var(--ux-ink-3) 0 36%,var(--ux-ink) 50%,var(--ux-ink-3) 64% 100%);
  background-size:280% 100%; background-position:100% 0; -webkit-background-clip:text; background-clip:text;
  -webkit-text-fill-color:transparent; animation:u454-sh 1.5s cubic-bezier(.45,0,.55,1) infinite; }
@keyframes u454-sh { to { background-position:0 0; } }
.u454 .u454-s[data-s="done"] .u454-t { color:var(--ux-ink); }
.u454 .u454-m { flex:none; font-size:12.5px; font-variant-numeric:tabular-nums; color:var(--ux-ink-3); }
.u454 .u454-f { display:flex; flex-wrap:wrap; align-items:center; gap:10px; min-height:52px; padding:12px 20px;
  border-top:1px solid var(--ux-line); font-size:14px; line-height:1.5; }
.u454 summary.u454-f { border-top:0; cursor:pointer; list-style:none; border-radius:18px; }
.u454 summary.u454-f::-webkit-details-marker { display:none; }
.u454 summary.u454-f::after { content:'+'; margin-left:auto; color:var(--ux-accent); font-size:20px; }
.u454 details[open]>summary.u454-f::after { content:'−'; }
.u454 summary.u454-f:hover { background:var(--ux-surface-2); }
.u454 .u454-f small { color:var(--ux-ink-2); font-size:13px; }
.u454 .u454-pu { width:7px; height:7px; border-radius:50%; background:var(--ux-accent); box-shadow:0 0 0 0 var(--ux-accent-soft); animation:u454-pulse 1.4s ease-out infinite; }
.u454 .u454-ok { width:21px; height:21px; flex:none; fill:none; stroke:var(--ux-mint); stroke-width:2; stroke-linecap:round; stroke-linejoin:round; }
@keyframes u454-pulse { 0% { box-shadow:0 0 0 0 var(--ux-accent-soft); } 70% { box-shadow:0 0 0 7px transparent; } 100% { box-shadow:0 0 0 0 transparent; } }
@media (max-width:900px) { .u420 .u420-gr { grid-template-columns:repeat(2,minmax(0,1fr)); } }
@media (max-width:600px) {
  .u420 .u420-gr { gap:12px; }
  .u420 .u420-t { padding:14px 10px; }
  .u420 .u420-t p { font-size:13px; }
  .u454 .u454-s { flex-wrap:wrap; padding:7px 0; }
  .u454 .u454-m { margin-left:33px; }
}
@media (prefers-reduced-motion:reduce) {
  .mm-ui,.mm-ui *,.mm-ui *::before,.mm-ui *::after { animation:none!important; transition:none!important; scroll-behavior:auto!important; }
  .u419 .hero-kicker,.u419 .u419-w>span { transform:none!important; opacity:1!important; }
}
</style>'''


def project_motion_styles(*, reduced=False):
    """Motion for all three app tabs. Scoped to Streamlit's main application area.

    The reduced flag exercises the same media-query branch in local UI tests.
    Production follows the user's prefers-reduced-motion setting automatically.
    """
    css = '''<style>
[data-testid="stMain"] {
  --mm-ease:cubic-bezier(.2,.8,.2,1);
  --mm-spring:cubic-bezier(.34,1.45,.64,1);
  --mm-enter:cubic-bezier(.25,1,.35,1);
}
/* One entrance per active panel, not one animation per paragraph or number. */
[data-testid="stMain"] [role="tabpanel"]:not([hidden]) { animation:mm-panel-in .45s var(--mm-enter) both; }
@keyframes mm-panel-in { from { opacity:0; transform:translateY(10px); } to { opacity:1; transform:none; } }
[data-testid="stMain"] [role="tab"] {
  transition:background-color .2s var(--mm-ease),color .2s var(--mm-ease),box-shadow .35s var(--mm-ease),transform .4s var(--mm-spring)!important;
}
[data-testid="stMain"] [role="tab"]:active { transform:scale(.98); }
[data-testid="stMain"] :is([data-testid="stBaseButton-primary"],[data-testid="stBaseButton-secondary"],[data-testid="stDownloadButton"] button) {
  transition:transform .45s var(--mm-spring),box-shadow .25s var(--mm-ease),background-color .2s var(--mm-ease),border-color .2s var(--mm-ease),opacity .2s var(--mm-ease)!important;
}
@media (hover:hover) and (pointer:fine) {
  [data-testid="stMain"] :is([data-testid="stBaseButton-primary"],[data-testid="stBaseButton-secondary"],[data-testid="stDownloadButton"] button):not(:disabled):hover {
    transform:translateY(-2px)!important; box-shadow:0 8px 18px -10px rgba(11,59,117,.35)!important;
  }
}
[data-testid="stMain"] :is([data-testid="stBaseButton-primary"],[data-testid="stBaseButton-secondary"],[data-testid="stDownloadButton"] button):not(:disabled):active {
  transform:scale(.98)!important; transition-duration:.12s!important;
}
[data-testid="stMain"] :is(.st-key-operating_card,.st-key-target_card,.st-key-design_input,.st-key-layout_search,
  .st-key-layout_predict_specs,.st-key-layout_predict_arrangement,.st-key-layout_predict_detail,
  .st-key-basis_physics,.st-key-basis_shapes,.st-key-basis_ai,.st-key-tradeoff_chart) {
  transition:border-color .25s var(--mm-ease),box-shadow .35s var(--mm-ease)!important;
}
[data-testid="stMain"] :is(.st-key-operating_card,.st-key-target_card,.st-key-design_input,.st-key-layout_search,
  .st-key-layout_predict_specs,.st-key-layout_predict_arrangement,.st-key-layout_predict_detail,
  .st-key-basis_physics,.st-key-basis_shapes,.st-key-basis_ai,.st-key-tradeoff_chart):is(:hover,:focus-within) {
  border-color:#B0CBE7!important; box-shadow:0 9px 28px rgba(11,59,117,.075)!important;
}
[data-testid="stMain"] :is([data-testid="stMetric"],.baffle-spec,.basis-kpi,.ai-stage,.ai-note-card,.spec-sheet-card) {
  transition:transform .5s cubic-bezier(.3,1.5,.5,1),box-shadow .35s var(--mm-ease),border-color .25s var(--mm-ease)!important;
}
@media (hover:hover) and (pointer:fine) {
  [data-testid="stMain"] :is([data-testid="stMetric"],.baffle-spec,.basis-kpi,.ai-stage,.ai-note-card,.spec-sheet-card):hover {
    transform:translateY(-4px); border-color:#B0CBE7; box-shadow:0 12px 26px -18px rgba(11,59,117,.3)!important;
  }
}
[data-testid="stMain"] :is([data-testid="stNumberInputContainer"],[data-baseweb="select"]>div,[data-baseweb="input"]>div) {
  transition:border-color .2s var(--mm-ease),box-shadow .3s var(--mm-ease),background-color .2s var(--mm-ease)!important;
}
[data-testid="stMain"] [data-testid="stSlider"] [role="slider"] {
  transition:scale .25s var(--mm-spring),box-shadow .25s var(--mm-ease)!important;
}
[data-testid="stMain"] [data-testid="stSlider"] [role="slider"]:is(:hover,:focus-visible) { scale:1.08; }
[data-testid="stMain"] .v7-table tbody tr { transition:background-color .18s var(--mm-ease); }
[data-testid="stMain"] :is(.st-key-search_summary,[data-testid="stAlert"]) { animation:mm-result-in .35s var(--mm-ease) both; }
@keyframes mm-result-in { from { opacity:0; transform:translateY(6px); } to { opacity:1; transform:none; } }
/* Keep native details state, focus and height handling. Animate only its content. */
[data-testid="stMain"] [data-testid="stExpander"] summary { transition:background-color .2s var(--mm-ease)!important; }
[data-testid="stMain"] [data-testid="stExpander"] details[open]>[data-testid="stExpanderDetails"] {
  animation:mm-details-in .45s var(--mm-enter) both;
}
@keyframes mm-details-in { from { opacity:0; transform:translateY(-6px); } to { opacity:1; transform:none; } }
[data-testid="stMain"] [data-testid="stExpander"] summary span:has(>[data-testid="stIconMaterial"]) { transform:none!important; rotate:none!important; }
[data-testid="stMain"] [data-testid="stExpander"] summary [data-testid="stIconMaterial"] {
  position:relative; display:inline-block; flex:none; width:26px; height:26px; border-radius:50%;
  font-size:0!important; transform:none!important; rotate:none!important;
  background:var(--apple-track,#E8E8ED); transition:background-color .3s var(--mm-ease),scale .5s var(--mm-spring);
}
[data-testid="stMain"] [data-testid="stExpander"] summary:hover [data-testid="stIconMaterial"] { scale:1.08; }
[data-testid="stMain"] [data-testid="stExpander"] summary [data-testid="stIconMaterial"]::before,
[data-testid="stMain"] [data-testid="stExpander"] summary [data-testid="stIconMaterial"]::after {
  content:''; position:absolute; left:50%; top:50%; width:10px; height:1.75px; margin:-.875px 0 0 -5px;
  border-radius:2px; background:var(--apple-text,#1D1D1F); transition:transform .55s cubic-bezier(.3,1.6,.5,1),background-color .3s;
}
[data-testid="stMain"] [data-testid="stExpander"] summary [data-testid="stIconMaterial"]::after { transform:rotate(90deg); }
[data-testid="stMain"] [data-testid="stExpander"] details[open]>summary [data-testid="stIconMaterial"] { background:var(--apple-text,#1D1D1F); }
[data-testid="stMain"] [data-testid="stExpander"] details[open]>summary [data-testid="stIconMaterial"]::before,
[data-testid="stMain"] [data-testid="stExpander"] details[open]>summary [data-testid="stIconMaterial"]::after { background:var(--apple-surface,#FFF); }
[data-testid="stMain"] [data-testid="stExpander"] details[open]>summary [data-testid="stIconMaterial"]::after { transform:rotate(180deg); }
@media (prefers-reduced-motion:reduce) {
  /* Layered important declarations override component-level important transitions. */
  @layer mm-reduced-motion {
  [data-testid="stMain"], [data-testid="stMain"] *, [data-testid="stMain"] *::before, [data-testid="stMain"] *::after {
    animation:none!important; transition:none!important; scroll-behavior:auto!important;
  }
  [data-testid="stMain"] :is([role="tabpanel"],.st-key-search_summary,[data-testid="stAlert"],
    [data-testid="stMetric"],.baffle-spec,.basis-kpi,.ai-stage,.ai-note-card,.spec-sheet-card,.u420-t,
    [data-testid="stBaseButton-primary"],[data-testid="stBaseButton-secondary"],[data-testid="stDownloadButton"] button,
    [data-testid="stExpanderDetails"]) { transform:none!important; }
  [data-testid="stMain"] :is([role="tab"],[role="slider"],[data-testid="stIconMaterial"]) { scale:1!important; }
  [data-testid="stMain"] .u419 :is(.hero-kicker,.u419-w>span) { opacity:1!important; transform:none!important; }
  }
}
</style>'''
    return css.replace('@media (prefers-reduced-motion:reduce)', '@media all') if reduced else css


def hero(*, theme='light'):
    words = TITLE.split()
    heading = ' '.join(
        '<span class="u419-w" aria-hidden="true">'
        f'<span style="--i:{i}">{escape(word)}</span></span>' for i, word in enumerate(words))
    return (f'<section class="mm-ui u419 hero" data-theme="{escape(theme, quote=True)}"><div class="hero-copy">'
            '<div class="hero-kicker">ĐỒ ÁN TỐT NGHIỆP</div>'
            f'<h1 id="danh-gia-va-thiet-ke-bo-tron-vi-luu-thu-dong" aria-label="{TITLE}">{heading}</h1>'
            '<p class="hero-sub">Ứng dụng mô phỏng CFD và học máy trong đánh giá và thiết kế bộ trộn vi lưu thụ động</p>'
            '</div></section>')


def baffle_specs(label, n, h, t, s):
    """Shared, escaped parameter cards for search and prediction panels."""
    records = [
        ('Dạng vách', label, ''),
        ('Số vách N', str(int(n)), ''),
        ('Chiều cao h', f'{float(h):.4f}', 'mm'),
        ('Bề dày t', f'{float(t):.4f}', 'mm'),
        ('Khoảng cách S', f'{float(s):.4f}', 'mm'),
    ]
    return '<dl class="baffle-specs">' + ''.join(
        f'<div class="baffle-spec"><dt>{escape(name)}</dt><dd>{escape(value)}'
        + (f' <small>{escape(unit)}</small>' if unit else '') + '</dd></div>'
        for name, value, unit in records
    ) + '</dl>'


def spec_text(text):
    """Explicit line breaks for reference labels and values, without reordering."""
    lines = text if isinstance(text, tuple) else (text,)
    return ''.join(
        f'<span class="spec-line{" spec-symbol" if line.startswith("(") else ""}">{escape(line)}</span>'
        for line in lines
    )


def shape_tiles(records, *, theme='light'):
    cards = ''.join(
        '<li><figure class="u420-t">'
        f'<span class="u420-ic"><svg viewBox="0 0 160 82" role="img" aria-label="Biên dạng {escape(label, quote=True)}">'
        f'<g>{profile}</g></svg></span><figcaption><b>{escape(label)}</b>'
        f'<small>{int(count)} mẫu CFD hợp lệ</small><p>{escape(note)}</p></figcaption></figure></li>'
        for _code, label, count, note, profile in records)
    return f'<section class="mm-ui u420" data-theme="{escape(theme, quote=True)}" aria-label="Bốn dạng vách cản"><ul class="u420-gr">{cards}</ul></section>'


def task_steps(phase, *, message='', source='', seconds=None, theme='light', result_count=None):
    """phase 0..3 is running, phase 4 is actually finished. No simulated timers."""
    if phase not in range(5):
        raise ValueError('Unknown search phase')
    done = phase == 4
    items = []
    for i, label in enumerate(STEPS):
        state = 'done' if i < phase else 'run' if i == phase else 'wait'
        status = {'done':'Đã hoàn thành','run':'Đang thực hiện','wait':'Chờ thực hiện'}[state]
        meta = message if i == 1 else ''
        current = ' aria-current="step"' if state == 'run' else ''
        items.append(f'<li class="u454-s" data-s="{state}"{current}>'
                     '<span class="u454-ic" aria-hidden="true"><i class="u454-d"></i><i class="u454-sp"></i>'
                     '<span class="u454-ck"><svg viewBox="0 0 24 24"><path d="m6 12.5 4 4 8-9"/></svg></span></span>'
                     f'<span class="u454-t">{label}<span class="mm-sr">. {status}</span></span>'
                     f'<span class="u454-m">{escape(meta)}</span></li>')
    listing = '<ol class="u454-l" aria-label="Các bước tìm thiết kế">' + ''.join(items) + '</ol>'
    if done:
        elapsed = f' · {float(seconds):.2f} giây' if seconds is not None else ''
        outcome = f'{int(result_count)} phương án Pareto đạt mục tiêu' if result_count else 'Chưa có phương án đạt mục tiêu'
        content = ('<details><summary class="u454-f"><svg class="u454-ok" viewBox="0 0 24 24" aria-hidden="true">'
                   '<circle cx="12" cy="12" r="9.2"/><path d="m8 12.3 2.8 2.8L16.2 9.6"/></svg>'
                   f'<b>Đã xử lý</b><small>{escape(source + elapsed)}</small></summary>'
                   f'{listing}<div class="u454-f">{escape(outcome)}</div></details>')
    else:
        content = (listing + '<div class="u454-f" role="status" aria-live="polite" aria-atomic="true">'
                   f'<i class="u454-pu" aria-hidden="true"></i><span>{STEPS[phase]}{": " + escape(message) if message else ""}</span></div>')
    return (f'<section class="mm-ui u454{" is-done" if done else ""}" data-theme="{escape(theme, quote=True)}" '
            f'aria-label="Tiến trình tìm thiết kế" aria-busy="{str(not done).lower()}"><div class="u454-c">{content}</div></section>')
