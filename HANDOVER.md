# Phase 04-F.4 — Baseline migration handover

Repositori `maddip9/MaddipStudio-AI-Fashion-Corporation` memakai branch `migration/phase04f-baseline` untuk staging. Status terstruktur tersedia di [DEVELOPMENT_STATE.json](DEVELOPMENT_STATE.json). Gunakan SHA commit yang dilaporkan pemilik saat membuka sesi serah terima.

## Sumber dan integritas

- SHA-256 ZIP gabungan dari tiga pecahan cocok dengan nilai yang diberikan pemilik, `10c63d9964fd5b02aff515ee105c21a3c02f79aa7ad1ec84371a6d84a70c7f70`. Pemeriksaan CRC ZIP lulus.
- Keenam ZIP asli ada di `migration/packages/`. Hash, ukuran, dan CRC cocok dengan [manifest migrasi](migration/MIGRATION_MANIFEST.json). [Catatan handover sumber](migration/source/HANDOVER.md) dipertahankan sebagai arsip.
- `phase04b/` mempertahankan struktur dan isi paket integrasi. Seluruh 107 file cocok dengan [manifest baseline](phase04b/BASELINE_SHA256.json). [Inventaris modul](phase04b/audit/module_inventory.json) mencatat 27 ID unik, dan pustaka AVL memuat 1.000 entri dengan ID unik di 10 kategori.
- Paket integrasi menyimpan PPCE 4.1, PPCE 5.0-G, Core Engine, Smart Click dan Strict QC. Arsip asli menyimpan bukti Phase 01–04-E, termasuk checkpoint Phase 04C1 dan ekspor Regression04 yang telah disetujui.

## Validasi lokal

Dari root checkout, gunakan Python 3.12 dengan Pillow, NumPy, SciPy, dan pustaka OpenCV native yang tersedia di mesin validasi.

```sh
(cd phase04b && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py')
```

Sebanyak 50 tes Core Engine dan HTTP Smart Click lulus. Pada salinan checkpoint, SQLite lulus `PRAGMA integrity_check`, Smart Click mengembalikan HTTP 200 dan menampilkan 4/4 status disetujui, dan hash keempat PNG hasil ekspor cocok dengan manifest Regression04. Validasi ini menggunakan CPU lokal. Bukti replay Phase 01 dan persetujuan visual terdahulu disimpan; QC visual seluler tetap tertunda.

## Cross-Account Handover Test

1. Pemilik menyediakan akses privat pada commit migrasi kepada akun kedua. Gunakan checkout bersih pada commit tersebut.
2. Dari root checkout, jalankan pemeriksaan manifest berikut. Hasil yang diharapkan adalah enam arsip dan 107 file baseline lulus.

   ```sh
   python3 - <<'PY'
   from pathlib import Path
   from zipfile import ZipFile
   import hashlib
   import json

   migration = Path('migration')
   packages = json.loads((migration / 'MIGRATION_MANIFEST.json').read_text())
   assert len(packages) == 6
   for name, record in packages.items():
       path = migration / 'packages' / name
       assert path.stat().st_size == record['bytes'], name
       with path.open('rb') as source:
           assert hashlib.file_digest(source, 'sha256').hexdigest() == record['sha256'], name
       with ZipFile(path) as package:
           assert package.testzip() is None, name

   phase = Path('phase04b')
   baseline = phase / 'baseline'
   files = json.loads((phase / 'BASELINE_SHA256.json').read_text())
   assert len(files) == 107
   assert {p.relative_to(baseline).as_posix() for p in baseline.rglob('*') if p.is_file()} == set(files)
   for name, expected in files.items():
       with (baseline / name).open('rb') as source:
           assert hashlib.file_digest(source, 'sha256').hexdigest() == expected, name
   print('6 packages and 107 baseline files verified')
   PY
   ```

3. Ekstrak arsip `MaddipStudio_Phase04C1_Checkpoint.zip` ke direktori kerja privat baru di luar checkout. Gunakan salinan `production.sqlite` dan nilai `run` dari `status.json` untuk menjalankan Smart Click lokal.

   ```sh
   cd phase04b
   python3 smart_click_web.py --db /path/to/private/production.sqlite --run 08ede133c2ad4202b7584adcdd327507
   ```

4. Periksa status empat foto pada Smart Click. Ekspor empat PNG dan cocokkan SHA-256 masing-masing dengan `manifest.json` dalam arsip Regression04. Catat SHA commit, hasil verifikasi, dan hasil akun kedua. Tahap akun kedua selesai setelah pengujian dilakukan dari akses privat yang disetujui pemilik.

Lihat [COLLABORATION.md](COLLABORATION.md) untuk aturan perubahan, privasi, dan persetujuan.
