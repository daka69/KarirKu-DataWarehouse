# KarirKu Intelligence — Executive Talent Market Analytics (Streamlit)
#
# Lima modul dashboard analitik pasar kerja dan executive overview.
# Seluruh metrik bersumber langsung
# dari query SQL pada Data Warehouse KarirKu (PostgreSQL, schema dw_lowongan)
# sehingga setiap angka memiliki audit trail lengkap.
#
# Cara menjalankan:
#   pip install -r requirements.txt
#   streamlit run app.py
#
# Koneksi database dibaca dari environment variable DATABASE_URL,
# contoh: postgresql+psycopg2://postgres:PASSWORD@localhost:5432/dw_lowongan

import base64
import html
import os
import re

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
import streamlit.components.v1 as components
from pandas.errors import DatabaseError
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# Template grafik global: Funnel Sans, tinta hitam, grid halus, hover gelap.
pio.templates["karirku"] = go.layout.Template(
    layout=dict(
        separators=",.",
        font=dict(family="Funnel Sans, system-ui, -apple-system, Segoe UI, sans-serif", color="#3B1F2A", size=13),
        paper_bgcolor="white",
        plot_bgcolor="white",
        hoverlabel=dict(
            bgcolor="#3B1F2A",
            bordercolor="#3B1F2A",
            font=dict(family="Funnel Sans, system-ui, -apple-system, Segoe UI, sans-serif", color="#FFFFFF", size=13),
        ),
        legend=dict(font=dict(size=13, color="rgba(59, 31, 42, 0.78)")),
        xaxis=dict(
            gridcolor="rgba(59, 31, 42, 0.05)",
            linecolor="rgba(59, 31, 42, 0.10)",
            tickfont=dict(color="rgba(59, 31, 42, 0.68)", size=12),
            zeroline=False,
        ),
        yaxis=dict(
            gridcolor="rgba(59, 31, 42, 0.05)",
            linecolor="rgba(59, 31, 42, 0.10)",
            tickfont=dict(color="rgba(59, 31, 42, 0.68)", size=12),
            zeroline=False,
        ),
    )
)
pio.templates.default = "karirku"

# Menu Streamlit disembunyikan (lihat CSS), jadi cache dibersihkan
# lewat parameter alamat: buka aplikasi dengan ?clear_cache=1 sekali.
if st.query_params.get("clear_cache") == "1":
    st.cache_data.clear()

# Palet burgundy dan amber, diperluas untuk kategori grafik.
BLUE = "#5B6FA6"
ORANGE = "#D99A4E"
ACCENT = "#9B3B54"
CORAL = "#D99A4E"
AMBER = "#C58A2E"
TEAL = "#4F7D78"
PINK = "#B85C78"
CHART_COLORS = [ACCENT, CORAL, BLUE, AMBER, TEAL, PINK]
CACHE_VERSION = "2026-12-05-audit-1"
OEWS_MIN_POSTINGS = 30
AIOE_MIN_POSTINGS = 200
COMPANY_MIN_APPLIES = 5
WORK_TYPE_LABELS = {
    "Full-time": "Penuh waktu",
    "Contract": "Kontrak",
    "Part-time": "Paruh waktu",
    "Temporary": "Sementara",
    "Internship": "Magang",
    "Volunteer": "Sukarelawan",
    "Other": "Lainnya",
}
LEVEL_LABELS = {
    "Internship": "Magang",
    "Entry level": "Level awal",
    "Associate": "Asosiat",
    "Mid-Senior level": "Level menengah-senior",
    "Director": "Direktur",
    "Executive": "Eksekutif",
    "Not specified": "Level tidak disebut",
}

def _database_url():
    """Ambil koneksi dari environment atau Streamlit secrets, tanpa nilai bawaan."""
    value = os.environ.get("DATABASE_URL")
    if value:
        return value
    try:
        return st.secrets.get("DATABASE_URL")
    except Exception:
        return None


DATABASE_URL = _database_url()

LOGO_PNG_BASE64 = """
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
lRyPuZsWxjcAAAAASUVORK5CYII=
"""
st.set_page_config(
    page_title="KarirKu Intelligence | Ringkasan pasar kerja",
    page_icon=base64.b64decode(LOGO_PNG_BASE64),
    layout="wide",
    initial_sidebar_state="collapsed",
)

if not DATABASE_URL:
    st.error(
        "DATABASE_URL belum diatur. Atur environment variable DATABASE_URL "
        "atau Streamlit secrets, lalu jalankan ulang dashboard."
    )
    st.stop()

