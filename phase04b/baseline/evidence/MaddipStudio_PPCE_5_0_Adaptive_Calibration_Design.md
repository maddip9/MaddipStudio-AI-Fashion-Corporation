# MaddipStudio PPCE 5.0 — Adaptive Branding Calibration Engine
Status: RANCANGAN EKSPERIMEN, belum diimplementasikan atau diuji.
Baseline tidak berubah: PPCE 4.1 approved pada Test 02; skill final tidak diubah.

## Tujuan
Kalibrasikan ulang branding dari foto produk asli untuk masing-masing foto target, tanpa mengganti bentuk huruf, tanpa regenerasi AI, tanpa perubahan piksel di luar mask yang disetujui. Bekerja dengan Python, NumPy, OpenCV, Pillow di CPU; SciPy opsional. Tidak memerlukan layanan AI lain, GPU, atau API berbayar. Bukan jaminan semua branding dapat dikoreksi.

## Alur
1. Product DNA / source provenance: product_id, SHA-256 file referensi dan target, sisi/region produk, jenis logo, apakah terlihat, warna, orientasi, batas area asli, resolusi dan oklusi.
2. Candidate detector: ROI produk dari inspeksi visual atau matching lokal OpenCV; cari landmark fisik (tepi garis, jahitan, sudut saku, tepi label, panel bahan). ORB/SIFT dan pencocokan fitur opsional untuk tekstur yang cukup, bukan deteksi universal. Jangan menjadikan logo yang salah pada target sebagai anchor registrasi.
3. Anchor verification: pasangkan titik sumber dan target pada bagian fisik yang sama, tetapkan sisi produk, cek keterlihatan. Persetujuan pengguna untuk anchor ambigu. Titik distribusi cukup, tidak nyaris segaris. Jika foto target memperlihatkan sisi berbeda, tidak menyalin logo ke sana.
4. Geometry selection: similarity (min. 2 pasangan berbeda; validasi dengan titik tambahan), affine (min. 3 nonkolinear; validasi tambahan), homography planar (min. 4 nonkolinear; utamakan 6+ dan pasangan tersebar untuk validasi); RANSAC hanya jika kecocokan redundan. Pilih model paling sederhana yang memenuhi galat dan struktur. Permukaan melengkung/berlipat: pemetaan lokal per segmen dengan titik tambahan, atau stop. Tolak transformasi degenerat, terbalik, salah sisi, di luar ROI.
5. Original Glyph Extraction: alpha dari patch asli, bukan font generatif/OCR reconstruction. Ambil tekstur yang menyatu dengan bordir/label bila perlu; transparansi dan pencahayaan adaptif; jangan menghapus lubang/ruang huruf. OCR hanya alat bantu opsional, bukan sumber tulisan. Bahan sumber tidak cukup tajam: minta close-up, jangan membuat detail baru.
6. Local Erase & Composite: pisahkan mask logo lama dan mask tujuan; jangan melintasi jahitan/garis/oklusi. Inpainting/patch transfer terbatas. Supersampling 8x pada ROI untuk transformasi glyph asli, satu downsampling area, alpha premultiplied; pertahankan label yang terlihat sebagian dan jangan mengarang yang terhalang.
7. Strict QC: cek source hash, target hash, bounds, arah, posisi relatif landmark, ukuran, distorsi, warna, halo, sisa logo lama, oklusi, keterbacaan native; bandingkan piksel di luar union mask, delta count harus nol; simpan PNG lossless tanpa resize global. Semua calon hasil masih perlu persetujuan visual.
8. Export: output individual dan crop QC terpisah, manifest kalibrasi, QA report, rollback ke target asli.

## Tiga jalur eksekusi
AUTO CANDIDATE: ROI dan pasangan anchor masuk akal, cukup titik uji dan area aman; tampilkan kandidat koreksi untuk QC.
GUIDED: kecocokan tidak cukup atau bidang melengkung; pengguna memilih kandidat landmark bernomor atau memberi anotasi screenshot. Tidak mengklaim Smart Click dapat membaca koordinat sentuhan gambar secara otomatis; tombol hanya mengirim perintah/opsi.
STOP / REQUEST REF: resolusi buruk, logo terhalang, sumber yang salah, tidak ada kesesuaian sisi, titik ambigu atau mask berisiko. Jangan tempel paksa, jangan regenerasi.

## Skema manifest per foto (usulan)
- product_id, shot_id, source_sha256, target_sha256, brand_region_id
- source_roi, target_roi, product_side, surface_type, occlusion_regions
- anchor_pairs (id, source_xy, target_xy, provenance, visible, confidence_flags)
- transform_type, matrix, independently_checked_anchors, residual_px
- old_logo_mask, destination_mask, supersampling=8, blend_method
- gates: geometry, fidelity, pixel_lock, visual_review, user_approval
- status: proposed / candidate / review_required / rejected / approved
- output_sha256, rollback_original, version

## QC gate (parameter awal untuk uji, bukan angka teruji)
- Hard fail: piksel di luar mask berubah satu saja; sumber/target salah; orientasi atau sisi keliru; transformasi singular/refleksi tak diizinkan; mask melintasi fitur terlindungi; logo rekaan; oklusi tak terjaga.
- Geometry: evaluasi residual titik cek yang tidak dipakai fitting, normalized_error = median(residual_px) / max(1, tinggi glyph target). Target usulan <=0,15 untuk kandidat auto, >0,15 untuk review; batas ini harus dikalibrasi melalui data baru. Galat kecil dari titik fitting saja bukan bukti benar.
- Readability: periksa ukuran native, tidak mengklaim supersampling menambah informasi; jika tinggi huruf hanya beberapa piksel, flag review dan minta resolusi lebih baik bila esensial.
- Confidence berupa kategori HIGH / REVIEW / STOP dari gate, bukan probabilitas atau skor akurasi fiktif.
- Final approval hanya setelah pengguna lolos QC.

## Regression plan
1. Ulangi Hero dan Alternative Test 02 dengan baseline PPCE 4.1; bandingkan dengan hasil yang disetujui (bukan wajib identik jika kalibrasi baru berbeda, tetapi tidak boleh lebih buruk secara visual).
2. Holdout: produk baru dengan logo cetak datar, bordir, label kecil; variasi rotasi, skala, perspektif, oklusi; semua memakai foto sumber asli yang valid.
3. Negative cases: logo tak visible, sisi keliru, resolusi rendah, tidak ada anchor, overlap jahitan; sistem harus menolak atau meminta review.
4. Catat keberhasilan auto/guided, waktu CPU, jumlah anchor tervalidasi, residual, perubahan luar mask, persetujuan QC; jangan menyebut angka keberhasilan sebelum uji.
5. Setelah uji, pertimbangkan integrasi hanya atas perintah pengguna. PPCE 4.1, semua histori modul, serta skill final tetap tidak diubah.
