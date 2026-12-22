import re
import json
import numpy as np
import pandas as pd

try:
    import skfuzzy as fuzz
    HAS_SKFUZZY = True
except ImportError:
    HAS_SKFUZZY = False


def load_rules(config_path="rules_config.json"):
    """Memuat konfigurasi basis pengetahuan pakar dan parameter fuzzy dari file JSON."""
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


# ==============================================================================
# MODUL DATA PROFILING & DATA CLEANING OTOMATIS
# ==============================================================================
def clean_text_value(val):
    """Membersihkan spasi berlebih, normalisasi ejaan lapangan, dan menangani NaN."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "Tidak Diketahui"
    text = str(val).strip()
    if text == "" or text.lower() in {"nan", "none", "null", "na", "n/a"}:
        return "Tidak Diketahui"
    # Hilangkan spasi ganda menjadi satu spasi
    text = re.sub(r"\s+", " ", text)
    # Normalisasi variasi typo umum di lapangan
    text = re.sub(r"\bprovensi\b", "Provinsi", text, flags=re.IGNORECASE)
    text = re.sub(r"\bdi\s+luar\b", "Diluar", text, flags=re.IGNORECASE)
    text = re.sub(r"\bdi\s+dalam\b", "Didalam", text, flags=re.IGNORECASE)
    text = re.sub(r"\b0\s*m2\b", "0 M2", text, flags=re.IGNORECASE)
    return text


def clean_numeric_distance(val, default_val=15.0):
    """Membersihkan kolom Jarak Pusat Kota (KM) tanpa menghapus baris pendaftar."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return float(default_val), True
    s = str(val).lower().replace("km", "").replace(",", ".").strip()
    match = re.search(r"-?\d+(?:\.\d+)?", s)
    if not match:
        return float(default_val), True
    num = float(match.group())
    if np.isnan(num) or num < 1.0 or num > 60.0:
        return float(np.clip(num if not np.isnan(num) else default_val, 1.0, 60.0)), num < 1.0 or num > 60.0
    return num, False


def clean_and_profile_dataset(df):
    """
    Melakukan profiling nilai kosong (NaN) & anomali ejaan serta membersihkan dataset
    tanpa menghapus baris pendaftar.
    """
    df_clean = df.copy()
    total_rows = len(df_clean)

    # Deteksi nilai kosong awal per kolom
    nan_per_col = {}
    spasi_typo_per_col = {}
    total_nan_awal = 0
    total_anomali_teks = 0

    for col in df_clean.columns:
        raw_series = df_clean[col]
        is_null = raw_series.isna() | raw_series.astype(str).str.strip().str.lower().isin(["", "nan", "none", "null"])
        n_null = int(is_null.sum())
        nan_per_col[col] = n_null
        total_nan_awal += n_null

        if col == "Jarak Pusat Kota (KM)":
            cleaned_vals = []
            n_anom = 0
            # Hitung median valid lebih dulu sebagai imputasi
            valid_nums = pd.to_numeric(
                raw_series.astype(str).str.replace("km", "", case=False).str.replace(",", ".").str.strip(),
                errors="coerce"
            )
            med_dist = float(valid_nums.median()) if pd.notna(valid_nums.median()) else 15.0
            med_dist = float(np.clip(med_dist, 1.0, 60.0))
            for v in raw_series:
                c_val, was_anom = clean_numeric_distance(v, default_val=med_dist)
                cleaned_vals.append(round(c_val, 1))
                if was_anom:
                    n_anom += 1
            df_clean[col] = cleaned_vals
            spasi_typo_per_col[col] = n_anom
            total_anomali_teks += n_anom
        else:
            n_anom = 0
            cleaned_texts = []
            for v in raw_series:
                raw_s = "" if pd.isna(v) else str(v)
                clean_s = clean_text_value(v)
                if raw_s != "" and clean_s != raw_s and raw_s.lower() not in {"nan", "none", "null"}:
                    n_anom += 1
                cleaned_texts.append(clean_s)
            df_clean[col] = cleaned_texts
            spasi_typo_per_col[col] = n_anom
            total_anomali_teks += n_anom

    # Pastikan kolom Kriteria ke-15 tersedia meski dataset lama belum memilikinya
    if "Jarak Pusat Kota (KM)" not in df_clean.columns:
        df_clean["Jarak Pusat Kota (KM)"] = 15.0
        nan_per_col["Jarak Pusat Kota (KM)"] = total_rows
        spasi_typo_per_col["Jarak Pusat Kota (KM)"] = 0

    profiling_report = {
        "total_baris_awal": total_rows,
        "total_baris_akhir": len(df_clean),
        "baris_dihapus": total_rows - len(df_clean),
        "total_sel_kosong_nan": total_nan_awal,
        "total_anomali_spasi_typo": total_anomali_teks,
        "nan_per_kolom": nan_per_col,
        "anomali_per_kolom": spasi_typo_per_col,
    }
    return df_clean, profiling_report


