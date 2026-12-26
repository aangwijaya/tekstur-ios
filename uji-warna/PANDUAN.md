# Panduan Uji Warna

Pertanyaannya satu: kalau orang melihat foto lipstik asli, bisakah ia menemukan Simulasi dari shade yang sama? Lulus kalau minimal **18 dari 25** tebakan benar.

## Yang disiapkan

- 5 lipstik **matte** dari minimal 2 merek, termasuk dua pasang yang warnanya mirip.
- 1 Model yang memberi izin difoto. 5 Penebak yang bisa dihubungi lewat chat.
- Kertas HVS putih, pembersih makeup, dan aplikator sekali pakai.
- iPhone dengan Pengaturan → Kamera → Format → **Paling Kompatibel**, supaya fotonya JPG.

## 1. Foto Model

Pilih tempat dekat jendela tanpa sinar matahari langsung, dan matikan lampu ruangan. Kerjakan semua foto dalam satu sesi.

1. Pakai kamera belakang, tanpa filter, tanpa mode Potret, tanpa flash. Taruh iPhone di tempat yang tidak bergeser.
2. Model menghadap depan, mulut tertutup, seluruh wajah terlihat.
3. Tekan lama di pipi Model sampai muncul **AE/AF Lock**, supaya terangnya tidak berubah antar-foto.
4. Foto bibir polos.
5. Pakai lipstik pertama sampai rata dan tunggu kering, lalu foto.
6. Bersihkan sampai bibir kembali ke warna awal. Kalau bibir memerah karena digosok, tunggu dulu. Ulangi untuk lipstik berikutnya.

## 2. Foto olesan lipstik

1. Oleskan tiap lipstik tebal-tebal di kertas putih, sampai kertasnya tidak terlihat. Tunggu kering.
2. Foto di dekat jendela yang sama, tanpa bayangan tangan di kertas.
3. Potong tiap foto sampai **kiri hanya kertas putih, kanan hanya olesan**, kira-kira setengah-setengah.

## 3. Susun file

Folder data harus di luar semua repo git, misalnya `~/uji-warna`. Nama file adalah kode shade, dan harus sama di kedua folder.

```
~/uji-warna/
├── polos.jpg
├── asli/     merah-1.jpg  merah-2.jpg  nude-1.jpg  nude-2.jpg  plum.jpg
└── swatch/   merah-1.jpg  merah-2.jpg  nude-1.jpg  nude-2.jpg  plum.jpg
```

Pindahkan foto lewat kabel atau sebagai file. Foto yang dikirim sebagai gambar di aplikasi chat dikompres, sehingga warnanya bisa berubah.

## 4. Buat lembar tebakan

```bash
./siapkan.sh
```

```bash
.venv/bin/python uji_warna.py ukur ~/uji-warna
```

```bash
.venv/bin/python uji_warna.py lembar ~/uji-warna
```

Hasilnya lima gambar di `~/uji-warna/hasil/`, dipotong di sekitar bibir. `kunci.json` berisi jawabannya, jadi jangan dibagikan.

## 5. Kirim ke Penebak

Kirim kelima lembar sebagai file dengan pesan ini:

> Di tiap gambar, foto paling atas memakai lipstik asli. Dari A sampai E, mana yang warnanya paling cocok? Jawab untuk gambar 1 sampai 5. Huruf yang sama boleh dipakai lagi. Matikan Night Shift atau mode baca dulu, dan jangan diskusi dengan yang lain.

Catat jawabannya di `~/uji-warna/jawaban.csv`:

```
penebak,lembar,jawaban
Ani,1,B
Ani,2,D
```

## 6. Hitung hasil

```bash
.venv/bin/python uji_warna.py nilai ~/uji-warna
```

Kalau belum lulus, lihat seberapa jauh warnanya meleset:

```bash
.venv/bin/python uji_warna.py selisih ~/uji-warna
```

Yang boleh diperbaiki adalah angka `OPASITAS`, `TERANG`, dan `KONTRAS` di `uji_warna.py`, berlaku sama untuk semua shade. Maksimal dua putaran, dan tiap putaran memakai Penebak baru. Menyetel angka per shade berarti mencontek jawaban, karena aplikasi nanti tidak punya foto lipstik aslinya.
