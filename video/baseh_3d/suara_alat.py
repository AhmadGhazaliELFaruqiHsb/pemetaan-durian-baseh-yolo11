"""Alat suara bersama untuk suara60.py dan suara5.py: narasi edge-tts, waktu tiap kata, bunyi dari kode, dan campuran akhir."""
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
SR = 48000
rng = np.random.default_rng(5)
hanya_campur = "--campur" in sys.argv


def urai(teks):
    """Pisahkan menjadi [(kata layar, ucapan)] tanpa memecah {layar|ucapan}."""
    hasil = []
    for p in re.findall(r"\{[^}]*\}[^\s]*|\S+", teks):
        m = re.match(r"\{([^|]*)\|([^}]*)\}(.*)", p)
        hasil.append((m[1] + m[3], m[2] + m[3]) if m else (p, p))
    return hasil


async def ucapkan(awalan, kode, teks, laju, nada, antre):
    mp3, js = DATA / f"{awalan}_{kode}.mp3", DATA / f"{awalan}_{kode}.json"
    kunci = [teks, laju, nada]
    if js.exists() and mp3.exists():
        d = json.loads(js.read_text(encoding="utf-8"))
        if d["kunci"] == kunci or hanya_campur:
            return d["batas"]
    batas, isi = [], b""
    async with antre:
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


async def narasi(NASKAH, awalan, mulai, ekor):
    DATA.mkdir(parents=True, exist_ok=True)
    antre = asyncio.Semaphore(6)
    semua = await asyncio.gather(*[ucapkan(awalan, k, "".join(u + " " for _, u in urai(t)).strip(), l, n, antre) for k, _, l, n, t in NASKAH])
    t, potongan, kal = mulai, [], []
    for (kode, jeda, _, _, teks), batas in zip(NASKAH, semua):
        x = baca(DATA / f"{awalan}_{kode}.mp3")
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
    return potongan, kal, round(np.ceil((t + ekor) * 30) / 30, 4)


def pita(x, lo, hi):
    f = np.fft.rfftfreq(len(x), 1 / SR)
    w = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    y = np.fft.irfft(np.fft.rfft(x) * w, len(x))
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-9)


def stereo(x, geser=0.0):
    s = (np.asarray(geser) + 1) * np.pi / 4
    return np.stack([x * np.cos(s), x * np.sin(s)], 1)


class Latar:
    def __init__(self, N):
        self.N = N
        self.m = np.zeros((N, 2))

    def taruh(self, x, mulai, vol, geser=0.0):
        a = int(mulai * SR)
        if a < 0 or a >= self.N:
            return
        x = x[:self.N - a]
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


def campur_simpan(POT, KAL, DUR, P, latar, wav, berkas):
    N = int(SR * DUR)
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
    latar = 1.4 * latar * (1 - .45 * np.clip(kuat / .05, 0, 1))[:, None]
    campur = latar + suara[:, None]
    bicara = kuat > .05
    db = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
    print(f"narator {db(suara[bicara]) - db(latar[bicara].mean(1)):.1f} dB di atas latar")
    campur = np.tanh(campur * 1.05)
    mentah = campur.astype(np.float32).tobytes()
    masuk = ["ffmpeg", "-hide_banner", "-nostats", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-"]
    ukur = subprocess.run(masuk + ["-af", "ebur128", "-f", "null", "-"], input=mentah, capture_output=True, check=True).stderr.decode(errors="replace")
    keras = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", ukur)[-1])
    subprocess.run(masuk + ["-af", f"volume={-15 - keras}dB,alimiter=limit=0.84:level=false", str(wav)], input=mentah, capture_output=True, check=True)
    berkas.write_text(json.dumps({"durasi": DUR, "peristiwa": P, "kalimat": KAL}, ensure_ascii=False, indent=1), encoding="utf-8")
    for q in KAL:
        print(f"{q['mulai']:6.2f} {q['selesai']:6.2f}  {' '.join(k[0] for k in q['kata'])}")
    print("durasi", DUR, P)