# ==============================================================================
# KALKULASI BATAS SKOR DINAMIS (MENGHILANGKAN HARDCODED VULNERABILITY)
# ==============================================================================
def compute_dynamic_bounds(cfg):
    """
    Menghitung SKOR_MIN, SKOR_MAX, serta rentang 4 dimensi utama (C1..C4)
    secara dinamis langsung dari struktur dictionary cfg (rules_config.json).
    """
    bk = cfg["bobot_khusus"]
    bu = cfg["bobot_prioritas_umum"]
    mul = cfg.get("bobot_pengali_kriteria", {})

    w_pek = float(mul.get("pekerjaan_ortu", 1.0))
    w_peng = float(mul.get("penghasilan_ortu", 1.0))
    w_kartu = float(mul.get("kartu_khusus", 1.0))
    w_jarak = float(mul.get("jarak_pusat_kota", 1.0))

    desil_vals = [float(v) for v in bk["desil"].values()] if bk.get("desil") else [0.0]

    # C1: Administrasi & Desil DTSEN (Aktif DTSEN + Desil + No. KIP + No. KKS)
    min_c1 = 0.0
    max_c1 = float(bk["aktif_dtsen"]) + max(desil_vals) + (float(bk["no_kip"]) + float(bk["no_kks"])) * w_kartu

    # C2: Kerentanan Ekonomi Orang Tua (Pekerjaan Ayah & Ibu + Penghasilan Ayah & Ibu)
    min_c2 = (2.0 * float(bu["P6"]) * w_pek) + (2.0 * float(bu["P5"]) * w_peng)
    max_c2 = (2.0 * float(bu["P1"]) * w_pek) + (2.0 * float(bu["P1"]) * w_peng)

    # C3: Kondisi Fisik Hunian & Sanitasi (Rumah, Listrik, Tanah, Bangunan, Air, MCK)
    min_c3 = float(bu["P4"]) + float(bu["P4"]) + float(bu["P5"]) + float(bu["P5"]) + float(bu["P4"]) + float(bu["P3"])
    max_c3 = 6.0 * float(bu["P1"])

    # C4: Beban Tanggungan, Prestasi, & Jarak Wilayah (Kriteria 13, 14, 15)
    min_c4 = float(bu["P6"]) + float(bu["P5"]) + (float(bu["P5"]) * w_jarak)
    max_c4 = float(bu["P1"]) + float(bu["P1"]) + (float(bu["P1"]) * w_jarak)

    skor_min = min_c1 + min_c2 + min_c3 + min_c4
    skor_max = max_c1 + max_c2 + max_c3 + max_c4

    span_c1 = max(max_c1 - min_c1, 1e-6)
    span_c2 = max(max_c2 - min_c2, 1e-6)
    span_c3 = max(max_c3 - min_c3, 1e-6)
    span_c4 = max(max_c4 - min_c4, 1e-6)
    total_span = span_c1 + span_c2 + span_c3 + span_c4

    return {
        "C1": (min_c1, max_c1),
        "C2": (min_c2, max_c2),
        "C3": (min_c3, max_c3),
        "C4": (min_c4, max_c4),
        "SKOR_MIN": round(skor_min, 4),
        "SKOR_MAX": round(skor_max, 4),
        "dim_weights": [
            span_c1 / total_span,
            span_c2 / total_span,
            span_c3 / total_span,
            span_c4 / total_span,
        ],
    }


