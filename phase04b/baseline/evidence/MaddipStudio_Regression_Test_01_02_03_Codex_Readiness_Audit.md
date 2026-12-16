# MaddipStudio — audit Regression Test 01–03 dan kesiapan Codex
Tanggal: 16 Desember 2026
Status: 12/12 keluaran akhir disetujui pengguna. SIAP untuk audit/integrasi eksperimen di Codex, BELUM siap untuk rilis skill final atau otomatisasi produksi penuh.
Tidak ada perubahan skill final, baseline PPCE4.1, kode PPCE5.0-G atau paket eksperimen lama dalam audit ini.

## 1. Hasil produksi
| Tahap | Test 01 Workwear | Test 02 Urban Olive | Test 03 Urban Olive repeatability |
|---|---|---|---|
| Hero | Disetujui setelah revisi denim/saku | Disetujui setelah PPCE4.1 | Coastal Seawall, disetujui; PPCE5.0-G STOP karena galat anchor |
| Creative Editorial | Industrial laundromat, disetujui | Retro Bowling, disetujui | Letterpress Studio, disetujui setelah PPCE5.0-G |
| Alternative | Basketball court, disetujui | Brutalist Blue Hour, disetujui setelah PPCE4.1 | After Dark Tennis Club, disetujui setelah PPCE5.0-G |
| Flat Lay | Industrial metal, disetujui | Ivory Terrazzo, disetujui | Warm Cork Atelier, disetujui; PPCE tidak digunakan |

Persetujuan pengguna atas 12 hasil akhir bukan akurasi objektif 100%, bukan first-pass success rate. Test 01 berdasarkan riwayat persetujuan dan laporan sebelumnya, tidak diaudit ulang seluruh pikselnya. Test 02–03 memakai produk yang sama: hanya dua outfit berbeda dalam cakupan 3 regression test. Hasil individual, tidak kolase, 4 per seri. Tiga foto model menggunakan identitas konsisten secara visual; flat lay tanpa manusia. Beberapa hasil perlu revisi branding atau tekstur. Ukuran 941×1672 mendekati 9:16 (selisih rasio relatif 0,0532%); bukan persis 9:16. Untuk rilis, tetapkan export exact-ratio sebagai tahap terpisah sebelum pixel-lock atau berdasarkan persetujuan crop.

## 2. Bukti teknis PPCE
| Versi/case | Piksel diubah | Piksel sama | Outside locked mask | Status |
|---|---:|---:|---:|---|
| 4.1 Test02 Hero | 864 | 99,935046% | 0 pada uji sebelumnya | Approved |
| 4.1 Test02 Alternative | 1.002 | 99,936314% | 0 pada uji sebelumnya | Approved |
| 5.0-G Test02 Hero candidate | 719 | 99,945947% | 0 | Approved eksperimen |
| 5.0-G Test02 Alternative candidate | 711 | 99,954810% | 0 | Approved eksperimen |
| 5.0-G Test03 Editorial | 650 | 99,958687% | 0 | Approved |
| 5.0-G Test03 Alternative | 551 | 99,964979% | 0 | Approved |

Audit ulang membaca 4 candidate PNG PPCE5.0-G dan target asli: jumlah piksel berbeda cocok dengan report; mask hash valid, outside mask=0, protected mask=0 untuk semuanya. Angka persentase adalah pixel preservation, bukan ketepatan bentuk logo. Baseline Hero PPCE4.1 SHA256 cocok dengan manifest; kedua ZIP lolos pemeriksaan integritas. Saved test suite 17/17 lulus (3 geometri sintetis, 2 real, 12 skenario STOP), bukan 17 produk baru. Test03 memberi 2 koreksi real tambahan dan 1 STOP real pada Hero (galat titik cek > toleransi), STOP berhasil direproduksi saat audit. Flat lay tidak dikoreksi. Anchor dipilih/diukur terpandu; belum deteksi semantik otomatis, matte gold/pink khusus referensi sepatu, belum diuji pada bordir/kaos/tas. Hasil PPCE5.0-G menggunakan OpenCV native C API di lingkungan ini; Python cv2 fallback disediakan tetapi belum diuji dalam lingkungan sekarang. PNG lossless dan CPU; tidak perlu paid API atau T4 untuk PPCE.