# Arsitektur visual editorial: burgundy dan amber + Funnel,
# satu sistem kartu, tepi sejajar, warna kategori, dan gerak interaktif.
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Funnel+Display:wght@400..700&family=Funnel+Sans:wght@400..700&display=swap');
    :root {
        --ink: #3B1F2A;
        --ink-75: rgba(59, 31, 42, 0.76);
        --ink-60: rgba(59, 31, 42, 0.72);
        --ink-45: rgba(59, 31, 42, 0.72);
        --border: rgba(59, 31, 42, 0.13);
        --ink-12: rgba(59, 31, 42, 0.13);
        --ink-06: rgba(59, 31, 42, 0.08);
        --accent: #9B3B54;
        --accent-hover: #7C2D43;
        --accent-light: rgba(155, 59, 84, 0.10);
        --accent-mid: rgba(155, 59, 84, 0.30);
        --coral: #D99A4E;
        --blue: #5B6FA6;
        --amber: #C58A2E;
        --teal: #4F7D78;
        --pink: #B85C78;
        --bg: #FAF4F1;
        --surface: #F1E4DF;
        --card: #FFFCF8;
        --mint: #F3E1E5;
        --peach: #F6E8D8;
        --sky: #E4E7F0;
        --butter: #F5EBCB;
        --radius-shell: 18px;
        --radius-core: 18px;
        --radius-sm: 12px;
        --shadow-ambient: 0 1px 2px rgba(59, 31, 42, 0.05);
        --shadow-hover: 0 18px 38px -20px rgba(59, 31, 42, 0.28);
        --ease-fluid: cubic-bezier(0.32, 0.72, 0, 1);
        --control-height: 44px;
        --motion-fast: 180ms;
        --motion-med: 340ms;
        --font-sans: 'Funnel Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
        --font-display: 'Funnel Display', 'Funnel Sans', system-ui, sans-serif;
        --font-mono: 'DM Mono', ui-monospace, monospace;
    }
    .stApp {
        background-color: var(--bg);
        background-image: radial-gradient(circle, rgba(59, 31, 42, 0.045) 1px, transparent 1px);
        background-size: 24px 24px;
        font-family: var(--font-sans);
        color: var(--ink);
        -webkit-font-smoothing: antialiased;
        -moz-osx-font-smoothing: grayscale;
        text-rendering: optimizeLegibility;
    }
    [data-testid="stMainBlockContainer"] {
        max-width: 1360px;
        padding-top: 1rem !important;
        padding-bottom: 4rem !important;
        position: relative;
        z-index: 1;
    }
    [data-testid="stSidebar"], [data-testid="stSidebarCollapseButton"] { display: none !important; }

    @keyframes riseIn {
        from { opacity: 0; transform: translateY(14px); }
        to { opacity: 1; transform: translateY(0); }
    }
    @keyframes barGrow {
        from { transform: scaleX(0); }
        to { transform: scaleX(1); }
    }
    @keyframes pulseDot {
        0%, 100% { transform: scale(1); opacity: 1; }
        50% { transform: scale(1.45); opacity: 0.55; }
    }
    .hero-shell { animation: riseIn 0.55s var(--ease-fluid) both; }
    .card-grid-2 > .bezel-shell, .card-grid-3 > .bezel-shell, .card-grid-4 > .bezel-shell {
        animation: riseIn 0.5s var(--ease-fluid) both;
    }
    .card-grid-2 > .bezel-shell:nth-child(2), .card-grid-3 > .bezel-shell:nth-child(2),
    .card-grid-4 > .bezel-shell:nth-child(2) { animation-delay: 0.07s; }
    .card-grid-3 > .bezel-shell:nth-child(3), .card-grid-4 > .bezel-shell:nth-child(3) { animation-delay: 0.14s; }
    .card-grid-4 > .bezel-shell:nth-child(4) { animation-delay: 0.21s; }

    /* --- Masthead navigation --- */
    [data-testid="stHorizontalBlock"]:has(.topnav-logo) {
        background: var(--ink) !important;
        border: 1px solid var(--ink) !important;
        border-radius: var(--radius-shell) !important;
        padding: 10px 12px 10px 22px !important;
        box-shadow: var(--shadow-hover) !important;
        margin: 0 auto 28px auto !important;
        align-items: center !important;
        position: sticky;
        top: 12px;
        z-index: 40;
    }
    /* Sticky tidak terasa bila hanya dipasang pada blok navigasi:
       induk langsung blok itu (stLayoutWrapper) hanya setinggi
       navigasi, jadi tidak ada ruang untuk menempel saat halaman
       digulir. Pasang sticky pada pembungkus tata letaknya, yang
       induknya adalah blok vertikal setinggi halaman. */
    [data-testid="stLayoutWrapper"]:has(.topnav-logo) {
        position: sticky;
        top: 12px;
        z-index: 40;
    }
    [data-testid="stHorizontalBlock"]:has(.topnav-logo) > [data-testid="stColumn"]:first-child {
        display: flex !important; align-items: center !important;
    }
    [data-testid="stMarkdownContainer"]:has(.topnav-logo) { margin-bottom: 0 !important; }
    .topnav-logo {
        color: #FFFFFF; font-family: var(--font-display);
        font-size: 25px; font-weight: 650; letter-spacing: -0.035em;
        line-height: 1; white-space: nowrap; height: 44px;
        display: flex; align-items: center; gap: 10px;
    }
    .brand-mark {
        width: 38px; height: 38px; flex: 0 0 auto;
        border-radius: 10px; box-shadow: 0 6px 18px rgba(0,0,0,0.22);
    }
    [data-testid="stHorizontalBlock"]:has(.topnav-logo) [data-testid="stBaseButton-secondary"] {
        background: transparent !important; color: rgba(255,255,255,0.82) !important;
        border-color: rgba(255,255,255,0.24) !important; box-shadow: none !important;
    }
    [data-testid="stHorizontalBlock"]:has(.topnav-logo) [data-testid="stBaseButton-secondary"]:hover {
        background: rgba(255,255,255,0.10) !important; color: #FFFFFF !important;
    }
    [data-testid="stHorizontalBlock"]:has(.topnav-logo) [data-testid="stBaseButton-primary"] {
        background: #FFFFFF !important; color: var(--ink) !important; border-color: #FFFFFF !important;
    }

    /* --- Grids and equal-height columns --- */
    .card-grid-2, .card-grid-3, .card-grid-4 {
        display: grid; gap: 16px; align-items: stretch; margin-bottom: 16px;
    }
    .card-grid-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .card-grid-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .card-grid-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
    @media (max-width: 960px) {
        .card-grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .card-grid-3 { grid-template-columns: 1fr; }
    }
    @media (max-width: 768px) {
        .card-grid-2 { grid-template-columns: 1fr; }
        .card-grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    [data-testid="stHorizontalBlock"] { align-items: stretch !important; }
    [data-testid="stColumn"]:has(.bezel-shell) { display: flex !important; flex-direction: column !important; }
    [data-testid="stColumn"]:has(.bezel-shell) > div {
        display: flex !important; flex-direction: column !important;
        flex: 1 1 auto !important; height: 100% !important;
    }
    [data-testid="stElementContainer"]:has(.bezel-shell) {
        display: flex !important; flex-direction: column !important; flex: 1 1 auto !important;
    }
    [data-testid="stElementContainer"]:has(.bezel-shell) > [data-testid="stMarkdownContainer"],
    [data-testid="stMarkdownContainer"] > div:has(> .bezel-shell):not(.card-grid-2):not(.card-grid-3):not(.card-grid-4) {
        display: flex !important; flex-direction: column !important;
        flex: 1 1 auto !important; height: 100% !important;
    }

    /* --- One editorial card recipe --- */
    .bezel-shell {
        background: transparent; border: 0; border-radius: var(--radius-shell);
        padding: 0; height: 100%; box-sizing: border-box;
        transition: transform var(--motion-fast) ease;
        display: flex; flex-direction: column;
    }
    .bezel-shell:hover { transform: none; }
    .bezel-core {
        background: var(--card); border: 1px solid var(--ink-06);
        border-radius: var(--radius-core); box-shadow: var(--shadow-ambient);
        transition: border-color var(--motion-fast) ease, box-shadow var(--motion-fast) ease;
        flex: 1 1 auto; box-sizing: border-box;
    }
    .bezel-shell:hover .bezel-core { border-color: var(--accent-mid); box-shadow: var(--shadow-hover); }

    /* --- KPI --- */
    .kpi-core {
        padding: 24px; display: flex; flex-direction: column;
        justify-content: flex-start; min-height: 150px;
        border-top: 6px solid var(--ink);
    }
    .card-grid-2 > .bezel-shell:nth-child(1) .kpi-core { background: var(--mint); border-top-color: var(--accent); }
    .card-grid-2 > .bezel-shell:nth-child(2) .kpi-core { background: var(--peach); border-top-color: var(--coral); }
    .kpi-core.kpi-accent { background: var(--mint); border-top-color: var(--accent); }
    .kpi-label {
        color: var(--ink-60); font-family: var(--font-mono); font-size: 13px;
        font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em;
        line-height: 1.45; min-height: 32px;
    }
    .kpi-value {
        color: var(--ink); font-family: var(--font-display); font-size: 48px;
        font-weight: 600; line-height: 1.02; margin-top: 10px;
        letter-spacing: -0.04em; font-variant-numeric: tabular-nums;
    }
    .kpi-sub { color: var(--ink-60); font-size: 15px; line-height: 1.5; margin-top: 8px; text-wrap: pretty; }
    .kpi-sm { padding: 20px 22px; min-height: 132px; }
    .kpi-sm .kpi-value { font-size: 38px; }

    /* --- Executive hero --- */
    .hero-shell { margin-bottom: 10px; }
    .st-key-hero_cta { margin-top: 0; margin-bottom: 4px; }
    .st-key-finding_0, .st-key-finding_1, .st-key-finding_2 {
        background: var(--card); border: 1px solid var(--ink-06);
        border-radius: var(--radius-shell); padding: 22px;
        box-shadow: var(--shadow-ambient); height: 100%;
    }
    .st-key-finding_0 .bezel-core, .st-key-finding_1 .bezel-core,
    .st-key-finding_2 .bezel-core {
        background: transparent; border: 0; box-shadow: none;
    }
    .st-key-finding_0 .info-core, .st-key-finding_1 .info-core,
    .st-key-finding_2 .info-core { padding: 0; border-top: 0; }
    .st-key-finding_0 [data-testid="stBaseButton-secondary"],
    .st-key-finding_1 [data-testid="stBaseButton-secondary"],
    .st-key-finding_2 [data-testid="stBaseButton-secondary"] { margin-top: 14px; }
    .hero-shell:hover { transform: none; }
    .hero-core { padding: 44px 48px; background: var(--ink); border-color: var(--ink); color: #FFFFFF; }
    .eyebrow-pill {
        display: block; color: var(--accent); font-family: var(--font-mono);
        font-size: 13px; font-weight: 500; letter-spacing: 0.12em;
        line-height: 1.4; text-transform: uppercase;
    }
    .hero-core .eyebrow-pill { color: #E8A7B8; }
    .hero-title {
        color: #FFFFFF !important; font-family: var(--font-display);
        font-size: 64px; font-weight: 550; line-height: 0.98; text-wrap: balance;
        margin-top: 16px; letter-spacing: -0.045em;
    }
    .hero-title .accent { color: #E8A7B8; }
    .hero-sub { color: rgba(255,255,255,0.76); font-size: 17px; line-height: 1.6; margin-top: 20px; max-width: 72ch; text-wrap: pretty; }
    @media (max-width: 768px) {
        .hero-core { padding: 30px 24px; }
        .hero-title { font-size: 42px; }
    }

    /* --- Stat tiles --- */
    .stat-core { padding: 22px; text-align: left; border-top: 6px solid var(--accent); }
    .card-grid-4 > .bezel-shell:nth-child(1) .stat-core { background: var(--mint); border-top-color: var(--accent); }
    .card-grid-4 > .bezel-shell:nth-child(2) .stat-core { background: var(--peach); border-top-color: var(--coral); }
    .card-grid-4 > .bezel-shell:nth-child(3) .stat-core { background: var(--sky); border-top-color: var(--blue); }
    .card-grid-4 > .bezel-shell:nth-child(4) .stat-core { background: var(--butter); border-top-color: var(--amber); }
    .stat-icon-wrap {
        width: 38px; height: 38px; border-radius: var(--radius-sm);
        background: rgba(255,255,255,0.72); display: inline-flex;
        align-items: center; justify-content: center; margin-bottom: 10px;
    }
    .stat-value {
        color: var(--ink); font-family: var(--font-display); font-size: 34px;
        font-weight: 600; line-height: 1.05; margin-top: 4px;
        letter-spacing: -0.035em; font-variant-numeric: tabular-nums;
    }
    .stat-label { color: var(--ink-60); font-size: 14px; font-weight: 600; line-height: 1.4; margin-top: 5px; text-wrap: balance; }

    /* --- Overview sections, findings, index, pipeline --- */
    .section-head { margin: 38px 0 18px 0; }
    .section-kicker {
        color: var(--accent); font-family: var(--font-mono); font-size: 13px;
        font-weight: 600; letter-spacing: 0.12em; text-transform: uppercase;
    }
    .section-title {
        color: var(--ink); font-family: var(--font-display); font-size: 38px;
        font-weight: 600; line-height: 1.05; letter-spacing: -0.04em;
        margin: 8px 0 0 0; text-wrap: balance;
    }
    .section-deck { color: var(--ink-60); font-size: 17px; line-height: 1.6; margin-top: 10px; max-width: 72ch; text-wrap: pretty; }
    .index-row {
        display: grid; grid-template-columns: 72px 1fr auto; gap: 22px; align-items: center;
        background: var(--card); border: 1px solid var(--ink-06);
        border-radius: var(--radius-shell); padding: 20px 24px; margin-bottom: 12px;
        box-shadow: var(--shadow-ambient);
        transition: transform var(--motion-fast) ease, border-color var(--motion-fast) ease, box-shadow var(--motion-fast) ease;
    }
    .index-row:hover { border-color: var(--accent-mid); }
    div[class*="st-key-overview-index-row-"] {
        display: flex; align-items: center; min-height: 116px;
        background: var(--card); border: 1px solid var(--ink-06);
        border-radius: var(--radius-shell); padding: 8px 14px 8px 0;
        margin-bottom: 12px; box-shadow: var(--shadow-ambient);
    }
    div[class*="st-key-overview-index-row-"] > [data-testid="stVerticalBlock"] {
        width: 100%;
    }
    div[class*="st-key-overview-index-row-"]:hover { border-color: var(--accent-mid); }
    div[class*="st-key-overview-index-row-"] .index-row {
        background: transparent; border: 0; border-radius: 0;
        padding: 12px 8px 12px 24px; margin-bottom: 0; box-shadow: none;
    }
    .index-number { font-family: var(--font-display); font-size: 42px; font-weight: 600; line-height: 1; letter-spacing: -0.04em; }
    .index-title { color: var(--ink); font-family: var(--font-display); font-size: 23px; font-weight: 600; line-height: 1.15; letter-spacing: -0.025em; }
    .index-desc { color: rgba(59, 31, 42, 0.85); font-size: 15.5px; font-weight: 500; line-height: 1.5; margin-top: 5px; text-wrap: pretty; }
    .index-metric { color: var(--ink); font-family: var(--font-mono); font-size: 14px; font-weight: 500; text-align: right; white-space: nowrap; }
    .interaction-hint {
        display: inline-flex; align-items: center; gap: 8px;
        margin: 2px 0 12px 0; padding: 9px 13px;
        border: 1px solid var(--accent-mid); border-radius: 999px;
        background: var(--accent-light); color: var(--ink);
        font-size: 14.5px; font-weight: 600; line-height: 1.35;
    }
    .interaction-hint::before {
        content: ""; width: 8px; height: 8px; flex: 0 0 auto;
        border-radius: 999px; background: var(--accent);
    }
    .interaction-hint-spacer { height: 53px; }
    .pipeline-item {
        background: var(--card); border: 1px solid var(--ink-06); border-top: 6px solid var(--accent);
        border-radius: var(--radius-shell); padding: 20px; min-height: 168px;
        box-shadow: var(--shadow-ambient);
        transition: transform var(--motion-fast) ease, box-shadow var(--motion-fast) ease;
    }
    .pipeline-item:hover { border-color: var(--accent-mid); }
    .pipeline-number { color: var(--accent); font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.1em; }
    .pipeline-title { color: var(--ink); font-family: var(--font-display); font-size: 20px; font-weight: 600; line-height: 1.15; margin-top: 10px; }
    .pipeline-body { color: var(--ink-60); font-size: 14.5px; line-height: 1.55; margin-top: 8px; text-wrap: pretty; }

    /* --- Step and node compatibility --- */
    .step-core { padding: 22px 24px; display: flex; flex-direction: column; justify-content: flex-start; }
    .step-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
    .step-icon-wrap {
        width: 38px; height: 38px; border-radius: var(--radius-sm);
        background: var(--accent-light); display: inline-flex; align-items: center; justify-content: center;
    }
    .info-core { padding: 24px 26px; border-top: 6px solid var(--accent); }
    .card-grid-3 > .bezel-shell:nth-child(1) .info-core { border-top-color: var(--accent); }
    .card-grid-3 > .bezel-shell:nth-child(2) .info-core { border-top-color: var(--coral); }
    .card-grid-3 > .bezel-shell:nth-child(3) .info-core { border-top-color: var(--blue); }
    .info-card-title { color: var(--ink); font-family: var(--font-display); font-size: 21px; font-weight: 600; line-height: 1.2; margin: 0; text-wrap: balance; }
    [data-testid="stMarkdownContainer"] h2.info-card-title,
    [data-testid="stMarkdownContainer"] h2.step-name {
        color: var(--ink) !important; font-family: var(--font-display) !important;
        font-size: 21px !important; font-weight: 600 !important;
        line-height: 1.2 !important; letter-spacing: -0.02em !important; margin: 0 !important;
    }
    .info-card-body { color: var(--ink-75); font-size: 16px; font-weight: 500; margin-top: 8px; line-height: 1.62; text-wrap: pretty; }
    .callout-core {
        padding: 22px 26px; display: flex; flex-direction: column;
        align-items: flex-start; gap: 7px;
        background: var(--ink); border-color: var(--ink); color: #FFFFFF;
    }
    .callout-badge {
        flex-shrink: 0; color: #E8A7B8; font-family: var(--font-mono);
        font-size: 13px; font-weight: 600; letter-spacing: 0.12em;
        line-height: 1.6; text-transform: uppercase;
    }
    .callout-text { color: rgba(255,255,255,0.84); font-size: 17px; line-height: 1.62; text-wrap: pretty; }
    .callout-text strong { color: #FFFFFF; }

    /* --- Editorial page header: box pembuka seperti hero Beranda --- */
    .page-header {
        background: var(--ink); color: #FFFFFF;
        border: 1px solid var(--ink); border-radius: 24px;
        padding: 42px 46px; margin-bottom: 26px;
        box-shadow: 0 18px 40px rgba(59, 31, 42, 0.16);
    }
    .page-header .eyebrow-pill { color: #E8A7B8; }
    .page-header .page-title {
        color: #FFFFFF !important; font-family: var(--font-display);
        font-size: 54px; font-weight: 600; line-height: 1.0;
        letter-spacing: -0.045em; margin: 10px 0 0 0; text-wrap: balance;
    }
    .page-header .page-subtitle { color: rgba(255,255,255,0.76); font-size: 17px; margin-top: 14px; line-height: 1.6; max-width: 74ch; text-wrap: pretty; }
    .page-header .page-scope { color: #E8A7B8; font-size: 13px; letter-spacing: 0.08em; text-transform: uppercase; margin-top: 18px; }

    :focus-visible { outline: 3px solid var(--blue) !important; outline-offset: 2px; }
    @media print {
        [data-testid="stHorizontalBlock"]:has(.topnav-logo),
        [data-testid="stButton"],
        [data-testid="stMultiSelect"],
        [data-testid="stToggle"],
        [data-testid="stExpander"] { display: none !important; }
        .bezel-shell, .index-row, .pipeline-item { box-shadow: none !important; break-inside: avoid; }
        body { background: #FFFFFF !important; }
    }
    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { transition: none !important; animation: none !important; }
    }

    /* --- Buttons --- */
    [data-testid="stBaseButton-primary"] {
        background: var(--accent) !important; color: #FFFFFF !important;
        border: 1px solid var(--accent) !important; font-weight: 650;
        border-radius: 999px !important; min-height: var(--control-height);
        padding: 0 20px !important; white-space: nowrap !important;
        box-shadow: none !important;
        transition: background-color var(--motion-fast) ease, border-color var(--motion-fast) ease, box-shadow var(--motion-fast) ease, transform var(--motion-fast) ease;
    }
    [data-testid="stBaseButton-primary"]:hover {
        background: var(--accent-hover) !important; border-color: var(--accent-hover) !important;
        transform: translateY(-2px); box-shadow: var(--shadow-hover) !important;
    }
    [data-testid="stBaseButton-primary"]:active { transform: translateY(0) scale(0.96); }
    [data-testid="stBaseButton-secondary"] {
        background: var(--card) !important; color: var(--ink-75) !important;
        border: 1px solid var(--ink-12) !important; font-weight: 650;
        border-radius: 999px !important; min-height: var(--control-height);
        padding: 0 18px !important; white-space: nowrap !important;
        box-shadow: none !important;
        transition: background-color var(--motion-fast) ease, border-color var(--motion-fast) ease, box-shadow var(--motion-fast) ease, color var(--motion-fast) ease, transform var(--motion-fast) ease;
    }
    [data-testid="stBaseButton-secondary"]:hover {
        background: var(--mint) !important; color: var(--ink) !important;
        border-color: var(--accent-mid) !important;
        transform: translateY(-2px); box-shadow: var(--shadow-hover) !important;
    }
    [data-testid="stBaseButton-secondary"]:active { transform: translateY(0) scale(0.96); }
    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p {
        color: rgba(59, 31, 42, 0.82) !important; font-size: 15.5px !important;
        font-weight: 500 !important; line-height: 1.55 !important; text-wrap: pretty;
    }

    /* --- Expanders, charts, tables --- */
    [data-testid="stExpander"] {
        background: var(--card); border-radius: var(--radius-shell);
        border: 1px solid var(--ink-06); box-shadow: var(--shadow-ambient);
    }
    [data-testid="stExpander"] * { color: var(--ink) !important; }
    [data-testid="stExpander"] summary { min-height: var(--control-height); display: flex; align-items: center; padding: 0 16px; }
    [data-testid="stPlotlyChart"], [data-testid="stDataFrame"] {
        background: var(--card); border-radius: var(--radius-shell);
        border: 1px solid var(--ink-06); padding: 0;
        box-shadow: var(--shadow-ambient);
        transition: border-color var(--motion-fast) ease, box-shadow var(--motion-fast) ease;
    }
    [data-testid="stPlotlyChart"] > div, [data-testid="stDataFrame"] > div {
        background: var(--card); border-radius: var(--radius-core); overflow: hidden;
    }
    [data-testid="stPlotlyChart"] > div { padding: 10px 12px 4px 8px; }
    [data-testid="stDataFrame"] > div { padding: 8px; }
    [data-testid="stPlotlyChart"]:hover, [data-testid="stDataFrame"]:hover {
        border-color: var(--accent-mid); box-shadow: var(--shadow-hover);
    }

    /* --- Typography and widgets --- */
    [data-testid="stMarkdownContainer"] p { font-size: 15px; line-height: 1.6; }
    h1, h2, h3 { color: var(--ink) !important; font-family: var(--font-display); text-wrap: balance; }
    [data-testid="stHeading"] h1, [data-testid="stHeading"] h2,
    [data-testid="stHeading"] h3 { color: var(--ink) !important; letter-spacing: -0.03em; }
    [data-testid="stHeading"] h2 { font-size: 30px !important; font-weight: 700 !important; margin-top: 2rem !important; }
    [data-testid="stHeading"] h3 { font-size: 27px !important; font-weight: 700 !important; margin-top: 2rem !important; }
    [data-testid="stWidgetLabel"] p { color: var(--ink-75) !important; font-weight: 650; font-size: 14.5px; }
    [data-testid="stAlert"] { background: var(--card) !important; border: 1px solid var(--ink-12) !important; border-radius: var(--radius-shell) !important; }
    [data-testid="stAlert"] * { color: var(--ink) !important; }
    [data-testid="stHeader"] { display: none !important; }

    /* --- Filters --- */
    [data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]) {
        background-color: var(--card) !important;
        border: 1px solid var(--ink-12) !important;
        border-radius: 14px !important; box-shadow: none;
    }
    [data-testid="stMultiSelect"] [data-tag] {
        background-color: var(--mint) !important; color: var(--ink) !important;
        border: 1px solid var(--accent-mid) !important;
        border-radius: 999px !important; font-weight: 600 !important;
    }
    [data-testid="stMultiSelect"] [data-tag] button { color: var(--ink-60) !important; }
    [data-testid="stMultiSelect"] [data-tag] button:hover { color: var(--ink) !important; }
    .filter-kicker { color: var(--ink); font-family: var(--font-display); font-size: 22px; font-weight: 600; letter-spacing: -0.025em; }
    .filter-note { color: rgba(59, 31, 42, 0.85); font-size: 14.5px; font-weight: 500; line-height: 1.45; margin-top: 2px; }
    [data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]) {
        height: auto !important; max-height: none !important; min-height: 48px; align-items: flex-start !important;
    }
    [data-testid="stMultiSelectTagsContainer"] {
        display: flex !important; flex-wrap: wrap !important; align-content: flex-start;
        flex: 1 1 auto; min-width: 0; gap: 4px; max-height: 68px;
        overflow-y: auto !important; padding: 4px; scrollbar-gutter: stable;
    }
    button[aria-label^="Help for"] { min-width: 24px; min-height: 24px; }
    [data-testid="stMultiSelect"] [data-tag] { min-height: 28px; align-items: center; }
    [data-testid="stMultiSelect"] [data-tag] button {
        min-width: 24px; min-height: 24px; display: inline-flex;
        align-items: center; justify-content: center; border-radius: 999px;
    }
    [data-testid="stMultiSelect"] button[aria-label="Clear all"],
    [data-testid="stMultiSelect"] button[aria-label="Open"] { min-width: 32px; min-height: 32px; }

    /* --- Responsive --- */
    @media (max-width: 768px) {
        [data-testid="stMainBlockContainer"] {
            padding-top: 0.75rem !important; padding-left: 1rem !important;
            padding-right: 1rem !important; padding-bottom: 3rem !important;
        }
        [data-testid="stHorizontalBlock"]:has(.topnav-logo) {
            display: grid !important; grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 8px; border-radius: var(--radius-shell) !important;
            padding: 14px !important; margin-bottom: 20px !important;
        }
        [data-testid="stLayoutWrapper"]:has(.topnav-logo) { top: 8px; }
        [data-testid="stHorizontalBlock"]:has(.topnav-logo) > [data-testid="stColumn"] { width: auto !important; min-width: 0 !important; }
        [data-testid="stHorizontalBlock"]:has(.topnav-logo) > [data-testid="stColumn"]:first-child { grid-column: 1 / -1; min-height: 36px; }
        .topnav-logo { min-height: 36px; padding: 2px 4px 4px; }
        [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-secondary"] {
            white-space: normal !important; line-height: 1.2;
            padding-left: 12px !important; padding-right: 12px !important;
        }
        .page-header { padding: 30px 24px; border-radius: 20px; }
        .page-header .page-title { font-size: 38px; }
        .page-header .page-subtitle { font-size: 15.5px; }
        .hero-title { font-size: 42px; }
        .section-title { font-size: 31px; }
        .kpi-core { padding: 20px; min-height: 138px; }
        .kpi-value { font-size: 40px; }
        .kpi-sm .kpi-value { font-size: 34px; }
        .info-core { padding: 20px; }
        .callout-core { gap: 7px; padding: 20px; }
        .index-row { grid-template-columns: 52px 1fr; gap: 16px; padding: 18px; }
        div[class*="st-key-overview-index-row-"] {
            align-items: stretch; min-height: 244px; padding: 8px 14px;
        }
        .interaction-hint-spacer { display: none; }
        div[class*="st-key-overview-index-row-"] .index-row { padding: 12px 4px; }
        .index-number { font-size: 34px; }
        .index-metric {
            grid-column: 2; text-align: left; white-space: normal;
            overflow-wrap: anywhere; line-height: 1.45;
        }
        .index-desc { overflow-wrap: anywhere; }
        .footer-giant { font-size: 34px; }
    }

    /* --- Footer --- */
    .footer-giant { font-family: var(--font-display); font-size: 46px; font-weight: 600; letter-spacing: -0.045em; color: var(--ink); line-height: 1; }
    .page-footer { border-top: 2px solid var(--ink); margin-top: 44px; padding: 24px 0 12px 0; }
    .page-footer .footer-note { color: var(--ink-60); font-size: 14px; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Ikon dan ilustrasi (SVG yang ditulis langsung di kode, tanpa gambar
# eksternal: selalu tampil walau aplikasi dibuka tanpa internet).
# ---------------------------------------------------------------------------

ICON_PATHS = {
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/>',
    "filter": '<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>',
    "home": '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
    "chart": '<line x1="12" y1="20" x2="12" y2="10"/><line x1="18" y1="20" x2="18" y2="4"/><line x1="6" y1="20" x2="6" y2="16"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "briefcase": '<rect x="2" y="7" width="20" height="14" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "pin": '<path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/>',
    "gift": '<polyline points="20 12 20 22 4 22 4 12"/><rect x="2" y="7" width="20" height="5"/><line x1="12" y1="22" x2="12" y2="7"/><path d="M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7z"/><path d="M12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z"/>',
    "money": '<line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2" ry="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>',
    "trend": '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
    "award": '<circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/>',
    "alert": '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    "bulb": '<path d="M9 18h6"/><path d="M10 22h4"/><path d="M12 2a7 7 0 0 0-4 12.7c.6.5 1 1.4 1 2.3h6c0-.9.4-1.8 1-2.3A7 7 0 0 0 12 2z"/>',
    "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
    "grid": '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/>',
}


def icon(name, size=24, color="currentColor"):
    """Ikon garis ultra-ringan (SVG 1.5px) berdasarkan nama; tanpa asset eksternal."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="1.5" '
        f'stroke-linecap="round" stroke-linejoin="round" '
        f'style="vertical-align: middle;" aria-hidden="true">{ICON_PATHS[name]}</svg>'
    )



def bezel(core_html, shell_cls="", core_cls=""):
    """Bungkus konten dengan kartu datar satu sistem."""
    s_cls = f"bezel-shell {shell_cls}".strip()
    c_cls = f"bezel-core {core_cls}".strip()
    return f'<div class="{s_cls}"><div class="{c_cls}">{core_html}</div></div>'


def banner(title, subtitle, icon_name=None, eyebrow=None):
    """Judul halaman: label kecil opsional, judul display, dan subjudul."""
    eyebrow_html = (
        f'<div class="eyebrow-pill" style="margin-bottom: 8px;">{html.escape(str(eyebrow))}</div>'
        if eyebrow
        else ""
    )
    st.markdown(
        f'<div class="page-header">{eyebrow_html}<h1 class="page-title">{html.escape(str(title))}</h1>'
        f'<div class="page-subtitle">{html.escape(str(subtitle))}</div>'
        f'<div class="page-scope">Pasar kerja Amerika Serikat (USD)</div></div>',
        unsafe_allow_html=True,
    )


def page_footer():
    """Kaki halaman eksekutif."""
    st.markdown(
        """<div class="page-footer"><div class="footer-giant">KarirKu Intelligence</div><div style="display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; margin-top: 14px;"><div class="footer-note">Sumber data warehouse KarirKu. Tolok ukur BLS, DOL, dan AIOE.</div></div></div>""",
        unsafe_allow_html=True,
    )


def stat_tile_html(icon_name, value, label):
    """HTML satu ubin statistik di Beranda."""
    inner = (
        f'<div class="stat-icon-wrap">{icon(icon_name, size=19, color="#9B3B54")}</div>'
        f'<div class="stat-value">{html.escape(str(value))}</div>'
        f'<div class="stat-label">{html.escape(str(label))}</div>'
    )
    return bezel(inner, core_cls="stat-core")


def stat_tile(icon_name, value, label):
    """Ubin statistik kecil di bawah hero Beranda."""
    st.markdown(stat_tile_html(icon_name, value, label), unsafe_allow_html=True)


def hero_block(metrics):
    """Executive overview: judul, cakupan data, dan angka skala."""
    hero_inner = (
        '<div class="eyebrow-pill">Amerika Serikat · '
        + fmt_id(metrics["total_postings"])
        + ' lowongan · 24 Mar–20 Apr 2024</div>'
        '<h1 class="hero-title">Analisis Pasar Lowongan Kerja</h1>'
        '<div class="hero-sub">Gaji, skill dan AI, '
        'rekrutmen, perusahaan, dan benefit dari '
        + fmt_id(metrics["total_companies"])
        + ' perusahaan.</div>'
    )
    st.markdown(bezel(hero_inner, shell_cls="hero-shell", core_cls="hero-core"), unsafe_allow_html=True)
    tiles_html = "".join(
        stat_tile_html(icn, val, lab)
        for icn, val, lab in [
            ("briefcase", fmt_id(metrics["total_postings"]), "Lowongan"),
            ("users", fmt_id(metrics["total_companies"]), "Perusahaan"),
            ("chart", "5", "Dashboard"),
            ("grid", "21", "Indikator utama"),
        ]
    )
    st.markdown(
        f'<div class="card-grid-4" style="margin-top: 16px;">{tiles_html}</div>',
        unsafe_allow_html=True,
    )

def kpi_card_html(label, value, sub=None, size="md", highlight=False):
    """Render HTML satu kartu angka KPI."""
    sub_html = f'<div class="kpi-sub">{html.escape(str(sub))}</div>' if sub else ""
    cls = ["kpi-core"]
    if size == "sm":
        cls.append("kpi-sm")
    if highlight:
        cls.append("kpi-accent")
    inner = (
        f'<div class="kpi-label">{html.escape(str(label))}</div>'
        f'<div class="kpi-value">{html.escape(str(value))}</div>{sub_html}'
    )
    return bezel(inner, core_cls=" ".join(cls))


def kpi_card(label, value, sub=None, size="md", highlight=False):
    """Kartu angka dengan nilai display besar dan sub-teks opsional."""
    st.markdown(
        kpi_card_html(label, value, sub=sub, size=size, highlight=highlight),
        unsafe_allow_html=True,
    )


def kpi_grid(items, cols=2):
    """Tampilkan daftar kartu KPI dalam grid berukuran seragam."""
    cards = []
    for item in items:
        if isinstance(item, dict):
            cards.append(kpi_card_html(**item))
        else:
            cards.append(kpi_card_html(*item))
    grid_cls = f"card-grid-{cols}" if cols in (2, 3, 4) else "card-grid-2"
    st.markdown(f'<div class="{grid_cls}">{"".join(cards)}</div>', unsafe_allow_html=True)


def info_card_html(title, body):
    """HTML satu kartu info."""
    inner = (
        f'<h2 class="info-card-title">{html.escape(str(title))}</h2>'
        f'<div class="info-card-body">{html.escape(str(body))}</div>'
    )
    return bezel(inner, core_cls="info-core")


def info_card(title, body):
    """Kartu informasi."""
    st.markdown(
        f'<div style="margin-bottom: 16px;">{info_card_html(title, body)}</div>',
        unsafe_allow_html=True,
    )


def info_grid(items, cols=3):
    """Tampilkan beberapa info_card dalam CSS Grid berukuran tinggi seragam."""
    cards = "".join(info_card_html(t, b) for t, b in items)
    grid_cls = f"card-grid-{cols}" if cols in (2, 3, 4) else "card-grid-3"
    st.markdown(f'<div class="{grid_cls}">{cards}</div>', unsafe_allow_html=True)


def insight_callout(badge, text_html):
    """Tampilkan kesimpulan dinamis di halaman analitik."""
    inner = f'<div class="callout-badge">{html.escape(str(badge))}</div><div class="callout-text">{text_html}</div>'
    st.markdown(
        f'<div style="margin: 4px 0 18px 0;">{bezel(inner, core_cls="callout-core")}</div>',
        unsafe_allow_html=True,
    )




AGENCY_NAME_PATTERN = (
    r"(staffing|recruit|consulting group|talent|search firm|"
    r"job network|dice|teksystems)"
)


def is_agency_name(name):
    """Heuristik nama agensi staffing/perekrut untuk tag dan toggle Dashboard 4."""
    return bool(re.search(AGENCY_NAME_PATTERN, str(name), flags=re.IGNORECASE))


def methodology_note(items):
    """Catatan metodologi ringkas: definisi, penyebut, tolok ukur, dan batas baca."""
    with st.expander("Catatan metodologi"):
        for item in items:
            st.markdown(f"- {item}")


def sql_str(value):
    """Literal string PostgreSQL yang aman untuk nilai dari filter/klik.

    Tanda petik tunggal digandakan. Karakter NUL ditolak karena tidak
    valid di literal PostgreSQL. Nilai ini hanya berasal dari opsi
    filter atau label grafik yang sudah ada di database.
    """
    text_value = str(value)
    if "\x00" in text_value:
        raise ValueError("Nilai filter tidak valid")
    return "'" + text_value.replace("'", "''") + "'"


def interaction_hint(text):
    """Instruksi singkat untuk grafik yang batangnya dapat diklik."""
    st.markdown(
        f'<div class="interaction-hint">{html.escape(str(text))}</div>',
        unsafe_allow_html=True,
    )


def scroll_to_detail():
    """Gulir tampilan ke panel detail perusahaan sesudah dibuka."""
    components.html(
        """<script>
        var el = window.parent.document.getElementById('detail-perusahaan');
        if (el) { el.scrollIntoView({behavior: 'smooth', block: 'start'}); }
        </script>""",
        height=0,
    )


def chart_widget_key(key):
    """Kunci widget grafik saat ini, termasuk versi sesudah pilihan dibersihkan."""
    return f"{key}_{st.session_state.get(key + '_version', 0)}"


def clear_chart_selection(key):
    """Bersihkan pilihan batang dan paksa Plotly menggambar grafik baru.

    Menghapus state saja tidak cukup karena tampilan pilihan di Plotly
    masih menempel pada widget yang sama. Versi kunci yang baru membuat
    semua batang kembali berwarna penuh pada rerun berikutnya.
    """
    st.session_state.pop(chart_widget_key(key), None)
    st.session_state[key + "_version"] = (
        st.session_state.get(key + "_version", 0) + 1
    )


def chart_selection(fig, key):
    """Gambar grafik Plotly yang bisa diklik; kembalikan kategori yang diklik.

    Mengembalikan label kategori (nilai sumbu y pada batang horizontal)
    atau None bila belum ada yang diklik.
    """
    event = st.plotly_chart(
        fig,
        width="stretch",
        theme=None,
        key=chart_widget_key(key),
        on_select="rerun",
        selection_mode="points",
        config={"displayModeBar": False},
    )
    points = (event or {}).get("selection", {}).get("points", []) or []
    if not points:
        return None
    point = points[0]
    # hbar menyimpan nama kategori utuh di customdata; pakai itu supaya
    # klik batang perusahaan/skill dengan nama panjang tidak mengembalikan
    # label yang terpotong (label potong tidak cocok dengan nama di data).
    # Grafik yang menimpa customdata dengan angka (mis. tooltip D3) tetap
    # memakai label sumbu y.
    custom = point.get("customdata")
    if isinstance(custom, (list, tuple)) and custom and isinstance(custom[0], str):
        return custom[0]
    return point.get("y")


# ---------------------------------------------------------------------------
# Koneksi dan utilitas
# ---------------------------------------------------------------------------

@st.cache_resource
def get_engine():
    if not DATABASE_URL:
        st.error(
            "DATABASE_URL belum diatur. Atur environment variable DATABASE_URL "
            "atau Streamlit secrets, lalu jalankan ulang dashboard."
        )
        st.stop()
    return create_engine(
        DATABASE_URL,
        connect_args={"options": "-c search_path=dw_lowongan"},
        # Koneksi yang menganggur dapat ditutup server (mis. Neon yang
        # tidur): periksa dulu sebelum dipakai dan daur ulang tiap 30 menit.
        pool_pre_ping=True,
        pool_recycle=1800,
    )


@st.cache_data(show_spinner=True, persist="disk")
def run_query(sql, cache_version=CACHE_VERSION):
    """Jalankan query dan kembalikan hasilnya sebagai DataFrame.

    Hasilnya disimpan di cache, dan persist="disk" membuat cache itu
    bertahan walau aplikasi direstart: kunjungan pertama ke sebuah
    halaman tetap cepat sesudah aplikasi dibuka ulang, karena hasilnya
    dibaca dari disk, bukan dihitung ulang dari database. TTL sengaja
    tidak dipakai karena cache persisten Streamlit tidak mendukungnya
    (nilainya diabaikan dan hanya menimbulkan peringatan di konsol).
    Data warehouse tidak berubah selama demo, jadi cache lama bukan
    masalah; kalau isi warehouse berubah, buka aplikasi sekali dengan
    ?clear_cache=1 atau naikkan CACHE_VERSION sebelum demo.
    """
    try:
        with get_engine().connect() as conn:
            return pd.read_sql(text(sql), conn)
    except (SQLAlchemyError, DatabaseError):
        # Koneksi basi (mis. ditutup server saat menganggur): buang
        # koneksi lama, lalu coba sekali lagi sebelum menyerah.
        try:
            get_engine().dispose()
            with get_engine().connect() as conn:
                return pd.read_sql(text(sql), conn)
        except (SQLAlchemyError, DatabaseError):
            st.error(
                "Dashboard tidak dapat terhubung ke database. "
                "Muat ulang halaman ini; bila masih gagal, coba lagi "
                "beberapa saat."
            )
            st.stop()


def fmt_id(value, decimals=0):
    """Format angka gaya Indonesia: pemisah ribuan titik, desimal koma.

    Nilai kosong (misalnya rata-rata applies perusahaan yang seluruh
    lowongannya tidak mencatat applies) ditampilkan sebagai strip,
    bukan membuat aplikasi error.
    """
    if value is None or pd.isna(value):
        return "-"
    s = f"{float(value):,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def frag_in(expr, selected, all_values):
    """Susun potongan WHERE untuk filter pilihan ganda.

    Kosong bila semua nilai terpilih (kondisi tanpa filter persis sama
    dengan query dasar yang sudah terverifikasi).
    """
    if selected is None or len(selected) == len(all_values):
        return ""
    if len(selected) == 0:
        return " AND 1 = 0"
    vals = ", ".join(sql_str(v) for v in selected)
    return f" AND {expr} IN ({vals})"


def frag_in_int(expr, selected, all_values):
    """Seperti frag_in, khusus kolom bilangan bulat."""
    if selected is None or len(selected) == len(all_values):
        return ""
    if len(selected) == 0:
        return " AND 1 = 0"
    vals = ", ".join(str(int(v)) for v in selected)
    return f" AND {expr} IN ({vals})"


def overview_metrics():
    """Angka Beranda dari definisi yang sama dengan dashboard, bukan ketikan manual."""
    sql = """
        SELECT
            (SELECT COUNT(*) FROM fact_posting) AS total_postings,
            (SELECT COUNT(*) FROM dim_company
             WHERE name IS NOT NULL AND TRIM(name) <> '') AS total_companies,
            (SELECT ROUND(100.0 * SUM(CASE WHEN f.salary_valid = 1 THEN 1 ELSE 0 END)
                          / COUNT(*), 1)
             FROM fact_posting f
             JOIN dim_location l ON l.location_key = f.location_key
             JOIN ext_state_clean s ON s.state_raw = l.state
             JOIN ext_paylaw p ON p.state = s.state_clean
             WHERE s.state_clean <> '' AND p.has_law = 1) AS salary_law_pct,
            (SELECT ROUND(100.0 * SUM(CASE WHEN f.salary_valid = 1 THEN 1 ELSE 0 END)
                          / COUNT(*), 1)
             FROM fact_posting f
             JOIN dim_location l ON l.location_key = f.location_key
             JOIN ext_state_clean s ON s.state_raw = l.state
             JOIN ext_paylaw p ON p.state = s.state_clean
             WHERE s.state_clean <> '' AND p.has_law = 0) AS salary_no_law_pct,
            (SELECT ROUND(100.0 * COUNT(DISTINCT job_id)
                          / (SELECT COUNT(*) FROM fact_posting), 1)
             FROM fact_posting_skill_nlp) AS skill_pct,
            (SELECT COUNT(DISTINCT pt.job_id)
             FROM ext_posting_title pt
             JOIN ext_title_soc_full m ON m.title = pt.title
             JOIN ext_aioe a ON a.soc_code = m.soc_code
             WHERE a.aioe_score > (SELECT AVG(aioe_score) FROM ext_aioe))
                AS aioe_above_avg,
            (SELECT COUNT(DISTINCT pt.job_id)
             FROM ext_posting_title pt
             JOIN ext_title_soc_full m ON m.title = pt.title
             JOIN ext_aioe a ON a.soc_code = m.soc_code) AS aioe_mapped,
            (SELECT COUNT(DISTINCT job_id) FROM fact_posting_benefit)
                AS benefit_postings,
            (SELECT ROUND(100.0 * COUNT(DISTINCT job_id)
                          / (SELECT COUNT(*) FROM fact_posting), 1)
             FROM fact_posting_benefit) AS benefit_pct,
            (SELECT ROUND(100.0 * SUM(CASE WHEN is_inferred = 1 THEN 1 ELSE 0 END)
                          / COUNT(*), 1)
             FROM fact_posting_benefit) AS benefit_inferred_pct,
            (SELECT COUNT(*) FROM fact_posting f
             JOIN dim_location l ON l.location_key = f.location_key
             JOIN ext_state_clean s ON s.state_raw = l.state
             WHERE s.state_clean = 'CA') AS ca_postings,
            (SELECT COUNT(*) FROM fact_posting f
             JOIN dim_location l ON l.location_key = f.location_key
             JOIN ext_state_clean s ON s.state_raw = l.state
             WHERE s.state_clean = 'TX') AS tx_postings,
            (SELECT c.name FROM fact_posting f
             JOIN dim_company c ON c.company_key = f.company_key
             WHERE c.name IS NOT NULL AND TRIM(c.name) <> ''
             GROUP BY c.name ORDER BY COUNT(*) DESC LIMIT 1) AS top_company,
            (SELECT COUNT(*) FROM fact_posting f
             JOIN dim_company c ON c.company_key = f.company_key
             WHERE c.name IS NOT NULL AND TRIM(c.name) <> ''
             GROUP BY c.name ORDER BY COUNT(*) DESC LIMIT 1) AS top_company_postings
    """
    row = run_query(sql).iloc[0]
    total = int(row["total_postings"])
    mapped = int(row["aioe_mapped"])
    return {
        "total_postings": total,
        "total_companies": int(row["total_companies"]),
        "salary_law_pct": float(row["salary_law_pct"]),
        "salary_no_law_pct": float(row["salary_no_law_pct"]),
        "skill_pct": float(row["skill_pct"]),
        "aioe_above_avg": int(row["aioe_above_avg"]),
        "aioe_mapped": mapped,
        "aioe_mapped_pct": round(100.0 * mapped / total, 1) if total else 0,
        "benefit_postings": int(row["benefit_postings"]),
        "benefit_pct": float(row["benefit_pct"]),
        "benefit_inferred_pct": float(row["benefit_inferred_pct"]),
        "ca_postings": int(row["ca_postings"]),
        "tx_postings": int(row["tx_postings"]),
        "top_company": str(row["top_company"]),
        "top_company_postings": int(row["top_company_postings"]),
    }


# ---------------------------------------------------------------------------
# Daftar nilai filter (diambil dari warehouse)
# ---------------------------------------------------------------------------

@st.cache_data(ttl=600, show_spinner=True)
def filter_options():
    opts = {}
    opts["states"] = run_query(
        "SELECT DISTINCT state_clean FROM ext_state_clean "
        "WHERE state_clean <> '' ORDER BY state_clean"
    )["state_clean"].tolist()
    opts["work_types"] = run_query(
        "SELECT DISTINCT work_type FROM dim_job_profile "
        "WHERE work_type IS NOT NULL ORDER BY work_type"
    )["work_type"].tolist()
    opts["levels"] = run_query(
        "SELECT DISTINCT COALESCE(experience_level, 'Not specified') AS lvl "
        "FROM dim_job_profile ORDER BY lvl"
    )["lvl"].tolist()
    opts["sizes"] = run_query(
        "SELECT DISTINCT company_size FROM dim_company "
        "WHERE company_size IS NOT NULL ORDER BY company_size"
    )["company_size"].tolist()
    opts["benefits"] = run_query(
        "SELECT DISTINCT benefit_type FROM dim_benefit ORDER BY benefit_type"
    )["benefit_type"].tolist()
    weeks = run_query(
        "SELECT DISTINCT DATE_TRUNC('week', d.full_date)::date AS wk "
        "FROM fact_posting f JOIN dim_date d ON d.date_key = f.listed_date_key "
        "ORDER BY wk"
    )["wk"].tolist()
    opts["weeks"] = [str(w) for w in weeks]
    return opts


# Filter bersama lintas halaman: Jenis pekerjaan dan State dipakai di
# semua dashboard dan tetap berlaku saat pindah halaman, sesuai
# masukan responden. Filter lain tetap terisolasi per halaman.
GLOBAL_FILTER_KEYS = {"work_types", "states"}


def global_filter_key(key):
    """Kunci session state satu filter bersama lintas halaman."""
    return f"flt_global_{key}"


def filter_state_key(page, key):
    """Kunci session state satu filter: bersama bila kuncinya global."""
    if key in GLOBAL_FILTER_KEYS:
        return global_filter_key(key)
    return f"flt3_{page}_{key}"


def reset_filter_state(page, keys):
    """Kembalikan semua filter ke kosong, yang berarti semua nilai aktif.

    Tombol "Atur ulang filter" membersihkan filter halaman ini dan
    filter bersama (Jenis pekerjaan dan State), supaya tidak ada
    pilihan lama yang diam-diam terbawa ke halaman lain.
    """
    for key in keys:
        st.session_state[filter_state_key(page, key)] = []
    for key in GLOBAL_FILTER_KEYS:
        st.session_state[global_filter_key(key)] = []
    # Pemilih jabatan juga filter: bersihkan supaya tidak diam-diam
    # bertahan sesudah reset (sebelumnya pilihan jabatan tetap aktif
    # walau ringkasan filter menyatakan semua).
    st.session_state.pop(f"{page}_job_search", None)
    st.session_state[f"{page}_job_select"] = "Semua jabatan"
    if page == "d2":
        st.session_state["d2_skill_group"] = "Semua"
        clear_chart_selection("d2_top_skills")
    if page == "d3":
        st.session_state.pop("d3_state_click", None)
        st.session_state["d3_last_sel"] = None
        clear_chart_selection("d3_tightness")
    if page == "d4":
        st.session_state.pop("d4_company", None)
        st.session_state["d4_company_select"] = ""
        st.session_state.pop("d4_scroll_to_detail", None)
        st.session_state["d4_last_sel1"] = None
        st.session_state["d4_last_sel2"] = None
        clear_chart_selection("d4_top_postings")
        clear_chart_selection("d4_top_applies")


def top_filters(page, keys):
    """Gambar filter yang diminta dalam satu baris di atas kartu."""
    opts = filter_options()
    labels = {
        "states": "State",
        "work_types": "Jenis pekerjaan",
        "levels": "Level pengalaman",
        "sizes": "Ukuran perusahaan",
        "benefits": "Tipe benefit",
        "weeks": "Minggu lowongan tayang",
    }
    heading_col, reset_col = st.columns([4, 1], vertical_alignment="center")
    with heading_col:
        st.markdown(
            '<div class="filter-kicker">Filter</div>'
            '<div class="filter-note">Jenis pekerjaan dan State dipakai bersama di semua dashboard dan tetap berlaku saat pindah halaman. Filter lain hanya berlaku di dashboard ini. Pilihan kosong berarti semua nilai dipakai.</div>',
            unsafe_allow_html=True,
        )
    with reset_col:
        st.button(
            "Atur ulang filter",
            key="reset_filters_" + page + "_" + "_".join(keys),
            use_container_width=True,
            on_click=reset_filter_state,
            args=(page, keys),
        )
    cols = st.columns(len(keys))
    selected = {}
    month_names = {
        "01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr",
        "05": "Mei", "06": "Jun", "07": "Jul", "08": "Agu",
        "09": "Sep", "10": "Okt", "11": "Nov", "12": "Des",
    }
    def format_option(key, value):
        if key == "weeks":
            year, month, day = str(value).split("-")
            return f"Minggu {int(day)} {month_names[month]}"
        if key == "work_types":
            return WORK_TYPE_LABELS.get(str(value), str(value))
        if key == "levels":
            return LEVEL_LABELS.get(str(value), str(value))
        if key == "sizes":
            suffix = " (terkecil)" if int(value) == min(opts[key]) else (
                " (terbesar)" if int(value) == max(opts[key]) else ""
            )
            return f"Kode {value}{suffix}"
        return str(value)
    all_labels = {
        "states": "Semua state",
        "work_types": "Semua jenis pekerjaan",
        "levels": "Semua level pengalaman",
        "sizes": "Semua ukuran perusahaan",
        "benefits": "Semua tipe benefit",
        "weeks": "Semua minggu tayang",
    }
    for col, key in zip(cols, keys):
        with col:
            help_text = (
                "Kosong berarti semua state. Kelompok transparansi gaji "
                "dibaca dari dua kartu keterbukaan di bawah, bukan dari "
                "filter ini."
                if page == "d1" and key == "states"
                else "Pilihan kosong berarti semua nilai dipakai. Pilih nilai untuk membatasi data."
            )
            chosen = st.multiselect(
                labels[key],
                opts[key],
                default=[],
                key=filter_state_key(page, key),
                placeholder=f"{all_labels[key]} ({len(opts[key])})",
                help=help_text,
                format_func=lambda value, key=key: format_option(key, value),
            )
            selected[key] = chosen if chosen else list(opts[key])
    summary = []
    for key in keys:
        shared = ", bersama" if key in GLOBAL_FILTER_KEYS else ""
        if len(selected[key]) == len(opts[key]):
            summary.append(f"{labels[key]} semua ({len(opts[key])}{shared})")
        else:
            summary.append(f"{labels[key]} {len(selected[key])} dipilih{shared}")
    st.caption("Filter aktif: " + ", ".join(summary) + ".")
    return selected, opts


def job_title_options():
    """200 jabatan dengan lowongan terbanyak, untuk pemilih jabatan."""
    df = run_query(
        "SELECT pt.title, COUNT(*) AS n "
        "FROM fact_posting f "
        "JOIN ext_posting_title pt ON pt.job_id = f.job_id "
        "GROUP BY pt.title ORDER BY n DESC LIMIT 200"
    )
    return df["title"].tolist() if not df.empty else []


def job_title_picker(page):
    """Pemilih jabatan: cari berdasarkan teks, lalu pilih satu jabatan.

    Mengembalikan nama jabatan yang dipilih, atau None bila
    "Semua jabatan". Tidak ada kolom bidang/industri di warehouse,
    jadi pengelompokan bidang memakai jabatan SOC pada grafik AIOE.
    """
    titles = job_title_options()
    search = st.text_input(
        "Cari jabatan",
        value="",
        key=f"{page}_job_search",
        placeholder="Ketik sebagian nama jabatan, mis. Software Engineer",
        help="Ketik untuk menyaring daftar jabatan, lalu pilih satu jabatan di bawah.",
    )
    query = (search or "").strip().lower()
    if query:
        matches = [t for t in titles if query in str(t).lower()][:50]
    else:
        matches = titles[:50]
    chosen = st.selectbox(
        "Jabatan",
        options=["Semua jabatan"] + matches,
        key=f"{page}_job_select",
        help="Memfilter grafik dan tabel di halaman ini ke satu jabatan.",
    )
    if query and not matches:
        st.caption("Tidak ada jabatan yang cocok dengan pencarian itu.")
    return chosen if chosen != "Semua jabatan" else None


def job_title_filter_sql(job):
    """Potongan WHERE untuk satu jabatan; kosong bila semua jabatan.

    Memakai alias pt (ext_posting_title); panggil hanya pada query
    yang sudah menggabungkan tabel itu.
    """
    return f" AND pt.title = {sql_str(job)}" if job else ""


# ---------------------------------------------------------------------------
# Komponen grafik
# ---------------------------------------------------------------------------

def short_labels(values, max_len=32):
    """Potong label kategori, tapi jaga tiap label tetap unik.

    Pemotongan buta bisa membuat dua kategori berbeda tampil dengan
    label yang sama (mis. "Human Resources Generalist" dan "Human
    Resources Manager" sama-sama menjadi "Human Resources…"), sehingga
    Plotly menggambar keduanya pada satu baris. Label yang bertabrakan
    dipakai utuh supaya tidak ada dua kategori berbagi satu baris.
    """
    strs = [str(v) for v in values]
    short = [
        s if len(s) <= max_len else s[: max_len - 1].rstrip() + "…"
        for s in strs
    ]
    seen = {}
    for i, label in enumerate(short):
        seen.setdefault(label, []).append(i)
    for label, idxs in seen.items():
        if len(idxs) > 1:
            for i in idxs:
                short[i] = strs[i]
    return short


def hbar(df, cat_col, val_col, value_title, decimals=0, color=None, height=None, wrap_labels=False):
    """Batang horizontal satu seri, nilai terbesar di atas.

    Margin kiri dihitung dari panjang label kategori terpanjang supaya
    nama kategori tidak terpotong, dan automargin diaktifkan sebagai
    pengaman. Margin bawah dilebarkan supaya label sumbu nilai tidak
    terpotong.
    """
    d = df.copy()
    d["label"] = d[val_col].map(lambda v: fmt_id(v, decimals))
    d["_full_category"] = d[cat_col].astype(str)
    d[cat_col] = short_labels(d["_full_category"], 32)
    max_label = max((len(str(c)) for c in d[cat_col]), default=0)
    left = min(190, max(70, max_label * 6 + 20))
    fig = go.Figure(
        go.Bar(
            x=d[val_col],
            y=d[cat_col],
            orientation="h",
            marker_color=color or ACCENT,
            text=d["label"],
            textposition="outside",
            textfont=dict(size=13, color="#3B1F2A"),
            customdata=d[["_full_category"]],
            hovertemplate=f"<b>%{{customdata[0]}}</b><br>{value_title}: %{{text}}<extra></extra>",
            # Tanpa ini, label di ujung batang terpanjang terpotong
            # tepi area plot walau margin kanan masih longgar.
            cliponaxis=False,
        )
    )
    fig.update_layout(
        margin=dict(l=left, r=70, t=30, b=80),
        xaxis_title=value_title,
        yaxis_title="",
        height=height or max(260, 30 * len(d) + 60),
        bargap=0.28,
        # Jangan biarkan grafik merebut gestur sentuh: di HP, seret
        # untuk menggulir halaman tidak boleh malah menggeser/zoom grafik.
        dragmode=False,
    )
    # Ruang tambahan di kanan supaya label nilai di ujung batang
    # terpanjang tidak terpotong tepi grafik.
    fig.update_xaxes(
        range=[0, d[val_col].max() * 1.15],
        tickfont=dict(size=12),
        title_font=dict(size=13),
        tickformat=",.3f" if decimals == 3 else ",.0f",
    )
    fig.update_yaxes(
        autorange="reversed",
        automargin=True,
        tickfont=dict(size=12),
    )
    return fig


def empty_note():
    st.info("Tidak ada data untuk filter ini. Kurangi pilihan filter atau atur ulang filter.")


# ---------------------------------------------------------------------------
# Dashboard 1 - Perbandingan Gaji Pasar
# ---------------------------------------------------------------------------

def dashboard_1():
    banner(
        "Keterbukaan gaji dan perbandingannya dengan median pasar",
        "Keterbukaan gaji, median gaji menurut pengalaman, dan selisih gaji jabatan dari median OEWS.",
        eyebrow="Dashboard 01 · Gaji",
    )
    sel, opts = top_filters("d1", ["states", "work_types", "levels"])
    f_state = frag_in("s.state_clean", sel["states"], opts["states"])
    f_wt = frag_in("jp.work_type", sel["work_types"], opts["work_types"])
    f_lvl = frag_in(
        "COALESCE(jp.experience_level, 'Not specified')",
        sel["levels"],
        opts["levels"],
    )
    # Pemilih jabatan (masukan responden): memfilter kartu, garis
    # median, dan grafik OEWS ke satu jabatan. Level pengalaman sudah
    # tersedia di filter atas; untuk lulusan baru pilih "Level awal".
    job = job_title_picker("d1")
    f_job = job_title_filter_sql(job)

    # Dua kartu angka keterbukaan gaji dari satu query berkelompok.
    kpi_sql = f"""
        SELECT p.has_law,
               ROUND(100.0 * SUM(CASE WHEN f.salary_valid = 1 THEN 1 ELSE 0 END)
                     / COUNT(*), 1) AS valid_salary_pct,
               COUNT(*) AS n
        FROM fact_posting f
        JOIN dim_location l ON l.location_key = f.location_key
        JOIN dim_job_profile jp ON jp.job_profile_key = f.job_profile_key
        JOIN ext_state_clean s ON s.state_raw = l.state
        JOIN ext_paylaw p ON p.state = s.state_clean
        JOIN ext_posting_title pt ON pt.job_id = f.job_id
        WHERE s.state_clean <> ''
        {f_state} {f_wt} {f_lvl} {f_job}
        GROUP BY p.has_law
    """
    kpi_df = run_query(kpi_sql)
    kpi_by_law = {
        int(row.has_law): (float(row.valid_salary_pct), int(row.n))
        for row in kpi_df.itertuples()
    }
    kpi_items = []
    law_vals = {}
    for law, label, highlight in [
        (1, "Lowongan mencantumkan gaji di state wajib transparansi", True),
        (0, "Lowongan mencantumkan gaji di state tanpa kewajiban", False),
    ]:
        value, n = kpi_by_law.get(law, (0.0, 0))
        law_vals[law] = (value, n)
        kpi_items.append(
            {
                "label": label,
                "value": fmt_id(value, 1) + "%",
                "sub": "dari " + fmt_id(n) + " lowongan",
                "highlight": highlight,
            }
        )
    kpi_grid(kpi_items, cols=2)
    st.caption(
        "Perbandingan ini mencakup "
        f"{fmt_id(law_vals[1][1] + law_vals[0][1])} lowongan dengan state terpetakan."
    )
    st.caption(
        "Filter State hanya membatasi lowongan yang dihitung. "
        "Perbandingan transparansi dibaca dari dua kartu di atas, "
        "bukan dari pilihan filter State."
    )
    v_law, n_law = law_vals[1]
    v_nolaw, _ = law_vals[0]
    if n_law > 0:
        gap = v_law - v_nolaw
        if gap >= 10:
            callout_text = (
                f"Di state yang mewajibkan transparansi gaji, "
                f"<strong>{fmt_id(v_law, 1)}%</strong> lowongan mencantumkan gaji. "
                f"Di state tanpa kewajiban, <strong>{fmt_id(v_nolaw, 1)}%</strong>."
            )
        else:
            callout_text = (
                f"Pencantuman gaji hampir sama di kedua kelompok state "
                f"(<strong>{fmt_id(v_law, 1)}%</strong> dan "
                f"<strong>{fmt_id(v_nolaw, 1)}%</strong>)."
            )
        insight_callout("Temuan", callout_text)


    # Grafik garis median gaji per level pengalaman
    st.subheader("Median gaji menurut pengalaman")
    line_sql = f"""
        SELECT jp.experience_level,
               COUNT(*) AS postings_bergaji_valid,
               ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP
                     (ORDER BY f.salary_min_annual_usd))::bigint AS median_min_usd,
               ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP
                     (ORDER BY f.salary_max_annual_usd))::bigint AS median_max_usd
        FROM fact_posting f
        JOIN dim_job_profile jp ON jp.job_profile_key = f.job_profile_key
        JOIN dim_location l ON l.location_key = f.location_key
        LEFT JOIN ext_state_clean s ON s.state_raw = l.state
        JOIN ext_posting_title pt ON pt.job_id = f.job_id
        WHERE f.salary_valid = 1
        {f_state} {f_wt} {f_lvl} {f_job}
        GROUP BY jp.experience_level
        ORDER BY CASE jp.experience_level
            WHEN 'Internship' THEN 1
            WHEN 'Entry level' THEN 2
            WHEN 'Associate' THEN 3
            WHEN 'Mid-Senior level' THEN 4
            WHEN 'Director' THEN 5
            WHEN 'Executive' THEN 6
            ELSE 7
        END
    """
    df = run_query(line_sql)
    if df.empty:
        empty_note()
    else:
        df["experience_level"] = df["experience_level"].fillna("Not specified")
        df["level_label"] = df.apply(
            lambda row: (
                f"{LEVEL_LABELS.get(row['experience_level'], row['experience_level'])}<br>n={fmt_id(row['postings_bergaji_valid'])}"
                + (" (sampel kecil)" if row["postings_bergaji_valid"] < 100 else "")
            ),
            axis=1,
        )
        df_line = df[df["experience_level"] != "Not specified"]
        df_unspecified = df[df["experience_level"] == "Not specified"]
        fig = go.Figure()
        for col_name, name, color, text_position in [
            ("median_min_usd", "Median minimum", ACCENT, "bottom center"),
            ("median_max_usd", "Median maksimum", CORAL, "top center"),
        ]:
            fig.add_trace(
                go.Scatter(
                    x=df_line["level_label"],
                    y=df_line[col_name],
                    mode="lines+markers+text",
                    name=name,
                    line=dict(color=color, width=3),
                    marker=dict(size=7),
                    text=[fmt_id(v) for v in df_line[col_name]],
                    textposition=text_position,
                    textfont=dict(size=10),
                    customdata=df_line[["postings_bergaji_valid"]],
                    hovertemplate=(
                        "%{x}<br>" + name + ": USD %{y:,.0f}<br>"
                        "Lowongan dengan gaji valid: %{customdata[0]:,.0f}<extra></extra>"
                    ),
                )
            )
            if not df_unspecified.empty:
                fig.add_trace(
                    go.Scatter(
                        x=df_unspecified["level_label"],
                        y=df_unspecified[col_name],
                        mode="markers+text",
                        name=name + ", level tidak disebut",
                        marker=dict(size=9, color=color, symbol="diamond"),
                        text=[fmt_id(v) for v in df_unspecified[col_name]],
                        textposition=text_position,
                        textfont=dict(size=10),
                        customdata=df_unspecified[["postings_bergaji_valid"]],
                        hovertemplate=(
                            "%{x}<br>" + name + ": USD %{y:,.0f}<br>"
                            "Lowongan dengan gaji valid: %{customdata[0]:,.0f}<extra></extra>"
                        ),
                        showlegend=False,
                    )
                )
        fig.update_layout(
            # Margin kiri dilebarkan supaya judul sumbu-y tidak terpotong
            # di layar sempit; margin atas memberi ruang bagi label nilai
            # tertinggi yang duduk di atas titik.
            margin=dict(l=104, r=55, t=56, b=115),
            xaxis_title="",
            yaxis_title="Median gaji tahunan (USD)",
            legend=dict(orientation="h", x=0, xanchor="left", yanchor="bottom", y=1.02),
            height=420,
            dragmode=False,
        )
        fig.update_xaxes(automargin=True, type="category")
        # Ruang kepala 15% supaya label nilai di atas titik tertinggi
        # tidak terpotong tepi atas gambar.
        _ymax = float(max(df["median_max_usd"].max(), df["median_min_usd"].max()))
        fig.update_yaxes(automargin=True, tickformat=",.0f", range=[0, _ymax * 1.15])
        st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
        st.caption(
            "Median dihitung dari "
            f"{fmt_id(df['postings_bergaji_valid'].sum())} lowongan dengan gaji valid, "
            "dengan n tiap level pada label sumbu. Level tidak disebut ditandai terpisah "
            "dan n di bawah 100 ditandai sampel kecil."
        )


    # Batang menyimpang premi/diskon gaji terhadap median OEWS
    st.subheader("Selisih gaji jabatan dari median OEWS")
    oews_sql = f"""
        SELECT g.jabatan,
               g.postings_bergaji_valid,
               g.median_nominal_usd,
               CASE WHEN g.median_gap_pct_vs_oews >= 0
                    THEN g.median_gap_pct_vs_oews END AS di_atas_median,
               CASE WHEN g.median_gap_pct_vs_oews < 0
                    THEN g.median_gap_pct_vs_oews END AS di_bawah_median
        FROM (
            SELECT pt.title AS jabatan,
                   COUNT(*) AS postings_bergaji_valid,
                   ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (
                       ORDER BY 100.0 * (((f.salary_min_annual_usd
                           + f.salary_max_annual_usd) / 2.0)
                           - o.a_median_usd) / o.a_median_usd
                   ))::numeric, 1) AS median_gap_pct_vs_oews,
                   ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (
                       ORDER BY o.a_median_usd
                   ))::bigint AS median_nominal_usd
            FROM fact_posting f
            JOIN dim_location l ON l.location_key = f.location_key
            JOIN dim_job_profile jp ON jp.job_profile_key = f.job_profile_key
            JOIN ext_state_clean s ON s.state_raw = l.state
            JOIN ext_posting_title pt ON pt.job_id = f.job_id
            JOIN ext_title_soc t ON t.title = pt.title
            JOIN ext_oews_median o ON o.state = s.state_clean
                 AND o.soc_code = t.soc_code
            WHERE f.salary_valid = 1 AND s.state_clean <> ''
              AND pt.title NOT ILIKE '%Trainee%'
            {f_state} {f_wt} {f_lvl} {f_job}
            GROUP BY pt.title
            HAVING COUNT(*) >= {OEWS_MIN_POSTINGS}
        ) g
        ORDER BY g.median_gap_pct_vs_oews DESC
    """
    df = run_query(oews_sql)
    if df.empty:
        empty_note()
    else:
        # Label dihitung dari SEMUA jabatan dulu supaya dua jabatan
        # yang berawalan sama (mis. "Human Resources Generalist" dan
        # "Human Resources Manager") tidak berbagi satu baris.
        oews_label = dict(zip(df["jabatan"], short_labels(df["jabatan"], 30)))
        oews_left = min(
            260, max(150, max(len(v) for v in oews_label.values()) * 6 + 20)
        )
        fig = go.Figure()
        for col_name, name, color in [
            ("di_atas_median", "Di atas median", ACCENT),
            ("di_bawah_median", "Di bawah median", CORAL),
        ]:
            d = df.dropna(subset=[col_name])
            fig.add_trace(
                go.Bar(
                    x=d[col_name],
                    y=[oews_label[jabatan] for jabatan in d["jabatan"]],
                    orientation="h",
                    name=name,
                    marker_color=color,
                    text=[fmt_id(v, 1) for v in d[col_name]],
                    textposition="outside",
                    textfont=dict(size=11, color="#3B1F2A"),
                    cliponaxis=False,
                    customdata=d[["jabatan", "postings_bergaji_valid", "median_nominal_usd"]],
                    hovertemplate=(
                        "%{customdata[0]}<br>Selisih dari median OEWS: %{x:.1f}%<br>"
                        "Median nominal OEWS: USD %{customdata[2]:,.0f} per tahun<br>"
                        "Lowongan dengan gaji valid: %{customdata[1]:,.0f}<extra></extra>"
                    ),
                )
            )
        fig.update_layout(
            barmode="relative",
            margin=dict(l=oews_left, r=55, t=42, b=80),
            xaxis_title="Selisih dari median OEWS (%)",
            yaxis_title="",
            legend=dict(orientation="h", x=0, xanchor="left", yanchor="bottom", y=1.01),
            height=max(400, 26 * len(df) + 80),
            dragmode=False,
        )
        fig.update_yaxes(autorange="reversed", automargin=True, tickfont=dict(size=11))
        gap_min = min(df["di_bawah_median"].min(), 0)
        gap_max = max(df["di_atas_median"].max(), 0)
        # Ruang kiri 40 satuan supaya label nilai di luar batang negatif
        # yang panjang tidak meluber ke kolom nama jabatan (di HP label
        # "-30,4" sempat menempel pada "Operations Manager").
        # Judul sumbu-x dibuat 11 pt supaya tidak terpotong 3 px di tepi
        # kanan pada layar sempit (judul 219 px, ruang tersedia 214 px).
        fig.update_xaxes(range=[gap_min - 40, gap_max + 8], title_font=dict(size=11))
        fig.add_vline(x=0, line_color="rgba(26, 26, 46, 0.25)", line_width=1)
        st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
        st.subheader("Median nominal OEWS per jabatan")
        nominal_df = pd.DataFrame({
            "Jabatan": df["jabatan"],
            "Median nominal OEWS (USD/tahun)": [
                fmt_id(v) if pd.notna(v) else "-"
                for v in df["median_nominal_usd"]
            ],
            "Lowongan dengan gaji valid": [
                fmt_id(v) for v in df["postings_bergaji_valid"]
            ],
            "Selisih dari median OEWS (%)": [
                fmt_id(a if pd.notna(a) else b, 1)
                for a, b in zip(df["di_atas_median"], df["di_bawah_median"])
            ],
        })
        st.dataframe(nominal_df, width="stretch", hide_index=True, height=320)
    if not df.empty:
        st.caption(
            "OEWS memakai median Mei 2023; grafik mencakup "
            f"{fmt_id(len(df))} jabatan dan {fmt_id(df['postings_bergaji_valid'].sum())} "
            "lowongan dengan gaji valid dan pemetaan SOC, minimal 30 per jabatan, tanpa Trainee. "
            "Selisih membandingkan titik tengah rentang gaji dengan median OEWS di state yang sama, "
            "yang mencakup semua senioritas dalam satu SOC, jadi selisih ini tidak membuktikan "
            "gaji terlalu rendah. Median nominal adalah nilai tengah median OEWS menurut state "
            "untuk jabatan itu; tanda \"-\" berarti median nominal tidak tersedia."
        )

    methodology_note([
        "Persentase keterbukaan gaji memakai lowongan dengan gaji valid sebagai pembilang. Penyebutnya lowongan dengan state terpetakan pada filter aktif.",
        "Median gaji hanya memakai lowongan dengan gaji valid. Label sumbu menunjukkan n tiap level, dan n di bawah 100 ditandai sampel kecil.",
        "OEWS memakai median tahunan Mei 2023 menurut state dan kode SOC. Selisih memakai titik tengah rentang gaji lowongan.",
        "Median OEWS mencakup semua senioritas dalam satu SOC. Selisih jabatan tidak membuktikan gaji terlalu rendah atau terlalu tinggi.",
        "Perbandingan state wajib dan tanpa kewajiban tidak disesuaikan menurut komposisi pekerjaan. Pada data penuh, selisih tetap terlihat di tiap jenis pekerjaan.",
        "Jenis pekerjaan dan State dipakai bersama di semua dashboard; tombol Atur ulang filter membersihkan semua filter.",
        "Pemilih jabatan memfilter halaman ini ke satu jabatan; kosong berarti semua jabatan. Median nominal OEWS adalah nilai tengah median OEWS menurut state untuk jabatan itu.",
        "Istilah: state adalah negara bagian Amerika Serikat; median adalah nilai tengah; OEWS adalah survei upah BLS; SOC adalah kode standar jabatan Amerika Serikat.",
    ])


# ---------------------------------------------------------------------------
# Dashboard 2 - Kebutuhan Skill dan Keterpaparan AI
# ---------------------------------------------------------------------------

def dashboard_2():
    banner(
        "Skill yang diminta dan keterpaparan AI jabatan",
        "Skill yang paling sering diminta dan jabatan dengan keterpaparan AI tertinggi.",
        eyebrow="Dashboard 02 · Skill & AI",
    )
    sel, opts = top_filters("d2", ["work_types", "states", "levels"])
    f_wt = frag_in("jp.work_type", sel["work_types"], opts["work_types"])
    f_state = frag_in("s.state_clean", sel["states"], opts["states"])
    f_lvl = frag_in(
        "COALESCE(jp.experience_level, 'Not specified')",
        sel["levels"],
        opts["levels"],
    )
    # Pemilih jabatan (masukan responden) dan filter level: untuk
    # lulusan baru, pilih Level pengalaman "Level awal".
    job = job_title_picker("d2")
    f_job = job_title_filter_sql(job)
    st.caption("Untuk lulusan baru, pilih Level pengalaman: Level awal.")

    fp_cte = f"""
        WITH fp AS (
            SELECT f.job_id
            FROM fact_posting f
            JOIN dim_job_profile jp ON jp.job_profile_key = f.job_profile_key
            JOIN dim_location l ON l.location_key = f.location_key
            LEFT JOIN ext_state_clean s ON s.state_raw = l.state
            JOIN ext_posting_title pt ON pt.job_id = f.job_id
            WHERE 1 = 1 {f_wt} {f_state} {f_lvl} {f_job}
        )
    """
    aioe_joins = f"""
        FROM ext_posting_title pt
        JOIN ext_title_soc_full m ON m.title = pt.title
        JOIN ext_aioe a ON a.soc_code = m.soc_code
        JOIN fact_posting f ON f.job_id = pt.job_id
        JOIN dim_job_profile jp ON jp.job_profile_key = f.job_profile_key
        JOIN dim_location l ON l.location_key = f.location_key
        LEFT JOIN ext_state_clean s ON s.state_raw = l.state
        WHERE 1 = 1 {f_wt} {f_state} {f_lvl} {f_job}
    """

    skill_cov_sql = (
        fp_cte
        + """
        SELECT ROUND(100.0 * COUNT(DISTINCT fs.job_id)
                     / NULLIF((SELECT COUNT(*) FROM fp), 0), 1) AS pct,
               COUNT(DISTINCT fs.job_id) AS n_with_skill,
               (SELECT COUNT(*) FROM fp) AS n_all
        FROM fact_posting_skill_nlp fs
        JOIN fp ON fp.job_id = fs.job_id
        """
    )
    df_cov = run_query(skill_cov_sql)
    cov_val = df_cov.iloc[0, 0] if not df_cov.empty and pd.notna(df_cov.iloc[0, 0]) else 0
    n_with = int(df_cov.iloc[0, 1]) if not df_cov.empty else 0
    n_all = int(df_cov.iloc[0, 2]) if not df_cov.empty else 0

    aioe_sql = (
        "SELECT COUNT(DISTINCT pt.job_id) AS postings_above_avg "
        + aioe_joins
        + " AND a.aioe_score > (SELECT AVG(aioe_score) FROM ext_aioe)"
    )
    df_aioe = run_query(aioe_sql)
    aioe_val = df_aioe.iloc[0, 0] if not df_aioe.empty else 0
    df_total = run_query("SELECT COUNT(DISTINCT pt.job_id) AS postings_with_aioe " + aioe_joins)
    total = int(df_total.iloc[0, 0]) if not df_total.empty else 0
    pct = round(100.0 * int(aioe_val) / total, 1) if total else 0

    kpi_grid(
        [
            {
                "label": "Lowongan terdeteksi skill-nya",
                "value": fmt_id(cov_val, 1) + "%",
                "sub": fmt_id(n_with) + " dari " + fmt_id(n_all) + " lowongan",
                "highlight": True,
            },
            {
                "label": "Lowongan di jabatan dengan keterpaparan AI di atas rata-rata",
                "value": fmt_id(aioe_val),
                "sub": (
                    fmt_id(pct, 1) + "% dari " + fmt_id(total) + " lowongan terpetakan ("
                    + fmt_id(round(100.0 * total / n_all, 1) if n_all else 0, 1)
                    + "% dari data terfilter)"
                ),
                "highlight": False,
            },
        ],
        cols=2,
    )
    if n_all > 0:
        missing_pct = max(0.0, round(100.0 - float(cov_val), 1))
        insight_callout(
            "Temuan",
            f"<strong>{fmt_id(missing_pct, 1)}%</strong> lowongan tidak terdeteksi "
            f"skill-nya dalam daftar skill sistem. <strong>{fmt_id(pct, 1)}%</strong> "
            f"lowongan terpetakan berada di jabatan dengan keterpaparan AI di atas rata-rata.",
        )


    st.caption(
        "AIOE mengukur keterpaparan tugas jabatan terhadap AI. "
        "Skor ini bukan peluang pekerjaan hilang."
    )

    st.subheader("20 skill paling sering diminta")
    skill_group = st.radio(
        "Kelompok skill",
        ["Semua", "Hard skill", "Soft skill"],
        horizontal=True,
        key="d2_skill_group",
    )
    soft_skills = [
        "Communication", "Critical Thinking", "Leadership", "Negotiation",
        "Problem Solving", "Teamwork", "Time Management",
    ]
    soft_sql = ", ".join(sql_str(skill) for skill in soft_skills)
    if skill_group == "Soft skill":
        skill_group_filter = f" AND s.skill_name IN ({soft_sql})"
    elif skill_group == "Hard skill":
        skill_group_filter = f" AND s.skill_name NOT IN ({soft_sql})"
    else:
        skill_group_filter = ""
    top20_sql = (
        fp_cte
        + """
        SELECT s.skill_name,
               COUNT(*) AS postings,
               ROUND(100.0 * COUNT(*) / NULLIF((SELECT COUNT(*) FROM fp), 0), 2)
                   AS pct_of_all_postings
        FROM fact_posting_skill_nlp fs
        JOIN fp ON fp.job_id = fs.job_id
        JOIN dim_skill_nlp s ON s.skill_key = fs.skill_key
        WHERE 1 = 1
        """
        + skill_group_filter
        + """
        GROUP BY s.skill_name
        ORDER BY postings DESC
        LIMIT 20
        """
    )
    df = run_query(top20_sql)
    if df.empty:
        empty_note()
    else:
        interaction_hint(
            "Klik salah satu batang skill. Detail jabatan dan state terbanyak "
            "akan muncul di bawah grafik."
        )
        skill = chart_selection(
            hbar(df, "skill_name", "postings", "Lowongan", height=620),
            "d2_top_skills",
        )
        if skill and skill not in set(df["skill_name"]):
            # Skill yang dipilih tidak lagi ada di Top 20 sesudah
            # filter di atas berubah: tutup panel detailnya.
            clear_chart_selection("d2_top_skills")
            st.rerun()
        if skill:
            info_card(
                "Skill " + str(skill),
                "Jabatan dan state berikut punya lowongan terbanyak yang "
                "menyebut skill ini pada filter aktif.",
            )
            col_a, col_b = st.columns(2)
            with col_a:
                st.subheader("Jabatan terbanyak")
                df_t = run_query(
                    f"""
                    SELECT pt.title, COUNT(*) AS n
                    FROM fact_posting_skill_nlp fs
                    JOIN fact_posting f ON f.job_id = fs.job_id
                    JOIN dim_job_profile jp
                        ON jp.job_profile_key = f.job_profile_key
                    JOIN dim_location l ON l.location_key = f.location_key
                    LEFT JOIN ext_state_clean s ON s.state_raw = l.state
                    JOIN ext_posting_title pt ON pt.job_id = fs.job_id
                    JOIN dim_skill_nlp sk ON sk.skill_key = fs.skill_key
                    WHERE sk.skill_name = {sql_str(skill)} {f_wt} {f_state} {f_lvl} {f_job}
                    GROUP BY pt.title
                    ORDER BY n DESC
                    LIMIT 5
                    """
                )
                if df_t.empty:
                    empty_note()
                else:
                    st.plotly_chart(
                        hbar(df_t, "title", "n", "Lowongan", height=260),
                        width="stretch", theme=None, config={"displayModeBar": False},
                    )
            with col_b:
                st.subheader("State terbanyak")
                df_s = run_query(
                    f"""
                    SELECT s.state_clean AS state, COUNT(*) AS n
                    FROM fact_posting_skill_nlp fs
                    JOIN fact_posting f ON f.job_id = fs.job_id
                    JOIN dim_job_profile jp
                        ON jp.job_profile_key = f.job_profile_key
                    JOIN dim_location l ON l.location_key = f.location_key
                    LEFT JOIN ext_state_clean s ON s.state_raw = l.state
                    JOIN ext_posting_title pt ON pt.job_id = fs.job_id
                    JOIN dim_skill_nlp sk ON sk.skill_key = fs.skill_key
                    WHERE sk.skill_name = {sql_str(skill)}
                        AND s.state_clean <> '' {f_wt} {f_state} {f_lvl} {f_job}
                    GROUP BY s.state_clean
                    ORDER BY n DESC
                    LIMIT 5
                    """
                )
                if df_s.empty:
                    empty_note()
                else:
                    st.plotly_chart(
                        hbar(df_s, "state", "n", "Lowongan", height=260),
                        width="stretch", theme=None, config={"displayModeBar": False},
                    )
            if st.button("Tutup detail skill", key="d2_close_skill"):
                clear_chart_selection("d2_top_skills")
                st.rerun()


    st.subheader("Jabatan dengan keterpaparan AI tertinggi")
    aioe_chart_sql = (
        """
        SELECT a.soc_title,
               ROUND(a.aioe_score::numeric, 3) AS aioe_score,
               COUNT(DISTINCT pt.job_id) AS postings
        """
        + aioe_joins
        + """
        GROUP BY a.soc_title, a.aioe_score
        HAVING COUNT(DISTINCT pt.job_id) >= 200
        ORDER BY aioe_score DESC
        LIMIT 15
        """
    )
    df = run_query(aioe_chart_sql)
    if df.empty:
        empty_note()
    else:
        fig = hbar(df, "soc_title", "aioe_score", "Skor keterpaparan AI", decimals=3, height=620, wrap_labels=True)
        fig.update_xaxes(range=[-0.15, df["aioe_score"].max() * 1.15])
        fig.add_vline(x=0, line_color=CORAL, line_width=3, line_dash="dash")
        fig.add_annotation(
            x=0,
            y=1.04,
            xref="x",
            yref="paper",
            # Teks dipendekkan supaya tidak terpotong di layar sempit;
            # kalimat lengkapnya sudah ada di caption bawah grafik.
            text="0 = rata-rata",
            showarrow=False,
            xanchor="left",
            font=dict(color=CORAL, size=13),
        )
        fig.update_layout(margin=dict(l=220, r=70, t=54, b=80))
        st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
    st.caption(
        "Grafik hanya menampilkan jabatan dengan minimal 200 lowongan terpetakan. "
        f"Cakupan pemetaan data terfilter ini {fmt_id(total)} dari {fmt_id(n_all)} lowongan, "
        "dan skor 0 adalah rata-rata seluruh jabatan."
    )

    methodology_note([
        "Persentase skill memakai lowongan yang terdeteksi memiliki minimal satu skill dari kamus kata kunci. Penyebutnya semua lowongan pada filter aktif.",
        "Grafik 20 skill menghitung lowongan yang menyebut tiap skill. Satu lowongan dapat masuk ke beberapa skill.",
        "AIOE memetakan judul lowongan ke jabatan SOC. Hanya lowongan yang judulnya terpetakan masuk penyebut persentase keterpaparan AI.",
        "Skor AIOE terstandar dengan rata-rata sekitar 0. Skor ini mengukur keterpaparan tugas terhadap AI dan bukan peluang pekerjaan hilang.",
        "Jenis pekerjaan dan State dipakai bersama di semua dashboard; tombol Atur ulang filter membersihkan semua filter.",
        "Pemilih jabatan memfilter halaman ini ke satu jabatan; kosong berarti semua jabatan. Filter Level pengalaman mencakup Level awal untuk lulusan baru.",
        "Istilah: AIOE adalah skor keterpaparan jabatan terhadap AI; 0 berarti rata-rata seluruh jabatan, bukan peluang pekerjaan hilang; SOC adalah kode standar jabatan Amerika Serikat.",
    ])


# ---------------------------------------------------------------------------
# Dashboard 3 - Pola Rekrutmen dan Keketatan Pasar
# ---------------------------------------------------------------------------

def dashboard_3():
    banner(
        "Lowongan menurut minggu, state, dan jenis pekerjaan",
        "Jumlah lowongan tidak menunjukkan jumlah kandidat.",
        eyebrow="Dashboard 03 · Rekrutmen",
    )
    sel, opts = top_filters("d3", ["states", "weeks"])
    f_state = frag_in("s.state_clean", sel["states"], opts["states"])
    f_week = frag_in(
        "DATE_TRUNC('week', d.full_date)::date::text",
        sel["weeks"],
        opts["weeks"],
    )
    loc_joins = """
        JOIN dim_location l ON l.location_key = f.location_key
        LEFT JOIN ext_state_clean s ON s.state_raw = l.state
        JOIN dim_date d ON d.date_key = f.listed_date_key
    """
    # State yang diklik pada grafik keketatan: grafik garis dan tabel
    # di bawah ikut terfilter ke state tersebut.
    clicked_state = st.session_state.get("d3_state_click")
    if chart_widget_key("d3_tightness") not in st.session_state:
        # Grafik baru dibuat (mis. sesudah pindah halaman): anggap
        # belum ada pilihan, supaya filter klik yang tersimpan tidak
        # ikut terhapus hanya karena grafiknya baru digambar.
        st.session_state["d3_last_sel"] = None
    last_sel = st.session_state.get("d3_last_sel")
    tight_sql = f"""
        SELECT s.state_clean AS state,
               COUNT(*) AS postings,
               ROUND(100.0 * SUM(CASE WHEN f.salary_valid = 1 THEN 1 ELSE 0 END)
                     / COUNT(*), 1) AS valid_salary_pct,
               la.avg_unemployment_mar_apr_2024
        FROM fact_posting f
        {loc_joins}
        JOIN (SELECT state_abbr,
                     AVG(unemployment_rate_pct) AS avg_unemployment_mar_apr_2024
              FROM ext_laus
              WHERE year = 2024 AND month IN (3, 4)
              GROUP BY state_abbr) la ON la.state_abbr = s.state_clean
        WHERE s.state_clean <> '' {f_state} {f_week}
        GROUP BY s.state_clean, la.avg_unemployment_mar_apr_2024
        ORDER BY postings DESC
        LIMIT 10
        """
    df_tight = run_query(tight_sql)
    # State yang diklik tidak lagi ada di data sesudah filter di atas
    # berubah: hapus filter klik itu supaya grafik garis dan tabel
    # tidak kosong tanpa penjelasan.
    if clicked_state and (
        df_tight.empty or clicked_state not in set(df_tight["state"])
    ):
        st.session_state.pop("d3_state_click", None)
        clear_chart_selection("d3_tightness")
        st.rerun()
    f_click = (
        frag_in("s.state_clean", [clicked_state], opts["states"])
        if clicked_state
        else ""
    )

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Lowongan menurut minggu tayang")
        week_sql = f"""
            SELECT DATE_TRUNC('week', d.full_date)::date AS week_start,
                   COUNT(*) AS postings
            FROM fact_posting f
            {loc_joins}
            WHERE 1 = 1 {f_state} {f_week} {f_click}
            GROUP BY week_start
            ORDER BY week_start
            """
        df = run_query(week_sql)
        if df.empty:
            empty_note()
        else:
            df["week_start"] = pd.to_datetime(df["week_start"])
            all_weeks = pd.date_range(df["week_start"].min(), df["week_start"].max(), freq="W-MON")
            df = (
                df.set_index("week_start")
                .reindex(all_weeks, fill_value=0)
                .rename_axis("week_start")
                .reset_index()
            )
            month_names = {
                1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "Mei", 6: "Jun",
                7: "Jul", 8: "Agu", 9: "Sep", 10: "Okt", 11: "Nov", 12: "Des",
            }
            df["week_label"] = df["week_start"].map(
                lambda value: f"Minggu {value.day} {month_names[value.month]}"
            )
            fig = go.Figure(
                go.Bar(
                    x=df["week_label"],
                    y=df["postings"],
                    marker_color=ACCENT,
                    text=[fmt_id(v) for v in df["postings"]],
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="%{x}<br>Lowongan: %{y:,.0f}<extra></extra>",
                )
            )
            fig.update_layout(
                # Margin bawah dilebarkan: di layar sempit label minggu
                # miring dan judul sumbu-x sempat terpotong tepi bawah.
                margin=dict(l=80, r=30, t=30, b=120),
                xaxis_title="Minggu lowongan tayang",
                yaxis_title="Lowongan",
                height=380,
                dragmode=False,
            )
            fig.update_xaxes(automargin=True, type="category")
            fig.update_yaxes(
                automargin=True,
                tickformat=",.0f",
                range=[0, max(df["postings"].max() * 1.15, 1)],
            )
            st.markdown(
                '<div class="interaction-hint-spacer" aria-hidden="true"></div>',
                unsafe_allow_html=True,
            )
            st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
            st.caption(
                "Pola mingguan mengikuti waktu pengambilan data, karena lowongan lama "
                "sudah tidak tersedia. Angka ini tidak menunjukkan tren perekrutan, "
                "dan minggu terbesar memuat "
                f"{fmt_id(round(100.0 * df['postings'].max() / df['postings'].sum(), 1) if df['postings'].sum() else 0, 1)}% "
                "lowongan."
            )

    with col2:
        st.subheader("State dengan lowongan terbanyak")
        if df_tight.empty:
            empty_note()
        else:
            fig = hbar(df_tight, "state", "postings", "Lowongan", height=380)
            fig.update_traces(
                customdata=df_tight[["avg_unemployment_mar_apr_2024"]],
                hovertemplate=(
                    "%{y}<br>Lowongan: %{x:,.0f}<br>"
                    "Pengangguran rata-rata: %{customdata[0]:.1f}%<extra></extra>"
                ),
            )
            interaction_hint(
                "Klik salah satu batang state untuk memfilter grafik mingguan dan tabel."
            )
            state = chart_selection(fig, "d3_tightness")
            st.caption(
                "Jumlah lowongan tidak mengukur persaingan kandidat, dan pengangguran "
                "di tooltip adalah konteks umum."
            )
            if state and state != clicked_state:
                st.session_state["d3_state_click"] = state
                st.session_state["d3_last_sel"] = state
                st.rerun()
            if not state and last_sel:
                # Batang yang sama diklik lagi: pilihan dibatalkan,
                # filter ikut dihapus supaya grafik garis dan tabel
                # kembali menampilkan semua state.
                st.session_state.pop("d3_state_click", None)
                clear_chart_selection("d3_tightness")
                st.session_state["d3_last_sel"] = None
                st.rerun()
            st.session_state["d3_last_sel"] = state


    if clicked_state:
        if not df_tight.empty:
            row = df_tight[df_tight["state"] == clicked_state]
            if not row.empty:
                r = row.iloc[0]
                info_card(
                    "State " + str(clicked_state),
                    fmt_id(r["postings"]) + " lowongan. Pengangguran rata-rata "
                    + fmt_id(r["avg_unemployment_mar_apr_2024"], 1)
                    + "%. " + fmt_id(r["valid_salary_pct"], 1)
                    + "% lowongan mencantumkan gaji valid. Grafik mingguan dan tabel "
                    "memakai state ini.",
                )
        if st.button("Tampilkan semua state", key="d3_reset_state"):
            st.session_state.pop("d3_state_click", None)
            clear_chart_selection("d3_tightness")
            st.rerun()

    st.subheader("Lowongan menurut jenis pekerjaan")
    type_sql = f"""
        SELECT jp.work_type,
               COUNT(*) AS postings,
               ROUND(100.0 * SUM(CASE WHEN jp.remote_allowed = 'Yes'
                                 THEN 1 ELSE 0 END) / COUNT(*), 1) AS remote_pct,
               ROUND(AVG(f.days_listed), 1) AS avg_days_listed,
               ROUND(AVG(f.applies_count), 1) AS avg_applies,
               COUNT(f.applies_count) AS n_applies,
               ROUND(AVG(f.views_count), 1) AS avg_views
        FROM fact_posting f
        JOIN dim_job_profile jp ON jp.job_profile_key = f.job_profile_key
        {loc_joins}
        WHERE 1 = 1 {f_state} {f_week} {f_click}
        GROUP BY jp.work_type
        ORDER BY postings DESC
        """
    df = run_query(type_sql)
    if df.empty:
        empty_note()
    else:
        applies_coverage = (
            round(100.0 * df["n_applies"].sum() / df["postings"].sum(), 1)
            if df["postings"].sum() else 0
        )
        df["work_type"] = df["work_type"].map(
            lambda value: WORK_TYPE_LABELS.get(str(value), str(value))
        )
        df = df.drop(columns=["n_applies"]).rename(
            columns={
                "work_type": "Jenis pekerjaan",
                "postings": "Lowongan",
                "remote_pct": "Remote (%)",
                "avg_days_listed": "Rata-rata hari tayang",
                "avg_applies": "Rata-rata lamaran",
                "avg_views": "Rata-rata dilihat",
            }
        )
        # Warna sel ditulis eksplisit: latar putih, tinta obsidian, header sejuk.
        styled = df.style.set_properties(
            **{"background-color": "#FFFFFF", "color": "#3B1F2A"}
        ).set_properties(
            subset=["Lowongan", "Remote (%)", "Rata-rata hari tayang",
                    "Rata-rata lamaran", "Rata-rata dilihat"],
            **{"text-align": "right"},
        ).set_table_styles(
            [
                {
                    "selector": "th",
                    "props": [
                        ("background-color", "#F3E1E5"),
                        ("color", "rgba(59, 31, 42, 0.78)"),
                        ("text-align", "right"),
                    ],
                }
            ]
        )
        # Satu desimal gaya Indonesia (",0" di ujung dibuang),
        # karena Styler tanpa format menampilkan enam desimal.
        one_decimal = lambda v: "-" if pd.isna(v) else fmt_id(v, 1)
        styled = styled.format(
            {
                "Lowongan": lambda v: fmt_id(v),
                "Remote (%)": one_decimal,
                "Rata-rata hari tayang": one_decimal,
                "Rata-rata lamaran": one_decimal,
                "Rata-rata dilihat": one_decimal,
            }
        )
        st.dataframe(styled, width="stretch", hide_index=True, height=300)
        st.caption(
            "Rata-rata lamaran hanya memakai lowongan dengan jumlah lamaran terisi, "
            f"yaitu {fmt_id(applies_coverage, 1)}% dari lowongan pada filter aktif."
        )
    st.caption("Data pengangguran berasal dari LAUS, Maret–April 2024.")
    methodology_note([
        "Grafik mingguan menghitung lowongan menurut minggu tanggal tayang pada filter aktif. Polanya mengikuti waktu pengambilan data dan tidak menunjukkan tren perekrutan.",
        "Grafik state menghitung jumlah lowongan. Angka ini tidak menunjukkan jumlah kandidat atau persaingan kandidat.",
        "Data pengangguran LAUS Maret–April 2024 adalah konteks umum menurut state. Data ini tidak menunjukkan kandidat yang sesuai jabatan.",
        "Rata-rata lamaran hanya memakai lowongan dengan jumlah lamaran terisi. Cakupannya tertulis di bawah tabel.",
        "Filter State dipakai bersama di semua dashboard; tombol Atur ulang filter membersihkan semua filter.",
        "Istilah: state adalah negara bagian Amerika Serikat; LAUS adalah data pengangguran menurut state dari BLS.",
    ])


# ---------------------------------------------------------------------------
# Dashboard 4 - Daya Tarik Perusahaan
# ---------------------------------------------------------------------------

def dashboard_4():
    banner(
        "Perusahaan dengan lowongan dan lamaran terbanyak",
        "Perusahaan dengan lowongan terbanyak, rata-rata lamaran tertinggi, dan rata-rata menurut ukuran perusahaan.",
        eyebrow="Dashboard 04 · Perusahaan",
    )
    sel, opts = top_filters("d4", ["states", "sizes"])
    if st.session_state.pop("d4_reset_select", False):
        # Pemilih perusahaan direset sesudah panel detail ditutup;
        # harus sebelum widget pemilih digambar pada run ini.
        st.session_state["d4_company_select"] = ""
    hide_agencies = st.toggle(
        "Sembunyikan agensi perekrut",
        value=False,
        key="d4_hide_agencies",
        help="Nama yang ditandai mengandung Staffing, Recruit, Consulting Group, Talent, Search Firm, Job Network, Dice, atau TEKsystems.",
    )
    f_state = frag_in("s.state_clean", sel["states"], opts["states"])
    f_size = frag_in_int("c.company_size", sel["sizes"], opts["sizes"])
    f_agency = (
        f" AND c.name !~* '{AGENCY_NAME_PATTERN}'" if hide_agencies else ""
    )
    loc_joins = """
        JOIN dim_location l ON l.location_key = f.location_key
        LEFT JOIN ext_state_clean s ON s.state_raw = l.state
    """

    if chart_widget_key("d4_top_postings") not in st.session_state:
        # Grafik baru dibuat (mis. sesudah pindah halaman): anggap
        # belum ada pilihan, supaya panel detail yang tersimpan tidak
        # ikut tertutup hanya karena grafiknya baru digambar.
        st.session_state["d4_last_sel1"] = None
    if chart_widget_key("d4_top_applies") not in st.session_state:
        st.session_state["d4_last_sel2"] = None
    last_sel1 = st.session_state.get("d4_last_sel1")
    last_sel2 = st.session_state.get("d4_last_sel2")
    sel1 = None
    sel2 = None
    top_postings_companies = set()
    top_applies_companies = set()
    top_postings_label_map = {}
    top_applies_label_map = {}
    interaction_hint(
        "Klik salah satu batang perusahaan, atau pilih dari daftar di bawah "
        "grafik. Detail perusahaan akan muncul di bawah grafik."
    )
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Perusahaan dengan lowongan terbanyak")
        top_postings_sql = f"""
            SELECT c.name AS company, COUNT(*) AS postings
            FROM fact_posting f
            JOIN dim_company c ON c.company_key = f.company_key
            {loc_joins}
            WHERE c.name IS NOT NULL AND TRIM(c.name) <> '' {f_state} {f_size} {f_agency}
            GROUP BY c.name
            ORDER BY postings DESC
            LIMIT 10
            """
        df = run_query(top_postings_sql)
        if df.empty:
            empty_note()
        else:
            df["company_label"] = df["company"].map(
                lambda name: f"{name} (agensi)" if is_agency_name(name) else name
            )
            sel1 = chart_selection(
                hbar(df, "company_label", "postings", "Lowongan", height=400),
                "d4_top_postings",
            )
            # Kunci peta memakai label pendek yang tampil di grafik
            # DAN label utuhnya, karena klik batang bisa mengembalikan
            # keduanya. Label pendek dihitung dengan short_labels yang
            # sama seperti di hbar supaya pasti cocok.
            top_postings_label_map = {}
            for _short, _full, company in zip(
                short_labels(df["company_label"], 32),
                df["company_label"],
                df["company"],
            ):
                top_postings_label_map[_short] = company
                top_postings_label_map[_full] = company
            if sel1:
                sel1 = top_postings_label_map.get(sel1, sel1.removesuffix(" (agensi)"))
            top_postings_companies = set(df["company"])

    with col2:
        st.subheader("Perusahaan dengan rata-rata lamaran tertinggi")
        top_applies_sql = f"""
            SELECT c.name AS company,
                   COUNT(*) AS postings,
                   COUNT(f.applies_count) AS n_applies,
                   ROUND(AVG(f.applies_count), 1) AS avg_applies,
                   ROUND(AVG(f.views_count), 1) AS avg_views
            FROM fact_posting f
            JOIN dim_company c ON c.company_key = f.company_key
            {loc_joins}
            WHERE c.name IS NOT NULL AND TRIM(c.name) <> '' {f_state} {f_size} {f_agency}
            GROUP BY c.name
            HAVING COUNT(f.applies_count) >= {COMPANY_MIN_APPLIES}
            ORDER BY avg_applies DESC NULLS LAST
            LIMIT 10
            """
        df = run_query(top_applies_sql)
        if df.empty:
            empty_note()
        else:
            df["company_label"] = df["company"].map(
                lambda name: f"{name} (agensi)" if is_agency_name(name) else name
            )
            fig_applies = hbar(
                df, "company_label", "avg_applies", "Rata-rata lamaran",
                decimals=1, height=400,
            )
            fig_applies.update_traces(
                customdata=df[["n_applies", "postings", "avg_views"]],
                hovertemplate=(
                    "<b>%{y}</b><br>Rata-rata lamaran: %{x:.1f}<br>"
                    "Lowongan dengan lamaran terisi: %{customdata[0]:,.0f} dari %{customdata[1]:,.0f}<br>"
                    "Rata-rata dilihat: %{customdata[2]:.1f}<extra></extra>"
                ),
            )
            sel2 = chart_selection(fig_applies, "d4_top_applies")
            top_applies_label_map = {}
            for _short, _full, company in zip(
                short_labels(df["company_label"], 32),
                df["company_label"],
                df["company"],
            ):
                top_applies_label_map[_short] = company
                top_applies_label_map[_full] = company
            if sel2:
                sel2 = top_applies_label_map.get(sel2, sel2.removesuffix(" (agensi)"))
            top_applies_companies = set(df["company"])

    st.caption(
        "Jumlah lowongan dan rata-rata lamaran mengukur hal berbeda. "
        "Rata-rata lamaran hanya memakai lowongan dengan jumlah lamaran terisi, "
        "yaitu 18,8% dari seluruh lowongan, dan peringkat mensyaratkan minimal "
        "5 lamaran terisi; agensi ditandai dari kata pada nama perusahaan, dapat "
        "disembunyikan dengan toggle, dan angka agensi tidak menunjukkan daya tarik "
        "perusahaan akhir."
    )
    # Klik terbaru menang; pilihan pada grafik satunya dibersihkan
    # supaya panel detail tidak bolak-balik.
    company = st.session_state.get("d4_company")
    if company and company not in (
        top_postings_companies | top_applies_companies
    ):
        # Perusahaan yang dipilih tidak lagi ada di kedua Top 10
        # sesudah filter di atas berubah: tutup panel detailnya.
        st.session_state.pop("d4_company", None)
        st.session_state["d4_company_select"] = ""
        clear_chart_selection("d4_top_postings")
        clear_chart_selection("d4_top_applies")
        st.session_state["d4_last_sel1"] = None
        st.session_state["d4_last_sel2"] = None
        st.rerun()
    if sel1 and sel1 != company:
        st.session_state["d4_company"] = sel1
        st.session_state["d4_last_sel1"] = sel1
        st.session_state["d4_company_select"] = ""
        st.session_state["d4_scroll_to_detail"] = True
        clear_chart_selection("d4_top_applies")
        st.session_state["d4_last_sel2"] = None
        st.rerun()
    if sel2 and sel2 != company:
        st.session_state["d4_company"] = sel2
        st.session_state["d4_last_sel2"] = sel2
        st.session_state["d4_company_select"] = ""
        st.session_state["d4_scroll_to_detail"] = True
        clear_chart_selection("d4_top_postings")
        st.session_state["d4_last_sel1"] = None
        st.rerun()
    if company and not sel1 and not sel2 and (last_sel1 or last_sel2):
        # Batang yang sama diklik lagi: kedua grafik tidak lagi
        # punya pilihan, jadi panel detail ditutup supaya tidak
        # memenuhi halaman.
        st.session_state.pop("d4_company", None)
        st.session_state["d4_company_select"] = ""
        clear_chart_selection("d4_top_postings")
        clear_chart_selection("d4_top_applies")
        st.session_state["d4_last_sel1"] = None
        st.session_state["d4_last_sel2"] = None
        st.rerun()
    st.session_state["d4_last_sel1"] = sel1
    st.session_state["d4_last_sel2"] = sel2
    company = st.session_state.get("d4_company")

    # Alternatif klik batang: pemilih perusahaan dari 20 perusahaan
    # teratas pada filter aktif.
    company_options = sorted(top_postings_companies | top_applies_companies)
    picked = st.selectbox(
        "Pilih perusahaan dari daftar",
        options=[""] + company_options,
        index=0,
        key="d4_company_select",
        help="Alternatif klik batang: pilih salah satu dari 20 perusahaan teratas pada filter aktif.",
    )
    if picked and picked != company:
        st.session_state["d4_company"] = picked
        st.session_state["d4_scroll_to_detail"] = True
        clear_chart_selection("d4_top_postings")
        clear_chart_selection("d4_top_applies")
        st.session_state["d4_last_sel1"] = None
        st.session_state["d4_last_sel2"] = None
        st.rerun()
    company = st.session_state.get("d4_company")

    if company:
        st.markdown('<div id="detail-perusahaan"></div>', unsafe_allow_html=True)
        if st.session_state.pop("d4_scroll_to_detail", False):
            scroll_to_detail()
        df_c = run_query(
            f"""
            SELECT c.name, c.company_size,
                   MAX(c.description) AS description,
                   COUNT(*) AS postings,
                   ROUND(AVG(f.applies_count), 1) AS avg_applies,
                   ROUND(AVG(f.views_count), 1) AS avg_views,
                   ROUND(AVG(f.days_listed), 1) AS avg_days
            FROM fact_posting f
            JOIN dim_company c ON c.company_key = f.company_key
            {loc_joins}
            WHERE c.name = {sql_str(company)} {f_state} {f_size}
            GROUP BY c.name, c.company_size
            """
        )
        if df_c.empty:
            empty_note()
        else:
            r = df_c.iloc[0]
            info_card(
                "Perusahaan " + str(company),
                "Kode ukuran perusahaan " + fmt_id(r["company_size"])
                + " dari skala ordinal 1 sampai 7. Angka berikut mengikuti filter aktif.",
            )
            # Label keterangan perusahaan (masukan responden): isi
            # deskripsi berasal dari data warehouse, bukan karangan.
            desc = str(r["description"]).strip() if pd.notna(r["description"]) else ""
            st.markdown("**Deskripsi perusahaan**")
            if desc:
                if len(desc) > 800:
                    st.markdown(html.escape(desc[:800].rstrip()) + "…")
                    with st.expander("Baca deskripsi lengkap"):
                        st.markdown(html.escape(desc))
                else:
                    st.markdown(html.escape(desc))
            else:
                st.caption("Tidak ada deskripsi perusahaan di data.")
            kpi_grid(
                [
                    ("Lowongan", fmt_id(r["postings"])),
                    ("Rata-rata lamaran", fmt_id(r["avg_applies"], 1)),
                    ("Rata-rata dilihat", fmt_id(r["avg_views"], 1)),
                    ("Rata-rata hari tayang", fmt_id(r["avg_days"], 1)),
                ],
                cols=4,
            )
            st.subheader("Skill yang paling sering diminta perusahaan ini")
            df_sk = run_query(
                f"""
                SELECT sk.skill_name, COUNT(*) AS n
                FROM fact_posting_skill_nlp fs
                JOIN fact_posting f ON f.job_id = fs.job_id
                JOIN dim_company c ON c.company_key = f.company_key
                JOIN dim_skill_nlp sk ON sk.skill_key = fs.skill_key
                {loc_joins}
                WHERE c.name = {sql_str(company)} {f_state} {f_size}
                GROUP BY sk.skill_name
                ORDER BY n DESC
                LIMIT 5
                """
            )
            if df_sk.empty:
                empty_note()
            else:
                st.plotly_chart(
                    hbar(df_sk, "skill_name", "n", "Lowongan", height=240),
                    width="stretch", theme=None, config={"displayModeBar": False},
                )
        if st.button("Tutup detail perusahaan", key="d4_close_company"):
            st.session_state.pop("d4_company", None)
            st.session_state["d4_reset_select"] = True
            clear_chart_selection("d4_top_postings")
            clear_chart_selection("d4_top_applies")
            st.rerun()

    st.subheader("Rata-rata dilihat dan lamaran menurut ukuran perusahaan")
    size_sql = f"""
        SELECT c.company_size,
               COUNT(*) AS postings,
               ROUND(AVG(f.views_count), 1) AS avg_views,
               ROUND(AVG(f.applies_count), 1) AS avg_applies,
               COUNT(f.applies_count) AS n_applies
        FROM fact_posting f
        JOIN dim_company c ON c.company_key = f.company_key
        {loc_joins}
        WHERE c.company_size IS NOT NULL {f_state} {f_size}
        GROUP BY c.company_size
        ORDER BY c.company_size
        """
    df = run_query(size_sql)
    if df.empty:
        empty_note()
    else:
        fig = go.Figure()
        for col_name, name, color in [
            ("avg_views", "Rata-rata dilihat", ACCENT),
            ("avg_applies", "Rata-rata lamaran", CORAL),
        ]:
            fig.add_trace(
                go.Bar(
                    x=df["company_size"].map(
                        lambda value: (
                            f"Kode {int(value)} (terkecil)" if int(value) == df["company_size"].min()
                            else f"Kode {int(value)} (terbesar)" if int(value) == df["company_size"].max()
                            else f"Kode {int(value)}"
                        )
                    ),
                    y=df[col_name],
                    name=name,
                    marker_color=color,
                    text=[fmt_id(v, 1) for v in df[col_name]],
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="%{x}<br>" + name + ": %{y:.1f}<extra></extra>",
                )
            )
        fig.update_layout(
            barmode="group",
            margin=dict(l=70, r=30, t=30, b=80),
            xaxis_title="Ukuran perusahaan",
            yaxis_title="Rata-rata",
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
            height=420,
            dragmode=False,
        )
        fig.update_xaxes(automargin=True, type="category")
        fig.update_yaxes(automargin=True, tickformat=",.0f")
        st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
    st.caption(
        "Ukuran perusahaan memakai kode ordinal 1 sampai 7. "
        "Rentang jumlah karyawan tidak ditampilkan karena pemetaan kodenya "
        "belum terkonfirmasi."
    )
    if not df.empty:
        st.caption(
            "Rata-rata lamaran pada grafik ini memakai "
            f"{fmt_id(round(100.0 * df['n_applies'].sum() / df['postings'].sum(), 1) if df['postings'].sum() else 0, 1)}% "
            "lowongan pada filter aktif yang jumlah lamarannya terisi."
        )

    methodology_note([
        "Peringkat lowongan menghitung jumlah lowongan per nama perusahaan pada filter aktif. Perusahaan tanpa nama tidak masuk peringkat.",
        "Peringkat rata-rata lamaran hanya memakai lowongan dengan jumlah lamaran terisi. Tiap perusahaan harus punya minimal 5 lamaran terisi.",
        "Label agensi memakai kata Staffing, Recruit, Consulting Group, Talent, Search Firm, Job Network, Dice, dan TEKsystems pada nama perusahaan. Cara ini dapat melewatkan agensi lain.",
        "Kode ukuran perusahaan bersifat ordinal 1 sampai 7. Rentang jumlah karyawan tidak ditampilkan sampai pemetaannya terkonfirmasi.",
        "Angka 18,8% memakai seluruh lowongan sebagai penyebut. Angka 18,3% pada grafik ukuran hanya memakai lowongan yang kode ukuran perusahaannya terisi.",
        "Peringkat perusahaan dikelompokkan menurut nama yang tampil. Nama yang sama dapat berasal dari lebih dari satu baris perusahaan di data.",
        "Detail perusahaan dapat dibuka dengan mengklik batang atau memilih dari daftar perusahaan di bawah grafik.",
        "Filter State dipakai bersama di semua dashboard; tombol Atur ulang filter membersihkan semua filter.",
        "Deskripsi perusahaan di panel detail berasal dari data warehouse; bila kosong, tertulis tidak ada deskripsi di data.",
        "Istilah: state adalah negara bagian Amerika Serikat; kode ukuran perusahaan adalah urutan 1 (terkecil) sampai 7 (terbesar), dan rentang jumlah karyawan belum terkonfirmasi.",
    ])


# ---------------------------------------------------------------------------
# Dashboard 5 - Benefit
# ---------------------------------------------------------------------------

def dashboard_5():
    banner(
        "Benefit yang dicantumkan di lowongan",
        "Benefit yang dicantumkan, cara penulisannya, dan perbandingannya dengan akses pekerja NCS.",
        eyebrow="Dashboard 05 · Benefit",
    )
    sel, opts = top_filters("d5", ["work_types", "benefits"])
    f_wt = frag_in("jp.work_type", sel["work_types"], opts["work_types"])
    f_type = frag_in("b.benefit_type", sel["benefits"], opts["benefits"])
    from_part = """
        FROM fact_posting_benefit fb
        JOIN dim_benefit b ON b.benefit_key = fb.benefit_key
        JOIN fact_posting f ON f.job_id = fb.job_id
        JOIN dim_job_profile jp ON jp.job_profile_key = f.job_profile_key
    """
    where_part = f" WHERE 1 = 1 {f_wt} {f_type} "
    # Penyebut persentase: jumlah lowongan pada segmen filter Jenis
    # Pekerjaan yang sama, bukan total seluruh lowongan.
    f_wt_denom = frag_in("jp2.work_type", sel["work_types"], opts["work_types"])
    denom_sql = (
        "(SELECT COUNT(*) FROM fact_posting f2 "
        "JOIN dim_job_profile jp2 ON jp2.job_profile_key = f2.job_profile_key "
        f"WHERE 1 = 1 {f_wt_denom})"
    )

    benefit_kpi_sql = (
        "SELECT COUNT(DISTINCT fb.job_id) AS postings_with_benefit "
        + from_part
        + where_part
    )
    df = run_query(benefit_kpi_sql)
    value = df.iloc[0, 0] if not df.empty else 0
    df_total = run_query(
        "SELECT COUNT(*) AS n FROM fact_posting f "
        "JOIN dim_job_profile jp ON jp.job_profile_key = f.job_profile_key "
        f"WHERE 1 = 1 {f_wt}"
    )
    total = int(df_total.iloc[0, 0]) if not df_total.empty else 0
    pct = round(100.0 * int(value) / total, 1) if total else 0
    origin_sql = (
        """
        SELECT CASE WHEN fb.is_inferred = 1 THEN 'Tersirat'
                    ELSE 'Tertulis' END AS origin,
               COUNT(*) AS offers,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)
                   AS pct_of_offers
        """
        + from_part
        + where_part
        + """
        GROUP BY fb.is_inferred
        ORDER BY offers DESC
        """
    )
    df_origin = run_query(origin_sql)
    inferred_pct = 0.0
    if not df_origin.empty:
        inferred_rows = df_origin[df_origin["origin"] == "Tersirat"]
        if not inferred_rows.empty:
            inferred_pct = float(inferred_rows.iloc[0]["pct_of_offers"])
    benefit_label = (
        "Lowongan mencantumkan benefit terpilih"
        if len(sel["benefits"]) < len(opts["benefits"])
        else "Lowongan mencantumkan benefit"
    )
    df_benefit_summary = run_query(
        "SELECT COUNT(DISTINCT b.benefit_type) AS type_count "
        + from_part + where_part
    )
    benefit_type_count = (
        int(df_benefit_summary.iloc[0, 0]) if not df_benefit_summary.empty else 0
    )
    df_top_benefit = run_query(
        "SELECT b.benefit_type, COUNT(DISTINCT fb.job_id) AS postings "
        + from_part + where_part
        + " GROUP BY b.benefit_type ORDER BY postings DESC LIMIT 1"
    )
    top_benefit = (
        str(df_top_benefit.iloc[0, 0]) if not df_top_benefit.empty else "-"
    )
    top_benefit_postings = (
        int(df_top_benefit.iloc[0, 1]) if not df_top_benefit.empty else 0
    )
    # Bila filter menghasilkan 0 penawaran benefit, df_origin kosong dan
    # inferred_pct tetap 0,0 sehingga "Benefit tertulis" sempat tampil
    # 100,0% dari pembilang nol. Tampilkan strip, bukan persentase.
    offers_total = int(df_origin["offers"].sum()) if not df_origin.empty else 0
    written_pct = max(0.0, 100.0 - inferred_pct) if offers_total else None
    written_value = fmt_id(written_pct, 1) + "%" if written_pct is not None else "-"
    kpi_grid(
        [
            {
                "label": benefit_label,
                "value": fmt_id(value),
                "sub": fmt_id(pct, 1) + "% dari lowongan pada filter aktif",
                "highlight": True,
            },
            {
                "label": "Benefit tertulis",
                "value": written_value,
                "sub": "dari penawaran benefit pada filter aktif",
            },
            {
                "label": "Benefit teratas",
                "value": top_benefit,
                "sub": fmt_id(top_benefit_postings) + " lowongan mencantumkannya",
            },
            {
                "label": "Tipe benefit",
                "value": fmt_id(benefit_type_count),
                "sub": "tipe pada filter aktif",
            },
        ],
        cols=4,
    )
    if total > 0 and offers_total > 0:
        origin_text = (
            f"<strong>{fmt_id(inferred_pct, 1)}%</strong> penawaran benefit "
            "dikenali dari teks tanpa ditulis sebagai benefit"
            if inferred_pct >= 50
            else f"<strong>{fmt_id(100.0 - inferred_pct, 1)}%</strong> penawaran benefit "
            "ditulis jelas di lowongan"
        )
        insight_callout(
            "Temuan",
            f"<strong>{fmt_id(pct, 1)}%</strong> lowongan mencantumkan benefit. "
            f"{origin_text}.",
        )

    st.subheader("Benefit paling sering dicantumkan")
    benefit_type_sql = (
        f"""
        SELECT b.benefit_type,
               COUNT(*) AS offers,
               COUNT(DISTINCT fb.job_id) AS postings,
               ROUND(100.0 * COUNT(DISTINCT fb.job_id)
                     / {denom_sql}, 2) AS pct_of_all_postings
        """
        + from_part
        + where_part
        + """
        GROUP BY b.benefit_type
        ORDER BY postings DESC
        """
    )
    df = run_query(benefit_type_sql)
    if df.empty:
        empty_note()
    else:
        st.plotly_chart(
            hbar(df, "benefit_type", "postings", "Lowongan", height=460),
            width="stretch", theme=None, config={"displayModeBar": False},
        )

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Benefit di lowongan dan akses pekerja NCS")
        ncs_sql = (
            f"""
            SELECT b.benefit_type AS benefit_karirku,
                   COUNT(DISTINCT fb.job_id) AS postings,
                   ROUND(100.0 * COUNT(DISTINCT fb.job_id)
                         / {denom_sql}, 1)
                       AS persen_lowongan_menyebut,
                   n.civilian_access_pct AS persen_akses_pekerja_ncs
            """
            + from_part
            + """
            JOIN ext_benefit_map m ON m.internal_benefit_type = b.benefit_type
            JOIN ext_ncs n ON n.benefit = m.ncs_benefit
            """
            + where_part
            + """
            AND m.ncs_benefit <> '' AND n.civilian_access_pct IS NOT NULL
            GROUP BY b.benefit_type, n.civilian_access_pct
            ORDER BY persen_lowongan_menyebut DESC
            """
        )
        df = run_query(ncs_sql)
        if df.empty:
            empty_note()
        else:
            fig = go.Figure()
            for col_name, name, color in [
                ("persen_lowongan_menyebut", "Lowongan KarirKu", ACCENT),
                ("persen_akses_pekerja_ncs", "Akses pekerja (NCS)", AMBER),
            ]:
                fig.add_trace(
                    go.Bar(
                        x=df["benefit_karirku"],
                        y=df[col_name],
                        name=name,
                        marker_color=color,
                        text=[fmt_id(v, 1) for v in df[col_name]],
                        textposition="outside",
                        cliponaxis=False,
                        hovertemplate="%{x}<br>" + name + ": %{y:.1f}%<extra></extra>",
                    )
                )
            fig.update_layout(
                barmode="group",
                # Margin bawah dilebarkan: di layar sempit label tipe
                # benefit miring dan judul sumbu-x sempat terpotong.
                margin=dict(l=70, r=30, t=30, b=120),
                xaxis_title="Tipe benefit",
                yaxis_title="Persen (%)",
                yaxis_range=[0, 100],
                legend=dict(orientation="h", yanchor="bottom", y=1.02),
                height=400,
                dragmode=False,
            )
            fig.update_xaxes(automargin=True, type="category")
            fig.update_yaxes(automargin=True, tickformat=",.0f")
            st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})

    with col2:
        st.subheader("Benefit tertulis dan tersirat")
        if df_origin.empty:
            empty_note()
        else:
            fig = go.Figure()
            for _, row in df_origin.iterrows():
                origin = str(row["origin"])
                fig.add_trace(
                    go.Bar(
                        x=[float(row["pct_of_offers"])],
                        y=[""],
                        orientation="h",
                        name=origin,
                        marker_color=ACCENT if origin == "Tertulis" else CORAL,
                        text=[f"{origin} {fmt_id(row['pct_of_offers'], 1)}%"],
                        textposition="inside",
                        customdata=[[int(row["offers"])]],
                        hovertemplate=(
                            origin + ": %{x:.1f}%<br>Jumlah penawaran benefit: %{customdata[0]}<extra></extra>"
                        ),
                    )
                )
            fig.update_layout(
                barmode="stack",
                margin=dict(l=30, r=30, t=30, b=80),
                xaxis_title="Penawaran benefit (%)",
                xaxis_range=[0, 100],
                yaxis_title="",
                legend=dict(orientation="h", yanchor="bottom", y=1.02),
                height=400,
                dragmode=False,
            )
            fig.update_xaxes(automargin=True)
            fig.update_yaxes(automargin=True)
            st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
            st.caption(
                "Benefit tertulis dinyatakan jelas di lowongan. "
                "Benefit tersirat dikenali dari teks lowongan."
            )
    st.caption(
        "NCS mengukur akses pekerja, sedangkan data KarirKu mengukur lowongan yang "
        "mencantumkan benefit, jadi keduanya tidak setara. Hanya 3 dari 12 tipe benefit "
        "punya nilai akses pekerja sipil NCS; 401(k) dan pension plan sama-sama memakai "
        "kategori retirement 75,0%, sedangkan medical care juga 75,0%."
    )
    methodology_note([
        "Persentase benefit memakai lowongan yang mencantumkan benefit sebagai pembilang. Penyebutnya lowongan pada filter jenis pekerjaan yang sama, tanpa filter tipe benefit.",
        "Persentase tertulis dan tersirat memakai penawaran benefit sebagai penyebut. Benefit tertulis dinyatakan jelas, sedangkan benefit tersirat dikenali dari teks.",
        "NCS Maret 2024 mengukur akses pekerja. Data KarirKu mengukur lowongan yang mencantumkan benefit, jadi populasi dan metodenya berbeda.",
        "Pada ext_benefit_map, 401(k) dan Pension plan sama-sama dipetakan ke retirement (75,0%). Medical insurance dipetakan ke medical_care (75,0%), dan hanya 3 dari 12 tipe punya nilai akses pekerja sipil NCS.",
        "Filter Jenis pekerjaan dipakai bersama di semua dashboard; tombol Atur ulang filter membersihkan semua filter.",
        "Istilah: NCS adalah survei benefit pekerja dari BLS; 401(k) adalah program tabungan pensiun dari perusahaan di Amerika Serikat.",
    ])


# ---------------------------------------------------------------------------
# Beranda: executive overview
# ---------------------------------------------------------------------------

def go_to(page_name):
    """Pindah halaman melalui navigasi atas."""
    st.session_state["current_page"] = page_name
    st.rerun()


def section_head(kicker, title, deck):
    st.markdown(
        f'<div class="section-head"><div class="section-kicker">{html.escape(str(kicker))}</div>'
        f'<h2 class="section-title">{html.escape(str(title))}</h2>'
        f'<div class="section-deck">{html.escape(str(deck))}</div></div>',
        unsafe_allow_html=True,
    )


def overview_page():
    metrics = overview_metrics()
    hero_block(metrics)

    section_head(
        "Indeks dashboard",
        "Pilih dashboard",
        "Tiap dashboard punya filter sendiri. Jenis pekerjaan dan State dipakai bersama.",
    )
    index_items = [
        ("01", "Gaji", "Keterbukaan gaji dan perbandingannya dengan median pasar.", f"{fmt_id(metrics['salary_law_pct'], 1)}% dan {fmt_id(metrics['salary_no_law_pct'], 1)}% mencantumkan gaji", "Perbandingan Gaji Pasar", "#9B3B54"),
        ("02", "Skill & AI", "Skill yang diminta dan jabatan dengan keterpaparan AI tertinggi.", f"{fmt_id(metrics['skill_pct'], 1)}% terdeteksi skill-nya", "Kebutuhan Skill dan Keterpaparan AI", "#D99A4E"),
        ("03", "Rekrutmen", "Lowongan menurut minggu, state, dan jenis pekerjaan.", f"California {fmt_id(metrics['ca_postings'])} lowongan", "Pola Rekrutmen dan Keketatan Pasar", "#5B6FA6"),
        ("04", "Perusahaan", "Perusahaan dengan lowongan dan rata-rata lamaran terbanyak.", f"{metrics['top_company']} {fmt_id(metrics['top_company_postings'])} lowongan", "Daya Tarik Perusahaan", "#C58A2E"),
        ("05", "Benefit", "Benefit yang dicantumkan dan cara penulisannya.", f"{fmt_id(metrics['benefit_pct'], 1)}% mencantumkan benefit", "Benefit", "#4F7D78"),
    ]
    for number, title, desc, metric, page, color in index_items:
        with st.container(key="overview-index-row-" + number):
            row_col, button_col = st.columns([5, 1], vertical_alignment="center")
            with row_col:
                st.markdown(
                    f'<div class="index-row"><div class="index-number" style="color: {color};">{html.escape(str(number))}</div>'
                    f'<div><div class="index-title">{html.escape(str(title))}</div>'
                    f'<div class="index-desc">{html.escape(str(desc))}</div></div>'
                    f'<div class="index-metric">{html.escape(str(metric))}</div></div>',
                    unsafe_allow_html=True,
                )
            with button_col:
                if st.button("Buka dashboard", key="overview_index_" + page, use_container_width=True):
                    go_to(page)

    section_head(
        "Asal data",
        "Asal angka di dashboard ini",
        "Angka dihitung dari data lowongan dan tolok ukur eksternal.",
    )
    pipeline = [
        ("01", "Sumber", f"{fmt_id(metrics['total_postings'])} lowongan dan data tolok ukur eksternal."),
        ("02", "Pembersihan", "478 baris bermasalah dipisahkan. Duplikat dihapus dan format diseragamkan."),
        ("03", "Data warehouse", "678.452 baris dalam 11 tabel fakta dan dimensi."),
        ("04", "Dashboard", "Dashboard dengan 21 indikator."),
        ("05", "Tindak lanjut", "Temuan disusun menjadi usulan per divisi."),
    ]
    cols = st.columns(5)
    colors = ["#9B3B54", "#D99A4E", "#5B6FA6", "#C58A2E", "#4F7D78"]
    for col, (number, title, body), color in zip(cols, pipeline, colors):
        with col:
            st.markdown(
                f'<div class="pipeline-item" style="border-top-color: {color};">'
                f'<div class="pipeline-number" style="color: {color};">{html.escape(str(number))}</div>'
                f'<div class="pipeline-title">{html.escape(str(title))}</div>'
                f'<div class="pipeline-body">{html.escape(str(body))}</div></div>',
                unsafe_allow_html=True,
            )

    section_head(
        "Rekomendasi",
        "Usulan tindak lanjut per divisi",
        "Usulan berikut disusun dari temuan dashboard.",
    )
    info_grid(
        [
            (
                "Divisi Bisnis",
                f"Periksa lowongan tanpa rentang gaji di state wajib transparansi dan jabatan di bawah median OEWS. Tulis benefit utama secara jelas karena {fmt_id(metrics['benefit_inferred_pct'], 1)}% benefit masih tersirat.",
            ),
            (
                "Divisi Marketing",
                f"Fokuskan kampanye di California ({fmt_id(metrics['ca_postings'])} lowongan) dan Texas ({fmt_id(metrics['tx_postings'])} lowongan). Susun panduan karier untuk jabatan dengan keterpaparan AI tinggi. Hanya {fmt_id(metrics['aioe_mapped_pct'], 1)}% lowongan terpetakan ke AIOE.",
            ),
            (
                "Divisi Produk",
                f"{fmt_id(100.0 - metrics['skill_pct'], 1)}% lowongan tidak terdeteksi skill-nya oleh kamus kata kunci. Tambahkan kolom skill wajib pada template lowongan dan gunakan istilah dari daftar skill teratas.",
            ),
        ],
        cols=3,
    )

# ---------------------------------------------------------------------------
# Navigasi utama
# ---------------------------------------------------------------------------

PAGES = {
    "Beranda": overview_page,
    "Perbandingan Gaji Pasar": dashboard_1,
    "Kebutuhan Skill dan Keterpaparan AI": dashboard_2,
    "Pola Rekrutmen dan Keketatan Pasar": dashboard_3,
    "Daya Tarik Perusahaan": dashboard_4,
    "Benefit": dashboard_5,
}

NAV_LABELS = {
    "Beranda": "Beranda",
    "Perbandingan Gaji Pasar": "Gaji Pasar",
    "Kebutuhan Skill dan Keterpaparan AI": "Skill & AI",
    "Pola Rekrutmen dan Keketatan Pasar": "Rekrutmen",
    "Daya Tarik Perusahaan": "Perusahaan",
    "Benefit": "Benefit",
}

# Navigasi atas: wordmark + tombol halaman.
# Halaman aktif ditandai tombol putih pada masthead hitam.
current = st.session_state.get("current_page", "Beranda")
nav_cols = st.columns([1.6, 0.9, 1.05, 1.0, 1.0, 1.05, 0.85])
with nav_cols[0]:
    st.markdown(
        '<div class="topnav-logo">'
        '<svg class="brand-mark" viewBox="0 0 40 40" role="img" '
        'aria-label="Logo KarirKu">'
        '<rect width="40" height="40" rx="10" fill="#FFFCF8"/>'
        '<path d="M13 10v20" stroke="#9B3B54" stroke-width="4" '
        'stroke-linecap="round"/>'
        '<path d="M17 20 28 10" stroke="#D99A4E" stroke-width="4" '
        'stroke-linecap="round"/>'
        '<path d="M19 22l9 8" stroke="#9B3B54" stroke-width="4" '
        'stroke-linecap="round"/>'
        '</svg><span>KarirKu</span></div>',
        unsafe_allow_html=True,
    )
for col, page in zip(nav_cols[1:], PAGES.keys()):
    with col:
        if st.button(
            NAV_LABELS[page],
            key=f"nav_{page}",
            type="primary" if page == current else "secondary",
            use_container_width=True,
        ):
            go_to(page)
# Pindah halaman lewat navigasi harus kembali ke atas halaman:
# Streamlit mempertahankan posisi gulir saat rerun, jadi tanpa ini
# halaman baru bisa terbuka di tengah (judulnya tertutup nav sticky).
if st.session_state.get("_last_page") not in (None, current):
    # Konten aplikasi digulir di dalam [data-testid="stMain"], bukan
    # window, jadi window.scrollTo tidak berpengaruh; atur scrollTop
    # wadahnya langsung.
    components.html(
        "<script>var m = window.parent.document.querySelector("
        "'[data-testid=\"stMain\"]'); if (m) { m.scrollTop = 0; }</script>",
        height=0,
    )
st.session_state["_last_page"] = current
PAGES.get(current, overview_page)()
page_footer()
