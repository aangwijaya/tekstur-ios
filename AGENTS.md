# AGENTS.md — tekstur-ios

Aturan kerja untuk setiap Coding Agent di repo ini. Claude Code membacanya lewat `CLAUDE.md`.

Tekstur adalah aplikasi iPhone untuk mencoba lipstik di foto wajah sendiri sebelum membeli. Rencana, glosarium, dan ADR ada di repo `aangwijaya/tekstur`, yang di laptop pengembang adalah folder induk repo ini (`../GLOSSARY.md`, `../docs/`). Pakai istilah dari glosarium itu persis di kode, komentar, dan dokumen.

## Status

Tahap 1: Uji Warna (`uji-warna/`). Kode aplikasi belum dimulai, dan baru dimulai setelah Uji Warna lulus.

## Aturan

- **Repo ini publik.** Jangan pernah memasukkan foto orang, data Katalog (warna hasil ukur dari produk nyata), secret, atau isi rencana bisnis.
- Foto wajah pengguna hanya diproses dan disimpan di iPhone. Tidak ada upload dan tidak ada akun.
- Warna dihitung dengan rumus dari data Shade. Tidak ada AI generatif yang menggambar ulang foto.
- Urutan Shade Mirip hanya dari kedekatan warna. Tidak ada jalur untuk menaikkan merek tertentu.
- Inti (rumus warna, Shade Mirip, Katalog) hanya memakai Swift dan Foundation, supaya bisa diuji di Linux. Tampilan (SwiftUI, kamera, Vision) dipisah dari inti.

## Cara kerja

- Kerja harian di `dev`. `main` hanya berubah lewat rilis yang di-merge oleh Human. Coding Agent tidak pernah me-merge.
- Pesan commit dalam bahasa Inggris dan singkat, judul maksimal 72 karakter.
