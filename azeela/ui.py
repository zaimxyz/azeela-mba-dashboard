"""Komponen tampilan bersama: format angka Indonesia, tema grafik, gaya, strip KPI beranimasi, deteksi HP."""
from __future__ import annotations
import html
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

BLUE = "#0f62fe"; INK = "#161616"; MUTED = "#525252"; SUBTLE = "#6f6f6f"; LINE = "#e0e0e0"; S1 = "#f4f4f4"
TEAL = "#009d9a"; PURPLE = "#8a3ffc"; MAGENTA = "#ee538b"; GREEN = "#198038"; RED = "#da1e28"
FONT = "IBM Plex Sans, system-ui, -apple-system, sans-serif"
CHART_CFG = {"displayModeBar": False, "responsive": True, "scrollZoom": False}

pio.templates["azeela"] = go.layout.Template(layout=dict(
    font=dict(family=FONT, size=13, color=INK), paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
    colorway=[BLUE, TEAL, PURPLE, MAGENTA, "#b28600", GREEN],
    xaxis=dict(showgrid=False, linecolor=LINE, ticks="outside", tickcolor=LINE, zeroline=False, title=dict(font=dict(color=MUTED, size=12))),
    yaxis=dict(gridcolor="#eeeeee", zeroline=False, linecolor="rgba(0,0,0,0)", title=dict(font=dict(color=MUTED, size=12))),
    margin=dict(l=8, r=8, t=36, b=8), hoverlabel=dict(font=dict(family=FONT), bgcolor="#ffffff", bordercolor=LINE),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(color=MUTED)),
    title=dict(font=dict(size=14, color=INK), x=0, xanchor="left"), separators=",.",
))
pio.templates.default = "azeela"


def is_mobile() -> bool:
    """Deteksi HP dari User-Agent browser, dipakai untuk menyesuaikan tinggi grafik dan susunan kontrol."""
    try:
        ua = st.context.headers.get("User-Agent", "") or ""
    except Exception:  # noqa: BLE001
        ua = ""
    return any(k in ua for k in ("Mobi", "Android", "iPhone", "iPod"))


def h(desktop: int, mobile: int | None = None) -> int:
    return (mobile if mobile is not None else int(desktop * 0.85)) if is_mobile() else desktop


CSS = f"""
<style>
html, body, [class*="st-"] {{ font-variant-numeric: tabular-nums; }}
::selection {{ background: #d0e2ff; color: {INK}; }}
:focus-visible {{ outline: 2px solid {BLUE} !important; outline-offset: 1px; }}
.block-container, [data-testid="stMainBlockContainer"] {{ padding-top: 2.5rem; max-width: 1240px; }}
h1 {{ font-size: 1.75rem !important; letter-spacing: 0; margin-bottom: .25rem !important; }}
h2 {{ font-size: 1.25rem !important; margin-top: 1.75rem !important; }}
h3 {{ font-size: 1.05rem !important; }}
.az-lead {{ color:{MUTED}; max-width: 70ch; margin: 0 0 1.25rem 0; line-height: 1.5; }}
.az-note {{ color:{MUTED}; font-size: .85rem; line-height: 1.45; max-width: 75ch; }}
.az-tag {{ display:inline-block; padding: 3px 8px; font-size: .8rem; border: 1px solid {LINE}; background:#fff; color:{INK}; margin: 0 6px 6px 0; }}
.az-tag.out {{ border-color:#ffd7d9; background:#fff1f1; color:#a2191f; }}
.az-status {{ border:1px solid {LINE}; padding: 14px 16px; background:#fff; margin-bottom: 12px; }}
.az-status .t {{ font-weight:600; font-size:1rem; line-height:1.35; }}
.az-status .d {{ color:{MUTED}; font-size:.88rem; margin-top:4px; line-height:1.45; }}
.az-status.on {{ background:#edf5ff; border-color:#a6c8ff; }}
.az-status.off {{ background:{S1}; }}
.az-status.warn {{ background:#fcf4d6; border-color:#f1c21b; }}
.az-step {{ display:grid; grid-template-columns: 28px 1fr; gap: 10px; padding: 12px 0; border-top:1px solid {LINE}; }}
.az-step .n {{ width:24px; height:24px; background:{INK}; color:#fff; font-size:.8rem; display:flex; align-items:center; justify-content:center; font-weight:600; }}
.az-step .w {{ font-size:1rem; line-height:1.4; }}
.az-step .s {{ color:{MUTED}; font-size:.85rem; margin-top:2px; line-height:1.4; }}
.az-cat {{ font-size:.8rem; color:{MUTED}; margin: 10px 0 4px 0; font-weight:500; }}
.az-kpi {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); border-top:1px solid {LINE}; border-left:1px solid {LINE}; margin: 4px 0 8px 0; }}
.az-kpi .c {{ padding:14px 16px; border-right:1px solid {LINE}; border-bottom:1px solid {LINE}; background:#fff; }}
.az-kpi .l {{ font-size:.82rem; color:{MUTED}; line-height:1.3; }}
.az-kpi .v {{ font-size:1.75rem; font-weight:400; margin-top:6px; line-height:1.2; white-space:nowrap; }}
.az-kpi .d {{ font-size:.78rem; margin-top:6px; color:{MUTED}; line-height:1.35; }}
.az-kpi .up {{ color:{GREEN}; }} .az-kpi .down {{ color:{RED}; }}
[data-testid="stMetricValue"] {{ font-weight: 400; }}
@media (max-width: 640px) {{
  .block-container, [data-testid="stMainBlockContainer"] {{ padding: 4rem .85rem 4rem .85rem !important; }}
  h1 {{ font-size: 1.4rem !important; }}
  h2, h3 {{ font-size: 1.05rem !important; margin-top: 1.25rem !important; }}
  .az-lead {{ font-size: .92rem; margin-bottom: .9rem; }}
  .az-kpi {{ grid-template-columns: 1fr 1fr; }}
  .az-kpi .c {{ padding: 11px 12px; }}
  .az-kpi .v {{ font-size: 1.3rem; white-space: normal; }}
  .az-kpi .l {{ font-size: .75rem; }} .az-kpi .d {{ font-size: .72rem; }}
  .az-step .w {{ font-size: 1.02rem; }}
  .az-tag {{ font-size: .86rem; padding: 5px 9px; }}
  [data-testid="stCheckbox"] label {{ min-height: 36px; align-items: center; }}
  .stButton button, .stDownloadButton button {{ min-height: 44px; }}
}}
</style>
"""

