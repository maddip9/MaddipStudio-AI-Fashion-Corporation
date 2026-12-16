# PPCE 5.0 — Audit desain pra-implementasi
Tanggal: 16 Desember 2026
Status: rancangan layak dikembangkan setelah mempersempit cakupan. Belum ada implementasi atau hasil uji baru. Skill final dan baseline PPCE 4.1 tidak diubah.

## Bukti yang tersedia
PPCE 4.1 lulus persetujuan pengguna pada Hero dan Alternative Test 02. Hero 864/1.330.176 piksel diubah; Alternative 1.002/1.573.352. Script sebelumnya menguji nol perubahan di luar mask. Audit ini tidak mengukur kinerja deteksi otomatis PPCE 5.0.

## Risiko dan mitigasi
| Risiko | Dampak | Mitigasi sebelum implementasi |
|---|---|---|
| Anchor berulang (tiga garis sepatu, jahitan paralel, motif kain) | Pencocokan salah tetapi residual kecil | Label landmark semantik, periksa urutan dan sisi, uji pembanding independen, bandingkan kandidat; ambigu = guided |
| Gambar AI mengubah konstruksi/geometri produk | Logo dipetakan ke produk yang sudah berbeda | Product Structure Gate sebelum PPCE; jika struktur salah, hentikan: modul branding tidak memperbaiki produk |
| Sumber dan target menampilkan sisi berbeda atau logo terhalang | Logo muncul pada bagian yang salah | Visibility & Side Guard, jangan mirror branding atau menempel detail di atas oklusi |
| Titik acuan terlalu berdekatan/segari atau seluruhnya di satu sisi | Transformasi tak stabil atau ekstrapolasi pada logo | Titik tersebar di sekitar ROI, cek kondisi numerik, local Jacobian, batas scale/orientation, residual titik cek terpisah |
| Homography pada kain melengkung atau suede tidak planar | Huruf melengkung palsu atau terdistorsi | Awal hanya bidang lokal mendekati planar; gunakan model paling sederhana; nonplanar wajib guided atau stop; piecewise warping tahap lanjutan |
| Resolusi rendah dan blur asli | Tulisan tetap tidak terbaca setelah 8× | Source Quality Gate, preview pada resolusi native; 8× hanya memperhalus sampling, tidak menciptakan informasi |
| Ekstraksi alpha menghilangkan glyph tipis atau membawa warna kain | Logo rusak atau halo | Preview layer alpha, periksa ruang dalam huruf, warna dan tepi, simpan ekstraksi referensi terpisah |
| Inpainting mengaburkan jahitan atau menyisakan logo lama | Hasil retouch terlihat dan fidelity gagal | Protection mask disetujui sebelum edit, old-brand mask terpisah, larang overlap jahitan, inspeksi residual dan tekstur, rollback |
| Pixel-lock menjadi tautologi jika mask digambar setelah edit | Klaim 0 perubahan di luar mask tidak bermakna | Bekukan union mask sebelum komposit, hash mask, batas area, protected mask independen, tes selisih RGB terhadap original |
| Metric residual 0,15 tinggi glyph terlalu sempit pada detail beberapa piksel | False reject/false accept | Jadikan angka hipotesis saja; nilai median + galat maksimum pada held-out points, definisikan toleransi berdasarkan anotasi dan ukuran fisik lokal, kalibrasi memakai data terpisah |
| Warna/pencahayaan lintas foto | Gold/pink tidak natural atau warna merk berubah | Estimasi cahaya dari area bahan lokal, jaga warna relatif dan jangan ubah nonbranding |
| Smart Click tidak menyediakan koordinat sentuhan langsung | Input pengguna tidak reliable | Guided: pilihan anchor bernomor atau upload anotasi; tool Gradio/Colab opsional nanti jika dibutuhkan |
| Retry tanpa batas atau revisi bertumpuk | Degradasi detail, waktu terbuang | Maksimum awal 2 kandidat otomatis per region, setiap koreksi dari foto asli, rollback; angka merupakan batas kerja yang dapat disetel |
| Confidence score palsu | Auto-approval tanpa dasar | HIGH/REVIEW/STOP sebagai keputusan aturan, bukan probabilitas; final QC manusia wajib |

## Arsitektur yang diperbaiki: PPCE 5.0-G (Guided-first)
1. Manifest + provenance (hash dan product/shot/region).
2. Product Structure Gate, Source Visibility & Quality Gate.
3. Auto-propose landmark jika fitur lokal tersedia; tidak auto-accept.
4. Guided Anchor Lock (pencocokan semantik, posisi, urutan; pilih titik cek terpisah).
5. Geometry Gate (similarity/affine dulu, homography lokal jika cukup dukungan).
6. Mask Lock (old-brand, destination, protected features; simpan hash sebelum komposit).
7. Patch transfer, 8× sampling, single downsampling, restore sumber tekstur lokal.
8. Verify residual, piksel di luar mask tepat nol, preview detail native dan cukup besar.
9. Smart Click QC: Approve / revise anchor / change mask / request reference / rollback.

## Tahapan eksperimen (usulan)
- 5.0-G Guided Calibration: struktur lurus atau bidang lokal datar, anchor input manual atau kandidat yang dipilih. Jalankan di CPU.
- 5.1 Adaptive Candidate Detection: pencarian fitur/landmark dan prior semantik; tidak mengganti guided jika ambigu.
- 5.2 Nonplanar Extension: opsional setelah data cukup, uji piecewise mapping dan oklusi. Jangan menjadi syarat final skill.

## Uji penerimaan sebelum integrasi
A. Reproduksi Test 02 tanpa mengubah baseline approved. Bandingkan kualitas visual, area selisih, residual titik cek dan waktu.
B. Warping sintetis dengan transformasi ground truth (rotasi, scale, affine, perspective) untuk isolasi kesalahan geometri, bukan bukti kemampuan foto real.
C. Holdout produk baru: satu logo cetak datar, satu bordir, satu label kecil; masing-masing minimal dua pose/perspektif. Data ini belum tersedia; jangan menyebut akurasi.
D. Negative tests: stripe salah urutan, motif berulang, sisi salah, lipatan, occlusion, referensi blur, mask menyentuh jahitan, gambar berbeda produk. Harus stop/review sebelum apply.
E. Simpan tiap kasus: input asli, anchor dan anchor cek independen, mask, transform, versi, runtime CPU, output, pixel diff, persetujuan pengguna. Laporkan false accept, false reject, guided intervention, dan keberhasilan per kategori; jangan gabungkan kasus lama dan holdout seolah independen.
F. Hard fail: satu piksel berubah di luar mask yang dibekukan; label salah/terbalik; oklusi; detail dibuat tanpa sumber; protected mask terlanggar. Tidak boleh mengganti approved output.

## Putusan
Rancangan PPCE 5.0 belum siap sebagai otomatisasi universal. Layak sebagai prototipe guided-first setelah gate ditambahkan. Tidak perlu GPU T4 atau API berbayar untuk metode piksel ini. Semua modul lama dan skill final tetap tidak berubah. Tidak ada foto atau kode implementasi baru pada audit ini.
