import os
import io
import json
import time
import shutil
import sqlite3
import hashlib
from datetime import datetime
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from fdss_engine import (
    load_rules,
    evaluate_applicant,
    compute_dynamic_bounds,
    clean_and_profile_dataset,
    apply_tie_breaking_ranking,
)

# ==============================================================================
# KONFIGURASI HALAMAN & GAYA ANTARMUKA PROFESIONAL
# ==============================================================================
st.set_page_config(
    page_title="SPK KIP Kuliah - Universitas Lembah Dempo",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif; }

    /* Tata letak kanvas utama lebih proporsional & nyaman dibaca */
    div.block-container {
        max-width: 1280px;
        padding-top: 1.5rem !important;
        padding-bottom: 3rem !important;
    }

    /* Scrollbar tipis modern */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: rgba(148, 163, 184, 0.4); border-radius: 999px; }
    ::-webkit-scrollbar-thumb:hover { background: rgba(100, 116, 139, 0.65); }

    /* ==========================================================================
       KEYFRAMES: ANIMASI HALUS & INTERAKTIVITAS HIDUP
       ========================================================================== */
    @keyframes fadeSlideUp {
        0% { opacity: 0; transform: translateY(12px); }
        100% { opacity: 1; transform: translateY(0); }
    }
    @keyframes gradientShift {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }
    @keyframes livePulse {
        0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.75); }
        70% { transform: scale(1); box-shadow: 0 0 0 7px rgba(16, 185, 129, 0); }
        100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
    }
    @keyframes floatOrb {
        0%, 100% { transform: translate(0, 0) scale(1); opacity: 0.3; }
        50% { transform: translate(-10px, 8px) scale(1.06); opacity: 0.5; }
    }

    /* ==========================================================================
       HERO HEADER DENGAN AMBIENT GRADIENT & FLOATING ORB
       ========================================================================== */
    .hero-header {
        position: relative;
        overflow: hidden;
        background: linear-gradient(135deg, #0B192C 0%, #1E3E62 48%, #274C77 82%, #15314E 100%);
        background-size: 200% 200%;
        animation: gradientShift 15s ease infinite, fadeSlideUp 0.5s cubic-bezier(0.22, 1, 0.36, 1) both;
        padding: 1.75rem 2.15rem;
        border-radius: 20px;
        color: #FFFFFF;
        margin-bottom: 1.35rem;
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-left: 5px solid #F59E0B;
        box-shadow: 0 14px 32px rgba(11, 25, 44, 0.18);
        transition: transform 0.3s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.3s ease;
    }
    .hero-header::before {
        content: "";
        position: absolute;
        top: -60px;
        right: -40px;
        width: 240px;
        height: 240px;
        border-radius: 50%;
        background: radial-gradient(circle, rgba(245, 158, 11, 0.28) 0%, rgba(245, 158, 11, 0) 70%);
        animation: floatOrb 9s ease-in-out infinite;
        pointer-events: none;
    }
    .hero-header::after {
        content: "";
        position: absolute;
        bottom: -80px;
        right: 150px;
        width: 200px;
        height: 200px;
        border-radius: 50%;
        background: radial-gradient(circle, rgba(56, 189, 248, 0.22) 0%, rgba(56, 189, 248, 0) 70%);
        animation: floatOrb 12s ease-in-out infinite reverse;
        pointer-events: none;
    }
    .hero-header:hover {
        transform: translateY(-2px);
        box-shadow: 0 18px 40px rgba(11, 25, 44, 0.24);
    }
    .hero-header h1 {
        position: relative;
        z-index: 1;
        font-size: 1.7rem;
        font-weight: 800;
        margin: 0 0 0.3rem 0;
        color: #FFFFFF;
        letter-spacing: -0.02em;
        line-height: 1.25;
    }
    .hero-header p {
        position: relative;
        z-index: 1;
        font-size: 0.92rem;
        color: #E2E8F0;
        margin: 0;
    }

    .realtime-pill {
        position: relative;
        z-index: 1;
        display: inline-flex;
        align-items: center;
        gap: 9px;
        background: rgba(16, 185, 129, 0.16);
        backdrop-filter: blur(8px);
        border: 1px solid rgba(16, 185, 129, 0.6);
        color: #A7F3D0;
        padding: 4px 13px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        margin-bottom: 0.7rem;
        transition: background 0.25s ease, transform 0.25s ease;
    }
    .realtime-pill:hover {
        background: rgba(16, 185, 129, 0.25);
        transform: scale(1.02);
    }
    .live-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #10B981;
        display: inline-block;
        animation: livePulse 2s infinite;
    }

    /* ==========================================================================
       KPI CARDS: TINGGI SERAGAM, TACTILE SPRING HOVER & AKSEN ATAS
       ========================================================================== */
    .kpi-card {
        position: relative;
        overflow: hidden;
        background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%);
        min-height: 112px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        padding: 1.15rem 1rem;
        border-radius: 16px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
        text-align: center;
        transition: transform 0.26s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.26s ease, border-color 0.26s ease;
        animation: fadeSlideUp 0.5s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    .kpi-card::before {
        content: "";
        position: absolute;
        top: 0;
        left: 50%;
        width: 34%;
        height: 3.5px;
        transform: translateX(-50%);
        border-radius: 0 0 6px 6px;
        background: linear-gradient(90deg, #1E3E62, #38BDF8);
        transition: width 0.3s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .kpi-card.kpi-2::before { background: linear-gradient(90deg, #2563EB, #60A5FA); }
    .kpi-card.kpi-3::before { background: linear-gradient(90deg, #059669, #34D399); }
    .kpi-card.kpi-4::before { background: linear-gradient(90deg, #D97706, #FBBF24); }
    .kpi-card.kpi-1 { animation-delay: 0.04s; }
    .kpi-card.kpi-2 { animation-delay: 0.10s; }
    .kpi-card.kpi-3 { animation-delay: 0.16s; }
    .kpi-card.kpi-4 { animation-delay: 0.22s; }
    .kpi-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 14px 28px rgba(15, 23, 42, 0.09);
        border-color: rgba(37, 99, 235, 0.35);
    }
    .kpi-card:hover::before { width: 100%; }
    .kpi-card span {
        font-size: 0.74rem;
        font-weight: 700;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .kpi-card h2 {
        font-size: 1.95rem;
        font-weight: 800;
        margin: 0.25rem 0 0 0;
        color: #0F172A;
        transition: transform 0.22s ease;
    }
    .kpi-card:hover h2 { transform: scale(1.04); }

    /* ==========================================================================
       SIDEBAR RAPI, LEGA, BERKELAS & SEJAJAR PENUH
       ========================================================================== */
    section[data-testid="stSidebar"] {
        border-right: 1px solid rgba(148, 163, 184, 0.20);
    }
    section[data-testid="stSidebar"] * {
        box-sizing: border-box;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarContent"],
    section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
        overflow-x: hidden !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stMarkdownContainer"] {
        margin-top: 0 !important;
        margin-bottom: 0 !important;
        padding-bottom: 0 !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stElementContainer"],
    section[data-testid="stSidebar"] div.element-container {
        margin-top: 0 !important;
        margin-bottom: 0.55rem !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {
        gap: 0.75rem !important;
    }

    .sidebar-brand-wrap {
        width: 100%;
        display: flex;
        align-items: center;
        gap: 13px;
        padding: 0.9rem 1rem;
        margin-bottom: 0.35rem;
        border-radius: 16px;
        background: linear-gradient(135deg, rgba(11, 25, 44, 0.05), rgba(37, 99, 235, 0.06));
        border: 1px solid rgba(148, 163, 184, 0.22);
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.03);
        transition: transform 0.24s ease, box-shadow 0.24s ease, border-color 0.24s ease;
    }
    .sidebar-brand-wrap:hover {
        transform: translateY(-1px);
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.07);
        border-color: rgba(245, 158, 11, 0.45);
    }
    .sidebar-brand-icon {
        width: 44px;
        height: 44px;
        flex-shrink: 0;
        border-radius: 12px;
        background: linear-gradient(135deg, #0B192C, #1E3E62);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 21px;
        border: 2px solid #F59E0B;
        box-shadow: 0 4px 12px rgba(11, 25, 44, 0.16);
        transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .sidebar-brand-wrap:hover .sidebar-brand-icon {
        transform: rotate(-5deg) scale(1.06);
    }

    .sidebar-section-label {
        font-size: 0.71rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.09em;
        opacity: 0.65;
        padding: 4px 4px 2px 4px;
        margin: 0.5rem 0 0.25rem 0;
        line-height: 1.4;
        display: block;
    }

    .sidebar-role-card {
        width: 100%;
        padding: 0.9rem 1rem;
        margin-bottom: 0.45rem;
        border-radius: 16px;
        background: rgba(148, 163, 184, 0.06);
        border: 1px solid rgba(148, 163, 184, 0.22);
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.02);
        transition: border-color 0.22s ease, box-shadow 0.22s ease;
    }
    .sidebar-role-card:hover {
        border-color: rgba(59, 130, 246, 0.32);
        box-shadow: 0 6px 16px rgba(15, 23, 42, 0.05);
    }
    .sidebar-role-name {
        font-weight: 700;
        font-size: 0.9rem;
        margin-top: 0.45rem;
        line-height: 1.4;
    }
    .sidebar-role-hint {
        font-size: 0.77rem;
        opacity: 0.78;
        margin-top: 0.5rem;
        line-height: 1.5;
    }

    .role-badge {
        display: inline-block;
        padding: 0.26rem 0.78rem;
        border-radius: 999px;
        font-size: 0.71rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.12);
    }

    /* Pastikan seluruh pilihan radio di sidebar selebar 100%, rapi, dan lega */
    section[data-testid="stSidebar"] div[data-testid="stRadio"] {
        width: 100% !important;
        margin-top: 0.15rem !important;
        margin-bottom: 0.45rem !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] {
        width: 100% !important;
        display: flex !important;
        flex-direction: column !important;
        align-items: stretch !important;
        gap: 0.55rem !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > div {
        width: 100% !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label {
        width: 100% !important;
        max-width: 100% !important;
        box-sizing: border-box !important;
        padding: 0.65rem 0.85rem !important;
        margin: 0 !important;
        border-radius: 12px !important;
        border: 1px solid rgba(148, 163, 184, 0.24) !important;
        background: rgba(148, 163, 184, 0.05) !important;
        transition: transform 0.18s ease, background-color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
        transform: translateX(3px);
        background-color: rgba(37, 99, 235, 0.08) !important;
        border-color: rgba(37, 99, 235, 0.36) !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
        background: linear-gradient(135deg, rgba(30, 62, 98, 0.13), rgba(37, 99, 235, 0.11)) !important;
        border-color: rgba(37, 99, 235, 0.55) !important;
        box-shadow: 0 4px 12px rgba(37, 99, 235, 0.10);
        font-weight: 700;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label p {
        font-size: 0.85rem !important;
        line-height: 1.4 !important;
    }

    section[data-testid="stSidebar"] div[data-testid="stCheckbox"] {
        padding: 0.25rem 0.15rem;
        margin-top: 0.15rem !important;
        margin-bottom: 0.25rem !important;
    }

    .sidebar-engine-pill {
        width: 100%;
        padding: 0.85rem 0.95rem;
        margin-top: 0.45rem;
        border-radius: 14px;
        background: rgba(148, 163, 184, 0.06);
        border: 1px solid rgba(148, 163, 184, 0.22);
        font-size: 0.75rem;
        line-height: 1.75;
        opacity: 0.9;
    }

    /* ==========================================================================
       TOMBOL, TABS, INPUT, GRAFIK, TABEL, EXPANDER & FORM MICROINTERACTIONS
       ========================================================================== */
    div.stButton > button,
    div.stDownloadButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        border-radius: 11px !important;
        font-weight: 600 !important;
        border: 1px solid rgba(148, 163, 184, 0.34) !important;
        transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.2s ease, border-color 0.2s ease !important;
    }
    div.stButton > button:hover,
    div.stDownloadButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 16px rgba(30, 62, 98, 0.14) !important;
        border-color: #2563EB !important;
    }
    div.stButton > button:active,
    div.stDownloadButton > button:active,
    div[data-testid="stFormSubmitButton"] > button:active {
        transform: translateY(1px) scale(0.99);
    }

    div[data-baseweb="tab-list"] {
        gap: 0.35rem;
        background: rgba(148, 163, 184, 0.10);
        padding: 0.35rem;
        border-radius: 14px;
        border: 1px solid rgba(148, 163, 184, 0.20);
        margin-bottom: 0.75rem;
    }
    button[data-baseweb="tab"] {
        border-radius: 10px !important;
        padding: 0.5rem 1rem !important;
        font-weight: 600 !important;
        transition: background-color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease !important;
    }
    button[data-baseweb="tab"]:hover {
        background-color: rgba(37, 99, 235, 0.08) !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        box-shadow: 0 3px 10px rgba(15, 23, 42, 0.08) !important;
    }

    div[data-baseweb="input"] > div,
    div[data-baseweb="select"] > div {
        border-radius: 10px !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    }
    div[data-baseweb="input"] > div:focus-within,
    div[data-baseweb="select"] > div:focus-within {
        box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.14) !important;
    }

    div[data-testid="stPlotlyChart"],
    div[data-testid="stDataFrame"],
    div[data-testid="stForm"] {
        border-radius: 16px;
        border: 1px solid rgba(148, 163, 184, 0.22);
        padding: 0.75rem;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.03);
        transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.24s ease, border-color 0.24s ease;
        animation: fadeSlideUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    div[data-testid="stPlotlyChart"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 24px rgba(15, 23, 42, 0.08);
        border-color: rgba(59, 130, 246, 0.35);
    }
    div[data-testid="stForm"]:focus-within {
        border-color: rgba(37, 99, 235, 0.45);
        box-shadow: 0 8px 22px rgba(37, 99, 235, 0.08);
    }

    div[data-testid="stExpander"] {
        border-radius: 14px !important;
        border: 1px solid rgba(148, 163, 184, 0.24) !important;
        transition: box-shadow 0.22s ease, border-color 0.22s ease;
    }
    div[data-testid="stExpander"]:hover {
        box-shadow: 0 6px 16px rgba(15, 23, 42, 0.05);
        border-color: rgba(30, 62, 98, 0.30) !important;
    }

    div[data-testid="stMetric"] {
        padding: 0.85rem 1rem;
        border-radius: 14px;
        border: 1px solid rgba(148, 163, 184, 0.22);
        box-shadow: 0 3px 10px rgba(15, 23, 42, 0.03);
        transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
        animation: fadeSlideUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 18px rgba(15, 23, 42, 0.07);
        border-color: rgba(37, 99, 235, 0.28);
    }

    div[data-testid="stAlert"] {
        border-radius: 14px !important;
        animation: fadeSlideUp 0.35s ease both;
    }

    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            animation-duration: 0.01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: 0.01ms !important;
        }
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# KONFIGURASI PATH & DATABASE RELASIONAL REAL-TIME (5 TABEL + WAL MODE)
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "data_kip_persisten.db")
RULES_FILE = os.path.join(BASE_DIR, "rules_config.json")


def get_safe_backup_dir():
    """Menentukan direktori auto-backup 05_SISTEM_UPDATE_AMAN/backup_otomatis."""
    parent_update = os.path.abspath(os.path.join(BASE_DIR, "..", "05_SISTEM_UPDATE_AMAN"))
    if os.path.isdir(parent_update):
        b_dir = os.path.join(parent_update, "backup_otomatis")
    else:
        b_dir = os.path.join(BASE_DIR, "05_SISTEM_UPDATE_AMAN", "backup_otomatis")
    os.makedirs(b_dir, exist_ok=True)
    return b_dir


def hash_pwd(pwd):
    return hashlib.sha256(pwd.encode("utf-8")).hexdigest()


def mask_nik(nik):
    """Melindungi privasi NIK pada tampilan publik (hanya tampilkan awal & akhir)."""
    s = str(nik or "").strip()
    if len(s) >= 8:
        return f"{s[:6]}{'*' * (len(s) - 8)}{s[-2:]}"
    return "****" if s else "-"


def safe_index(options, value, default=0):
    try:
        return options.index(value)
    except ValueError:
        return default


def get_db_connection():
    conn = sqlite3.connect(DB_FILE, timeout=30, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def ensure_column_exists(conn, table_name, col_name, col_def):
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table_name})")
    cols = [c[1] for c in cur.fetchall()]
    if col_name not in cols:
        cur.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}")


def map_db_row_to_payload(r):
    """Memetakan baris database calon_pendaftar ke format input fdss_engine."""
    return {
        "Aktif DTSEN": r["aktif_dtsen"],
        "Desil DTSEN": r["desil_dtsen"],
        "No. KIP": r["no_kip"],
        "No. KKS": r["no_kks"],
        "Pekerjaan Ayah": r["pekerjaan_ayah"],
        "Pekerjaan Ibu": r["pekerjaan_ibu"],
        "Penghasilan Ayah": r["penghasilan_ayah"],
        "Penghasilan Ibu": r["penghasilan_ibu"],
        "Kepemilikan Rumah": r["kepemilikan_rumah"],
        "Sumber Listrik": r["sumber_listrik"],
        "Luas Tanah": r["luas_tanah"],
        "Luas Bangunan": r["luas_bangunan"],
        "Sumber Air": r["sumber_air"],
        "MCK": r["mck"],
        "Prestasi Siswa": r["prestasi_siswa"],
        "Jumlah Tanggungan": r["jumlah_tanggungan"],
        "Jarak Pusat Kota (KM)": r["jarak_pusat_kota"] if "jarak_pusat_kota" in r.keys() else 15.0,
    }


def refresh_rankings_in_db(conn):
    """Memperbarui peringkat tie-breaking pada tabel hasil_evaluasi_fdss secara atomik."""
    df_eval = pd.read_sql_query(
        "SELECT no_pendaftaran, skor_pakar, indeks_fuzzy, flag_gugur FROM hasil_evaluasi_fdss",
        conn
    )
    if df_eval.empty:
        return
    df_eval = df_eval.rename(columns={
        "flag_gugur": "Flag_Gugur",
        "indeks_fuzzy": "Indeks_Fuzzy",
        "skor_pakar": "Skor_Pakar",
    })
    df_ranked = apply_tie_breaking_ranking(df_eval)
    for _, row in df_ranked.iterrows():
        conn.execute(
            "UPDATE hasil_evaluasi_fdss SET peringkat = ? WHERE no_pendaftaran = ?",
            (int(row["Peringkat"]), row["no_pendaftaran"])
        )


def init_database():
    conn = get_db_connection()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            nama_lengkap TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin', 'operator', 'pendaftar')),
            no_pendaftaran TEXT,
            created_at TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS calon_pendaftar (
            no_pendaftaran TEXT PRIMARY KEY,
            nik TEXT,
            nama_siswa TEXT NOT NULL,
            asal_sekolah TEXT,
            prodi TEXT,
            aktif_dtsen TEXT,
            desil_dtsen TEXT,
            no_kip TEXT,
            no_kks TEXT,
            pekerjaan_ayah TEXT,
            pekerjaan_ibu TEXT,
            penghasilan_ayah TEXT,
            penghasilan_ibu TEXT,
            kepemilikan_rumah TEXT,
            sumber_listrik TEXT,
            luas_tanah TEXT,
            luas_bangunan TEXT,
            sumber_air TEXT,
            mck TEXT,
            prestasi_siswa TEXT,
            jumlah_tanggungan TEXT,
            jarak_pusat_kota REAL DEFAULT 15.0,
            status_verifikasi TEXT DEFAULT 'Menunggu Verifikasi',
            catatan_operator TEXT DEFAULT '',
            updated_at TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS hasil_evaluasi_fdss (
            eval_id INTEGER PRIMARY KEY AUTOINCREMENT,
            no_pendaftaran TEXT UNIQUE,
            skor_pakar REAL,
            indeks_fuzzy REAL,
            kategori_keputusan TEXT,
            flag_gugur INTEGER,
            peringkat INTEGER DEFAULT 0,
            keterangan TEXT,
            rincian_json TEXT,
            evaluated_at TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS calon_penerima (
            nominasi_id INTEGER PRIMARY KEY AUTOINCREMENT,
            no_pendaftaran TEXT UNIQUE,
            nama_siswa TEXT,
            prodi TEXT,
            indeks_fuzzy REAL,
            peringkat_prodi INTEGER,
            diverifikasi_oleh TEXT,
            tanggal_nominasi TEXT,
            status_rekomendasi TEXT DEFAULT 'Direkomendasikan'
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS penetapan_final (
            sk_id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomor_sk TEXT,
            no_pendaftaran TEXT UNIQUE,
            nama_siswa TEXT,
            asal_sekolah TEXT,
            prodi TEXT,
            indeks_fuzzy REAL,
            status_penetapan TEXT DEFAULT 'DITETAPKAN SEBAGAI PENERIMA KIP KULIAH',
            ditetapkan_oleh TEXT,
            tanggal_penetapan TEXT
        )
    """)

    # Migrasi aman kolom baru jika database berasal dari versi sebelumnya
    ensure_column_exists(conn, "calon_pendaftar", "jarak_pusat_kota", "REAL DEFAULT 15.0")
    ensure_column_exists(conn, "hasil_evaluasi_fdss", "peringkat", "INTEGER DEFAULT 0")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        "INSERT OR IGNORE INTO users (username, password_hash, nama_lengkap, role, no_pendaftaran, created_at) VALUES (?, ?, ?, 'admin', NULL, ?)",
        ("admin", hash_pwd("adminunived2026"), "Administrator Utama SPK Unived", now_str)
    )
    c.execute(
        "INSERT OR IGNORE INTO users (username, password_hash, nama_lengkap, role, no_pendaftaran, created_at) VALUES (?, ?, ?, 'operator', NULL, ?)",
        ("operator", hash_pwd("unived2026"), "Operator Seleksi Kemahasiswaan", now_str)
    )

    # Seed otomatis 80 data simulasi jika database masih kosong (siap deploy Streamlit Cloud)
    c.execute("SELECT COUNT(*) FROM calon_pendaftar")
    if c.fetchone()[0] == 0 and os.path.exists(RULES_FILE):
        cfg_seed = load_rules(RULES_FILE)
        rng = np.random.default_rng(42)
        n_samples = 80
        prodi_list = ["Informatika", "Sistem Informasi", "Manajemen", "Akuntansi", "Bisnis Digital"]
        pekerjaan_ayah_list = [
            "Belum / Tidak Bekerja", "Buruh Harian Lepas", "Buruh Tani / Perkebunan",
            "Mekanik", "Sopir", "Tukang Batu", "Tukang Kayu", "Pedagang",
            "Petani / Pekebun", "Guru", "Karyawan Swasta", "Karyawan Honorer", "Pensiunan"
        ]
        pekerjaan_ibu_list = [
            "Ibu Rumah Tangga", "Belum / Tidak Bekerja", "Buruh Tani / Perkebunan",
            "Pembantu Rumah Tangga", "Tukang Jahit", "Penata Rias", "Pedagang",
            "Petani / Pekebun", "Guru", "Bidan", "Karyawan Honorer"
        ]
        penghasilan_list = [
            "Tidak Berpenghasilan", "< Rp 1.000.000 / bulan",
            "Rp 1.000.000 – Rp 2.500.000 / bulan", "Rp 2.500.001 – Rp 4.000.000 / bulan",
            "> Rp 4.000.000 / bulan"
        ]
        sekolah_list = [
            "SMAN 1 Pagar Alam", "SMAN 2 Pagar Alam", "SMKN 1 Pagar Alam",
            "MAN 1 Pagar Alam", "SMAS Muhammadiyah Pagar Alam"
        ]

        rows_eval = []
        for i in range(n_samples):
            no_p = f"KIP2026-{str(i + 1).zfill(4)}"
            nik = f"167201{str(1000000000 + i)}"
            nama = f"Calon Mahasiswa {i + 1}"
            sekolah = str(rng.choice(sekolah_list))
            prodi = str(rng.choice(prodi_list))
            aktif_dtsen = str(rng.choice(["Aktif", "Tidak Aktif"], p=[0.65, 0.35]))
            desil_dtsen = str(rng.choice(["Desil 1", "Desil 2", "Desil 3", "Desil 4", "Desil 5", "Desil 7"], p=[0.25, 0.25, 0.20, 0.15, 0.10, 0.05]))
            no_kip = str(rng.choice(["KIP-771209", "KIP-882310", "-"], p=[0.35, 0.25, 0.40]))
            no_kks = str(rng.choice(["KKS-99102", "KKS-44120", "-"], p=[0.30, 0.20, 0.50]))
            pk_ayah = str(rng.choice(pekerjaan_ayah_list))
            pk_ibu = str(rng.choice(pekerjaan_ibu_list))
            ph_ayah = str(rng.choice(penghasilan_list))
            ph_ibu = str(rng.choice(penghasilan_list))
            rumah = str(rng.choice(["Bebas Sewa / Menumpang", "Kontrak / Sewa", "Milik Sendiri", "Rumah Dinas"]))
            listrik = str(rng.choice(["Tidak Ada Listrik", "Menumpang (Sambungan dari pihak lain)", "Genset / Mandiri", "PLN"]))
            tanah = str(rng.choice(["Tidak Memiliki Tanah (0 M2)", "Sangat Sempit / Padat (< 50 M2)", "Sederhana / Standar Subsidi (50-100 M2)", "Menengah Luas (101-200 M2)", "Sangat Luas (> 200 M2)"]))
            bangunan = str(rng.choice(["Sangat Sempit / Hunian Darurat (< 21 M2)", "Kecil / Standar MBR (21 - 36 M2)", "Sederhana Menengah (37-60 M2)", "Menengah Luas (61-100 M2)", "Besar (> 100 M2)"]))
            air = str(rng.choice(["Mata Air", "Sungai / Danau / Waduk", "Air Hujan", "Sumur Gali Terlindung", "Sumur Bor / Pompa Listrik", "Leding / PDAM"]))
            mck = str(rng.choice(["Berbagi Pakai", "Kepemilikan Sendiri Diluar", "Kepemilikan Sendiri Didalam"]))
            prestasi = str(rng.choice(["Tingkat Nasional", "Tingkat Provinsi", "Tingkat Kabupaten/Kota", "Tingkat Sekolah", "Tidak Ada Prestasi"], p=[0.05, 0.10, 0.15, 0.20, 0.50]))
            tanggungan = str(rng.choice([">6", "5", "4", "3", "2", "1"]))
            jarak_km = float(np.round(rng.uniform(1.0, 60.0), 1))

            payload = {
                "Aktif DTSEN": aktif_dtsen, "Desil DTSEN": desil_dtsen, "No. KIP": no_kip, "No. KKS": no_kks,
                "Pekerjaan Ayah": pk_ayah, "Pekerjaan Ibu": pk_ibu,
                "Penghasilan Ayah": ph_ayah, "Penghasilan Ibu": ph_ibu,
                "Kepemilikan Rumah": rumah, "Sumber Listrik": listrik,
                "Luas Tanah": tanah, "Luas Bangunan": bangunan,
                "Sumber Air": air, "MCK": mck,
                "Prestasi Siswa": prestasi, "Jumlah Tanggungan": tanggungan,
                "Jarak Pusat Kota (KM)": jarak_km,
            }
            res = evaluate_applicant(payload, cfg_seed)
            rows_eval.append((no_p, nama, sekolah, prodi, jarak_km, res))

            c.execute("""
                INSERT OR REPLACE INTO calon_pendaftar (
                    no_pendaftaran, nik, nama_siswa, asal_sekolah, prodi, aktif_dtsen, desil_dtsen,
                    no_kip, no_kks, pekerjaan_ayah, pekerjaan_ibu, penghasilan_ayah, penghasilan_ibu,
                    kepemilikan_rumah, sumber_listrik, luas_tanah, luas_bangunan, sumber_air, mck,
                    prestasi_siswa, jumlah_tanggungan, jarak_pusat_kota, status_verifikasi, catatan_operator, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                no_p, nik, nama, sekolah, prodi, aktif_dtsen, desil_dtsen,
                no_kip, no_kks, pk_ayah, pk_ibu, ph_ayah, ph_ibu,
                rumah, listrik, tanah, bangunan, air, mck,
                prestasi, tanggungan, jarak_km,
                "Terverifikasi" if i < 25 else "Menunggu Verifikasi",
                "Berkas lengkap & valid" if i < 25 else "",
                now_str
            ))
            c.execute("""
                INSERT OR REPLACE INTO hasil_evaluasi_fdss (
                    no_pendaftaran, skor_pakar, indeks_fuzzy, kategori_keputusan,
                    flag_gugur, keterangan, rincian_json, evaluated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                no_p, float(res["Skor_Pakar"]), float(res["Indeks_Fuzzy"]),
                res["Kategori_Keputusan"], 1 if res["Flag_Gugur"] else 0,
                res["Keterangan"], json.dumps(res["Detail_Poin"]), now_str
            ))
            c.execute("""
                INSERT OR IGNORE INTO users (username, password_hash, nama_lengkap, role, no_pendaftaran, created_at)
                VALUES (?, ?, ?, 'pendaftar', ?, ?)
            """, (no_p, hash_pwd("123456"), nama, no_p, now_str))

        conn.commit()
        refresh_rankings_in_db(conn)
        # Seed nominasi & SK awal pada 15 & 10 kandidat teratas yang valid
        df_top = pd.read_sql_query("""
            SELECT p.no_pendaftaran, p.nama_siswa, p.asal_sekolah, p.prodi, e.indeks_fuzzy, e.peringkat
            FROM calon_pendaftar p
            JOIN hasil_evaluasi_fdss e ON p.no_pendaftaran = e.no_pendaftaran
            WHERE e.flag_gugur = 0
            ORDER BY e.indeks_fuzzy DESC, e.skor_pakar DESC
        """, conn)
        for idx_t, tr in df_top.head(15).iterrows():
            c.execute("""
                INSERT OR REPLACE INTO calon_penerima (
                    no_pendaftaran, nama_siswa, prodi, indeks_fuzzy, peringkat_prodi,
                    diverifikasi_oleh, tanggal_nominasi, status_rekomendasi
                ) VALUES (?, ?, ?, ?, ?, 'operator', ?, 'Direkomendasikan')
            """, (tr["no_pendaftaran"], tr["nama_siswa"], tr["prodi"], float(tr["indeks_fuzzy"]), int(tr["peringkat"]), now_str))
            if idx_t < 10:
                c.execute("""
                    INSERT OR REPLACE INTO penetapan_final (
                        nomor_sk, no_pendaftaran, nama_siswa, asal_sekolah, prodi,
                        indeks_fuzzy, status_penetapan, ditetapkan_oleh, tanggal_penetapan
                    ) VALUES (?, ?, ?, ?, ?, ?, 'DITETAPKAN SEBAGAI PENERIMA KIP KULIAH', 'admin', ?)
                """, ("SK/042/UNIVED-KIP/2026", tr["no_pendaftaran"], tr["nama_siswa"], tr["asal_sekolah"], tr["prodi"], float(tr["indeks_fuzzy"]), now_str))

    conn.commit()
    conn.close()


init_database()
cfg = load_rules(RULES_FILE)
dyn_bounds = compute_dynamic_bounds(cfg)

# Session State Login & Real-Time Sync
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_role = "publik"
    st.session_state.username = ""
    st.session_state.nama_lengkap = "Pengunjung Publik"
    st.session_state.no_pendaftaran = None
if "last_sync" not in st.session_state:
    st.session_state.last_sync = datetime.now().strftime("%H:%M:%S")

# ==============================================================================
# BANNER UTAMA DENGAN INDIKATOR REAL-TIME
# ==============================================================================
st.markdown(f"""
<div class="hero-header">
    <div class="realtime-pill"><span class="live-dot"></span> REAL-TIME DATABASE SYNC • Terakhir Sinkron: {datetime.now().strftime('%d %b %Y %H:%M:%S')} WIB</div>
    <h1>🎓 Sistem Pendukung Keputusan Seleksi KIP Kuliah</h1>
    <p><b>Universitas Lembah Dempo</b> • <i>Fuzzy Decision Support System (FDSS 15 Kriteria + Centroid Defuzzification)</i></p>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# SIDEBAR: NAVIGASI & KONTROL REAL-TIME
# ==============================================================================
with st.sidebar:
    st.markdown("""
    <div class="sidebar-brand-wrap">
        <div class="sidebar-brand-icon">🎓</div>
        <div>
            <div style="font-weight:800;font-size:0.95rem;color:inherit;line-height:1.2;">UNIVED KIP-Kuliah</div>
            <div style="font-size:0.75rem;opacity:0.72;margin-top:2px;">Multi-Portal SPK FDSS</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if st.session_state.logged_in:
        role_color = {"admin": "#DC2626", "operator": "#2563EB", "pendaftar": "#059669"}.get(st.session_state.user_role, "#475569")
        st.markdown(f"""
        <div class="sidebar-role-card">
            <span class="role-badge" style="background:{role_color}; color:white;">AKSES: {st.session_state.user_role.upper()}</span>
            <div class="sidebar-role-name">{st.session_state.nama_lengkap}</div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("🚪 Keluar (Logout)", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.user_role = "publik"
            st.session_state.username = ""
            st.session_state.nama_lengkap = "Pengunjung Publik"
            st.session_state.no_pendaftaran = None
            st.rerun()
    else:
        st.markdown("""
        <div class="sidebar-role-card">
            <span class="role-badge" style="background:#475569; color:white;">AKSES: PUBLIKASI UMUM</span>
            <div class="sidebar-role-hint">Silakan login untuk mengakses portal Calon Pendaftar, Operator, atau Admin.</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div class='sidebar-section-label'>Navigasi Antarmuka</div>", unsafe_allow_html=True)
    nav_options = ["🌐 Publikasi Umum & Analitik Data"]
    if not st.session_state.logged_in:
        nav_options.append("🔐 Login / Registrasi Akun")
    elif st.session_state.user_role == "pendaftar":
        nav_options.append("🎓 Portal Calon Pendaftar KIP")
    elif st.session_state.user_role == "operator":
        nav_options.append("📋 Portal Operator Seleksi")
    elif st.session_state.user_role == "admin":
        nav_options.extend(["🛡️ Portal Administrator", "📋 Portal Operator Seleksi"])

    selected_portal = st.radio("Navigasi Antarmuka:", nav_options, label_visibility="collapsed")

    st.markdown("<div class='sidebar-section-label'>⚡ Kontrol Sinkronisasi Real-Time</div>", unsafe_allow_html=True)
    live_auto_refresh = st.toggle("Aktifkan Auto-Refresh (Setiap 10 Detik)", value=False)
    if st.button("🔄 Sinkronkan Data Sekarang", use_container_width=True):
        st.session_state.last_sync = datetime.now().strftime("%H:%M:%S")
        st.rerun()
    st.markdown(f"""
    <div class="sidebar-engine-pill">
        <div><b>Engine:</b> FDSS <code>v{cfg['version']}</code></div>
        <div><b>Database:</b> SQLite WAL Active</div>
        <div><b>Rentang Dinamis:</b> <code>{dyn_bounds['SKOR_MIN']:.0f}</code> – <code>{dyn_bounds['SKOR_MAX']:.0f}</code> Poin</div>
    </div>
    """, unsafe_allow_html=True)


# ==============================================================================
# PORTAL 1: PUBLIKASI UMUM & ANALITIK VISUAL MENDALAM
# ==============================================================================
if selected_portal == "🌐 Publikasi Umum & Analitik Data":
    conn = get_db_connection()
    df_pendaftar_pub = pd.read_sql_query("SELECT * FROM calon_pendaftar", conn)
    df_final_pub = pd.read_sql_query("SELECT * FROM penetapan_final ORDER BY indeks_fuzzy DESC", conn)
    conn.close()

    st.subheader("📢 Portal Informasi & Transparansi Seleksi KIP Kuliah")
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(f"<div class='kpi-card kpi-1'><span>Total Pendaftar Masuk</span><h2>{len(df_pendaftar_pub)}</h2></div>", unsafe_allow_html=True)
    with k2:
        terverif = len(df_pendaftar_pub[df_pendaftar_pub["status_verifikasi"] == "Terverifikasi"]) if not df_pendaftar_pub.empty else 0
        st.markdown(f"<div class='kpi-card kpi-2'><span>Berkas Terverifikasi</span><h2 style='color:#2563EB;'>{terverif}</h2></div>", unsafe_allow_html=True)
    with k3:
        ditetapkan = len(df_final_pub)
        st.markdown(f"<div class='kpi-card kpi-3'><span>Penerima Ditetapkan SK</span><h2 style='color:#059669;'>{ditetapkan}</h2></div>", unsafe_allow_html=True)
    with k4:
        prodi_count = df_pendaftar_pub["prodi"].dropna().nunique() if not df_pendaftar_pub.empty else 0
        st.markdown(f"<div class='kpi-card kpi-4'><span>Program Studi Terlibat</span><h2 style='color:#D97706;'>{prodi_count}</h2></div>", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    tab_sk, tab_grafik, tab_cek = st.tabs([
        "🏆 Pengumuman Hasil Penetapan Final (SK)",
        "📊 Visualisasi & Penjelasan Detail Analisis Data",
        "🔎 Cek Status Kelulusan Cepat"
    ])

    with tab_sk:
        st.markdown("#### Daftar Resmi Penerima Bantuan Pendidikan KIP Kuliah Universitas Lembah Dempo")
        st.caption("Privasi NIK dilindungi: hanya Nomor Pendaftaran, Nama, Asal Sekolah, Prodi, dan Indeks Kelayakan yang ditampilkan ke publik.")
        if df_final_pub.empty:
            st.info("Pengumuman penetapan final SK Rektor belum dipublikasikan oleh Administrator.")
        else:
            df_tampil_sk = df_final_pub[["nomor_sk", "no_pendaftaran", "nama_siswa", "asal_sekolah", "prodi", "indeks_fuzzy", "status_penetapan", "tanggal_penetapan"]].copy()
            df_tampil_sk.insert(0, "No", range(1, len(df_tampil_sk) + 1))
            st.dataframe(df_tampil_sk, use_container_width=True, hide_index=True)

    with tab_grafik:
        if not df_pendaftar_pub.empty:
            conn_viz = get_db_connection()
            df_viz_full = pd.read_sql_query("""
                SELECT p.no_pendaftaran, p.nama_siswa, p.prodi, p.desil_dtsen, p.aktif_dtsen,
                       p.pekerjaan_ayah, p.penghasilan_ayah, p.kepemilikan_rumah, p.jumlah_tanggungan,
                       p.jarak_pusat_kota, e.skor_pakar, e.indeks_fuzzy, e.kategori_keputusan,
                       e.peringkat, e.keterangan
                FROM calon_pendaftar p
                LEFT JOIN hasil_evaluasi_fdss e ON p.no_pendaftaran = e.no_pendaftaran
            """, conn_viz)
            conn_viz.close()

            # Tangani NaN secara aman per tipe kolom agar grafik Plotly tidak error
            text_cols = [
                "prodi", "desil_dtsen", "aktif_dtsen", "pekerjaan_ayah",
                "penghasilan_ayah", "kepemilikan_rumah", "jumlah_tanggungan",
                "kategori_keputusan", "keterangan"
            ]
            for tc in text_cols:
                df_viz_full[tc] = df_viz_full[tc].fillna("Tidak Diketahui")
            df_viz_full["skor_pakar"] = pd.to_numeric(df_viz_full["skor_pakar"], errors="coerce").fillna(0.0)
            df_viz_full["indeks_fuzzy"] = pd.to_numeric(df_viz_full["indeks_fuzzy"], errors="coerce").fillna(0.0)
            df_viz_full["jarak_pusat_kota"] = pd.to_numeric(df_viz_full["jarak_pusat_kota"], errors="coerce").fillna(15.0)
            df_viz_full["ukuran_titik"] = df_viz_full["skor_pakar"].clip(lower=10.0)

            st.markdown("#### 📈 Analitik Visual & Penjelasan Akademik Mendalam Metode FDSS")
            st.info("Setiap grafik dilengkapi **Interpretasi Statistik & Akademik Otomatis** yang diperbarui secara real-time mengikuti data terbaru yang masuk ke database.")

            total_n = len(df_viz_full)
            prodi_counts = df_viz_full["prodi"].value_counts()
            top_prodi = prodi_counts.index[0] if not prodi_counts.empty else "-"
            top_prodi_n = int(prodi_counts.iloc[0]) if not prodi_counts.empty else 0
            top_prodi_pct = round((top_prodi_n / total_n) * 100, 1) if total_n > 0 else 0

            desil_counts = df_viz_full["desil_dtsen"].value_counts()
            top_desil = desil_counts.index[0] if not desil_counts.empty else "-"
            top_desil_n = int(desil_counts.iloc[0]) if not desil_counts.empty else 0
            gugur_desil_n = len(df_viz_full[df_viz_full["kategori_keputusan"].isin(["GUGUR ADMINISTRATIF", "TIDAK MEMENUHI SYARAT"])])

            mean_fuzzy = round(float(df_viz_full["indeks_fuzzy"].mean()), 4)
            median_fuzzy = round(float(df_viz_full["indeks_fuzzy"].median()), 4)
            std_fuzzy = round(float(df_viz_full["indeks_fuzzy"].std()), 4) if total_n > 1 else 0.0
            layak_total = len(df_viz_full[df_viz_full["kategori_keputusan"].isin(["SANGAT LAYAK", "LAYAK"])])
            layak_pct = round((layak_total / total_n) * 100, 1) if total_n > 0 else 0.0

            c_g1, c_g2 = st.columns(2)
            with c_g1:
                fig_prodi = px.pie(
                    df_viz_full, names="prodi", hole=0.48,
                    title="1. Proporsi Pendaftar Berdasarkan Program Studi",
                    color_discrete_sequence=px.colors.qualitative.Bold
                )
                fig_prodi.update_traces(textposition="inside", textinfo="percent+label")
                st.plotly_chart(fig_prodi, use_container_width=True)
                with st.expander("📖 Penjelasan Detail Grafik 1 (Sebaran Program Studi)", expanded=True):
                    st.markdown(f"""
                    * **Temuan Utama:** Dari total **{total_n} pendaftar**, Program Studi **{top_prodi}** memiliki konsentrasi peminat tertinggi sebesar **{top_prodi_n} mahasiswa ({top_prodi_pct}%)**.
                    * **Implikasi Alokasi Kuota:** Distribusi ini menjadi dasar pertimbangan bagi Wakil Rektor Bidang Kemahasiswaan dan Admin Seleksi dalam memproporsikan kuota penetapan final agar merata di seluruh program studi Universitas Lembah Dempo.
                    """)

            with c_g2:
                df_desil_vc = df_viz_full["desil_dtsen"].value_counts().reset_index()
                df_desil_vc.columns = ["desil_dtsen", "count"]
                fig_desil = px.bar(
                    df_desil_vc,
                    x="desil_dtsen", y="count", color="desil_dtsen", text_auto=True,
                    title="2. Sebaran Pendaftar Berdasarkan Kategori Desil DTSEN",
                    labels={"desil_dtsen": "Kategori Desil", "count": "Jumlah Mahasiswa"},
                    color_discrete_sequence=px.colors.sequential.Viridis
                )
                fig_desil.update_layout(showlegend=False)
                st.plotly_chart(fig_desil, use_container_width=True)
                with st.expander("📖 Penjelasan Detail Grafik 2 (Stratifikasi Desil DTSEN)", expanded=True):
                    st.markdown(f"""
                    * **Dominasi Stratifikasi:** Kelompok terbanyak berada pada kategori **{top_desil}** ({top_desil_n} pendaftar).
                    * **Filter Ketat Sistem Pakar:** Terdeteksi sebanyak **{gugur_desil_n} pendaftar** berada pada **Desil 5–10** yang secara otomatis diberikan status *GUGUR ADMINISTRATIF* sesuai regulasi prioritas kemiskinan ekstrem/rentan miskin.
                    """)

            c_g3, c_g4 = st.columns(2)
            with c_g3:
                fig_hist = px.histogram(
                    df_viz_full, x="indeks_fuzzy", color="kategori_keputusan", nbins=20,
                    title="3. Distribusi Indeks Kelayakan Fuzzy & Ambang Keputusan",
                    labels={"indeks_fuzzy": "Indeks Kelayakan Fuzzy (0.00 - 1.00)", "count": "Frekuensi"},
                    color_discrete_sequence=px.colors.qualitative.Prism
                )
                fig_hist.add_vline(x=cfg["fuzzy_membership"]["layak_min"], line_dash="dash", line_color="#DC2626", annotation_text="Batas Layak")
                fig_hist.add_vline(x=cfg["fuzzy_membership"]["sangat_layak_min"], line_dash="dot", line_color="#059669", annotation_text="Sangat Layak")
                st.plotly_chart(fig_hist, use_container_width=True)
                with st.expander("📖 Penjelasan Detail Grafik 3 (Statistik Defuzzifikasi Centroid)", expanded=True):
                    st.markdown(f"""
                    * **Ukuran Pemusatan & Sebaran:** Nilai rata-rata (*Mean*) Indeks Kelayakan Fuzzy seluruh pendaftar adalah **{mean_fuzzy}** dengan nilai tengah (*Median*) **{median_fuzzy}** dan simpangan baku (*Std. Dev*) **{std_fuzzy}**.
                    * **Tingkat Kelayakan:** Sebanyak **{layak_total} mahasiswa ({layak_pct}%)** melampaui garis ambang batas minimal kelayakan (`μ ≥ {cfg['fuzzy_membership']['layak_min']}`), sedangkan pendaftar dengan indeks `0.00` merupakan kelompok yang tereliminasi pada tahap *crisp filtering* (Desil 5–10).
                    """)

            with c_g4:
                fig_sun = px.sunburst(
                    df_viz_full,
                    path=["prodi", "kategori_keputusan", "desil_dtsen"],
                    title="4. Hirarki Pemetaan Prodi → Keputusan FDSS → Desil DTSEN",
                    color="indeks_fuzzy",
                    color_continuous_scale="RdYlGn"
                )
                st.plotly_chart(fig_sun, use_container_width=True)
                with st.expander("📖 Penjelasan Detail Grafik 4 (Audit Multi-Level Hierarki)", expanded=True):
                    st.markdown("""
                    * **Cara Membaca Diagram Sunburst:** Lingkaran terdalam merepresentasikan **Program Studi**, cincin tengah menunjukkan **Hasil Keputusan FDSS**, dan cincin terluar memvalidasi **Komposisi Desil DTSEN**.
                    * **Transparansi Keputusan:** Warna **hijau tua** menandakan konsentrasi kandidat dengan indeks kelayakan mendekati `1.00` (Desil 1–2 dengan kepemilikan KIP/KKS aktif), memastikan tidak ada anomali kelulusan pada desil tinggi.
                    """)

            c_g5, c_g6 = st.columns(2)
            with c_g5:
                fig_box = px.box(
                    df_viz_full, x="desil_dtsen", y="skor_pakar", color="desil_dtsen", points="all",
                    title="5. Analisis Sebaran & Outlier Skor Pakar per Kelompok Desil",
                    labels={"desil_dtsen": "Kelompok Desil DTSEN", "skor_pakar": "Total Skor Pakar (Poin)"}
                )
                fig_box.update_layout(showlegend=False)
                st.plotly_chart(fig_box, use_container_width=True)
                with st.expander("📖 Penjelasan Detail Grafik 5 (Analisis Box-Plot & Variansi)", expanded=True):
                    st.markdown("""
                    * **Daya Pembeda (*Discriminatory Power*):** Diagram *Box-Plot* membuktikan adanya pemisahan klaster skor yang tegas antar-Desil berkat suntikan bobot khusus (`Desil 1 = +150`, `Desil 2 = +100`, `Desil 3 = +70`, `Desil 4 = +30`).
                    * **Peran Variabel Pendukung:** Titik-titik *outlier* atas di dalam satu kelompok Desil yang sama menunjukkan pendaftar yang memiliki akumulasi skor tinggi dari variabel sekunder (kepemilikan KIP/KKS, penghasilan orang tua nol, kondisi rumah, serta jarak wilayah pelosok).
                    """)

            with c_g6:
                fig_mf = go.Figure()
                fig_mf.add_trace(go.Scatter(x=[0, 0, 0.14, 0.40], y=[0, 1, 1, 0], mode="lines", name="Kurang Layak (trapmf)", fill="tozeroy"))
                fig_mf.add_trace(go.Scatter(x=[0.28, 0.46, 0.62], y=[0, 1, 0], mode="lines", name="Dipertimbangkan (trimf)", fill="tozeroy"))
                fig_mf.add_trace(go.Scatter(x=[0.50, 0.66, 0.82], y=[0, 1, 0], mode="lines", name="Layak (trimf)", fill="tozeroy"))
                fig_mf.add_trace(go.Scatter(x=[0.72, 0.88, 1.0, 1.0], y=[0, 1, 1, 0], mode="lines", name="Sangat Layak (trapmf)", fill="tozeroy"))
                fig_mf.update_layout(
                    title="6. Kurva Fungsi Keanggotaan Output Fuzzy & Defuzzifikasi Centroid",
                    xaxis_title="Domain Indeks Kelayakan (μ)",
                    yaxis_title="Derajat Keanggotaan [0, 1]",
                    legend=dict(orientation="h", y=-0.25)
                )
                st.plotly_chart(fig_mf, use_container_width=True)
                with st.expander("📖 Penjelasan Detail Grafik 6 (Model Matematis Fuzzy Sejati)", expanded=True):
                    st.markdown("""
                    * **Representasi Kurva Trapesium & Segitiga (`trapmf` & `trimf`):** Grafik ini memodelkan kurva himpunan fuzzy output yang digabungkan dari 81 aturan inferensi 4 dimensi (`C1`–`C4`) dan didefuzzifikasi menggunakan metode **Centroid**.
                    * **Zona Transisi (*Overlapping Region*):** Area perpotongan antar-kurva menangani ambiguitas pada batas nilai kriteria sosial ekonomi dan jarak wilayah, sehingga keputusan sistem lebih fleksibel dan adil dibandingkan sistem *cut-off* crisp konvensional.
                    """)

            c_g7, c_g8 = st.columns(2)
            with c_g7:
                df_cross = df_viz_full.groupby(["penghasilan_ayah", "kategori_keputusan"]).size().reset_index(name="jumlah")
                fig_stack = px.bar(
                    df_cross, x="penghasilan_ayah", y="jumlah", color="kategori_keputusan", barmode="stack",
                    title="7. Analisis Komposisi Tingkat Penghasilan Ayah vs Keputusan FDSS",
                    labels={"penghasilan_ayah": "Kategori Penghasilan Ayah", "jumlah": "Jumlah Pendaftar"}
                )
                st.plotly_chart(fig_stack, use_container_width=True)
                with st.expander("📖 Penjelasan Detail Grafik 7 (Validasi Sensitivitas Ekonomi)", expanded=True):
                    st.markdown("""
                    * **Korelasi Tingkat Pendapatan:** Pendaftar dengan kategori orang tua *Tidak Berpenghasilan* atau *< Rp 1.000.000/bulan* mendominasi proporsi kategori **Sangat Layak** dan **Layak**.
                    * **Konsistensi Keadilan:** Sebaliknya, kelompok dengan penghasilan di atas Rp 2.500.000/bulan cenderung tergeser ke kategori *Dipertimbangkan* atau *Kurang Layak* kecuali memiliki faktor pemberat ekstrem (Desil 1 DTSEN, tanggungan > 6 jiwa, atau wilayah pelosok > 30 km).
                    """)

            with c_g8:
                fig_scatter = px.scatter(
                    df_viz_full, x="skor_pakar", y="indeks_fuzzy", color="kategori_keputusan",
                    size="ukuran_titik", hover_data=["nama_siswa", "prodi", "desil_dtsen", "jarak_pusat_kota"],
                    title="8. Pemetaan Korelasi Skor Pakar (Crisp) vs Indeks Defuzzifikasi Centroid",
                    labels={"skor_pakar": "Total Skor Pakar (Poin)", "indeks_fuzzy": "Indeks Kelayakan Fuzzy"}
                )
                st.plotly_chart(fig_scatter, use_container_width=True)
                with st.expander("📖 Penjelasan Detail Grafik 8 (Verifikasi Non-Linearitas & Veto Rule)", expanded=True):
                    st.markdown("""
                    * **Pemetaan Multi-Dimensi:** Untuk seluruh kandidat valid (Desil 1–4), kenaikan *Skor Pakar* memetakan skor ke kurva *Indeks Fuzzy Centroid* berdasarkan keseimbangan 4 dimensi utama (`C1`–`C4`).
                    * **Deteksi Anomali Veto Rule:** Titik-titik yang berada pada sumbu dasar (`Indeks Fuzzy = 0.00`) meskipun memiliki *Skor Pakar* di atas 200 poin merupakan bukti bekerjanya **Aturan Veto Mutlak (`GUGUR ADMINISTRATIF`)** terhadap pendaftar Desil 5–10.
                    """)
        else:
            st.warning("Data pendaftar masih kosong.")

    with tab_cek:
        st.caption("Pencarian publik berdasarkan Nomor Pendaftaran. Nomor Induk Kependudukan (NIK) disamarkan otomatis demi perlindungan privasi data pribadi.")
        cari_no = st.text_input("Masukkan Nomor Pendaftaran KIP Anda:", placeholder="Contoh: KIP2026-0001")
        if st.button("🔍 Periksa Status Seleksi"):
            conn = get_db_connection()
            df_cek = pd.read_sql_query("""
                SELECT p.no_pendaftaran, p.nik, p.nama_siswa, p.prodi, p.status_verifikasi, p.jarak_pusat_kota,
                       e.skor_pakar, e.indeks_fuzzy, e.kategori_keputusan, e.flag_gugur, e.peringkat,
                       f.status_penetapan, f.nomor_sk
                FROM calon_pendaftar p
                LEFT JOIN hasil_evaluasi_fdss e ON p.no_pendaftaran = e.no_pendaftaran
                LEFT JOIN penetapan_final f ON p.no_pendaftaran = f.no_pendaftaran
                WHERE p.no_pendaftaran = ?
            """, conn, params=(cari_no.strip(),))
            conn.close()

            if df_cek.empty:
                st.error("Nomor pendaftaran tidak ditemukan dalam database.")
            else:
                r = df_cek.iloc[0]
                nik_terlindungi = mask_nik(r["nik"])
                st.success(f"Ditemukan: **{r['nama_siswa']}** (`{r['no_pendaftaran']}` • NIK: `{nik_terlindungi}`) • Program Studi: **{r['prodi']}**")
                c_s1, c_s2, c_s3, c_s4 = st.columns(4)
                c_s1.metric("Status Verifikasi Berkas", r["status_verifikasi"])
                if pd.notna(r["indeks_fuzzy"]):
                    c_s2.metric("Indeks Kelayakan FDSS", f"{r['indeks_fuzzy']} ({r['kategori_keputusan']})")
                else:
                    c_s2.metric("Indeks Kelayakan FDSS", "Belum Dievaluasi")
                peringkat_txt = "GUGUR ADMINISTRATIF" if r["flag_gugur"] == 1 else (f"Peringkat #{int(r['peringkat'])}" if pd.notna(r["peringkat"]) and int(r["peringkat"]) > 0 else "-")
                c_s3.metric("Peringkat Seleksi", peringkat_txt)
                c_s4.metric("Status Penetapan Final", r["status_penetapan"] if pd.notna(r["status_penetapan"]) else "Dalam Proses Seleksi")


# ==============================================================================
# PORTAL 2: LOGIN & REGISTRASI AKUN
# ==============================================================================
elif selected_portal == "🔐 Login / Registrasi Akun":
    col_l1, col_l2 = st.columns(2)
    with col_l1:
        st.subheader("🔑 Masuk ke Sistem")
        with st.form("form_login_sistem"):
            in_user = st.text_input("Username / Nomor Pendaftaran")
            in_pass = st.text_input("Password", type="password")
            btn_login = st.form_submit_button("Masuk Sekarang", use_container_width=True)

        if btn_login:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(
                "SELECT username, nama_lengkap, role, no_pendaftaran FROM users WHERE username = ? AND password_hash = ?",
                (in_user.strip(), hash_pwd(in_pass))
            )
            user_row = cur.fetchone()
            conn.close()

            if user_row:
                st.session_state.logged_in = True
                st.session_state.username = user_row[0]
                st.session_state.nama_lengkap = user_row[1]
                st.session_state.user_role = user_row[2]
                st.session_state.no_pendaftaran = user_row[3]
                st.rerun()
            else:
                st.error("Username atau password salah.")

    with col_l2:
        st.subheader("📝 Buat Akun Calon Pendaftar Baru")
        with st.form("form_registrasi_pendaftar"):
            reg_nama = st.text_input("Nama Lengkap Sesuai Ijazah/KTP")
            reg_nik = st.text_input("NIK (16 Digit)")
            reg_pass = st.text_input("Buat Password Akun", type="password")
            btn_reg = st.form_submit_button("Daftar & Dapatkan Nomor Pendaftaran", use_container_width=True)

        if btn_reg:
            if not reg_nama.strip() or not reg_pass.strip():
                st.error("Nama lengkap dan password wajib diisi.")
            else:
                conn = get_db_connection()
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) FROM calon_pendaftar")
                urut = cur.fetchone()[0] + 1
                no_pend_baru = f"KIP2026-{str(urut).zfill(4)}"
                while cur.execute("SELECT 1 FROM users WHERE username = ?", (no_pend_baru,)).fetchone():
                    urut += 1
                    no_pend_baru = f"KIP2026-{str(urut).zfill(4)}"
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                cur.execute("""
                    INSERT INTO users (username, password_hash, nama_lengkap, role, no_pendaftaran, created_at)
                    VALUES (?, ?, ?, 'pendaftar', ?, ?)
                """, (no_pend_baru, hash_pwd(reg_pass), reg_nama.strip(), no_pend_baru, now_str))

                cur.execute("""
                    INSERT INTO calon_pendaftar (no_pendaftaran, nik, nama_siswa, status_verifikasi, updated_at)
                    VALUES (?, ?, ?, 'Belum Melengkapi Biodata', ?)
                """, (no_pend_baru, reg_nik.strip(), reg_nama.strip(), now_str))

                conn.commit()
                conn.close()
                st.success(f"Registrasi berhasil! Nomor Pendaftaran (Username) Anda: **{no_pend_baru}**. Silakan login di panel sebelah kiri.")


# ==============================================================================
# PORTAL 3: KHUSUS CALON PENDAFTAR KIP KULIAH
# ==============================================================================
elif selected_portal == "🎓 Portal Calon Pendaftar KIP":
    no_pend = st.session_state.no_pendaftaran
    st.subheader(f"🎓 Portal Mahasiswa Calon Penerima KIP Kuliah • ID: `{no_pend}`")

    conn = get_db_connection()
    df_me = pd.read_sql_query("SELECT * FROM calon_pendaftar WHERE no_pendaftaran = ?", conn, params=(no_pend,))
    df_eval_me = pd.read_sql_query("SELECT * FROM hasil_evaluasi_fdss WHERE no_pendaftaran = ?", conn, params=(no_pend,))
    df_sk_me = pd.read_sql_query("SELECT * FROM penetapan_final WHERE no_pendaftaran = ?", conn, params=(no_pend,))
    conn.close()

    me = df_me.iloc[0] if not df_me.empty else {}

    tab_biodata, tab_hasil_saya = st.tabs(["📝 Lengkapi / Perbarui Formulir KIP Kuliah", "📊 Hasil Evaluasi FDSS & Status SK Saya"])

    with tab_biodata:
        prodi_opts = ["Informatika", "Sistem Informasi", "Manajemen", "Akuntansi", "Bisnis Digital"]
        dtsen_opts = ["Aktif", "Tidak Aktif"]
        desil_opts = ["Desil 1", "Desil 2", "Desil 3", "Desil 4", "Desil 5", "Desil 6", "Desil 7", "Desil 8", "Desil 9", "Desil 10", "Tidak Terdaftar"]
        pk_list = [
            "Belum / Tidak Bekerja", "Ibu Rumah Tangga", "Buruh Harian Lepas", "Buruh Tani / Perkebunan",
            "Buruh Nelayan / Perikanan", "Buruh Peternakan", "Pembantu Rumah Tangga",
            "Tukang Gigi", "Tabib", "Paraji", "Mekanik", "Sopir", "Tukang Listrik", "Tukang Batu",
            "Tukang Kayu", "Tukang Las / Pandai Besi", "Tukang Sol Sepatu", "Tukang Jahit",
            "Tukang Cukur", "Penata Rambut", "Penata Rias", "Penata Busana", "Seniman",
            "Ustadz / Mubaligh", "Perdagangan", "Pedagang", "Petani / Pekebun", "Peternak",
            "Nelayan / Perikanan", "Industri", "Konstruksi", "Transportasi", "Guru", "Perawat",
            "Bidan", "Karyawan Swasta", "Karyawan Honorer", "Tenaga Tata Usaha", "Operator",
            "Wartawan", "Pensiunan"
        ]
        pk_ayah_opts = [p for p in pk_list if p != "Ibu Rumah Tangga"]
        ph_opts = [
            "Tidak Berpenghasilan", "< Rp 1.000.000 / bulan",
            "Rp 1.000.000 – Rp 2.500.000 / bulan", "Rp 2.500.001 – Rp 4.000.000 / bulan",
            "> Rp 4.000.000 / bulan"
        ]
        tanggungan_opts = [">6", "5", "4", "3", "2", "1"]
        prestasi_opts = ["Tingkat Nasional", "Tingkat Provinsi", "Tingkat Kabupaten/Kota", "Tingkat Sekolah", "Tidak Ada Prestasi"]
        rumah_opts = ["Bebas Sewa / Menumpang", "Kontrak / Sewa", "Milik Sendiri", "Rumah Dinas"]
        listrik_opts = ["Tidak Ada Listrik", "Menumpang (Sambungan dari pihak lain)", "Genset / Mandiri", "PLN"]
        tanah_opts = ["Tidak Memiliki Tanah (0 M2)", "Sangat Sempit / Padat (< 50 M2)", "Sederhana / Standar Subsidi (50-100 M2)", "Menengah Luas (101-200 M2)", "Sangat Luas (> 200 M2)"]
        bangunan_opts = ["Sangat Sempit / Hunian Darurat (< 21 M2)", "Kecil / Standar MBR (21 - 36 M2)", "Sederhana Menengah (37-60 M2)", "Menengah Luas (61-100 M2)", "Besar (> 100 M2)"]
        air_opts = ["Mata Air", "Sungai / Danau / Waduk", "Air Hujan", "Sumur Gali Terlindung", "Sumur Gali Tidak Terlindung", "Sumur Bor / Pompa Listrik", "Air Isi Ulang (Depot)", "Air Kemasan Bermerek", "Leding / PDAM"]
        mck_opts = ["Berbagi Pakai", "Kepemilikan Sendiri Diluar", "Kepemilikan Sendiri Didalam"]

        with st.form("form_lengkapi_kip"):
            c1, c2, c3 = st.columns(3)
            with c1:
                nama_s = st.text_input("Nama Lengkap", value=str(me.get("nama_siswa") or st.session_state.nama_lengkap))
                nik_s = st.text_input("NIK", value=str(me.get("nik") or ""))
                sekolah_s = st.text_input("Asal Sekolah", value=str(me.get("asal_sekolah") or ""))
                prodi_s = st.selectbox("Pilihan Program Studi", prodi_opts, index=safe_index(prodi_opts, me.get("prodi")))
                dtsen_s = st.selectbox("Status Aktif DTSEN", dtsen_opts, index=safe_index(dtsen_opts, me.get("aktif_dtsen")))
                desil_s = st.selectbox("Desil DTSEN", desil_opts, index=safe_index(desil_opts, me.get("desil_dtsen")))
                kip_s = st.text_input("No. KIP (Isi '-' jika tidak ada)", value=str(me.get("no_kip") or "-"))
                kks_s = st.text_input("No. KKS (Isi '-' jika tidak ada)", value=str(me.get("no_kks") or "-"))

            with c2:
                pk_ayah = st.selectbox("Pekerjaan Ayah", pk_ayah_opts, index=safe_index(pk_ayah_opts, me.get("pekerjaan_ayah")))
                pk_ibu = st.selectbox("Pekerjaan Ibu", pk_list, index=safe_index(pk_list, me.get("pekerjaan_ibu")))
                ph_ayah = st.selectbox("Tingkat Penghasilan Ayah", ph_opts, index=safe_index(ph_opts, me.get("penghasilan_ayah")))
                ph_ibu = st.selectbox("Tingkat Penghasilan Ibu", ph_opts, index=safe_index(ph_opts, me.get("penghasilan_ibu")))
                tanggungan_s = st.selectbox("Jumlah Tanggungan", tanggungan_opts, index=safe_index(tanggungan_opts, me.get("jumlah_tanggungan")))
                prestasi_s = st.selectbox("Prestasi Siswa", prestasi_opts, index=safe_index(prestasi_opts, me.get("prestasi_siswa")))
                default_jarak = float(me.get("jarak_pusat_kota")) if pd.notna(me.get("jarak_pusat_kota")) else 15.0
                jarak_s = st.number_input("Jarak Rumah ke Pusat Kota Pagar Alam (KM)", min_value=1.0, max_value=60.0, value=float(np.clip(default_jarak, 1.0, 60.0)), step=0.5)

            with c3:
                rumah_s = st.selectbox("Kepemilikan Rumah", rumah_opts, index=safe_index(rumah_opts, me.get("kepemilikan_rumah")))
                listrik_s = st.selectbox("Sumber Listrik", listrik_opts, index=safe_index(listrik_opts, me.get("sumber_listrik")))
                tanah_s = st.selectbox("Luas Tanah", tanah_opts, index=safe_index(tanah_opts, me.get("luas_tanah")))
                bangunan_s = st.selectbox("Sumber / Luas Bangunan", bangunan_opts, index=safe_index(bangunan_opts, me.get("luas_bangunan")))
                air_s = st.selectbox("Sumber Air", air_opts, index=safe_index(air_opts, me.get("sumber_air")))
                mck_s = st.selectbox("MCK", mck_opts, index=safe_index(mck_opts, me.get("mck")))

            btn_simpan_mhs = st.form_submit_button("💾 Simpan Data & Hitung Kelayakan FDSS Secara Real-Time", use_container_width=True)

        if btn_simpan_mhs:
            payload = {
                "Aktif DTSEN": dtsen_s, "Desil DTSEN": desil_s, "No. KIP": kip_s, "No. KKS": kks_s,
                "Pekerjaan Ayah": pk_ayah, "Pekerjaan Ibu": pk_ibu,
                "Penghasilan Ayah": ph_ayah, "Penghasilan Ibu": ph_ibu,
                "Kepemilikan Rumah": rumah_s, "Sumber Listrik": listrik_s,
                "Luas Tanah": tanah_s, "Luas Bangunan": bangunan_s,
                "Sumber Air": air_s, "MCK": mck_s,
                "Prestasi Siswa": prestasi_s, "Jumlah Tanggungan": tanggungan_s,
                "Jarak Pusat Kota (KM)": jarak_s,
            }
            res = evaluate_applicant(payload, cfg)
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            conn = get_db_connection()
            conn.execute("""
                INSERT OR REPLACE INTO calon_pendaftar (
                    no_pendaftaran, nik, nama_siswa, asal_sekolah, prodi, aktif_dtsen, desil_dtsen,
                    no_kip, no_kks, pekerjaan_ayah, pekerjaan_ibu, penghasilan_ayah, penghasilan_ibu,
                    kepemilikan_rumah, sumber_listrik, luas_tanah, luas_bangunan, sumber_air, mck,
                    prestasi_siswa, jumlah_tanggungan, jarak_pusat_kota, status_verifikasi, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Menunggu Verifikasi', ?)
            """, (
                no_pend, nik_s, nama_s, sekolah_s, prodi_s, dtsen_s, desil_s, kip_s, kks_s,
                pk_ayah, pk_ibu, ph_ayah, ph_ibu, rumah_s, listrik_s, tanah_s, bangunan_s,
                air_s, mck_s, prestasi_s, tanggungan_s, float(jarak_s), now_str
            ))
            conn.execute("""
                INSERT OR REPLACE INTO hasil_evaluasi_fdss (
                    no_pendaftaran, skor_pakar, indeks_fuzzy, kategori_keputusan,
                    flag_gugur, keterangan, rincian_json, evaluated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                no_pend, res["Skor_Pakar"], res["Indeks_Fuzzy"], res["Kategori_Keputusan"],
                1 if res["Flag_Gugur"] else 0, res["Keterangan"], json.dumps(res["Detail_Poin"]), now_str
            ))
            conn.commit()
            refresh_rankings_in_db(conn)
            conn.commit()
            conn.close()
            st.success("Data pendaftaran Anda telah tersimpan secara real-time di database dan dievaluasi oleh mesin FDSS!")
            st.rerun()

    with tab_hasil_saya:
        if df_eval_me.empty:
            st.info("Anda belum melengkapi biodata pengajuan KIP Kuliah.")
        else:
            ev = df_eval_me.iloc[0]
            col_m1, col_m2 = st.columns([1, 1.3])
            with col_m1:
                fig_gauge = go.Figure(go.Indicator(
                    mode="gauge+number",
                    value=float(ev["indeks_fuzzy"]),
                    domain={"x": [0, 1], "y": [0, 1]},
                    title={"text": f"Indeks Fuzzy ({ev['kategori_keputusan']})"},
                    gauge={
                        "axis": {"range": [0, 1]},
                        "bar": {"color": "#1E3E62"},
                        "steps": [
                            {"range": [0, cfg["fuzzy_membership"]["dipertimbangkan_min"]], "color": "#FEE2E2"},
                            {"range": [cfg["fuzzy_membership"]["dipertimbangkan_min"], cfg["fuzzy_membership"]["layak_min"]], "color": "#FEF3C7"},
                            {"range": [cfg["fuzzy_membership"]["layak_min"], cfg["fuzzy_membership"]["sangat_layak_min"]], "color": "#DBEAFE"},
                            {"range": [cfg["fuzzy_membership"]["sangat_layak_min"], 1.0], "color": "#D1FAE5"}
                        ]
                    }
                ))
                fig_gauge.update_layout(height=300, margin=dict(t=40, b=10))
                st.plotly_chart(fig_gauge, use_container_width=True)
                st.metric("Skor Pakar Total", f"{ev['skor_pakar']} Poin")
                rank_info = "GUGUR ADMINISTRATIF" if ev["flag_gugur"] == 1 else f"#{int(ev['peringkat'])}" if pd.notna(ev.get("peringkat")) and int(ev["peringkat"]) > 0 else "-"
                st.info(f"**Status Verifikasi Operator:** {me.get('status_verifikasi', '-')} | **Peringkat Sementara:** {rank_info}")

            with col_m2:
                rincian = json.loads(ev["rincian_json"])
                df_rad = pd.DataFrame({"Kriteria": list(rincian.keys()), "Poin": list(rincian.values())})
                fig_rad = px.line_polar(df_rad, r="Poin", theta="Kriteria", line_close=True, title="Profil Kontribusi 15 Kriteria Anda")
                fig_rad.update_traces(fill="toself", line_color="#059669")
                fig_rad.update_layout(height=320)
                st.plotly_chart(fig_rad, use_container_width=True)

                dim_tertinggi = max(rincian, key=rincian.get) if rincian else "-"
                st.info(f"💡 **Diagnosis Otomatis Profil Anda:** Kontribusi bobot terbesar berasal dari **{dim_tertinggi}** ({rincian.get(dim_tertinggi, 0)} poin). Status validasi akhir: *{ev['keterangan']}*.")

            if not df_sk_me.empty:
                st.success(f"🎉 SELAMAT! Anda telah ditetapkan dalam SK Final Nomor **{df_sk_me.iloc[0]['nomor_sk']}** sebagai Penerima KIP Kuliah Universitas Lembah Dempo.")


# ==============================================================================
# PORTAL 4: KHUSUS OPERATOR SELEKSI
# ==============================================================================
elif selected_portal == "📋 Portal Operator Seleksi":
    st.subheader("📋 Portal Operator Verifikasi, Simulasi What-If & Seleksi KIP Kuliah")
    tab_op1, tab_op2, tab_op3, tab_op4 = st.tabs([
        "✅ Verifikasi Berkas & Nominasi Calon Penerima",
        "📂 Import Massal Data Pendaftar (Excel)",
        "🏅 Daftar Calon Penerima Terverifikasi",
        "🎛️ Simulasi What-If Analysis"
    ])

    with tab_op1:
        conn = get_db_connection()
        df_all_op = pd.read_sql_query("""
            SELECT e.peringkat, p.no_pendaftaran, p.nama_siswa, p.asal_sekolah, p.prodi, p.desil_dtsen,
                   p.jarak_pusat_kota, p.status_verifikasi, e.skor_pakar, e.indeks_fuzzy, e.kategori_keputusan, e.flag_gugur
            FROM calon_pendaftar p
            LEFT JOIN hasil_evaluasi_fdss e ON p.no_pendaftaran = e.no_pendaftaran
            ORDER BY e.flag_gugur ASC, e.indeks_fuzzy DESC, e.skor_pakar DESC
        """, conn)
        conn.close()

        st.dataframe(df_all_op, use_container_width=True, hide_index=True)

        if not df_all_op.empty:
            st.markdown("#### Form Verifikasi & Nominasi Kandidat")
            c_op1, c_op2, c_op3 = st.columns([1.2, 1, 1.5])
            with c_op1:
                pilih_id = st.selectbox("Pilih Nomor Pendaftaran:", df_all_op["no_pendaftaran"].tolist())
            with c_op2:
                status_v = st.selectbox("Keputusan Verifikasi:", ["Terverifikasi", "Berkas Tidak Valid", "Menunggu Verifikasi"])
            with c_op3:
                catatan_v = st.text_input("Catatan Verifikasi Lapangan/Berkas:", value="Dokumen fisik & DTSEN sesuai")

            if st.button("💾 Simpan Verifikasi & Masukkan ke Calon Penerima", use_container_width=True):
                row_sel = df_all_op[df_all_op["no_pendaftaran"] == pilih_id].iloc[0]
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                conn = get_db_connection()
                conn.execute(
                    "UPDATE calon_pendaftar SET status_verifikasi = ?, catatan_operator = ?, updated_at = ? WHERE no_pendaftaran = ?",
                    (status_v, catatan_v, now_str, pilih_id)
                )

                if status_v == "Terverifikasi" and row_sel["flag_gugur"] == 0:
                    rank_val = int(row_sel["peringkat"]) if pd.notna(row_sel["peringkat"]) and int(row_sel["peringkat"]) > 0 else 1
                    conn.execute("""
                        INSERT OR REPLACE INTO calon_penerima (
                            no_pendaftaran, nama_siswa, prodi, indeks_fuzzy, peringkat_prodi,
                            diverifikasi_oleh, tanggal_nominasi, status_rekomendasi
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Direkomendasikan')
                    """, (pilih_id, row_sel["nama_siswa"], row_sel["prodi"], float(row_sel["indeks_fuzzy"]), rank_val, st.session_state.username, now_str))
                else:
                    if status_v == "Terverifikasi" and row_sel["flag_gugur"] == 1:
                        st.warning("Kandidat berstatus GUGUR ADMINISTRATIF (Desil 5–10) sehingga tidak dapat dinominasikan ke calon_penerima.")
                    conn.execute("DELETE FROM calon_penerima WHERE no_pendaftaran = ?", (pilih_id,))

                conn.commit()
                conn.close()
                st.success(f"Status verifikasi untuk {pilih_id} berhasil diperbarui secara real-time!")
                st.rerun()

    with tab_op2:
        st.caption("Modul Data Profiling & Data Cleaning otomatis dijalankan sebelum evaluasi FDSS (menangani NaN, spasi berlebih, dan variasi ejaan tanpa menghapus baris pendaftar).")
        up_file = st.file_uploader("Unggah File Excel Pendaftar (.xlsx)", type=["xlsx"])
        if up_file and st.button("🚀 Bersihkan, Evaluasi & Simpan Massal ke Database"):
            df_u_raw = pd.read_excel(up_file)
            df_u, prof = clean_and_profile_dataset(df_u_raw)

            c_p1, c_p2, c_p3 = st.columns(3)
            c_p1.metric("Total Baris Diproses", prof["total_baris_akhir"])
            c_p2.metric("Sel Kosong (NaN) Dibersihkan", prof["total_sel_kosong_nan"])
            c_p3.metric("Anomali Spasi/Typo Diperbaiki", prof["total_anomali_spasi_typo"])

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM calon_pendaftar")
            base_idx = cur.fetchone()[0]

            for i, r in df_u.iterrows():
                raw_no = str(r.get("No_Pendaftaran", "")).strip()
                no_p = raw_no if raw_no and raw_no != "Tidak Diketahui" else f"KIP2026-{str(base_idx + i + 1).zfill(4)}"
                res = evaluate_applicant(r, cfg)
                col_b = "Luas Bangunan" if "Luas Bangunan" in r else "Sumber Bangunan"
                jarak_val = float(r.get("Jarak Pusat Kota (KM)", 15.0))
                cur.execute("""
                    INSERT OR REPLACE INTO calon_pendaftar (
                        no_pendaftaran, nik, nama_siswa, asal_sekolah, prodi, aktif_dtsen, desil_dtsen,
                        no_kip, no_kks, pekerjaan_ayah, pekerjaan_ibu, penghasilan_ayah, penghasilan_ibu,
                        kepemilikan_rumah, sumber_listrik, luas_tanah, luas_bangunan, sumber_air, mck,
                        prestasi_siswa, jumlah_tanggungan, jarak_pusat_kota, status_verifikasi, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Menunggu Verifikasi', ?)
                """, (
                    no_p, str(r.get("NIK", "-")), str(r.get("Nama Siswa", "-")), str(r.get("Asal Sekolah", "-")),
                    str(r.get("Pilihan Prodi 1", "-")), str(r.get("Aktif DTSEN", "-")), str(r.get("Desil DTSEN", "-")),
                    str(r.get("No. KIP", "-")), str(r.get("No. KKS", "-")), str(r.get("Pekerjaan Ayah", "-")),
                    str(r.get("Pekerjaan Ibu", "-")), str(r.get("Penghasilan Ayah", "-")), str(r.get("Penghasilan Ibu", "-")),
                    str(r.get("Kepemilikan Rumah", "-")), str(r.get("Sumber Listrik", "-")), str(r.get("Luas Tanah", "-")),
                    str(r.get(col_b, "-")), str(r.get("Sumber Air", "-")), str(r.get("MCK", "-")),
                    str(r.get("Prestasi Siswa", "-")), str(r.get("Jumlah Tanggungan", "-")), jarak_val, now_str
                ))
                cur.execute("""
                    INSERT OR REPLACE INTO hasil_evaluasi_fdss (
                        no_pendaftaran, skor_pakar, indeks_fuzzy, kategori_keputusan,
                        flag_gugur, keterangan, rincian_json, evaluated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    no_p, res["Skor_Pakar"], res["Indeks_Fuzzy"], res["Kategori_Keputusan"],
                    1 if res["Flag_Gugur"] else 0, res["Keterangan"], json.dumps(res["Detail_Poin"]), now_str
                ))
            conn.commit()
            refresh_rankings_in_db(conn)
            conn.commit()
            conn.close()
            st.success(f"Berhasil membersihkan & memproses {len(df_u)} pendaftar secara real-time!")
            st.rerun()

    with tab_op3:
        conn = get_db_connection()
        df_nom = pd.read_sql_query("SELECT * FROM calon_penerima ORDER BY indeks_fuzzy DESC, peringkat_prodi ASC", conn)
        conn.close()
        st.dataframe(df_nom, use_container_width=True, hide_index=True)

        if not df_nom.empty:
            fig_rank = px.bar(
                df_nom.head(20), x="indeks_fuzzy", y="nama_siswa", color="prodi", orientation="h",
                title="Top 20 Peringkat Kandidat Terverifikasi Berdasarkan Indeks Fuzzy",
                labels={"indeks_fuzzy": "Indeks Kelayakan Fuzzy", "nama_siswa": "Nama Kandidat"}
            )
            fig_rank.update_layout(yaxis=dict(autorange="reversed"), height=480)
            st.plotly_chart(fig_rank, use_container_width=True)

    with tab_op4:
        st.markdown("#### 🎛️ Simulasi Interaktif *What-If Analysis* (Tanpa Mengubah Database)")
        st.info("Geser ambang batas `fuzzy_membership` secara real-time untuk mengamati perubahan jumlah mahasiswa yang lolos kuota dan pergeseran kategori kelayakan.")

        conn = get_db_connection()
        df_wif = pd.read_sql_query("""
            SELECT e.peringkat, p.no_pendaftaran, p.nama_siswa, p.prodi, p.desil_dtsen,
                   p.jarak_pusat_kota, e.skor_pakar, e.indeks_fuzzy,
                   e.kategori_keputusan AS kategori_aktual, e.flag_gugur
            FROM calon_pendaftar p
            JOIN hasil_evaluasi_fdss e ON p.no_pendaftaran = e.no_pendaftaran
            ORDER BY e.flag_gugur ASC, e.indeks_fuzzy DESC, e.skor_pakar DESC
        """, conn)
        conn.close()

        if df_wif.empty:
            st.warning("Belum ada data evaluasi untuk disimulasikan.")
        else:
            fm_base = cfg["fuzzy_membership"]
            cw1, cw2, cw3, cw4 = st.columns(4)
            with cw1:
                sim_d = st.slider("Simulasi Min. Dipertimbangkan", 0.15, 0.55, float(fm_base["dipertimbangkan_min"]), 0.01)
            with cw2:
                sim_l = st.slider("Simulasi Min. Layak", max(sim_d + 0.05, 0.35), 0.78, max(float(fm_base["layak_min"]), sim_d + 0.05), 0.01)
            with cw3:
                sim_sl = st.slider("Simulasi Min. Sangat Layak", max(sim_l + 0.05, 0.55), 0.95, max(float(fm_base["sangat_layak_min"]), sim_l + 0.05), 0.01)
            with cw4:
                sim_kuota = st.number_input("Target Kuota Beasiswa", min_value=5, max_value=max(10, len(df_wif)), value=min(25, len(df_wif)))

            def classify_sim(row):
                if row["flag_gugur"] == 1:
                    return "GUGUR ADMINISTRATIF"
                idx_f = float(row["indeks_fuzzy"])
                if idx_f >= sim_sl:
                    return "SANGAT LAYAK"
                elif idx_f >= sim_l:
                    return "LAYAK"
                elif idx_f >= sim_d:
                    return "DIPERTIMBANGKAN"
                return "KURANG LAYAK"

            df_wif["kategori_simulasi"] = df_wif.apply(classify_sim, axis=1)
            lolos_aktual = int(df_wif["kategori_aktual"].isin(["SANGAT LAYAK", "LAYAK"]).sum())
            lolos_sim = int(df_wif["kategori_simulasi"].isin(["SANGAT LAYAK", "LAYAK"]).sum())
            sl_aktual = int((df_wif["kategori_aktual"] == "SANGAT LAYAK").sum())
            sl_sim = int((df_wif["kategori_simulasi"] == "SANGAT LAYAK").sum())
            kuota_terisi = min(int(sim_kuota), lolos_sim)
            zona_abu_sim = int((df_wif["kategori_simulasi"] == "DIPERTIMBANGKAN").sum())

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Sangat Layak (Simulasi)", sl_sim, delta=sl_sim - sl_aktual)
            m2.metric("Total Layak + Sangat Layak", lolos_sim, delta=lolos_sim - lolos_aktual)
            m3.metric("Keterisian Kuota Target", f"{kuota_terisi} / {int(sim_kuota)}", delta=f"{lolos_sim - int(sim_kuota)} cadangan")
            m4.metric("Zona Abu-Abu (Visitasi Rumah)", zona_abu_sim)

            cats_order = ["SANGAT LAYAK", "LAYAK", "DIPERTIMBANGKAN", "KURANG LAYAK", "GUGUR ADMINISTRATIF"]
            df_cmp = pd.DataFrame({
                "Kategori": cats_order * 2,
                "Skenario": ["Aktual (rules_config.json)"] * len(cats_order) + ["Simulasi What-If"] * len(cats_order),
                "Jumlah": (
                    [int((df_wif["kategori_aktual"] == k).sum()) for k in cats_order]
                    + [int((df_wif["kategori_simulasi"] == k).sum()) for k in cats_order]
                )
            })
            fig_wif = px.bar(
                df_cmp, x="Kategori", y="Jumlah", color="Skenario", barmode="group", text_auto=True,
                title="Perbandingan Distribusi Keputusan: Aktual vs Simulasi What-If"
            )
            st.plotly_chart(fig_wif, use_container_width=True)

            df_berubah = df_wif[df_wif["kategori_aktual"] != df_wif["kategori_simulasi"]]
            st.markdown(f"**Kandidat yang Mengalami Perubahan Status pada Simulasi ({len(df_berubah)} orang):**")
            if df_berubah.empty:
                st.info("Tidak ada kandidat yang berpindah kategori pada kombinasi ambang batas saat ini.")
            else:
                st.dataframe(df_berubah[["peringkat", "no_pendaftaran", "nama_siswa", "prodi", "indeks_fuzzy", "kategori_aktual", "kategori_simulasi"]], use_container_width=True, hide_index=True)


# ==============================================================================
# PORTAL 5: KHUSUS ADMINISTRATOR SISTEM
# ==============================================================================
elif selected_portal == "🛡️ Portal Administrator":
    st.subheader("🛡️ Portal Administrator Utama & Penetapan Final SK")
    tab_adm1, tab_adm2, tab_adm3, tab_adm4 = st.tabs([
        "📜 Penetapan Final Seleksi (SK Penerima)",
        "👥 Manajemen Akun (Admin/Operator/Mahasiswa)",
        "⚙️ Kalibrasi Bobot Pakar & Fuzzy",
        "🛡️ Safe-Update & Backup Database"
    ])

    with tab_adm1:
        st.markdown("#### Penetapan Resmi Penerima KIP Kuliah Berdasarkan Kuota")
        conn = get_db_connection()
        df_kandidat_siap = pd.read_sql_query("""
            SELECT c.peringkat_prodi AS peringkat, c.no_pendaftaran, c.nama_siswa, p.asal_sekolah, c.prodi, c.indeks_fuzzy, e.skor_pakar
            FROM calon_penerima c
            JOIN calon_pendaftar p ON c.no_pendaftaran = p.no_pendaftaran
            LEFT JOIN hasil_evaluasi_fdss e ON c.no_pendaftaran = e.no_pendaftaran
            ORDER BY c.indeks_fuzzy DESC, e.skor_pakar DESC
        """, conn)
        conn.close()

        c_sk1, c_sk2 = st.columns(2)
        with c_sk1:
            nomor_sk_input = st.text_input("Nomor Surat Keputusan (SK) Rektor:", value="SK/042/UNIVED-KIP/2026")
        with c_sk2:
            kuota_input = st.number_input("Jumlah Kuota Penerima Ditetapkan:", min_value=1, max_value=500, value=min(10, max(1, len(df_kandidat_siap))))

        if not df_kandidat_siap.empty:
            st.dataframe(df_kandidat_siap.head(int(kuota_input)), use_container_width=True, hide_index=True)

        if st.button("🏅 Tetapkan & Publikasikan Hasil Final ke Portal Umum", use_container_width=True):
            if df_kandidat_siap.empty:
                st.warning("Belum ada calon penerima yang diverifikasi oleh Operator.")
            else:
                terpilih = df_kandidat_siap.head(int(kuota_input))
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                conn = get_db_connection()
                conn.execute("DELETE FROM penetapan_final")
                for _, r in terpilih.iterrows():
                    conn.execute("""
                        INSERT INTO penetapan_final (
                            nomor_sk, no_pendaftaran, nama_siswa, asal_sekolah, prodi,
                            indeks_fuzzy, status_penetapan, ditetapkan_oleh, tanggal_penetapan
                        ) VALUES (?, ?, ?, ?, ?, ?, 'DITETAPKAN SEBAGAI PENERIMA KIP KULIAH', ?, ?)
                    """, (nomor_sk_input, r["no_pendaftaran"], r["nama_siswa"], r["asal_sekolah"], r["prodi"], float(r["indeks_fuzzy"]), st.session_state.username, now_str))
                conn.commit()
                conn.close()
                st.success(f"Sebanyak {len(terpilih)} mahasiswa resmi ditetapkan dalam {nomor_sk_input} secara real-time!")
                st.rerun()

    with tab_adm2:
        conn = get_db_connection()
        df_users = pd.read_sql_query("SELECT user_id, username, nama_lengkap, role, no_pendaftaran, created_at FROM users", conn)
        conn.close()
        st.dataframe(df_users, use_container_width=True, hide_index=True)

        with st.form("tambah_staf_form"):
            st.markdown("**Tambah Akun Operator / Admin Baru**")
            u_new = st.text_input("Username Baru")
            n_new = st.text_input("Nama Lengkap")
            r_new = st.selectbox("Peran (Role)", ["operator", "admin"])
            p_new = st.text_input("Password", type="password")
            if st.form_submit_button("Tambah Pengguna"):
                if u_new and p_new:
                    conn = get_db_connection()
                    conn.execute(
                        "INSERT OR IGNORE INTO users (username, password_hash, nama_lengkap, role, created_at) VALUES (?, ?, ?, ?, ?)",
                        (u_new.strip(), hash_pwd(p_new), n_new.strip(), r_new, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                    )
                    conn.commit()
                    conn.close()
                    st.success("Akun staf berhasil ditambahkan!")
                    st.rerun()

    with tab_adm3:
        st.markdown("#### Editor Visual Basis Pengetahuan (`rules_config.json`) & Auto-Backup")
        st.caption("Setiap perubahan bobot secara otomatis menghitung ulang `SKOR_MIN` & `SKOR_MAX` dinamis, mencadangkan konfigurasi & database ke folder `05_SISTEM_UPDATE_AMAN`, lalu memicu **Batch Re-Evaluation** ke tabel `hasil_evaluasi_fdss`.")

        c_cfg1, c_cfg2, c_cfg3 = st.columns(3)
        with c_cfg1:
            st.markdown("**1. Bobot Khusus (Kartu & Desil)**")
            b_dtsen = st.number_input("Bobot Aktif DTSEN", min_value=0, value=int(cfg["bobot_khusus"]["aktif_dtsen"]))
            b_kip = st.number_input("Bobot No. KIP", min_value=0, value=int(cfg["bobot_khusus"]["no_kip"]))
            b_kks = st.number_input("Bobot No. KKS", min_value=0, value=int(cfg["bobot_khusus"]["no_kks"]))
            d1 = st.number_input("Bobot Desil 1", min_value=0, value=int(cfg["bobot_khusus"]["desil"]["1"]))
            d2 = st.number_input("Bobot Desil 2", min_value=0, value=int(cfg["bobot_khusus"]["desil"]["2"]))
            d3 = st.number_input("Bobot Desil 3", min_value=0, value=int(cfg["bobot_khusus"]["desil"]["3"]))
            d4 = st.number_input("Bobot Desil 4", min_value=0, value=int(cfg["bobot_khusus"]["desil"]["4"]))
        with c_cfg2:
            st.markdown("**2. Bobot Prioritas Umum (P1–P6)**")
            bu_cur = cfg["bobot_prioritas_umum"]
            p1_v = st.number_input("Prioritas Utama (P1)", min_value=1, value=int(bu_cur["P1"]))
            p2_v = st.number_input("Prioritas Kedua (P2)", min_value=1, value=int(bu_cur["P2"]))
            p3_v = st.number_input("Prioritas Ketiga (P3)", min_value=1, value=int(bu_cur["P3"]))
            p4_v = st.number_input("Prioritas Keempat (P4)", min_value=1, value=int(bu_cur["P4"]))
            p5_v = st.number_input("Prioritas Kelima (P5)", min_value=1, value=int(bu_cur["P5"]))
            p6_v = st.number_input("Prioritas Keenam (P6)", min_value=1, value=int(bu_cur["P6"]))
        with c_cfg3:
            st.markdown("**3. Pengali Kriteria & Ambang Fuzzy**")
            mul_cur = cfg.get("bobot_pengali_kriteria", {})
            w_pek = st.number_input("Pengali Pekerjaan Ortu", min_value=0.1, max_value=5.0, value=float(mul_cur.get("pekerjaan_ortu", 1.0)), step=0.1)
            w_peng = st.number_input("Pengali Penghasilan Ortu", min_value=0.1, max_value=5.0, value=float(mul_cur.get("penghasilan_ortu", 1.0)), step=0.1)
            w_kartu = st.number_input("Pengali Kartu (KIP/KKS)", min_value=0.1, max_value=5.0, value=float(mul_cur.get("kartu_khusus", 1.0)), step=0.1)
            w_jarak = st.number_input("Pengali Jarak Pusat Kota", min_value=0.1, max_value=5.0, value=float(mul_cur.get("jarak_pusat_kota", 1.0)), step=0.1)
            f_sl = st.slider("Batas Minimum Sangat Layak", 0.50, 0.95, float(cfg["fuzzy_membership"]["sangat_layak_min"]), 0.01)
            f_l = st.slider("Batas Minimum Layak", 0.30, 0.80, float(cfg["fuzzy_membership"]["layak_min"]), 0.01)
            f_d = st.slider("Batas Minimum Dipertimbangkan", 0.10, 0.60, float(cfg["fuzzy_membership"]["dipertimbangkan_min"]), 0.01)

        preview_cfg = {
            **cfg,
            "bobot_khusus": {
                "aktif_dtsen": b_dtsen,
                "no_kip": b_kip,
                "no_kks": b_kks,
                "desil": {"1": d1, "2": d2, "3": d3, "4": d4}
            },
            "bobot_prioritas_umum": {"P1": p1_v, "P2": p2_v, "P3": p3_v, "P4": p4_v, "P5": p5_v, "P6": p6_v},
            "bobot_pengali_kriteria": {
                "pekerjaan_ortu": w_pek,
                "penghasilan_ortu": w_peng,
                "kartu_khusus": w_kartu,
                "jarak_pusat_kota": w_jarak,
            },
            "fuzzy_membership": {"sangat_layak_min": f_sl, "layak_min": f_l, "dipertimbangkan_min": f_d}
        }
        prev_bounds = compute_dynamic_bounds(preview_cfg)
        st.info(
            f"📐 **Kalkulasi Batas Dinamis Baru:** `SKOR_MIN = {prev_bounds['SKOR_MIN']:.2f}` | `SKOR_MAX = {prev_bounds['SKOR_MAX']:.2f}` | "
            f"Dimensi (`C1`: {prev_bounds['C1'][0]:.0f}–{prev_bounds['C1'][1]:.0f}, `C2`: {prev_bounds['C2'][0]:.0f}–{prev_bounds['C2'][1]:.0f}, "
            f"`C3`: {prev_bounds['C3'][0]:.0f}–{prev_bounds['C3'][1]:.0f}, `C4`: {prev_bounds['C4'][0]:.0f}–{prev_bounds['C4'][1]:.0f})"
        )

        if st.button("🔄 Auto-Backup, Simpan Aturan & Batch Re-Evaluation", use_container_width=True):
            ts_file = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_dir = get_safe_backup_dir()
            if os.path.exists(RULES_FILE):
                shutil.copy2(RULES_FILE, os.path.join(backup_dir, f"rules_config_backup_{ts_file}.json"))
            if os.path.exists(DB_FILE):
                shutil.copy2(DB_FILE, os.path.join(backup_dir, f"database_kip_backup_{ts_file}.db"))

            now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            preview_cfg["last_updated"] = now_ts
            with open(RULES_FILE, "w", encoding="utf-8") as f:
                json.dump(preview_cfg, f, indent=4)

            conn = get_db_connection()
            conn.row_factory = sqlite3.Row
            rows_re = conn.execute("SELECT * FROM calon_pendaftar").fetchall()
            for r in rows_re:
                mapped = map_db_row_to_payload(r)
                res = evaluate_applicant(mapped, preview_cfg)
                conn.execute("""
                    INSERT OR REPLACE INTO hasil_evaluasi_fdss (
                        no_pendaftaran, skor_pakar, indeks_fuzzy, kategori_keputusan,
                        flag_gugur, keterangan, rincian_json, evaluated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    r["no_pendaftaran"], res["Skor_Pakar"], res["Indeks_Fuzzy"], res["Kategori_Keputusan"],
                    1 if res["Flag_Gugur"] else 0, res["Keterangan"], json.dumps(res["Detail_Poin"]), now_ts
                ))
            conn.commit()
            refresh_rankings_in_db(conn)
            conn.commit()
            conn.close()
            st.success(f"Auto-backup tersimpan di `{backup_dir}` & seluruh {len(rows_re)} data dievaluasi ulang pada `{now_ts}`!")
            st.rerun()

    with tab_adm4:
        backup_dir = get_safe_backup_dir()
        st.caption(f"Lokasi direktori auto-backup aman: `{backup_dir}`")
        if os.path.exists(DB_FILE):
            with open(DB_FILE, "rb") as f_db:
                st.download_button("🛡️ Unduh Cadangan Penuh Database (.db)", data=f_db.read(), file_name=f"Backup_KIP_Unived_{datetime.now().strftime('%Y%m%d_%H%M')}.db", use_container_width=True)

        conn = get_db_connection()
        df_exp = pd.read_sql_query("""
            SELECT p.*, e.peringkat, e.skor_pakar, e.indeks_fuzzy, e.kategori_keputusan, e.evaluated_at, f.nomor_sk, f.status_penetapan
            FROM calon_pendaftar p
            LEFT JOIN hasil_evaluasi_fdss e ON p.no_pendaftaran = e.no_pendaftaran
            LEFT JOIN penetapan_final f ON p.no_pendaftaran = f.no_pendaftaran
            ORDER BY e.flag_gugur ASC, e.indeks_fuzzy DESC, e.skor_pakar DESC
        """, conn)
        conn.close()

        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df_exp.to_excel(writer, index=False, sheet_name="Database_Lengkap_KIP")
        st.download_button("📥 Ekspor Laporan Lengkap ke Excel (.xlsx)", data=buf.getvalue(), file_name=f"Laporan_Final_KIP_Unived_{datetime.now().strftime('%Y%m%d')}.xlsx", use_container_width=True)

        st.markdown("#### 🕒 Jejak Audit Sinkronisasi & Riwayat Auto-Backup")
        backup_files = sorted(os.listdir(backup_dir), reverse=True) if os.path.isdir(backup_dir) else []
        if backup_files:
            st.dataframe(pd.DataFrame({"File Cadangan (05_SISTEM_UPDATE_AMAN)": backup_files[:15]}), use_container_width=True, hide_index=True)
        else:
            st.info("Belum ada riwayat auto-backup dari editor konfigurasi.")

# ==============================================================================
# AUTO-POLLING REAL-TIME LOOP (JIKA DIAKTIFKAN PENGGUNA)
# ==============================================================================
if live_auto_refresh:
    time.sleep(10)
    st.rerun()
