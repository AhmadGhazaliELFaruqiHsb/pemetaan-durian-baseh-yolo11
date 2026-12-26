"""Suara untuk film 60 detik "tebak jumlah pohon durian".

    python video/baseh_3d/suara60.py            # narasi + waktu kata + campuran
    python video/baseh_3d/suara60.py --campur   # campur ulang saja (narasi memakai mp3 yang sudah ada)

Narator: edge-tts id-ID-ArdiNeural (suara AI). Efek dan musik dibuat dari kode, bebas lisensi.
Keluaran: outputs/video/data/film60.json (waktu tiap kalimat dan kata) dan outputs/video/suara60.wav
"""
import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path

import edge_tts
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "outputs" / "video" / "data"
WAV = ROOT / "outputs" / "video" / "suara60.wav"
SR = 48000
MULAI, EKOR = 0.25, 1.15

# id, jeda sesudahnya (detik), laju, nada, teks. {layar|ucapan}: angka di layar, huruf di suara.
NASKAH = [
    ("tebak", 0.42, "+0%", "+6Hz", "Coba tebak, ada berapa pohon durian di desa ini?"),
    ("belum", 0.65, "+0%", "+0Hz", "Tenang, kami juga belum tahu."),
    ("panen", 0.45, "+1%", "+0Hz", "Tahun {2025|dua ribu dua puluh lima}, kecamatannya panen durian hampir {880|delapan ratus delapan puluh} ton."),
    ("tapi", 0.75, "+0%", "-2Hz", "Tapi angka itu nggak bilang pohonnya ada berapa."),
    ("jalan", 0.45, "+0%", "+7Hz", "Mau dihitung jalan kaki?"),
    ("panjang", 1.0, "+1%", "+0Hz", "Desanya memanjang {12|dua belas} kilometer di lereng Gunung Slamet."),
    ("drone", 0.35, "+0%", "+0Hz", "Jadi kami pakai drone."),
    ("setel", 0.45, "+0%", "+0Hz", "Kami setel {100|seratus} meter, terbangnya datar."),
    ("nah", 2.3, "-2%", "+6Hz", "Nah, jaraknya ke tanah ikut {100|seratus} meter nggak?"),
    ("ternyata", 0.25, "+2%", "+6Hz", "Ternyata berubah terus!"),
    ("rentang", 0.6, "+0%", "+0Hz", "Dari {78|tujuh puluh delapan} sampai {117|seratus tujuh belas} meter, soalnya tanahnya miring."),
    ("curam", 0.4, "+1%", "+0Hz", "Di blok yang lebih curam, simulasinya tembus {194.|seratus sembilan puluh empat.}"),
    ("batas", 0.7, "-2%", "-3Hz", "Padahal batasnya {120.|seratus dua puluh.}"),
    ("ikut", 0.35, "+1%", "+0Hz", "Makanya, rencana berikutnya, drone ikut naik turun bareng tanah."),
    ("ai", 1.0, "+1%", "+0Hz", "Fotonya lalu dibaca AI yang mencari tajuk durian."),
    ("jadi", 0.4, "-2%", "+5Hz", "Jadi, pohonnya ada berapa?"),
    ("tulis", 0, "-1%", "+0Hz", "Tulis tebakanmu, nanti kita cocokkan."),
]
hanya_campur = "--campur" in sys.argv


def urai(teks):
    """Pisahkan menjadi [(kata layar, ucapan)] tanpa memecah {layar|ucapan}."""
    hasil = []
    for p in re.findall(r"\{[^}]*\}[^\s]*|\S+", teks):
        m = re.match(r"\{([^|]*)\|([^}]*)\}(.*)", p)
        hasil.append((m[1] + m[3], m[2] + m[3]) if m else (p, p))
    return hasil


async def ucapkan(kode, teks, laju, nada):
    mp3, js = DATA / f"f60_{kode}.mp3", DATA / f"f60_{kode}.json"
    kunci = [teks, laju, nada]
    if js.exists() and mp3.exists():
        d = json.loads(js.read_text(encoding="utf-8"))
        if d["kunci"] == kunci or hanya_campur:
            return d["batas"]
    batas, isi = [], b""
    async for c in edge_tts.Communicate(teks, "id-ID-ArdiNeural", rate=laju, pitch=nada, boundary="WordBoundary").stream():
        if c["type"] == "audio":
            isi += c["data"]
        elif c["type"] == "WordBoundary":
            batas.append([c["text"], c["offset"] / 1e7, c["duration"] / 1e7])
    mp3.write_bytes(isi)
    js.write_text(json.dumps({"kunci": kunci, "batas": batas}, ensure_ascii=False), encoding="utf-8")
    return batas