# ==============================================================================
# FUNGSI KEANGGOTAAN FUZZY (TRAPMF / TRIMF) & DEFUZZIFIKASI CENTROID
# ==============================================================================
def _trapmf(x, abcd):
    """Trapezoidal membership function (kompatibel dengan scikit-fuzzy & NumPy)."""
    if HAS_SKFUZZY and isinstance(x, np.ndarray):
        return fuzz.trapmf(x, abcd)
    a, b, c, d = [float(v) for v in abcd]
    x_arr = np.atleast_1d(np.asarray(x, dtype=float))
    y = np.zeros_like(x_arr, dtype=float)
    if b > a:
        idx = (x_arr > a) & (x_arr < b)
        y[idx] = (x_arr[idx] - a) / (b - a)
    idx_top = (x_arr >= b) & (x_arr <= c)
    y[idx_top] = 1.0
    if d > c:
        idx = (x_arr > c) & (x_arr < d)
        y[idx] = (d - x_arr[idx]) / (d - c)
    return float(y[0]) if np.ndim(x) == 0 else y


def _trimf(x, abc):
    """Triangular membership function (kompatibel dengan scikit-fuzzy & NumPy)."""
    if HAS_SKFUZZY and isinstance(x, np.ndarray):
        return fuzz.trimf(x, abc)
    a, b, c = [float(v) for v in abc]
    x_arr = np.atleast_1d(np.asarray(x, dtype=float))
    y = np.zeros_like(x_arr, dtype=float)
    if b > a:
        idx = (x_arr > a) & (x_arr <= b)
        y[idx] = (x_arr[idx] - a) / (b - a)
    if c > b:
        idx = (x_arr > b) & (x_arr < c)
        y[idx] = (c - x_arr[idx]) / (c - b)
    if b == a == c:
        y[x_arr == b] = 1.0
    else:
        y[x_arr == b] = 1.0
    return float(y[0]) if np.ndim(x) == 0 else y


def _centroid_defuzz(x, mfx):
    """Defuzzifikasi metode Centroid (Center of Gravity)."""
    if HAS_SKFUZZY:
        if np.sum(mfx) <= 1e-12:
            return 0.0
        return float(fuzz.defuzz(x, mfx, "centroid"))
    area = float(np.sum(mfx))
    if area <= 1e-12:
        return 0.0
    return float(np.sum(x * mfx) / area)


# Semesta pembicaraan output & kurva himpunan fuzzy output (dipakai berulang)
_OUTPUT_UNIVERSE = np.linspace(0.0, 1.0, 501)
_MF_OUT_KL = _trapmf(_OUTPUT_UNIVERSE, [0.0, 0.0, 0.14, 0.40])
_MF_OUT_DP = _trimf(_OUTPUT_UNIVERSE, [0.28, 0.46, 0.62])
_MF_OUT_LY = _trimf(_OUTPUT_UNIVERSE, [0.50, 0.66, 0.82])
_MF_OUT_SL = _trapmf(_OUTPUT_UNIVERSE, [0.72, 0.88, 1.0, 1.0])


def fuzzify_dimension(u):
    """Menghitung derajat keanggotaan Rendah, Sedang, Tinggi pada domain [0, 1]."""
    u_val = float(np.clip(u, 0.0, 1.0))
    return (
        float(_trapmf(u_val, [0.0, 0.0, 0.10, 0.45])),
        float(_trimf(u_val, [0.15, 0.50, 0.85])),
        float(_trapmf(u_val, [0.55, 0.95, 1.0, 1.0])),
    )


