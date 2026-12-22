# LAPORAN EVALUASI TEKNIS, ANALISIS SENSITIVITAS, & REKOMENDASI MANAJERIAL
## Sistem Pendukung Keputusan KIP Kuliah Universitas Lembah Dempo (Metode FDSS)

**Mata Kuliah:** Sistem Pendukung Keputusan (MPP215205)  
**Dosen Pengampu:** Idi Hermansyah, S.Kom., M.Kom  
**Program Studi:** S1 Sistem Informasi — Universitas Lembah Dempo 
**Nama:** Alysha Dwi Rahayu
**Prodi:** 2431022 

---

## 1. BAGIAN A: CODE REVIEW, DIAGNOSTIK, & AUDIT ARSITEKTUR SISTEM

### 1.1 Audit Logika Matematis & *Hardcoded Vulnerability*
Pada kode *baseline* (`hitung_fdss_mahakarya` pada Tahap 4 dan `evaluate_applicant` pada `fdss_engine.py`), terdapat implementasi normalisasi linear:

```python
SKOR_MIN, SKOR_MAX = 115.0, 810.0
indeks_fuzzy = float(np.clip((skor - SKOR_MIN) / (SKOR_MAX - SKOR_MIN), 0.0, 1.0))
```

Secara teknis, penggunaan konstanta *hardcoded* tersebut mengandung **3 kerentanan kritis**:
1. **Saturasi dan Pemotongan Skor (*Clipping Distortion*):** Jika Administrator menaikkan bobot `no_kip` dari `100` menjadi `150` di `rules_config.json` atau menambahkan kriteria ke-15 (`Jarak Pusat Kota (KM)` maksimal `+30`), total skor maksimum teoretis bertambah dari `810.0` menjadi `890.0` (atau `840.0` pada konfigurasi standar 15 kriteria). Karena `SKOR_MAX` terkunci pada `810.0`, setiap pendaftar yang melampaui `810.0` akan terpotong menjadi `1.0000` oleh `np.clip(..., 0.0, 1.0)` sehingga kandidat terbaik dengan skor berbeda tidak dapat dibedakan.
2. **Pergeseran Ambang Keputusan (*Threshold Misalignment*):** Jika bobot diturunkan atau diubah oleh Admin, rentang pembagi tetap `695.0`, menyebabkan perubahan skala skor tidak sebanding dengan ambang `fuzzy_membership` (`0.72`, `0.55`, `0.38`).
3. **Ketiadaan Inferensi Fuzzy Sejati:** Normalisasi *Min-Max* hanya melakukan penskalaan *crisp* satu dimensi tanpa kurva fungsi keanggotaan (*membership function*) dan defuzzifikasi.

### 1.2 Rumus Matematis Dinamis `SKOR_MIN` dan `SKOR_MAX` dari `cfg` (`rules_config.json`)
Dengan memetakan seluruh 15 kriteria ke dalam 4 dimensi utama ($C_1, C_2, C_3, C_4$) dan membaca langsung kamus `bk = cfg["bobot_khusus"]`, `bu = cfg["bobot_prioritas_umum"]`, serta faktor pengali `mul = cfg["bobot_pengali_kriteria"]` ($w_{\text{pek}}, w_{\text{peng}}, w_{\text{kartu}}, w_{\text{jarak}}$):

- **Dimensi $C_1$ (Administrasi & Desil DTSEN):**
  $$C_1^{\min} = 0, \qquad C_1^{\max} = bk[\text{aktif\_dtsen}] + \max(bk[\text{desil}]) + \left(bk[\text{no\_kip}] + bk[\text{no\_kks}]\right) \cdot w_{\text{kartu}}$$
- **Dimensi $C_2$ (Kerentanan Ekonomi Orang Tua):**
  $$C_2^{\min} = 2 \cdot bu[P_6] \cdot w_{\text{pek}} + 2 \cdot bu[P_5] \cdot w_{\text{peng}}, \qquad C_2^{\max} = 2 \cdot bu[P_1] \cdot w_{\text{pek}} + 2 \cdot bu[P_1] \cdot w_{\text{peng}}$$
