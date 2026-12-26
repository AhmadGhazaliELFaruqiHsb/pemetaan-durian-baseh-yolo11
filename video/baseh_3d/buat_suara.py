"""Buat narasi (edge-tts, id-ID-ArdiNeural), waktu tiap kata, dan efek suara untuk klip contoh.

    python video/baseh_3d/buat_suara.py
Butuh: edge-tts, numpy, dan ffmpeg. Semua efek dan musik dibuat dari kode (bebas lisensi).
Keluaran: outputs/video/data/narasi.json dan outputs/video/suara_contoh.wav
"""
import asyncio
import json
import re
import subprocess
from pathlib import Path

import edge_tts
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "outputs" / "video" / "data"
OUT = ROOT / "outputs" / "video"
SR, DUR = 48000, 22.0
SUARA, LAJU = "id-ID-ArdiNeural", "-4%"
# (detik mulai, teks layar, teks ucapan). *kata* = kuning. Jumlah kata layar dan ucapan harus sama.
NASKAH = [
    (1.0, "Ini *Desa Baseh,* di lereng selatan Gunung Slamet.", "Ini Desa Baseh, di lereng selatan Gunung Slamet."),
    (5.6, "Tanggal 29 November, kami terbang di *Blok 5.*", "Tanggal 29 November, kami terbang di Blok 5."),
    (9.9, "Hasilnya *206 foto pertama* dari udara Baseh.", "Hasilnya 206 foto pertama dari udara Baseh."),
    (16.6, "Desa ini kami bagi menjadi *22 blok.*", "Desa ini kami bagi menjadi 22 blok."),
]


async def ucapkan(teks, berkas):
    kata, isi = [], b""
    async for c in edge_tts.Communicate(teks, SUARA, rate=LAJU, boundary="WordBoundary").stream():
        if c["type"] == "audio":
            isi += c["data"]
        elif c["type"] == "WordBoundary":
            # "29 November" datang sebagai satu batas: bagi menurut panjang hurufnya
            bagian, a, d = c["text"].split(), c["offset"] / 1e7, c["duration"] / 1e7
            total = sum(map(len, bagian))
            for b in bagian:
                kata.append((b, a, d * len(b) / total))
                a += d * len(b) / total
    berkas.write_bytes(isi)
    return kata


def baca(berkas):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(berkas), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(5)


def pita(x, lo, hi):
    f = np.fft.rfftfreq(len(x), 1 / SR)
    w = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    y = np.fft.irfft(np.fft.rfft(x) * w, len(x))
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-9)


def amplop(*titik):
    return np.interp(t, [a for a, _ in titik], [b for _, b in titik])


def stereo(x, geser=0.0):  # geser: -1 kiri, 1 kanan (boleh larik)
    s = (np.asarray(geser) + 1) * np.pi / 4
    return np.stack([x * np.cos(s), x * np.sin(s)], 1)