def fuzzy_inference_4d(c1, c2, c3, c4, bounds):
    """
    Mesin Inferensi Fuzzy Mamdani pada 4 dimensi utama (C1, C2, C3, C4)
    menggunakan kurva Trapezoidal/Triangular dan Defuzzifikasi Centroid.
    """
    dims_raw = [c1, c2, c3, c4]
    dim_keys = ["C1", "C2", "C3", "C4"]
    u_vals = []
    for key, val in zip(dim_keys, dims_raw):
        lo, hi = bounds[key]
        u = (val - lo) / (hi - lo) if hi > lo else 0.0
        u_vals.append(float(np.clip(u, 0.0, 1.0)))

    mu_vecs = [fuzzify_dimension(u) for u in u_vals]
    w1, w2, w3, w4 = bounds["dim_weights"]

    # Agregasi 81 aturan penuh (3^4 kombinasi Rendah/Sedang/Tinggi)
    act_kl, act_dp, act_ly, act_sl = 0.0, 0.0, 0.0, 0.0
    level_scores = (0.0, 0.5, 1.0)

    for i1 in range(3):
        m1 = mu_vecs[0][i1]
        if m1 <= 0.0:
            continue
        for i2 in range(3):
            m2 = min(m1, mu_vecs[1][i2])
            if m2 <= 0.0:
                continue
            for i3 in range(3):
                m3 = min(m2, mu_vecs[2][i3])
                if m3 <= 0.0:
                    continue
                for i4 in range(3):
                    alpha = min(m3, mu_vecs[3][i4])
                    if alpha <= 0.0:
                        continue
                    rule_strength = (
                        w1 * level_scores[i1]
                        + w2 * level_scores[i2]
                        + w3 * level_scores[i3]
                        + w4 * level_scores[i4]
                    )
                    if rule_strength < 0.35:
                        if alpha > act_kl:
                            act_kl = alpha
                    elif rule_strength < 0.55:
                        if alpha > act_dp:
                            act_dp = alpha
                    elif rule_strength < 0.75:
                        if alpha > act_ly:
                            act_ly = alpha
                    else:
                        if alpha > act_sl:
                            act_sl = alpha

    aggregated = np.zeros_like(_OUTPUT_UNIVERSE)
    if act_kl > 0.0:
        aggregated = np.fmax(aggregated, np.fmin(act_kl, _MF_OUT_KL))
    if act_dp > 0.0:
        aggregated = np.fmax(aggregated, np.fmin(act_dp, _MF_OUT_DP))
    if act_ly > 0.0:
        aggregated = np.fmax(aggregated, np.fmin(act_ly, _MF_OUT_LY))
    if act_sl > 0.0:
        aggregated = np.fmax(aggregated, np.fmin(act_sl, _MF_OUT_SL))

    if np.sum(aggregated) <= 1e-12:
        indeks_fuzzy = float(w1 * u_vals[0] + w2 * u_vals[1] + w3 * u_vals[2] + w4 * u_vals[3])
    else:
        indeks_fuzzy = _centroid_defuzz(_OUTPUT_UNIVERSE, aggregated)

    return (
        float(np.clip(indeks_fuzzy, 0.0, 1.0)),
        {
            "C1_Administrasi_DTSEN": round(u_vals[0], 4),
            "C2_Ekonomi_Ortu": round(u_vals[1], 4),
            "C3_Hunian_Sanitasi": round(u_vals[2], 4),
            "C4_Tanggungan_Prestasi_Jarak": round(u_vals[3], 4),
        },
        {
            "Kurang_Layak": round(act_kl, 4),
            "Dipertimbangkan": round(act_dp, 4),
            "Layak": round(act_ly, 4),
            "Sangat_Layak": round(act_sl, 4),
        },
    )