# Animasi angka KPI: dari nilai sebelumnya ke nilai baru (expo-out, 600 ms); mati bila prefers-reduced-motion.
_KPI_JS = """
<script>
(()=>{
 const W=window.parent&&window.parent!==window?window:window; W.__azk=W.__azk||{};
 const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const n=(x,d)=>x.toLocaleString('id-ID',{minimumFractionDigits:d,maximumFractionDigits:d});
 const fmt=(v,f)=>f==='rp'?(v<0?'−':'')+'Rp'+n(Math.abs(Math.round(v)),0):f==='num1'?n(v,1):f==='pct'?n(v,1)+'%':n(Math.round(v),0);
 document.querySelectorAll('.az-kpi .v[data-v]').forEach(el=>{
   if(el.dataset.done) return; el.dataset.done=1;
   const to=+el.dataset.v, f=el.dataset.f, key=el.dataset.k; const from=(key in W.__azk)?W.__azk[key]:to*0.85; W.__azk[key]=to;
   if(still||from===to){el.textContent=fmt(to,f);return;}
   const t0=performance.now(), D=600;
   const step=t=>{const p=Math.min(1,(t-t0)/D), e=p===1?1:1-Math.pow(2,-10*p); el.textContent=fmt(from+(to-from)*e,f); if(p<1) requestAnimationFrame(step);};
   requestAnimationFrame(step);
 });
})();
</script>
"""


def setup(title: str, lead: str | None = None):
    st.markdown(CSS, unsafe_allow_html=True)
    st.title(title)
    if lead:
        st.markdown(f'<p class="az-lead">{lead}</p>', unsafe_allow_html=True)


def _bad(x) -> bool:
    return x is None or (isinstance(x, (float, np.floating)) and not np.isfinite(x)) or (not isinstance(x, str) and pd.isna(x))


def rp(x, sign=False) -> str:
    if _bad(x):
        return "–"
    s = f"{abs(x):,.0f}".replace(",", ".")
    pre = ("+" if x > 0.5 else "−" if x < -0.5 else "") if sign else ("−" if x < -0.5 else "")
    return f"{pre}Rp{s}"