## 3. Kesiapan modul
Kelas: A = komponen/fitur terbukti di lingkup pengujian; B = workflow/protokol visual terbukti terpandu, perlu implementasi/test formal; C = eksperimen/opsi belum terbukti.
| Modul | Kelas | Catatan integrasi |
|---|---|---|
| Adaptive Visual Library 1000 | A | JSON: 1000 ID dan deskripsi unik normalize strip/casefold; semantik belum teruji. Schema validator dan selector reproducible diperlukan. |
| Anti-Repetition Engine | B | 3 seri menunjukkan variasi konsep; ledger anti-repeat dan scoring antarproduk perlu kode. |
| Visual Contrast Engine | B | Perbedaan lokasi/cahaya/komposisi nyata; belum otomatis. |
| Expression Diversity Control | B | Test03 neutral/laugh/nonchalant lebih variatif; evaluasi manusia. |
| Model Identity Lock | B | Konsisten visual, tidak ada pengenal biometrik otomatis atau jaminan piksel. |
| Product DNA / Multi-Layer Lock / PFE 2.1 | B | Spesifikasi produk, struktur/material/branding; belum manifest unified & validator. |
| Texture Fidelity Guard 2.0 | B | Perbaikan denim berhasil melalui iterasi, belum detektor universal. |
| Typography Guard 2.0 | B | Instruksi generatif tidak menjamin tipografi; fallback PPCE. |
| PPCE 4.1 | A | Backup approved kalibrasi input-spesifik. |
| PPCE 5.0-G | A (terbatas) | Guided anchor, geometry, mask protection, CPU test. Jangan klaim auto branding universal. |
| PPCE 5.1/5.2 | C | Auto semantic candidate dan nonplanar belum diimplementasi. |
| Fidelity Inspector | B | Pemeriksaan visual pengguna + statistik piksel untuk PPCE. Bukan AI detektor otomatis. |
| Reference Reset / Context Isolation | B/C | Reset sebagai protokol; isolasi eksekusi penuh belum terbukti. |
| Single Frame / Flat Lay Isolation | B | Semua hasil akhir diterima individual dan flat lay sesuai; gate format file dapat diotomasi. |
| Sequential manual / Two-stage / Selective Revision | B | Berfungsi dengan persetujuan pengguna; tombol historis bukan API/pipeline autonom. |
| Automatic Sequential / Auto Retry / One-click autonomous | C | Tidak stabil/belum teruji; jangan menjadi default. |
| Smart Click | B | Persetujuan/pemilihan manusia, bukan validasi mesin. |
| Strict QC Gate | A pada PPCE; B global | Gate teknis pixel/geometry teruji; QC visual harus manual. |
| Colab T4 / ComfyUI / FLUX | C / opsi | Tidak menjadi syarat GPT-only; jangan dipasang otomatis. |
| Couple outfit | Di luar scope | Modul tersendiri di masa depan, bukan skill individual. |

## 4. Rekomendasi integrasi Codex (belum dieksekusi)
Mulai dari repository privat atau workspace lokal Codex dengan staging branch; jangan ubah skill final V2.1. Pisahkan:
- library/ (AVL JSON dan schema + unit tests)
- product_dna/ (manifest dan validator sumber, shot ID dan referensi)
- ppce/ (PPCE4.1 archived, PPCE5.0-G engine, config yang terpisah dan backend CPU)
- qc/ (pixel-lock, format/exact-aspect, provenance, gate state machine)
- tests/ (fixture regresi yang diizinkan, test positive/negative, holdout produk berbeda)
- workflow/ (approval-driven stage machine 1→2→3→4; setiap stage menyimpan status, rollback, no overwrite)
- docs/ (guide operator, diagram, limitations, version log, audit)
- skill_draft/ (draft instruksi integrasi, belum pasang)

Gate per stage: DRAFT → TECHNICAL_PASS / REVIEW / STOP → USER_APPROVED → NEXT; tidak ada auto-approve kalau hasil visual meragukan. Simpan manifest sumber, hash, file output lossless, mask, review flags dan persetujuan. Shot IDs terpisah, source reset per product. Usulkan export 1080×1920 pada tahap sebelum koreksi pixel atau secara eksplisit setelah QC, bukan resize diam-diam.

Codex tahap 1: inventaris, kunci baseline, tests di CPU, dry run/mock tanpa API; cek dependency pinning, portability cv2, error handling JSON, idempotensi, file collision, privacy/fixtures, retry & rollback. Tahap 2: unit test selector/manifest/QC state machine; jangan klaim auto QC visual. Tahap 3: holdout produk baru dengan cetak/bordir/label, uji wrong-side/occlusion/no anchor; jangan menganggap Test03 sebagai holdout produk. Tahap 4: integrasi draft dan jalankan uji regresi terpisah; final release/handoff hanya atas persetujuan pengguna.

## 5. Keputusan
GO: Codex audit, refactor, staging, mock tests dan penyatuan modul eksperimental terpisah. NO-GO: instalasi skill final, live API, public publish, autoproduction full tanpa persetujuan dan validasi lebih luas. ChatGPT tetap image generator + Creative Direction + Visual QC; Codex adalah engineering/testing/packaging. Tidak perlu paid API atau GPU untuk audit ini. Tidak dilakukan upload ke GitHub maupun integrasi Codex di audit ini.