# ==============================================================================
# MESIN EVALUASI UTAMA (15 KRITERIA + 4 DIMENSI FUZZY + CENTROID)
# ==============================================================================
def _score_criteria_components(row, cfg):
    """Menghitung rincian skor 15 kriteria untuk FDSS maupun komparasi SAW."""
    bk = cfg["bobot_khusus"]
    bu = cfg["bobot_prioritas_umum"]
    mul = cfg.get("bobot_pengali_kriteria", {})

    w_pek = float(mul.get("pekerjaan_ortu", 1.0))
    w_peng = float(mul.get("penghasilan_ortu", 1.0))
    w_kartu = float(mul.get("kartu_khusus", 1.0))
    w_jarak = float(mul.get("jarak_pusat_kota", 1.0))

    gagal_mutlak = False
    alasan_gugur = []

    # 1. Aktif DTSEN
    t_dtsen = clean_text_value(row.get("Aktif DTSEN", "")).lower()
    if "aktif" in t_dtsen and "tidak" not in t_dtsen:
        s_dtsen = float(bk["aktif_dtsen"])
    else:
        s_dtsen = 0.0

    # 2. Desil DTSEN (1=150, 2=100, 3=70, 4=30, 5-10=Gugur Mutlak)
    t_desil = clean_text_value(row.get("Desil DTSEN", ""))
    match = re.search(r"\d+", t_desil)
    s_desil = 0.0
    if match:
        d = int(match.group())
        if str(d) in bk["desil"]:
            s_desil = float(bk["desil"][str(d)])
        elif d >= 5:
            gagal_mutlak = True
            alasan_gugur.append(f"Terdeteksi pada Desil {d} (Aturan: Desil 5-10 Tidak Memenuhi Syarat)")

    # 3. No. KIP
    t_kip = clean_text_value(row.get("No. KIP", ""))
    if t_kip.lower() not in {"-", "", "0", "nan", "none", "tidak diketahui", "tidak ada"}:
        s_kip = float(bk["no_kip"]) * w_kartu
    else:
        s_kip = 0.0

    # 4. No. KKS
    t_kks = clean_text_value(row.get("No. KKS", ""))
    if t_kks.lower() not in {"-", "", "0", "nan", "none", "tidak diketahui", "tidak ada"}:
        s_kks = float(bk["no_kks"]) * w_kartu
    else:
        s_kks = 0.0

    # 5. Pekerjaan Ayah & Ibu
    def kasta_pekerjaan(teks, is_ibu=False):
        t = clean_text_value(teks).lower()
        if t == "tidak diketahui":
            return float(bu["P6"])
        if any(k in t for k in ["belum", "tidak bekerja"]):
            return float(bu["P1"])
        if is_ibu and "ibu rumah tangga" in t:
            return float(bu["P1"])
        if any(k in t for k in ["buruh", "harian lepas", "pembantu"]):
            return float(bu["P2"])
        if any(k in t for k in [
            "tukang", "tabib", "paraji", "mekanik", "sopir", "pandai besi",
            "penata", "seniman", "ustadz", "mubaligh"
        ]):
            return float(bu["P3"])
        if any(k in t for k in [
            "perdagangan", "pedagang", "petani", "pekebun", "peternak",
            "nelayan", "perikanan", "industri", "konstruksi", "transportasi"
        ]):
            return float(bu["P4"])
        if any(k in t for k in [
            "guru", "perawat", "bidan", "karyawan", "swasta", "honorer",
            "tata usaha", "operator", "wartawan", "pensiunan"
        ]):
            return float(bu["P5"])
        return float(bu["P6"])

    p_ayah = kasta_pekerjaan(row.get("Pekerjaan Ayah", ""), False) * w_pek
    p_ibu = kasta_pekerjaan(row.get("Pekerjaan Ibu", ""), True) * w_pek

    # 6. Tingkat Penghasilan Ayah & Ibu
    def kasta_penghasilan(teks):
        t = clean_text_value(teks).lower()
        if "tidak berpenghasilan" in t:
            return float(bu["P1"])
        elif "<" in t or "kurang" in t or ("1.000.000" in t and "–" not in t and "-" not in t):
            return float(bu["P2"])
        elif "1.000.000" in t and "2.500.000" in t:
            return float(bu["P3"])
        elif "2.500.001" in t:
            return float(bu["P4"])
        elif ">" in t or "4.000.000" in t:
            return float(bu["P5"])
        return float(bu["P5"])

    g_ayah = kasta_penghasilan(row.get("Penghasilan Ayah", "")) * w_peng
    g_ibu = kasta_penghasilan(row.get("Penghasilan Ibu", "")) * w_peng

    # 7. Kepemilikan Rumah
    t_rumah = clean_text_value(row.get("Kepemilikan Rumah", "")).lower()
    if "bebas sewa" in t_rumah or "menumpang" in t_rumah:
        p_rumah = float(bu["P1"])
    elif "kontrak" in t_rumah or "sewa" in t_rumah:
        p_rumah = float(bu["P2"])
    elif "milik sendiri" in t_rumah:
        p_rumah = float(bu["P3"])
    else:
        p_rumah = float(bu["P4"])

    # 8. Sumber Listrik
    t_listrik = clean_text_value(row.get("Sumber Listrik", "")).lower()
    if "tidak ada" in t_listrik:
        p_listrik = float(bu["P1"])
    elif "menumpang" in t_listrik:
        p_listrik = float(bu["P2"])
    elif "genset" in t_listrik or "mandiri" in t_listrik:
        p_listrik = float(bu["P3"])
    else:
        p_listrik = float(bu["P4"])

    # 9. Luas Tanah
    t_tanah = clean_text_value(row.get("Luas Tanah", "")).lower()
    if "tidak memiliki" in t_tanah or "0 m2" in t_tanah:
        p_tanah = float(bu["P1"])
    elif "< 50" in t_tanah or "sempit" in t_tanah:
        p_tanah = float(bu["P2"])
    elif "50-100" in t_tanah or "sederhana" in t_tanah:
        p_tanah = float(bu["P3"])
    elif "101-200" in t_tanah or "menengah" in t_tanah:
        p_tanah = float(bu["P4"])
    else:
        p_tanah = float(bu["P5"])

    # 10. Luas / Sumber Bangunan
    col_b = "Luas Bangunan" if "Luas Bangunan" in row else "Sumber Bangunan"
    t_bangunan = clean_text_value(row.get(col_b, "")).lower()
    if "< 21" in t_bangunan or "sangat sempit" in t_bangunan or "darurat" in t_bangunan:
        p_bangunan = float(bu["P1"])
    elif "21 - 36" in t_bangunan or "21-36" in t_bangunan or "kecil" in t_bangunan:
        p_bangunan = float(bu["P2"])
    elif "37-60" in t_bangunan or "sederhana" in t_bangunan:
        p_bangunan = float(bu["P3"])
    elif "61-100" in t_bangunan or "menengah" in t_bangunan:
        p_bangunan = float(bu["P4"])
    else:
        p_bangunan = float(bu["P5"])

    # 11. Sumber Air
    t_air = clean_text_value(row.get("Sumber Air", "")).lower()
    if any(w in t_air for w in ["mata air", "sungai", "danau", "waduk", "hujan"]):
        p_air = float(bu["P1"])
    elif "sumur gali" in t_air or "terlindung" in t_air:
        p_air = float(bu["P2"])
    elif "bor" in t_air or "pompa" in t_air or "isi ulang" in t_air:
        p_air = float(bu["P3"])
    else:
        p_air = float(bu["P4"])

    # 12. MCK
    t_mck = clean_text_value(row.get("MCK", "")).lower()
    if "berbagi" in t_mck:
        p_mck = float(bu["P1"])
    elif "diluar" in t_mck:
        p_mck = float(bu["P2"])
    else:
        p_mck = float(bu["P3"])

    # 13. Prestasi Siswa (sudah menangani typo 'Provensi' via clean_text_value + fallback)
    t_prestasi = clean_text_value(row.get("Prestasi Siswa", "")).lower()
    if "nasional" in t_prestasi:
        p_prestasi = float(bu["P1"])
    elif "provinsi" in t_prestasi or "provensi" in t_prestasi:
        p_prestasi = float(bu["P2"])
    elif "kabupaten" in t_prestasi or "kota" in t_prestasi:
        p_prestasi = float(bu["P3"])
    elif "sekolah" in t_prestasi:
        p_prestasi = float(bu["P4"])
    else:
        p_prestasi = float(bu["P5"])

    # 14. Jumlah Tanggungan
    t_tanggungan = clean_text_value(row.get("Jumlah Tanggungan", "")).lower()
    if ">6" in t_tanggungan or "6" in t_tanggungan:
        p_tanggungan = float(bu["P1"])
    elif "5" in t_tanggungan:
        p_tanggungan = float(bu["P2"])
    elif "4" in t_tanggungan:
        p_tanggungan = float(bu["P3"])
    elif "3" in t_tanggungan:
        p_tanggungan = float(bu["P4"])
    elif "2" in t_tanggungan:
        p_tanggungan = float(bu["P5"])
    else:
        p_tanggungan = float(bu["P6"])

    # 15. Kriteria Ke-15: Jarak Pusat Kota (KM) (Kontekstual Pagar Alam & Sekitarnya)
    jarak_raw = row.get("Jarak Pusat Kota (KM)", row.get("jarak_pusat_kota", 15.0))
    jarak_km, _ = clean_numeric_distance(jarak_raw, default_val=15.0)
    if jarak_km > 30.0:
        p_jarak = float(bu["P1"]) * w_jarak
    elif jarak_km > 20.0:
        p_jarak = float(bu["P2"]) * w_jarak
    elif jarak_km > 10.0:
        p_jarak = float(bu["P3"]) * w_jarak
    elif jarak_km >= 5.0:
        p_jarak = float(bu["P4"]) * w_jarak
    else:
        p_jarak = float(bu["P5"]) * w_jarak

    c1 = s_dtsen + s_desil + s_kip + s_kks
    c2 = p_ayah + p_ibu + g_ayah + g_ibu
    c3 = p_rumah + p_listrik + p_tanah + p_bangunan + p_air + p_mck
    c4 = p_prestasi + p_tanggungan + p_jarak
    total_skor = c1 + c2 + c3 + c4

    detail_ringkas = {
        "Aktif DTSEN": round(s_dtsen, 2),
        "Desil DTSEN": round(s_desil, 2),
        "No. KIP": round(s_kip, 2),
        "No. KKS": round(s_kks, 2),
        "Pekerjaan Ortu": round(p_ayah + p_ibu, 2),
        "Penghasilan Ortu": round(g_ayah + g_ibu, 2),
        "Rumah & Sanitasi": round(c3, 2),
        "Prestasi & Tanggungan": round(p_prestasi + p_tanggungan, 2),
        "Jarak Pusat Kota (KM)": round(p_jarak, 2),
    }

    subkriteria = {
        "aktif_dtsen": s_dtsen,
        "desil_dtsen": s_desil,
        "no_kip": s_kip,
        "no_kks": s_kks,
        "pekerjaan_ayah": p_ayah,
        "pekerjaan_ibu": p_ibu,
        "penghasilan_ayah": g_ayah,
        "penghasilan_ibu": g_ibu,
        "rumah": p_rumah,
        "listrik": p_listrik,
        "tanah": p_tanah,
        "bangunan": p_bangunan,
        "air": p_air,
        "mck": p_mck,
        "prestasi": p_prestasi,
        "tanggungan": p_tanggungan,
        "jarak_kota": p_jarak,
    }

    return {
        "total_skor": round(total_skor, 2),
        "c1": c1,
        "c2": c2,
        "c3": c3,
        "c4": c4,
        "gagal_mutlak": gagal_mutlak,
        "alasan_gugur": alasan_gugur,
        "detail": detail_ringkas,
        "subkriteria": subkriteria,
    }