def waktu_kata(pasangan, batas):
    """Cocokkan kata layar dengan batas kata dari TTS lewat posisi huruf."""
    huruf = lambda s: re.sub(r"\W", "", s.lower())
    titik, n = [], 0
    for teks, a, d in batas:
        k = len(huruf(teks))
        titik.append((n, n + k, a, a + d))
        n += k
    assert n == sum(len(huruf(u)) for _, u in pasangan), (pasangan, batas)

    def di(pos, akhir):
        for a, b, t0, t1 in titik:
            if (a < pos <= b) if akhir else (a <= pos < b):
                return t0 + (t1 - t0) * (pos - a) / (b - a)
    hasil, n = [], 0
    for layar, ucap in pasangan:
        k = len(huruf(ucap))
        hasil.append([layar, di(n, False), di(n + k, True)])
        n += k
    return hasil


def baca(berkas):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(berkas), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


async def narasi():
    DATA.mkdir(parents=True, exist_ok=True)
    semua = await asyncio.gather(*[ucapkan(k, "".join(u + " " for _, u in urai(t)).strip(), l, n) for k, _, l, n, t in NASKAH])
    t, potongan, kal = MULAI, [], []
    for (kode, jeda, _, _, teks), batas in zip(NASKAH, semua):
        x = baca(DATA / f"f60_{kode}.mp3")
        kata = waktu_kata(urai(teks), batas)
        a0, a1 = max(0, kata[0][1] - .04), kata[-1][2] + .10   # buang sunyi di tepi mp3
        x = x[int(a0 * SR):int(a1 * SR)].copy()
        r = int(.02 * SR)
        x[:r] *= np.linspace(0, 1, r)
        x[-3 * r:] *= np.linspace(1, 0, 3 * r)
        potongan.append((t, x))
        kal.append({"id": kode, "mulai": round(t, 3), "selesai": round(t + kata[-1][2] - a0, 3),
                    "kata": [[k, round(t + a - a0, 3), round(t + b - a0, 3)] for k, a, b in kata]})
        t = t + len(x) / SR + jeda
    return potongan, kal, round(np.ceil((t + EKOR) * 30) / 30, 4)


POT, KAL, DUR = asyncio.run(narasi())
W = {k["id"]: k for k in KAL}
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(5)


def kata(kode, cari):  # detik mulai sebuah kata layar
    return next(a for k, a, _ in W[kode]["kata"] if k.strip(".,?!") == cari)


# Peristiwa bersama gambar dan suara: film60.js memakai angka yang sama
P = {
    "s2": W["panen"]["mulai"] - .30, "s3": W["jalan"]["mulai"] - .30, "s4": W["drone"]["mulai"] - .30,
    "hitung": W["nah"]["selesai"] + .30, "buka": W["ternyata"]["mulai"] - .12,
    "t78": kata("rentang", "78"), "t117": kata("rentang", "117"), "s6": W["curam"]["mulai"] - .15,
    "t194": kata("curam", "194"), "t120": kata("batas", "120"), "s7": W["ikut"]["mulai"] - .15,
    "s7b": W["ai"]["mulai"] - .20, "s8": W["jadi"]["mulai"] - .30, "tulis": W["tulis"]["mulai"],
    "t880": kata("panen", "880"), "tapi": W["tapi"]["mulai"], "t12": kata("panjang", "12"),
}
P = {k: round(float(v), 3) for k, v in P.items()}


def pita(x, lo, hi):
    f = np.fft.rfftfreq(len(x), 1 / SR)
    w = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    y = np.fft.irfft(np.fft.rfft(x) * w, len(x))
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-9)


def amplop(*titik):
    return np.interp(t, [a for a, _ in titik], [b for _, b in titik])


def stereo(x, geser=0.0):
    s = (np.asarray(geser) + 1) * np.pi / 4
    return np.stack([x * np.cos(s), x * np.sin(s)], 1)


class Latar:
    def __init__(self):
        self.m = np.zeros((N, 2))

    def taruh(self, x, mulai, vol, geser=0.0):
        a = int(mulai * SR)
        if a < 0 or a >= N:
            return
        x = x[:N - a]
        self.m[a:a + len(x)] += stereo(x * vol, geser)


def det(d):
    return np.arange(int(d * SR)) / SR


def desir(d, puncak=.55, lo=300, hi=5000):  # whoosh perpindahan
    p = det(d)
    e = np.where(p < puncak * d, (p / (puncak * d)) ** 2, np.maximum(0, 1 - (p - puncak * d) / ((1 - puncak) * d)) ** 1.6)
    return pita(rng.standard_normal(len(p)), lo, hi) * e


def bonang(f, d=1.3, keras=1.0):  # gong kecil: harmonik tidak bulat
    p = det(d)
    return sum(a * np.sin(2 * np.pi * f * r * p) * np.exp(-p * k) for r, a, k in ((1, 1, 3.2), (2.02, .42 * keras, 5.5), (2.97, .22 * keras, 9), (5.1, .10 * keras, 16)))


