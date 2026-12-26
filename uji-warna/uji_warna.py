#!/usr/bin/env python3
"""Alat Uji Warna: apakah Penebak bisa mencocokkan lipstik asli dengan Simulasi-nya?

Isi folder data (di luar semua repo git, karena berisi foto orang):
    polos.jpg            Model tanpa makeup bibir
    asli/<kode>.jpg      Model memakai lipstik asli
    swatch/<kode>.jpg    potongan foto: kertas putih di kiri, olesan lipstik di kanan
Yang dihasilkan: shade.json, hasil/, kunci.json
"""
import argparse
import csv
import io
import json
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageFilter, ImageFont, ImageOps

# Titik bibir di MediaPipe Face Landmarker, berurutan mengelilingi bibir.
BIBIR_LUAR = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
BIBIR_DALAM = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191]

# Yang boleh diubah saat putaran perbaikan. Belum dikalibrasi terhadap lipstik asli.
OPASITAS = 0.85        # seberapa kuat lipstik matte menutupi warna bibir
TERANG = 1.0           # perkiraan cahaya di selfie: warna putih difus = 1.0
KONTRAS = 0.8          # matte meredam terang-gelap di permukaan bibir
PANTULAN_KERTAS = 0.9  # kertas HVS putih memantulkan sekitar 90% cahaya

HURUF = "ABCDE"
SYARAT_LULUS = 18
JUMLAH_TEBAKAN = 25


# --- warna ---------------------------------------------------------------

