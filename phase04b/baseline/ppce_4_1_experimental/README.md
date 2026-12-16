# MaddipStudio PPCE 4.1 — Experimental checkpoint
Status: LULUS berdasarkan persetujuan pengguna, 16 Desember 2026.
Modul terpisah; tidak mengubah skill final atau modul lama.

## Metode
Original Glyph Preservation, lapisan tipografi independen, supersampling 8x,
registrasi relatif terhadap garis fuchsia pertama, downsampling OpenCV INTER_AREA
sekali, dan verifikasi per-piksel di luar mask. Tidak ada regenerasi AI.
## Reproduksi
Gunakan Python dengan numpy, Pillow, scipy, dan opencv-python-headless.
Alternatif: native OpenCV 4.10 Linux dengan libopencv_core.so.410 dan
libopencv_imgproc.so.410; jalur ini yang sudah diuji.
Jalankan `python run_ppce41.py`. Input regresi terlampir dalam fixtures/.
Output: foto Hero, detail sepatu, dan layer RGBA branding.
## Batas
Ini checkpoint spesifik untuk pasangan foto regresi yang disetujui. Koordinat,
mask, dan estimasi perspektif harus dikalibrasi ulang pada produk baru.
Skrip menolak input dengan hash berbeda untuk mencegah koreksi salah lokasi.
Ketajaman huruf dibatasi resolusi asli, meskipun pengguna menyetujui hasil 4.1.
Belum diintegrasikan ke produksi otomatis atau skill final.