- **Dimensi $C_3$ (Kondisi Fisik Hunian & Sanitasi):**
  $$C_3^{\min} = bu[P_4] + bu[P_4] + bu[P_5] + bu[P_5] + bu[P_4] + bu[P_3], \qquad C_3^{\max} = 6 \cdot bu[P_1]$$
- **Dimensi $C_4$ (Beban Tanggungan, Prestasi, & Jarak Wilayah):**
  $$C_4^{\min} = bu[P_6] + bu[P_5] + bu[P_5] \cdot w_{\text{jarak}}, \qquad C_4^{\max} = bu[P_1] + bu[P_1] + bu[P_1] \cdot w_{\text{jarak}}$$

Sehingga batas total dinamis adalah:
$$\text{SKOR\_MIN}_{\text{dinamis}} = \sum_{k=1}^{4} C_k^{\min}, \qquad \text{SKOR\_MAX}_{\text{dinamis}} = \sum_{k=1}^{4} C_k^{\max}$$

Pada konfigurasi standar 15 kriteria (`w = 1.0`), diperoleh $\text{SKOR\_MIN}_{\text{dinamis}} = 140.0$ dan $\text{SKOR\_MAX}_{\text{dinamis}} = 840.0$. Implementasi ini dituangkan pada fungsi `compute_dynamic_bounds(cfg)` di `fdss_engine.py`.

### 1.3 Evaluasi Ketepatan Metode (FDSS vs. SAW vs. TOPSIS)
1. **Penanganan Ambiguitas Sosial-Ekonomi:** Kriteria seleksi KIP Kuliah seperti batas penghasilan orang tua (*Tidak Berpenghasilan*, *< Rp 1 juta*, *Rp 1–2,5 juta*) dan kondisi fisik rumah di lapangan memiliki sifat samar (*fuzzy*). **SAW** (*Simple Additive Weighting*) bersifat penjumlahan linear *crisp*, sementara **TOPSIS** hanya mengukur jarak Euclidean ke solusi ideal positif/negatif. Keduanya menganggap batas antar-kategori terpisah secara kaku.
2. **Keunggulan Non-Kompensatoris (*Veto Rule*) & Inferensi Multi-Dimensi pada FDSS:** Pada SAW maupun TOPSIS klasik, kandidat dengan Desil tinggi (misalnya Desil 5) tetap bisa memperoleh skor tinggi apabila ditopang kriteria sekunder lain (kompensasi linear penuh). Sebaliknya, arsitektur **FDSS** memadukan aturan *veto* mutlak (`GUGUR ADMINISTRATIF` bagi Desil 5–10) dengan pemetaan 4 dimensi ke kurva keanggotaan *Trapezoidal* (`trapmf`) dan *Triangular* (`trimf`), 81 aturan inferensi Mamdani, serta **Defuzzifikasi Centroid**, sehingga keputusan di zona batas menjadi lebih moderat, transparan, dan adil.

---

## 2. BAGIAN B & C: RINGKASAN PENYEMPURNAAN ENGINE & APLIKASI WEB MULTI-PORTAL