def ke_linear(srgb):
    c = np.asarray(srgb, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def ke_srgb(linear):
    c = np.clip(linear, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def hex_ke_linear(kode):
    kode = kode.lstrip("#")
    return ke_linear([int(kode[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def linear_ke_hex(linear):
    return "#" + "".join(f"{round(float(v) * 255):02X}" for v in ke_srgb(linear))


def terang(linear):
    return np.asarray(linear) @ np.array([0.2126, 0.7152, 0.0722])


def ke_lab(linear):
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    t = m @ np.asarray(linear, dtype=float) / np.array([0.95047, 1.0, 1.08883])
    f = np.where(t > (6 / 29) ** 3, np.cbrt(t), t / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def delta_e(lab1, lab2):
    """CIEDE2000: jarak dua warna menurut mata. Sekitar 1 nyaris tidak terlihat."""
    (l1, a1, b1), (l2, a2, b2) = lab1, lab2
    c_rata = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    g = 0.5 * (1 - np.sqrt(c_rata ** 7 / (c_rata ** 7 + 25 ** 7)))
    a1, a2 = a1 * (1 + g), a2 * (1 + g)
    c1, c2 = np.hypot(a1, b1), np.hypot(a2, b2)
    h1, h2 = np.degrees(np.arctan2(b1, a1)) % 360, np.degrees(np.arctan2(b2, a2)) % 360
    dh = 0 if c1 * c2 == 0 else (h2 - h1 + 180) % 360 - 180
    d_h = 2 * np.sqrt(c1 * c2) * np.sin(np.radians(dh / 2))
    l_, c_ = (l1 + l2) / 2, (c1 + c2) / 2
    h_ = h1 + h2 if c1 * c2 == 0 else (h1 + dh / 2) % 360
    t = (1 - 0.17 * np.cos(np.radians(h_ - 30)) + 0.24 * np.cos(np.radians(2 * h_))
         + 0.32 * np.cos(np.radians(3 * h_ + 6)) - 0.20 * np.cos(np.radians(4 * h_ - 63)))
    s_l = 1 + 0.015 * (l_ - 50) ** 2 / np.sqrt(20 + (l_ - 50) ** 2)
    s_c, s_h = 1 + 0.045 * c_, 1 + 0.015 * c_ * t
    r = (-2 * np.sqrt(c_ ** 7 / (c_ ** 7 + 25 ** 7))
         * np.sin(np.radians(60 * np.exp(-((h_ - 275) / 25) ** 2))))
    x, y, z = (l2 - l1) / s_l, (c2 - c1) / s_c, d_h / s_h
    return float(np.sqrt(x * x + y * y + z * z + r * y * z))


# --- foto ----------------------------------------------------------------

def buka_foto(path):
    """Membuka foto sebagai sRGB. Foto iPhone memakai Display P3, jadi profilnya harus diubah dulu."""
    img = ImageOps.exif_transpose(Image.open(path))
    profil = img.info.get("icc_profile")
    img = img.convert("RGB")
    if profil:
        img = ImageCms.profileToProfile(img, ImageCms.ImageCmsProfile(io.BytesIO(profil)),
                                        ImageCms.createProfile("sRGB"))
    return img


def ke_array(img):
    return ke_linear(np.asarray(img, dtype=float) / 255)


def ke_gambar(linear):
    return Image.fromarray(np.rint(ke_srgb(linear) * 255).astype(np.uint8))


def cari_bibir(img):
    """Mengembalikan titik tepi luar dan dalam bibir, dalam piksel."""
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    model = Path(__file__).with_name("face_landmarker.task")
    if not model.exists():
        sys.exit("Model wajah belum ada. Jalankan ./siapkan.sh dulu.")
    opsi = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(model)), num_faces=1)
    with vision.FaceLandmarker.create_from_options(opsi) as pencari:
        hasil = pencari.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(img).copy()))
    if not hasil.face_landmarks:
        return None
    titik = np.array([(p.x * img.width, p.y * img.height) for p in hasil.face_landmarks[0]])
    return titik[BIBIR_LUAR], titik[BIBIR_DALAM]


def bibir_wajib(img, nama):
    bibir = cari_bibir(img)
    if bibir is None:
        sys.exit(f"Wajah tidak ditemukan di {nama}. Pakai foto seluruh wajah, menghadap depan.")
    return bibir


def masker_bibir(ukuran, luar, dalam):
    """1 di bibir, 0 di luar dan di celah mulut, dengan tepi halus."""
    kanvas = Image.new("L", ukuran, 0)
    gambar = ImageDraw.Draw(kanvas)
    gambar.polygon([tuple(p) for p in luar], fill=255)
    gambar.polygon([tuple(p) for p in dalam], fill=0)
    lebar = float(np.ptp(luar[:, 0]))
    return np.asarray(kanvas.filter(ImageFilter.GaussianBlur(lebar * 0.012)), dtype=float) / 255


def warnai(foto, masker, pigmen, opasitas=OPASITAS, cahaya=TERANG, kontras=KONTRAS):
    """Menerapkan satu Shade matte. Semua warna dalam RGB linear."""
    t = terang(foto)
    inti = masker > 0.9
    if not inti.any():
        raise ValueError("area bibir terlalu kecil")
    bentuk = (np.maximum(t, 1e-4) / np.median(t[inti])) ** kontras
    lipstik = np.asarray(pigmen) * cahaya * bentuk[..., None]
    a = (masker * opasitas)[..., None]
    return np.clip(foto * (1 - a) + lipstik * a, 0, 1)


def warna_bibir(linear, masker):
    return np.median(linear[masker > 0.9], axis=0)


def potong(img, luar):
    """Hanya bibir dan kulit sekitarnya, supaya Model tidak dikenali."""
    (x0, y0), (x1, y1) = luar.min(axis=0), luar.max(axis=0)
    lebar, tx, ty = x1 - x0, (x0 + x1) / 2, (y0 + y1) / 2
    kotak = (tx - lebar * 0.8, ty - lebar * 0.42, tx + lebar * 0.8, ty + lebar * 0.5)
    return img.crop(tuple(round(v) for v in kotak)).resize((640, 368), Image.LANCZOS)


# --- perintah ------------------------------------------------------------

def folder_data(teks):
    path = Path(teks).expanduser().resolve()
    if not path.is_dir():
        sys.exit(f"Folder {path} tidak ada.")
    if any((p / ".git").exists() for p in [path, *path.parents]):
        sys.exit("Folder data ada di dalam repo git. Pindahkan ke luar, karena isinya foto orang.")
    return path


def cari_foto(folder):
    foto = {p.stem: p for p in sorted(folder.glob("*")) if p.suffix.lower() in (".jpg", ".jpeg", ".png")}
    if not foto:
        sys.exit(f"Tidak ada foto .jpg atau .png di {folder}.")
    return foto


def ukur_swatch(img):
    """Warna olesan relatif terhadap kertas putih, sehingga warna lampu ikut terhapus."""
    a = np.asarray(img, dtype=float) / 255
    tinggi, lebar = a.shape[:2]
    baris = slice(tinggi // 5, tinggi - tinggi // 5)
    kertas = np.median(a[baris, lebar // 20: lebar // 4].reshape(-1, 3), axis=0)
    olesan = np.median(a[baris, lebar - lebar // 4: lebar - lebar // 20].reshape(-1, 3), axis=0)
    if kertas.max() > 0.985:
        raise ValueError("kertas terlalu terang sampai warnanya hilang; foto ulang lebih gelap")
    if kertas.min() < 0.35:
        raise ValueError("kertas terlalu gelap; pastikan kertas di kiri dan cahayanya cukup")
    return ke_linear(olesan) / ke_linear(kertas) * PANTULAN_KERTAS


def perintah_ukur(data):
    shade = {}
    for kode, path in cari_foto(data / "swatch").items():
        try:
            shade[kode] = linear_ke_hex(ukur_swatch(buka_foto(path)))
        except ValueError as e:
            sys.exit(f"{path.name}: {e}")
        print(f"{kode}: {shade[kode]}")
    (data / "shade.json").write_text(json.dumps(shade, indent=2) + "\n")


def baca_shade(data):
    path = data / "shade.json"
    if not path.exists():
        sys.exit("shade.json belum ada. Jalankan perintah ukur dulu.")
    return json.loads(path.read_text())


def buat_simulasi(data, shade):
    polos = buka_foto(data / "polos.jpg")
    luar, dalam = bibir_wajib(polos, "polos.jpg")
    masker, foto = masker_bibir(polos.size, luar, dalam), ke_array(polos)
    hasil = {k: warnai(foto, masker, hex_ke_linear(h)) for k, h in shade.items()}
    return hasil, masker, luar


def susun_lembar(asli, pilihan):
    """Satu gambar: foto asli di atas, lima Simulasi berhuruf di bawah."""
    w, h, tepi, judul = 640, 368, 24, 52
    kanvas = Image.new("RGB", (w * 2 + tepi * 3, (h + judul) * 4 + tepi), (128, 128, 128))
    gambar, huruf = ImageDraw.Draw(kanvas), ImageFont.load_default(34)
    kotak = [("LIPSTIK ASLI", asli, ((w + tepi * 3) // 2, 0))]
    for i, (nama, img) in enumerate(pilihan):
        kolom = (w + tepi * 3) // 2 if i == 4 else tepi + (i % 2) * (w + tepi)
        kotak.append((nama, img, (kolom, (h + judul) * (1 + i // 2))))
    for nama, img, (x, y) in kotak:
        gambar.text((x, y + 8), nama, fill="white", font=huruf)
        kanvas.paste(img, (x, y + judul))
    return kanvas


def perintah_lembar(data, benih):
    shade, asli = baca_shade(data), cari_foto(data / "asli")
    if set(shade) != set(asli):
        sys.exit(f"Kode di swatch/ dan asli/ harus sama. Berbeda: {sorted(set(shade) ^ set(asli))}")
    if len(shade) != len(HURUF):
        sys.exit(f"Uji Warna butuh tepat {len(HURUF)} shade, sekarang ada {len(shade)}.")
    simulasi, _, luar = buat_simulasi(data, shade)
    potongan = {k: potong(ke_gambar(v), luar) for k, v in simulasi.items()}
    acak, hasil, kunci = random.Random(benih), data / "hasil", {}
    hasil.mkdir(exist_ok=True)
    urutan = acak.sample(sorted(shade), len(shade))
    for nomor, kode in enumerate(urutan, 1):
        foto = buka_foto(asli[kode])
        pilihan = acak.sample(sorted(shade), len(shade))
        lembar = susun_lembar(potong(foto, bibir_wajib(foto, asli[kode].name)[0]),
                              [(HURUF[i], potongan[k]) for i, k in enumerate(pilihan)])
        lembar.save(hasil / f"lembar-{nomor}.png")
        kunci[str(nomor)] = {"asli": kode, "pilihan": dict(zip(HURUF, pilihan))}
    (data / "kunci.json").write_text(json.dumps(kunci, indent=2) + "\n")
    print(f"{len(kunci)} lembar tebakan ada di {hasil}. Jangan kirim kunci.json ke Penebak.")


def perintah_selisih(data):
    shade, asli = baca_shade(data), cari_foto(data / "asli")
    simulasi, masker, _ = buat_simulasi(data, shade)
    for kode in shade:
        if kode not in asli:
            sys.exit(f"Foto asli/{kode} tidak ada.")
        foto = buka_foto(asli[kode])
        nyata = warna_bibir(ke_array(foto), masker_bibir(foto.size, *bibir_wajib(foto, asli[kode].name)))
        tiruan = warna_bibir(simulasi[kode], masker)
        print(f"{kode}: asli {linear_ke_hex(nyata)}  simulasi {linear_ke_hex(tiruan)}  "
              f"selisih {delta_e(ke_lab(nyata), ke_lab(tiruan)):.1f}")


def nilai(kunci, baris):
    """Menghitung tebakan benar. baris: (penebak, lembar, jawaban)."""
    sudah, benar, tertukar = set(), 0, {}
    for penebak, lembar, jawaban in baris:
        penebak, lembar, jawaban = penebak.strip().lower(), lembar.strip(), jawaban.strip().upper()
        if lembar not in kunci or jawaban not in kunci[lembar]["pilihan"]:
            raise ValueError(f"jawaban tidak dikenal: {penebak}, {lembar}, {jawaban}")
        if (penebak, lembar) in sudah:
            raise ValueError(f"{penebak} menjawab lembar {lembar} dua kali")
        sudah.add((penebak, lembar))
        asli, tebakan = kunci[lembar]["asli"], kunci[lembar]["pilihan"][jawaban]
        if asli == tebakan:
            benar += 1
        else:
            tertukar[(asli, tebakan)] = tertukar.get((asli, tebakan), 0) + 1
    return benar, len(sudah), tertukar


def perintah_nilai(data):
    path = data / "jawaban.csv"
    if not path.exists():
        sys.exit("jawaban.csv belum ada. Isinya: penebak,lembar,jawaban")
    with path.open(newline="", encoding="utf-8-sig") as f:
        baris = [tuple(b) for b in csv.reader(f) if b][1:]
    try:
        benar, total, tertukar = nilai(json.loads((data / "kunci.json").read_text()), baris)
    except ValueError as e:
        sys.exit(f"jawaban.csv: {e}")
    print(f"Benar {benar} dari {total} tebakan.")
    for (asli, tebakan), n in sorted(tertukar.items(), key=lambda x: -x[1]):
        print(f"  {asli} dikira {tebakan}: {n}x")
    if total != JUMLAH_TEBAKAN:
        print(f"Belum bisa diputuskan: syarat {SYARAT_LULUS} benar berlaku untuk {JUMLAH_TEBAKAN} tebakan.")
    else:
        print("LULUS" if benar >= SYARAT_LULUS else f"BELUM LULUS (butuh {SYARAT_LULUS})")


def main():
    p = argparse.ArgumentParser(description="Alat Uji Warna")
    p.add_argument("perintah", choices=["ukur", "lembar", "selisih", "nilai"])
    p.add_argument("folder", help="folder data di luar repo git")
    p.add_argument("--benih", type=int, help="angka acak tetap, untuk mengulang susunan yang sama")
    a = p.parse_args()
    data = folder_data(a.folder)
    if a.perintah == "lembar":
        perintah_lembar(data, a.benih)
    else:
        {"ukur": perintah_ukur, "selisih": perintah_selisih, "nilai": perintah_nilai}[a.perintah](data)


if __name__ == "__main__":
    main()