def ketuk(f=170, d=.16):  # ketukan kayu
    p = det(d)
    return np.sin(2 * np.pi * f * p * (1 + .25 * np.exp(-p * 60))) * np.exp(-p * 34) + .25 * pita(rng.standard_normal(len(p)), 900, 4000) * np.exp(-p * 90)


def dentum(f=46, d=.9):
    p = det(d)
    return np.sin(2 * np.pi * (f * p + 5 * (1 - np.exp(-p * 14)))) * np.exp(-p * 5)


def susun():
    L = Latar()
    lambat = lambda f: .5 + .5 * np.interp(t, np.arange(0, DUR + 1, 1 / f), rng.random(len(np.arange(0, DUR + 1, 1 / f))))
    # udara luar: hanya adegan lereng (awal, jalan kaki, akhir)
    luar = amplop((0, 1), (P["s2"], 1), (P["s2"] + .3, .15), (P["s3"], .15), (P["s3"] + .3, 1), (P["s4"], .9), (P["s4"] + .4, .3), (P["s8"], .3), (P["s8"] + .4, 1), (DUR, 1))
    for sisi in (-.8, .8):
        L.m += stereo(pita(rng.standard_normal(N), 90, 700) * luar * .016 * lambat(1.1), sisi)
    serangga = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 23 * t) > .2) * (np.sin(2 * np.pi * .9 * t) > -.3)
    L.m += stereo(pita(serangga + .02 * rng.standard_normal(N), 3000, 6500) * luar * .004, .35)
    # burung pendek
    for a in (.9, 3.1, P["s3"] + 1.0, P["s8"] + 1.4):
        for i in range(3):
            p = det(.09)
            L.taruh(np.sin(2 * np.pi * (2900 * p + 900 * p ** 2 * 6 * (1 - i * .4))) * np.sin(np.pi * p / .09) ** 2, a + i * .13, .018, -.6)
    # musik: pola slendro pelan, 104 ketuk per menit; berhenti saat menghitung mundur
    b, sl = 60 / 104 / 2, [293.7, 337.4, 387.5, 445.2, 511.4, 587.3]
    pola = [0, 2, 4, 3, 1, 3, 5, 4, 0, 3, 2, 4, 1, 4, 3, 2]
    i = 0
    while i * b < DUR - .6:
        a = i * b
        diam = W["nah"]["selesai"] - .2 < a < P["buka"] or P["t194"] - .05 < a < P["t194"] + 1.0
        if not diam:
            naik = 1.0 if a > P["buka"] else .8
            L.taruh(bonang(sl[pola[i % 16]], 1.1, .6), a, .020 * naik * (1.25 if i % 4 == 0 else .8), (-.45, .1, .5, -.15)[i % 4])
            if i % 8 == 0:
                L.taruh(bonang(sl[pola[i % 16]] / 4, 2.4, .5), a, .050 * naik, 0)
            if i % 4 == 2:
                L.taruh(ketuk(210, .12), a, .020, .25)
        i += 1
    # pindah adegan
    for k, v in (("s2", .06), ("s3", .05), ("s4", .06), ("s6", .045), ("s7", .045), ("s7b", .06), ("s8", .06)):
        L.taruh(desir(.75), P[k] - .38, v, 0)
    # penghitung berputar lalu berhenti di tanda tanya
    akhir = W["belum"]["mulai"] + .55
    a = .15
    while a < akhir:
        L.taruh(ketuk(900, .03), a, .020, rng.uniform(-.3, .3))
        a += .055 + .10 * max(0, (a - akhir + 1.2)) ** 2
    for j in range(4):
        L.taruh(ketuk(420, .10), akhir - .45 + j * .15, .07, -.3 + .2 * j)
    # durian jatuh ke timbangan
    for a in np.sort(rng.uniform(P["s2"] + .55, P["t880"] + .9, 60)):
        L.taruh(ketuk(rng.uniform(80, 150), .16), a, rng.uniform(.02, .06), rng.uniform(-.6, .6))
    L.taruh(dentum(50), P["t880"], .13)
    L.taruh(bonang(587.3, 1.6), P["t880"] + .02, .05, .1)
    L.taruh(bonang(293.7 * .94, 1.4), P["tapi"] + .1, .045, -.2)
    # langkah kaki, lalu kamera melesat naik
    for j in range(6):
        L.taruh(pita(rng.standard_normal(int(.09 * SR)), 500, 2600) * np.exp(-det(.09) * 45), P["s3"] + .30 + j * .30, .045, (-.25, .25)[j % 2])
    L.taruh(desir(2.6, .45, 160, 2600), W["jalan"]["selesai"] - .35, .075)
    L.taruh(bonang(445.2, 1.6), P["t12"], .045, .2)
    # dengung drone
    bz = np.zeros(N)
    for k, d in enumerate((0, 1.7, -2.3, 3.1)):
        naik = amplop((P["s4"], -60), (P["s4"] + 1.2, 0), (P["s7"], 0), (P["s7"] + 1, 14), (P["s7"] + 2, -8), (P["s7"] + 3, 10), (DUR, 0))
        fase = 2 * np.pi * np.cumsum(172 + d + 5 * np.sin(2 * np.pi * (.21 + .05 * k) * t) + naik) / SR
        bz += sum(np.sin(h * fase + k) / h ** .9 for h in range(1, 9))
    L.m += stereo(pita(bz, 150, 2400) * amplop((P["s4"] + .1, 0), (P["s4"] + .9, .030), (P["hitung"], .022), (P["buka"], .022), (P["s7b"] - .3, .024), (P["s7b"] + .8, .010), (P["s8"], 0)), .4 * np.sin(2 * np.pi * t / 3.1))
    # hitung mundur dan jawaban
    for j in range(3):
        L.taruh(ketuk(520, .14), P["hitung"] + j * .62, .13)
        L.taruh(bonang(445.2, .5), P["hitung"] + j * .62, .035)
    for j, f in enumerate((445.2, 587.3, 890.4)):
        L.taruh(bonang(f, 1.6), P["buka"] + j * .07, .06, -.2 + .2 * j)
    L.taruh(dentum(52), P["buka"], .10)
    for k, f in (("t78", 511.4), ("t117", 337.4)):
        L.taruh(bonang(f, 1.4), P[k], .06, .3 if k == "t78" else -.3)
    # melewati batas: dua nada rendah yang mengganjal
    for f in (146.8, 155.6):
        L.taruh(bonang(f, 1.8, 1.4), P["t194"], .075)
    L.taruh(dentum(42, 1.2), P["t194"], .16)
    L.taruh(ketuk(520, .14), P["t120"], .06)
    # rana kamera dan kotak penanda
    p = det(.05)
    for j in range(3):
        L.taruh(rng.standard_normal(len(p)) * (np.exp(-p * 420) + .6 * np.exp(-np.abs(p - .022) * 520)), P["s7b"] - .05 + j * .16, .09)
    for j in range(8):
        L.taruh(ketuk(760 + 40 * j, .06), P["s7b"] + .95 + j * .19, .05, rng.uniform(-.5, .5))
    # mengetik tebakan
    for j in range(11):
        L.taruh(ketuk(rng.uniform(1100, 1500), .025), P["tulis"] + .12 + j * .085 + rng.uniform(0, .02), .045, rng.uniform(-.2, .3))
    L.taruh(bonang(587.3, 1.2), P["tulis"] + 1.55, .04)
    m = L.m
    return m * np.clip(t / .06, 0, 1)[:, None] * np.clip((DUR - t) / .35, 0, 1)[:, None]