def efek():
    lambat = lambda f: 0.5 + 0.5 * np.interp(t, np.arange(0, DUR + 1, 1 / f), rng.random(len(np.arange(0, DUR + 1, 1 / f))))
    m = np.zeros((N, 2))
    # sungai: dekat di awal, menjauh saat kamera naik
    air = amplop((0, 0), (.8, .10), (3.5, .085), (5.5, .02), (8, .006), (22, .003))
    for sisi in (-.6, .6):
        m += stereo(pita(rng.standard_normal(N), 350, 4200) * air * lambat(6), sisi)
    # angin: menguat di ketinggian
    angin = amplop((0, .02), (4, .035), (6, .04), (13, .035), (15.5, .075), (19, .05), (21, .04), (22, 0))
    for sisi in (-.8, .8):
        m += stereo(pita(rng.standard_normal(N), 70, 420) * angin * lambat(1.2), sisi)
    # serangga hutan
    tong = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 23 * t) > .2) * (np.sin(2 * np.pi * .9 * t) > -.3)
    m += stereo(pita(tong + .02 * rng.standard_normal(N), 3000, 6500) * amplop((0, 0), (1.5, .009), (4, .009), (6.5, .002), (22, .001)), .3)
    # dengung drone: harmonik baling-baling dengan empat motor yang sedikit berbeda
    bz = np.zeros(N)
    for k, d in enumerate((0, 1.7, -2.3, 3.1)):
        fase = 2 * np.pi * np.cumsum(172 + d + 5 * np.sin(2 * np.pi * (.21 + .05 * k) * t) + amplop((5.9, -45), (6.9, 0), (22, 0))) / SR
        bz += sum(np.sin(h * fase + k) / h ** .9 for h in range(1, 9))
    bz = pita(bz, 150, 2600)
    m += stereo(bz * amplop((5.7, 0), (6.7, .055), (9, .04), (13, .03), (15, 0)), .5 * np.sin(2 * np.pi * t / 2.6))
    # rana kamera: satu bunyi untuk tiap empat foto, T_FOTO di film.js = 6,7 sampai 11,4 detik
    p = np.arange(int(.05 * SR)) / SR
    for i in range(0, 205, 4):
        a = int((6.7 + 4.7 * i / 204 + .6) * SR)
        klik = rng.standard_normal(len(p)) * (np.exp(-p * 420) + .6 * np.exp(-np.abs(p - .022) * 520)) * .055 * (.7 + .5 * rng.random())
        m[a:a + len(p)] += stereo(klik, rng.uniform(-.6, .6))
    # musik: tiga akor lembut
    for a, b, nada in ((0, 6.2, (146.8, 220, 293.7, 370)), (5.4, 14.2, (123.5, 185, 246.9, 293.7)), (13.4, 22, (98, 196, 246.9, 293.7, 440))):
        env = np.clip((t - a) / 1.8, 0, 1) * np.clip((b - t) / 1.6, 0, 1)
        env = env * env * (3 - 2 * env)
        for j, f in enumerate(nada):
            nd = sum(np.sin(2 * np.pi * f * d * t + j) + .25 * np.sin(4 * np.pi * f * d * t) for d in (.9985, 1.0015))
            m += stereo(nd * env * .0125 * (1 + .25 * np.sin(2 * np.pi * .13 * t + j)), (-.5, .5, -.2, .3, 0)[j])
    # dentum lembut ketika 22 blok menyala
    s = np.maximum(t - 16.3, 0)
    m += stereo(np.sin(2 * np.pi * (52 * s + 14 * (1 - np.exp(-s * 9)) / 9)) * np.exp(-s * 2.6) * (t > 16.3) * .16)
    return m * np.clip(t / .5, 0, 1)[:, None] * np.clip((DUR - t) / 1.4, 0, 1)[:, None]


async def main():
    DATA.mkdir(parents=True, exist_ok=True)
    suara, hasil = np.zeros(N), []
    for i, (mulai, layar, ucap) in enumerate(NASKAH):
        f = DATA / f"narasi_{i + 1}.mp3"
        batas = await ucapkan(ucap, f)
        kata = layar.split()
        assert len(batas) == len(kata), (layar, batas)
        x = baca(f)
        a = int(mulai * SR)
        x = x[:N - a]
        suara[a:a + len(x)] += x
        akhir = mulai + batas[-1][1] + batas[-1][2]
        hasil.append({"mulai": mulai, "selesai": round(akhir, 3), "kata": [[k, round(mulai + b[1], 3)] for k, b in zip(kata, batas)]})
        print(f"{mulai:5.1f} sampai {akhir:5.2f}  {layar}")
    for a, b in zip(hasil, hasil[1:]):
        assert a["selesai"] < b["mulai"], "narasi bertumpuk"
    suara *= .16 / np.sqrt(np.mean(suara[np.abs(suara) > .01] ** 2))
    # efek mengecil saat narator bicara
    k = np.exp(-np.arange(int(.35 * SR)) / (.12 * SR)); k /= k.sum()
    n = N + len(k) - 1
    kuat = np.fft.irfft(np.fft.rfft(np.abs(suara), n) * np.fft.rfft(k, n), n)[:N]
    latar = efek() * (1 - .5 * np.clip(kuat / .05, 0, 1))[:, None]
    campur = latar + suara[:, None]
    bicara = kuat > .05
    db = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
    print(f"narator {db(suara[bicara]) - db(latar[bicara].mean(1)):.1f} dB di atas latar; latar tanpa narator {db(latar[~bicara].mean(1)):.1f} dBFS")
    campur = np.tanh(campur * 1.05)
    mentah = campur.astype(np.float32).tobytes()
    masuk = ["ffmpeg", "-hide_banner", "-nostats", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-"]
    ukur = subprocess.run(masuk + ["-af", "ebur128", "-f", "null", "-"], input=mentah, capture_output=True, check=True).stderr.decode(errors="replace")
    keras = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", ukur)[-1])
    wav = OUT / "suara_contoh.wav"  # penguatan tetap ke -16 LUFS, supaya bagian sunyi tetap sunyi
    subprocess.run(masuk + ["-af", f"volume={-16 - keras}dB,alimiter=limit=0.84:level=false", str(wav)], input=mentah, capture_output=True, check=True)
    print(f"kekerasan awal {keras} LUFS")
    (DATA / "narasi.json").write_text(json.dumps(hasil, ensure_ascii=False), encoding="utf-8")
    print("jadi:", wav)


asyncio.run(main())