1. **Modul Data Profiling & Data Cleaning (`clean_and_profile_dataset`):** Mendeteksi seluruh sel kosong (`NaN`), membersihkan spasi awal/akhir dan spasi ganda, menormalisasi variasi ejaan lapangan (`"Provensi"` $\rightarrow$ `"Provinsi"`, `"0 M2 "` $\rightarrow$ `"0 M2"`), dan mengisi kolom teks kosong dengan `"Tidak Diketahui"` tanpa menghapus satu pun baris pendaftar.
2. **Penambahan Kriteria Ke-15 (`Jarak Pusat Kota (KM)`):** Rentang 1–60 km untuk konteks wilayah Pagar Alam dan sekitarnya dengan pembobotan berjenjang (`>30 km = P1/30`, `21–30 km = P2/25`, `11–20 km = P3/20`, `5–10 km = P4/15`, `<5 km = P5/10`).
3. **Mesin Inferensi Fuzzy Sejati & Defuzzifikasi Centroid (`fuzzy_inference_4d`):** Menggunakan kurva *Trapezoidal* dan *Triangular* (`scikit-fuzzy` / NumPy) pada 4 dimensi utama ($C_1, C_2, C_3, C_4$) dan defuzzifikasi *Centroid* pada domain $[0.0000, 1.0000]$.
4. **Algoritma Pemeringkatan *Tie-Breaking* (`apply_tie_breaking_ranking`):** Menggunakan `rank(ascending=False, method='min')` berbasis komposit `(Indeks_Fuzzy, Skor_Pakar)` pada kandidat valid, dan memberikan status `GUGUR ADMINISTRATIF` (peringkat `0`) pada Desil 5–10 tanpa merusak urutan peringkat valid.
5. **Aplikasi Web Streamlit 4 Multi-Portal & SQLite WAL Mode (`app.py`):**
   - **Portal Publik & Transparansi Hasil:** Menampilkan statistik pendaftar, 8 grafik analitik otomatis, serta pencarian status berdasarkan `No_Pendaftaran` dengan penyamaran NIK (`mask_nik`).
   - **Portal Calon Pendaftar KIP:** Registrasi mandiri dan pembaruan profil 15 kriteria dengan kalkulasi *real-time* dan penyimpanan langsung ke SQLite.
   - **Portal Operator Seleksi:** Verifikasi berkas, import massal Excel dengan *auto-cleaning*, nominasi ke `calon_penerima`, dan **Simulasi What-If Analysis** interaktif (*slider* ambang `fuzzy_membership` dan kuota target secara *real-time*).
   - **Portal Administrator Utama:** Editor visual bobot `rules_config.json` dengan pratinjau `SKOR_MIN/MAX` dinamis, mekanisme *auto-backup* ke folder `05_SISTEM_UPDATE_AMAN`, tombol **Batch Re-Evaluation** ke `hasil_evaluasi_fdss` dengan pencatatan *timestamp*, serta penetapan SK ke tabel `penetapan_final`.

---

## 3. BAGIAN D: RANCANGAN ANALISIS SENSITIVITAS & KOMPARASI LINTAS METODE

Pada Notebook Google Colab (`UAS_Capstone_FDSS_KIP_Unived_[NIM]_[Nama].ipynb`), Bagian D mengeksekusi pengujian komprehensif pada dataset yang sama:

### 3.1 Pengujian 3 Skenario Analisis Sensitivitas
1. **Skenario 1 (*Baseline*):** Konfigurasi bobot standar sesuai `rules_config.json` (seluruh pengali = `1.0`, `SKOR_MIN = 140.0`, `SKOR_MAX = 840.0`).
2. **Skenario 2 (*Afirmasi Ekonomi Ekstrem*):** Menaikkan bobot kriteria Pekerjaan & Penghasilan Orang Tua sebesar `+50%` (`w_pek = 1.5, w_peng = 1.5`) dan menurunkan bobot Kartu Khusus (`no_kip`, `no_kks`) sebesar `-30%` (`w_kartu = 0.7`).
3. **Skenario 3 (*Afirmasi Wilayah Pelosok*):** Menaikkan bobot kriteria `Jarak Pusat Kota (KM)` sebesar `+100%` (`w_jarak = 2.0`).

Keluaran pada notebook menghasilkan tabel perbandingan **Top-10 Kandidat Terbaik**, nilai **Korelasi Peringkat Spearman ($\rho$)** untuk mengukur *robustness* antar-skenario, serta grafik pergeseran peringkat dan perbandingan indeks fuzzy yang diekspor ke `03_HASIL_ANALISIS_COLAB/Grafik_Analisis_Sensitivitas_FDSS.png`.

### 3.2 Komparasi Lintas Metode (FDSS vs. SAW Klasik)
Implementasi fungsi `compute_saw_scores(df, cfg)` membandingkan daftar Top-10 FDSS dengan Top-10 SAW klasik. Fenomena **pergeseran peringkat (*rank reversal*)** teridentifikasi secara analitis karena dua mekanisme utama:
1. **Efek Kompensasi Linear pada SAW vs. Keseimbangan Multi-Dimensi FDSS:** Pada SAW, nilai tinggi di kriteria sekunder (prestasi nasional, jumlah tanggungan besar, dan jarak terjauh) dijumlahkan secara linear sehingga mampu menutupi kelemahan pada dimensi ekonomi/kartu bantuan. Pada FDSS, kurva *trapmf/trimf* dan aturan agregasi 4 dimensi mencegah dominasi sepihak satu sub-kriteria dan memberi bobot proporsional pada kesesuaian seluruh profil keluarga.
2. **Perlindungan Aturan Veto (*Non-Compensatory Filtering*):** SAW klasik tetap memberi nilai positif bagi pendaftar Desil 5 ke atas apabila tidak dipotong secara manual, sedangkan FDSS secara tegas mengklasifikasikan Desil 5–10 sebagai `GUGUR ADMINISTRATIF` agar kuota tepat sasaran.