def pct(x, d=1, sign=False) -> str:
    if _bad(x):
        return "–"
    s = f"{abs(x):.{d}f}".replace(".", ",")
    pre = ("+" if x > 0 else "−" if x < 0 else "") if sign else ("−" if x < 0 else "")
    return f"{pre}{s}%"


def num(x, d=1) -> str:
    if _bad(x):
        return "–"
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def nice(p: str) -> str:
    keep = {"LED": "LED", "2B": "2B"}
    return " ".join(keep.get(w, w.capitalize()) for w in str(p).split())


def note(text: str):
    st.markdown(f'<p class="az-note">{text}</p>', unsafe_allow_html=True)


def tags(items, kind=""):
    return "".join(f'<span class="az-tag {kind}">{html.escape(nice(i))}</span>' for i in items)


def status(title: str, desc: str, kind: str = ""):
    st.markdown(f'<div class="az-status {kind}"><div class="t">{html.escape(title)}</div><div class="d">{desc}</div></div>', unsafe_allow_html=True)


def kpis(items: list[dict]):
    """Strip KPI di DOM utama (tinggi mengikuti isi, 4 kolom di laptop, 2 kolom di HP).
    items: {label, value, fmt('rp'|'num1'|'num0'|'pct'|'text'), delta, tone('up'|'down')}."""
    cells = []
    for it in items:
        f = it.get("fmt", "num0"); v = it["value"]; lab = html.escape(it["label"])
        if f == "text" or not isinstance(v, (int, float, np.number)) or _bad(v):
            val = f'<div class="v">{html.escape(str(v)) if not _bad(v) else "–"}</div>'
        else:
            shown = {"rp": rp(v), "num1": num(v, 1), "pct": pct(v)}.get(f, num(v, 0))
            val = f'<div class="v" data-v="{float(v)}" data-f="{f}" data-k="{lab}">{shown}</div>'
        d = f'<div class="d {it.get("tone", "")}">{html.escape(it["delta"])}</div>' if it.get("delta") else ""
        cells.append(f'<div class="c"><div class="l">{lab}</div>{val}{d}</div>')
    st.html(f'<div class="az-kpi">{"".join(cells)}</div>{_KPI_JS}', unsafe_allow_javascript=True)


_F = {"rp": lambda v: rp(v), "rp+": lambda v: rp(v, sign=True), "int": lambda v: num(v, 0), "num1": lambda v: num(v, 1),
      "num2": lambda v: num(v, 2), "pct": lambda v: pct(v), "pct0": lambda v: pct(v, 0), "pct+": lambda v: pct(v, sign=True)}


def df_view(df: pd.DataFrame, fmt: dict | None = None, **kw):
    """Tabel dengan format angka Indonesia; nilai kosong tampil '–'."""
    df = df.copy()
    for c, k in (fmt or {}).items():
        if c in df.columns:
            df[c] = [_F[k](v) for v in df[c]]
    df = df.astype({c: str for c in df.columns if df[c].dtype == object}).replace({"None": "–", "nan": "–"})
    cfg = {c: st.column_config.TextColumn(c, width="small") for c in (fmt or {}) if c in df.columns}
    cfg.update(kw.pop("column_config", {}))
    st.dataframe(df, hide_index=True, width="stretch", column_config=cfg, **kw)


BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def tgl(d) -> str:
    d = pd.Timestamp(d); return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def bln(d) -> str:
    d = pd.Timestamp(d); return f"{BULAN[d.month - 1]} {d.year}"


def month_axis(fig, start, end, axis="xaxis"):
    ms = pd.date_range(pd.Timestamp(start).to_period("M").start_time, pd.Timestamp(end), freq="MS")
    step = 2 if is_mobile() and len(ms) > 4 else 1
    ms = ms[::step]
    fig.update_layout(**{axis: dict(tickvals=list(ms), ticktext=[bln(m) for m in ms])})
    return fig


def ramadan_band(fig, start, end, label="Ramadan"):
    fig.add_vrect(x0=start, x1=end, fillcolor="#fcf4d6", opacity=0.7, line_width=0, layer="below",
                  annotation_text=label, annotation_position="top left", annotation_font=dict(size=11, color="#8e6a00"))
    return fig


def chart(fig, height: int, mobile_height: int | None = None):
    fig.update_layout(height=h(height, mobile_height))
    if is_mobile():
        fig.update_layout(margin=dict(l=4, r=4, t=30, b=4), font=dict(size=11.5), dragmode=False)
    st.plotly_chart(fig, width="stretch", config=CHART_CFG)