def main():
    suara = np.zeros(N)
    for a, x in POT:
        i = int(a * SR)
        x = x[:N - i]
        suara[i:i + len(x)] += x
    # samakan kerasnya tiap kalimat, lalu rapikan nada rendah
    for a, x in POT:
        i = int(a * SR)
        s = suara[i:i + len(x)]
        s *= .16 / np.sqrt(np.mean(s[np.abs(s) > .01] ** 2))
    k = np.exp(-np.arange(int(.35 * SR)) / (.12 * SR))
    k /= k.sum()
    n = N + len(k) - 1
    kuat = np.fft.irfft(np.fft.rfft(np.abs(suara), n) * np.fft.rfft(k, n), n)[:N]
    latar = 1.4 * susun() * (1 - .45 * np.clip(kuat / .05, 0, 1))[:, None]
    campur = latar + suara[:, None]
    bicara = kuat > .05
    db = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
    print(f"narator {db(suara[bicara]) - db(latar[bicara].mean(1)):.1f} dB di atas latar")
    campur = np.tanh(campur * 1.05)
    mentah = campur.astype(np.float32).tobytes()
    masuk = ["ffmpeg", "-hide_banner", "-nostats", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-"]
    ukur = subprocess.run(masuk + ["-af", "ebur128", "-f", "null", "-"], input=mentah, capture_output=True, check=True).stderr.decode(errors="replace")
    keras = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", ukur)[-1])
    subprocess.run(masuk + ["-af", f"volume={-15 - keras}dB,alimiter=limit=0.84:level=false", str(WAV)], input=mentah, capture_output=True, check=True)
    (DATA / "film60.json").write_text(json.dumps({"durasi": DUR, "peristiwa": P, "kalimat": KAL}, ensure_ascii=False, indent=1), encoding="utf-8")
    for q in KAL:
        print(f"{q['mulai']:6.2f} {q['selesai']:6.2f}  {' '.join(k[0] for k in q['kata'])}")
    print("durasi", DUR, P)


main()