*(Jalankan sel Bagian D di Google Colab untuk menampilkan angka eksak Top-10, koefisien $\rho$ Spearman, dan pasangan kandidat rank-reversal spesifik dari hasil eksekusi dataset aktual/simulasi.)*

---

## 4. EXECUTIVE SUMMARY & REKOMENDASI AKHIR UNTUK PIMPINAN UNIVERSITAS LEMBAH DEMPO

**Kepada Yth.**  
**Rektor & Wakil Rektor Bidang Kemahasiswaan**  
**Universitas Lembah Dempo**

Berdasarkan hasil audit kode, penyempurnaan mesin inferensi *Fuzzy Decision Support System* (FDSS) berbasis 15 kriteria dengan penambahan dimensi afirmasi wilayah Pagar Alam dan sekitarnya (`Jarak Pusat Kota (KM)`), serta evaluasi sensitivitas dan komparasi lintas metode terhadap *Simple Additive Weighting* (SAW), kami merekomendasikan langkah kebijakan strategis bagi tata kelola seleksi KIP Kuliah Universitas Lembah Dempo Tahun 2026 sebagai berikut. Pertama, **penetapan kuota optimal penerima KIP Kuliah** hendaknya diprioritaskan secara berurutan mulai dari klaster kandidat berstatus **`SANGAT LAYAK`** ($\mu \ge 0.72$) sebagai penerima utama tanpa keraguan (*high-confidence tier*), diikuti kandidat peringkat teratas pada klaster **`LAYAK`** ($\mu \ge 0.55$) hingga memenuhi batas kuota institusi yang tersedia. Penggunaan algoritma *tie-breaking* berbasis `(Indeks_Fuzzy, Skor_Pakar)` menjamin bahwa pemeringkatan hingga batas akhir kuota tetap adil, objektif, dan bebas dari bias skor kembar.

Kedua, **kebijakan verifikasi faktual lapangan (visitasi rumah/wawancara terverifikasi)** perlu difokuskan secara selektif kepada kandidat yang berada di zona abu-abu, yaitu kategori **`DIPERTIMBANGKAN`** ($0.38 \le \mu < 0.55$). Kelompok ini umumnya merupakan calon mahasiswa yang berada di perbatasan ambang batas ekonomi atau memiliki profil gabungan antara ketiadaan kartu KIP/KKS dengan beban tanggungan maupun jarak tempat tinggal dari pusat kota yang jauh. Dengan memfokuskan sumber daya Tim Operator Kemahasiswaan hanya pada klaster zona abu-abu ini (dibandingkan memeriksa seluruh pendaftar secara seragam), universitas dapat menekan biaya dan waktu verifikasi lapangan sekaligus meminimalkan kesalahan inklusi maupun eksklusi sebelum daftar nominasi disahkan ke tabel `calon_penerima`.

Ketiga, **pemanfaatan fitur *Simulasi What-If Analysis* dan kalibrasi bobot dinamis** pada sistem multi-portal Streamlit harus dijadikan standar sebelum penerbitan Surat Keputusan (SK) Rektor melalui tabel `penetapan_final`. Ketika kebijakan pemerintah atau pimpinan daerah menuntut afirmasi lebih kuat bagi pendaftar dari kecamatan pelosok atau keluarga rentan non-pemegang kartu bantuan, Administrator cukup menyesuaikan parameter di `rules_config.json` yang secara otomatis mencadangkan konfigurasi dan basis data ke folder `05_SISTEM_UPDATE_AMAN`, lalu mengeksekusi *Batch Re-Evaluation* tanpa mengganggu data pendaftar yang sudah masuk. Akhirnya, perlindungan privasi berupa penyamaran NIK di portal publik menjamin kepatuhan terhadap prinsip transparansi informasi sekaligus keamanan data pribadi mahasiswa Universitas Lembah Dempo.