def evaluate_applicant(row, cfg):
    """Evaluasi tunggal pelamar menggunakan Sistem Pakar 15 Kriteria + FDSS Sejati."""
    comp = _score_criteria_components(row, cfg)
    bounds = compute_dynamic_bounds(cfg)

    if comp["gagal_mutlak"]:
        indeks_fuzzy = 0.0
        kategori_fdss = "GUGUR ADMINISTRATIF"
        dim_norm = {
            "C1_Administrasi_DTSEN": 0.0,
            "C2_Ekonomi_Ortu": 0.0,
            "C3_Hunian_Sanitasi": 0.0,
            "C4_Tanggungan_Prestasi_Jarak": 0.0,
        }
        mf_out = {"Kurang_Layak": 1.0, "Dipertimbangkan": 0.0, "Layak": 0.0, "Sangat_Layak": 0.0}
    else:
        indeks_fuzzy, dim_norm, mf_out = fuzzy_inference_4d(
            comp["c1"], comp["c2"], comp["c3"], comp["c4"], bounds
        )
        fm = cfg["fuzzy_membership"]
        if indeks_fuzzy >= fm["sangat_layak_min"]:
            kategori_fdss = "SANGAT LAYAK"
        elif indeks_fuzzy >= fm["layak_min"]:
            kategori_fdss = "LAYAK"
        elif indeks_fuzzy >= fm["dipertimbangkan_min"]:
            kategori_fdss = "DIPERTIMBANGKAN"
        else:
            kategori_fdss = "KURANG LAYAK"

    return {
        "Skor_Pakar": comp["total_skor"],
        "Indeks_Fuzzy": round(indeks_fuzzy, 4),
        "Kategori_Keputusan": kategori_fdss,
        "Flag_Gugur": comp["gagal_mutlak"],
        "Keterangan": "; ".join(comp["alasan_gugur"]) if comp["alasan_gugur"] else "Memenuhi Syarat Administratif",
        "Detail_Poin": comp["detail"],
        "Dimensi_Fuzzy": dim_norm,
        "Aktivasi_Output": mf_out,
        "Skor_Min_Dinamis": bounds["SKOR_MIN"],
        "Skor_Max_Dinamis": bounds["SKOR_MAX"],
    }


