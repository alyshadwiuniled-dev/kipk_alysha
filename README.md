# SPK-FDSS-KIP-UNIVED

**Sistem Pendukung Keputusan Seleksi KIP Kuliah Universitas Lembah Dempo**  
Metode: *Fuzzy Decision Support System* (FDSS 15 Kriteria + *Trapezoidal/Triangular Membership* & Defuzzifikasi *Centroid*) berbasis Web Multi-Portal Streamlit & SQLite WAL Mode.

---

## Link Aplikasi Web Streamlit
- **Streamlit Community Cloud:** `https://kipkalysha-2026.streamlit.app/' *(perbarui setelah deploy ke Streamlit Cloud)*

---

## Struktur Direktori Repositori

```text
SPK-FDSS-KIP-UNIVED/
├── README.md                                       # Dokumentasi sistem, arsitektur, & link Streamlit
├── requirements.txt                                # Daftar pustaka (streamlit, scikit-fuzzy, dll.)
├── app.py                                          # Aplikasi utama Multi-Portal Streamlit Web App
├── fdss_engine.py                                  # Modul inti mesin pakar, data cleaning, & inferensi Fuzzy
├── rules_config.json                               # Basis pengetahuan pakar & parameter dinamis
├── UAS_Capstone_FDSS_KIP_Unived_[2431022]_[Alysha_Dwi_Rahayu].ipynb # Notebook Colab (Tahap 1-8 + Sensitivitas & SAW)
└── Laporan_Evaluasi_Rekomendasi_UAS.md             # Dokumen Audit, Sensitivitas, & Rekomendasi
```

---

## Arsitektur 8 Tahap & Penyempurnaan UAS

1. **Data Profiling & Data Cleaning Otomatis (`clean_and_profile_dataset`)**:
   - Mendeteksi jumlah sel kosong (`NaN`), membersihkan spasi berlebih (`.strip()` & spasi ganda), normalisasi ejaan lapangan (seperti `"Provensi"` $\rightarrow$ `"Provinsi"`, `"0 M2 "`), dan mengisi nilai kosong teks dengan `"Tidak Diketahui"` tanpa menghapus baris pendaftar.
2. **Kriteria Ke-15: `Jarak Pusat Kota (KM)`** (Kontekstual Wilayah Pagar Alam & Sekitarnya, 1–60 km):
   - `> 30 km` $\rightarrow$ Prioritas Utama (`P1 = 30 poin`)
   - `21–30 km` $\rightarrow$ Prioritas Kedua (`P2 = 25 poin`)
   - `11–20 km` $\rightarrow$ Prioritas Ketiga (`P3 = 20 poin`)
   - `5–10 km` $\rightarrow$ Prioritas Keempat (`P4 = 15 poin`)
   - `< 5 km` $\rightarrow$ Prioritas Kelima (`P5 = 10 poin`)
3. **Batas Skor Dinamis (`compute_dynamic_bounds`)**:
   - Menghilangkan *hardcoded* `SKOR_MIN, SKOR_MAX = 115.0, 810.0`; seluruh batas minimum dan maksimum dimensi $C_1$–$C_4$ dihitung langsung dari `rules_config.json`.
4. **Mesin Inferensi Fuzzy Sejati (`fuzzy_inference_4d`)**:
   - Memodelkan 4 dimensi utama ($C_1$ Administrasi & Desil DTSEN, $C_2$ Kerentanan Ekonomi Ortu, $C_3$ Kondisi Fisik Hunian & Sanitasi, $C_4$ Beban Tanggungan, Prestasi, & Jarak Wilayah) menggunakan kurva *Trapezoidal* (`trapmf`) dan *Triangular* (`trimf`) serta **Defuzzifikasi Centroid** (`scikit-fuzzy` / NumPy).
5. **Tie-Breaking Ranking (`apply_tie_breaking_ranking`)**:
   - Kandidat valid (`Flag_Gugur == False`) diperingkatkan dengan `rank(ascending=False, method='min')` berbasis `(Indeks_Fuzzy, Skor_Pakar)`, sedangkan Desil 5–10 berstatus `GUGUR ADMINISTRATIF` tanpa merusak urutan peringkat valid.
6. **4 Antarmuka Multi-Portal Streamlit (`app.py`) + SQLite WAL Mode**:
   - **Portal Publik & Transparansi Hasil** (KPI, 8 visualisasi + interpretasi otomatis, cek status kelulusan dengan penyamaran NIK).
   - **Portal Calon Pendaftar KIP** (registrasi mandiri, formulir 15 kriteria termasuk jarak pusat kota, evaluasi *real-time*).
   - **Portal Operator Seleksi** (verifikasi berkas, import massal Excel dengan *auto-cleaning*, daftar nominasi, serta tab **Simulasi What-If Analysis** interaktif).
   - **Portal Administrator Utama** (editor visual `rules_config.json` dengan *auto-backup* ke `05_SISTEM_UPDATE_AMAN`, tombol **Batch Re-Evaluation**, manajemen akun, & penerbitan SK ke `penetapan_final`).

---

## Cara Menjalankan Secara Lokal

```bash
pip install -r requirements.txt
streamlit run app.py
```

### Akun Default Sistem
| Peran | Username | Password |
| :--- | :--- | :--- |
| Administrator Utama | `admin` | `adminunived2026` |
| Operator Kemahasiswaan | `operator` | `unived2026` |
| Calon Pendaftar (Contoh) | `KIP2026-0001` | `123456` |