# ==============================================================================
# ALGORITMA PEMERINGKATAN TIE-BREAKING & KOMPARASI METODE SAW
# ==============================================================================
def apply_tie_breaking_ranking(df, flag_col="Flag_Gugur", fuzzy_col="Indeks_Fuzzy", skor_col="Skor_Pakar"):
    """
    Memberikan peringkat adil dengan tie-breaking (method='min') pada kandidat valid
    berdasarkan (Indeks_Fuzzy, Skor_Pakar), sementara kandidat gugur mutlak diberi
    peringkat 0 tanpa merusak urutan peringkat kandidat valid.
    """
    df_out = df.copy()
    is_gugur = df_out[flag_col].astype(bool)
    valid_mask = ~is_gugur

    df_out["Peringkat"] = 0
    if valid_mask.any():
        komposit = (
            df_out.loc[valid_mask, fuzzy_col].astype(float).round(4) * 1_000_000.0
            + df_out.loc[valid_mask, skor_col].astype(float)
        )
        df_out.loc[valid_mask, "Peringkat"] = komposit.rank(ascending=False, method="min").astype(int)

    df_out = df_out.sort_values(
        by=[flag_col, fuzzy_col, skor_col],
        ascending=[True, False, False]
    ).reset_index(drop=True)
    return df_out


def compute_saw_scores(df, cfg):
    """
    Menghitung Simple Additive Weighting (SAW) klasik pada dataset yang sama
    untuk keperluan komparasi lintas metode (FDSS vs SAW).
    """
    records = []
    for _, r in df.iterrows():
        comp = _score_criteria_components(r, cfg)
        records.append(comp["subkriteria"])
    mat = pd.DataFrame(records, index=df.index)

    # Normalisasi benefit r_ij = x_ij / max(x_j) dan bobot proporsional terhadap max tiap subkriteria
    max_per_col = mat.max(axis=0).replace(0.0, 1.0)
    norm_mat = mat.div(max_per_col, axis=1)
    weights = max_per_col / max_per_col.sum()
    skor_saw = (norm_mat * weights).sum(axis=1).round(4)
    peringkat_saw = skor_saw.rank(ascending=False, method="min").astype(int)
    return skor_saw, peringkat_saw
