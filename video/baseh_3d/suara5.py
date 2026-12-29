"""Suara untuk film penjelasan ±5 menit (docs/video/naskah_video_5menit.md).

    python video/baseh_3d/suara5.py            # narasi + waktu kata + campuran
    python video/baseh_3d/suara5.py --campur   # campur ulang saja

Narator: edge-tts id-ID-ArdiNeural (suara AI). Efek dan musik dibuat dari kode, bebas lisensi.
Keluaran: outputs/video/data/film5.json dan outputs/video/suara5.wav
"""
import asyncio

import numpy as np

from suara_alat import DATA, ROOT, SR, Latar, bonang, campur_simpan, dentum, desir, det, ketuk, narasi, pita, rng, stereo

# id (angka depan = bab), jeda sesudahnya, laju, nada, teks
NASKAH = [
    ("1panen", .35, "+0%", "+0Hz", "Panen durian di kecamatan ini tercatat sampai ke kuintalnya."),
    ("1jumlah", .40, "+0%", "-2Hz", "Jumlah pohonnya beda cerita."),
    ("1cari", .40, "+0%", "+0Hz", "Kami sudah cari, dan belum ketemu datanya."),
    ("1udara", .40, "+0%", "+0Hz", "Jadi kami coba menghitungnya dari udara."),
    ("1gunung", .55, "+0%", "+0Hz", "Ternyata, gunungnya nggak gampang diajak kerja sama."),
    ("1ikut", .30, "+0%", "+2Hz", "Di video ini kami jelaskan tiga hal."),
    ("1tiga", 1.0, "+0%", "+0Hz", "Alasan pohonnya perlu dihitung, hasil uji terbangnya, dan cara yang akhirnya kami pilih."),

    ("2bps", .35, "+0%", "+0Hz", "Kita mulai dari angka BPS."),
    ("2th24", .45, "+0%", "+0Hz", "Tahun {2024,|dua ribu dua puluh empat,} Kecamatan Kedungbanteng panen {6.858|enam ribu delapan ratus lima puluh delapan} kuintal durian."),
    ("2th25", .35, "+0%", "+0Hz", "Setahun kemudian, {8.789|delapan ribu tujuh ratus delapan puluh sembilan} kuintal."),
    ("2naik", .45, "+0%", "+3Hz", "Naik {28|dua puluh delapan} persen."),
    ("2atau", .50, "+0%", "+0Hz", "Bisa jadi pohonnya bertambah, bisa jadi juga buahnya yang lebih lebat."),
    ("2tabel", .30, "+0%", "+0Hz", "Dari tabel itu, penyebabnya nggak kelihatan."),
    ("2cuma", .45, "+0%", "-2Hz", "Yang dicatat cuma hasil panennya."),
    ("2butuh", 1.0, "+0%", "+0Hz", "Padahal desa butuh tahu jumlah dan letak pohonnya, misalnya untuk merencanakan peremajaan."),

    ("3pilih", .40, "+0%", "+0Hz", "Kami pilih satu desa: Baseh, di lereng selatan Gunung Slamet."),
    ("3bentuk", .25, "+0%", "+0Hz", "Bentuknya panjang dan kurus."),
    ("3ujung", .45, "+0%", "+0Hz", "Dari ujung ke ujung sekitar {12|dua belas} kilometer, lebarnya cuma sekitar satu kilometer."),
    ("3rendah", .40, "+0%", "+0Hz", "Titik terendahnya {246|dua ratus empat puluh enam} meter di atas laut, titik tertingginya {2.193|dua ribu seratus sembilan puluh tiga} meter."),
    ("3satu", .60, "+0%", "+5Hz", "Satu desa, tapi beda tingginya hampir dua kilometer!"),
    ("3luas", .35, "+0%", "+2Hz", "Luasnya juga punya dua versi."),
    ("3resmi", .30, "+0%", "+0Hz", "Data resmi menyebut {479|empat ratus tujuh puluh sembilan} hektare."),
    ("3hitung", .50, "+0%", "+0Hz", "Waktu kami hitung dari peta batas desa, keluarnya {958.|sembilan ratus lima puluh delapan.}"),
    ("3duga", .35, "+0%", "+0Hz", "Dugaan kami, hutan di sisi utara dimasukkan ke desa yang berbeda."),
    ("3batas", 1.0, "+0%", "-2Hz", "Jadi batasnya harus dipastikan dulu bareng desa."),

    ("4kamu", .35, "+0%", "+2Hz", "Kesulitan berikutnya ada di kebunnya sendiri."),
    ("4kebun", .50, "+0%", "+0Hz", "Ini contoh kebun campuran dilihat dari atas: ada durian, ada kelapa, ada juga pohon lain."),
    ("4jawab", .70, "+0%", "+0Hz", "Duriannya sembilan, kami tandai satu per satu."),
    ("4tajuk", .45, "+0%", "+0Hz", "Tajuknya saling menempel, dan di sela-selanya ada pohon lain."),
    ("4jalan", 1.0, "+0%", "+0Hz", "Kalau dihitung sambil jalan kaki, satu pohon gampang kehitung dua kali, atau malah terlewat."),

    ("5kecil", .45, "+0%", "+0Hz", "Jadi kami pakai drone kecil, beratnya di bawah {249|dua ratus empat puluh sembilan} gram."),
    ("5awal", .35, "+0%", "+0Hz", "Jadwal terbang pertama, awal November."),
    ("5error", .45, "+0%", "-2Hz", "Sampai di sana, dronenya error."),
    ("5cadang", .40, "+0%", "+0Hz", "Drone cadangan ada, tapi jenisnya untuk terbang manual, nggak bisa menjalankan rute pemetaan."),
    ("5ulang", .40, "+0%", "-2Hz", "Jadwalnya terpaksa diulang."),
    ("5nov", .40, "+0%", "+3Hz", "Tanggal {29|dua puluh sembilan} November, kami coba lagi."),
    ("5titik", .30, "+0%", "+0Hz", "Rute satu blok isinya {206|dua ratus enam} titik."),
    ("5lemot", .60, "+0%", "+0Hz", "Begitu dibuka di remote, lemot banget."),
    ("5pecah", .45, "+0%", "+3Hz", "Akhirnya rutenya kami pecah jadi potongan pendek, dan baru lancar."),
    ("5foto", .40, "+0%", "+0Hz", "Hari itu kami dapat {206|dua ratus enam} foto dari satu blok."),
    ("5cuaca", 1.0, "+0%", "-2Hz", "Lima blok lainnya belum bisa terbang karena cuaca."),

    ("6setel", .40, "+0%", "+0Hz", "Dronenya kami setel {100|seratus} meter dari titik lepas landas, terbangnya datar."),
    ("6tetap", .50, "+0%", "+0Hz", "Angka itu diukur dari tempat drone berangkat, padahal tanah di bawahnya naik turun."),
    ("6ubah", .30, "+0%", "+3Hz", "Jadi di Blok {5,|lima,} jarak drone ke tanah berubah terus."),
    ("6dekat", .45, "+0%", "+0Hz", "Paling dekat {78,|tujuh puluh delapan,} paling jauh {117|seratus tujuh belas} meter."),
    ("6masalah", .25, "+0%", "-2Hz", "Ini jadi masalah."),
    ("6kasar", .40, "+0%", "+0Hz", "Makin jauh dari tanah, fotonya makin kasar."),
    ("6aturan", .50, "+0%", "+0Hz", "Lalu ada aturannya juga: drone maksimal {120|seratus dua puluh} meter di atas tanah."),
    ("6simul", .40, "+0%", "+0Hz", "Waktu cara ini kami simulasikan di enam blok, lima di antaranya lewat batas."),
    ("6parah", 1.1, "+0%", "-2Hz", "Yang paling parah tembus {194|seratus sembilan puluh empat} meter."),

    ("7punya", .40, "+0%", "+0Hz", "Lalu kami bandingkan tiga cara."),
    ("7a", .40, "+0%", "+0Hz", "A, foto dari satu ketinggian."),
    ("7b", .40, "+0%", "+0Hz", "B, foto sambil naik turun mengikuti tanah."),
    ("7c", .70, "+0%", "+0Hz", "C, rekam video, lalu pohonnya dilacak."),
    ("7cepat", .25, "+0%", "+0Hz", "C paling cepat, satu baterai bisa sekitar {60|enam puluh} hektare."),
    ("7tapi", .45, "+0%", "-2Hz", "Tapi videonya nggak menghasilkan peta tinggi pohon."),
    ("7asatu", .50, "+0%", "+0Hz", "A paling sederhana, tapi ya itu tadi, lewat batas di lima blok."),
    ("7bobot", .50, "+0%", "+0Hz", "Ketiganya kami nilai pakai tujuh kriteria. Bobot terbesarnya di tinggi terbang dan ketepatan menghitung pohon."),
    ("7nilai", .50, "+0%", "+0Hz", "Hasilnya, A dapat {65,|enam puluh lima,} C dapat {61,|enam puluh satu,} dan B dapat {86.|delapan puluh enam.}"),
    ("7kami", .40, "+0%", "+3Hz", "Jadi kami pilih B."),
    ("7jaga", .45, "+0%", "+0Hz", "Tinggi tiap titik diatur dari peta ketinggian, supaya drone tetap sekitar {90|sembilan puluh} meter di atas tanah."),
    ("7uji", .20, "+0%", "+0Hz", "Rute pendeknya sudah kami uji."),
    ("7belum", 1.0, "+0%", "-2Hz", "Terbang mengikuti tanahnya belum."),

    ("8apa", .40, "+0%", "+2Hz", "Setelah terbang, giliran fotonya diolah."),
    ("8tumpuk", .45, "+0%", "+0Hz", "Fotonya memang harus saling tumpuk. Target kami {80|delapan puluh} persen ke depan dan {70|tujuh puluh} persen ke samping."),
    ("8puzzle", .40, "+0%", "+0Hz", "Dengan begitu, semuanya bisa disambung kayak puzzle, sampai jadi satu peta besar."),
    ("8tinggi", .35, "+0%", "+0Hz", "Dari tumpukan foto itu, komputer juga bisa menghitung tinggi permukaan."),
    ("8kurang", .45, "+0%", "+0Hz", "Kurangi dengan tinggi tanah, ketemulah tinggi pohonnya."),
    ("8ai", .35, "+0%", "+0Hz", "Baru setelah itu AI mencari tajuk durian."),
    ("8tempel", .50, "+0%", "+0Hz", "Kalau ada dua tajuk menempel, puncaknya dipakai untuk memisahkan."),
    ("8kenapa", .35, "+0%", "+0Hz", "Kami seteliti ini karena hitungan AI bisa meleset."),
    ("8k612", .50, "+0%", "+0Hz", "Sistem dari kelompok capstone sebelumnya menghitung {612|enam ratus dua belas} pohon, padahal yang benar {520.|lima ratus dua puluh.}"),
    ("8target", 1.0, "+0%", "+0Hz", "Target kami, selisihnya maksimal {10|sepuluh} persen dari hitungan di kebun."),

    ("9mana", .35, "+0%", "+2Hz", "Ini posisi kami sekarang."),
    ("9satu", .40, "+0%", "+0Hz", "Foto yang ada baru dari satu blok."),
    ("9belum", .45, "+0%", "+0Hz", "AI-nya belum dilatih dengan durian Baseh, jadi jumlah pohonnya belum bisa kami sebut."),
    ("9jadwal", .70, "+0%", "+0Hz", "Januari sampai Juni {2027,|dua ribu dua puluh tujuh,} giliran blok lain yang difoto, lalu dicocokkan dengan hitungan langsung di kebun."),
    ("9jadi", .50, "+0%", "+0Hz", "Setelah semua itu selesai, barulah jumlah pohon durian Baseh bisa kami umumkan."),
    ("9tulis", .45, "+0%", "+0Hz", "Hasil akhirnya peta letak pohon, melengkapi angka panen yang sudah ada."),
    ("9cocok", 0, "+0%", "+2Hz", "Dari peta itu, peremajaan kebun bisa direncanakan."),
]
POT, KAL, DUR = asyncio.run(narasi(NASKAH, "f5", .5, 5.2))
W = {k["id"]: k for k in KAL}
N = int(SR * DUR)
t = np.arange(N) / SR
A = lambda q: W[q]["mulai"]
Z = lambda q: W[q]["selesai"]


def kata(q, cari, ke=0):
    return [a for k, a, _ in W[q]["kata"] if k.strip(".,?!:") == cari][ke]


# awal tiap bab dan peristiwa bersama gambar
BAB = [0.0] + [A(q) - .55 for q in ("2bps", "3pilih", "4kamu", "5kecil", "6setel", "7punya", "8apa", "9mana")]
P = {"bab": BAB, "b4": A("4jawab") - .25, "b6": A("6ubah") - .12, "b7": A("7cepat") - .25}
P = {k: ([round(float(x), 3) for x in v] if isinstance(v, list) else round(float(v), 3)) for k, v in P.items()}


def amplop(*titik):
    return np.interp(t, [a for a, _ in titik], [b for _, b in titik])


def jendela(*rentang, r=.4):  # 1 di dalam tiap rentang, 0 di luar
    y = np.zeros(N)
    for a, b in rentang:
        y = np.maximum(y, np.interp(t, [a - r, a, b, b + r], [0, 1, 1, 0]))
    return y


def susun():
    L = Latar(N)
    B = BAB + [DUR]
    # udara luar: adegan lanskap
    luar = jendela((0, B[1]), (B[2], A("3rendah") - .3), (B[3], B[4]), (A("5foto"), B[5]), (B[8], DUR))
    grid = np.arange(0, DUR + 1, .9)
    for sisi in (-.8, .8):
        L.m += stereo(pita(rng.standard_normal(N), 90, 700) * luar * .014 * (.5 + .5 * np.interp(t, grid, rng.random(len(grid)))), sisi)
    serangga = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 23 * t) > .2) * (np.sin(2 * np.pi * .9 * t) > -.3)
    L.m += stereo(pita(serangga + .02 * rng.standard_normal(N), 3000, 6500) * luar * .003, .35)
    for a in (1.4, B[2] + 1.2, B[3] + 2, A("4jalan") + 1, B[8] + 1.2, A("9jadi")):
        for i in range(3):
            p = det(.09)
            L.taruh(np.sin(2 * np.pi * (2900 * p + 5400 * p ** 2 * (1 - i * .4))) * np.sin(np.pi * p / .09) ** 2, a + i * .13, .016, -.6)
    # musik slendro: tiap bab punya pola dan kepadatan sendiri, berhenti di momen penting
    ket, sl = 60 / 100 / 2, [293.7, 337.4, 387.5, 445.2, 511.4, 587.3]
    pola = [[0, 2, 4, 3, 1, 3, 5, 4, 0, 3, 2, 4, 1, 4, 3, 2], [0, -1, 3, -1, 2, -1, 4, -1, 1, -1, 3, -1, 2, 4, 3, -1],
            [5, 4, 2, 4, 3, 2, 0, 2, 5, 3, 4, 2, 3, 1, 0, 1], [0, 0, 3, -1, 1, 1, 4, -1, 2, 2, 5, -1, 3, 1, 2, -1]]
    pakai = [0, 1, 2, 3, 1, 0, 3, 2, 0]
    kuatB = [.95, .75, .9, .8, .85, .8, .95, .9, 1.0]
    diam = [(A("5error") - .1, Z("5error") + .5), (kata("6parah", "194") - .05, kata("6parah", "194") + 1)]
    i = 0
    while i * ket < DUR - 1.6:
        a = i * ket
        b = max(j for j in range(9) if B[j] <= a)
        if not any(x < a < y for x, y in diam) and not B[b] - .0 < a < B[b] + .25 * (b > 0):
            q, v = pola[pakai[b]][i % 16], kuatB[b]
            if q >= 0:
                L.taruh(bonang(sl[q], 1.1, .6), a, .018 * v * (1.25 if i % 4 == 0 else .8), (-.45, .1, .5, -.15)[i % 4])
            if i % 8 == 0:
                L.taruh(bonang(sl[max(q, 0)] / 4, 2.4, .5), a, .046 * v, 0)
            if i % 4 == 2 and b not in (1, 7):
                L.taruh(ketuk(210, .12), a, .018, .25)
        i += 1
    # pergantian bab: desir dan gong
    for x in B[1:9]:
        L.taruh(desir(.9), x - .45, .06)
        L.taruh(bonang(146.8, 3.0, .8), x + .10, .075)
    ding = lambda a, f=445.2, v=.05, g=.1: L.taruh(bonang(f, 1.4), a, v, g)
    ketik = lambda a, n, d, v=.045, f=900: [L.taruh(ketuk(f + 30 * j, .05), a + j * d, v, rng.uniform(-.5, .5)) for j in range(n)]
    pindah = lambda a, v=.045: L.taruh(desir(.7), a - .35, v)
    # bab 1
    ketik(.6, 26, .09, .02)
    ding(kata("1panen", "kuintalnya"), 587.3)
    for j in range(4):
        L.taruh(ketuk(420, .1), A("1jumlah") + .15 + j * .13, .07, -.3 + .2 * j)
    pindah(A("1gunung"), .06)
    for j, k in enumerate(("Alasan", "hasil", "cara")):
        ding(kata("1tiga", k), (387.5, 445.2, 587.3)[j], .045, -.4 + .4 * j)
    # bab 2: durian jatuh dua kali
    for a, b, n in ((A("2th24") + .3, kata("2th24", "6.858") + 1.2, 60), (A("2th25") + .2, kata("2th25", "8.789") + 1.2, 24)):
        for x in np.sort(rng.uniform(a, b, n)):
            L.taruh(ketuk(rng.uniform(80, 150), .16), x, rng.uniform(.018, .05), rng.uniform(-.6, .6))
    ding(kata("2naik", "28"), 587.3, .06)
    pindah(A("2atau") - .1)
    ketik(kata("2atau", "bertambah") - .3, 5, .22, .05, 500)
    ketik(kata("2atau", "buahnya") + .1, 9, .13, .04, 700)
    pindah(A("2tabel") - .1)
    ding(A("2cuma") + .3, 276, .05, -.2)
    pindah(A("2butuh") - .1)
    ketik(kata("2butuh", "jumlah"), 12, .11, .045, 800)
    # bab 3
    L.taruh(desir(2.8, .5, 160, 2600), A("3bentuk") - .9, .06)
    ding(kata("3ujung", "12"), 445.2)
    ding(kata("3ujung", "satu"), 511.4)
    pindah(A("3rendah") - .15)
    ding(kata("3rendah", "246"), 293.7)
    ding(kata("3rendah", "2.193"), 587.3)
    L.taruh(dentum(48), A("3satu") + .1, .1)
    pindah(A("3luas") - .1)
    ding(kata("3resmi", "479"), 387.5)
    ding(kata("3hitung", "958"), 511.4)
    # bab 4 dan 6: penanda saat angkanya muncul
    for j, k in enumerate(("durian", "kelapa", "lain")):
        ding(kata("4kebun", k), (445.2, 511.4, 387.5)[j], .045, -.4 + .4 * j)
    for a in (P["b4"], P["b6"]):
        for j, f in enumerate((445.2, 587.3, 890.4)):
            L.taruh(bonang(f, 1.6), a + j * .07, .055, -.2 + .2 * j)
    ketik(P["b4"] + .1, 9, .16, .06, 700)
    langkah = np.arange(A("4jalan") + .2, Z("4jalan") + .2, .42)
    for j, a in enumerate(langkah):
        L.taruh(pita(rng.standard_normal(int(.09 * SR)), 500, 2600) * np.exp(-det(.09) * 45), a, .035, (-.25, .25)[j % 2])
    # bab 5
    ding(kata("5kecil", "249"), 511.4)
    pindah(A("5awal") - .1)
    p = det(.5)
    for j in range(3):  # galat: dengung putus-putus
        L.taruh(np.sign(np.sin(2 * np.pi * (155 - 25 * j) * p)) * np.exp(-p * 7), kata("5error", "error") + j * .2, .045)
    pindah(A("5cadang") - .1)
    pindah(A("5ulang") - .1)
    ketik(A("5ulang") + .1, 8, .12, .045, 600)
    ding(kata("5nov", "29"), 587.3)
    pindah(A("5titik") - .1)
    ketik(A("5titik") + .2, 26, .07, .02, 1000)
    for j in range(5):
        L.taruh(ketuk(300, .06), A("5lemot") + .3 + j * .42, .05)
    for j in range(6):
        ding(kata("5pecah", "pecah") + j * .14, sl[j], .035, -.5 + .2 * j)
    p = det(.05)
    for j in range(26):  # rana kamera
        L.taruh(rng.standard_normal(len(p)) * (np.exp(-p * 420) + .6 * np.exp(-np.abs(p - .022) * 520)), A("5foto") + .15 + j * .1, .035, rng.uniform(-.5, .5))
    hujan = pita(rng.standard_normal(N), 900, 7000) * jendela((A("5cuaca") + .5, BAB[5] - .4), r=.9)
    L.m += stereo(hujan * .022, 0)
    L.taruh(pita(rng.standard_normal(int(2.6 * SR)), 30, 160) * np.exp(-det(2.6) * 1.6), A("5cuaca") + 1.2, .10, .3)
    # dengung drone
    bz = np.zeros(N)
    for k, d in enumerate((0, 1.7, -2.3, 3.1)):
        fase = 2 * np.pi * np.cumsum(172 + d + 5 * np.sin(2 * np.pi * (.21 + .05 * k) * t)) / SR
        bz += sum(np.sin(h * fase + k) / h ** .9 for h in range(1, 8))
    terbang = jendela((A("1udara") + .3, Z("1gunung"))) * .7 + jendela((B[4] + .3, Z("5kecil"))) * .8 + jendela((A("5cadang") + .3, Z("5cadang"))) + jendela((A("5foto"), Z("5foto"))) * .6 + jendela((B[5] + .3, A("6simul") - .4), (B[6] + .3, P["b7"]), (A("7kami"), Z("7belum")))
    L.m += stereo(pita(bz, 150, 2400) * terbang * .019, .4 * np.sin(2 * np.pi * t / 3.1))
    # bab 6
    ding(kata("6dekat", "78"), 511.4, .055, .3)
    ding(kata("6dekat", "117"), 337.4, .055, -.3)
    ding(kata("6aturan", "120"), 445.2)
    pindah(A("6simul") - .1)
    for j in range(6):
        ding(A("6simul") + .5 + j * .22, sl[j] / 2, .045, -.5 + .2 * j)
    for j in range(5):
        L.taruh(bonang(155.6, 1.0, 1.4), kata("6simul", "lima") + j * .13, .04, -.4 + .2 * j)
    for f in (146.8, 155.6):
        L.taruh(bonang(f, 1.8, 1.4), kata("6parah", "194"), .07)
    L.taruh(dentum(42, 1.2), kata("6parah", "194"), .15)
    # bab 7
    for q, f in (("7a", 387.5), ("7b", 445.2), ("7c", 511.4)):
        ding(A(q), f, .05)
    pindah(A("7bobot") - .1)
    ketik(A("7bobot") + .4, 7, .16, .045, 700)
    pindah(A("7nilai") - .1)
    for c, f in (("65", 387.5), ("61", 337.4), ("86", 587.3)):
        ding(kata("7nilai", c), f, .06)
    L.taruh(dentum(50), kata("7nilai", "86"), .1)
    pindah(A("7kami") - .1)
    ding(kata("7jaga", "90"), 511.4, .055)
    # bab 8
    for j in range(24):
        L.taruh(ketuk(rng.uniform(260, 420), .09), BAB[7] + .8 + j / 23 * (Z("8puzzle") - 2.4 - BAB[7]), .045, rng.uniform(-.6, .6))
    ding(kata("8tumpuk", "80"), 445.2)
    ding(kata("8tumpuk", "70"), 511.4)
    L.taruh(desir(2.0, .6, 200, 2500), A("8tinggi") + .6, .05)
    L.taruh(desir(1.6, .5, 160, 1800), A("8kurang") + .2, .05)
    ketik(kata("8ai", "mencari"), 9, .13, .05, 760)
    ding(kata("8tempel", "puncaknya"), 587.3)
    pindah(A("8kenapa") - .1)
    ding(kata("8k612", "612"), 293.7, .055)
    ding(kata("8k612", "520"), 511.4, .055)
    ding(kata("8target", "10"), 587.3, .055)
    # bab 9
    ding(A("9satu") + .4, 445.2)
    ketik(A("9jadwal") + .1, 6, .28, .05, 560)
    ketik(A("9tulis") + .3, 16, .12, .045, 800)
    for j, f in enumerate((293.7, 445.2, 587.3)):
        L.taruh(bonang(f, 3.0), Z("9cocok") + .3 + j * .14, .06, -.2 + .2 * j)
    return 1.4 * L.m * np.clip(t / .06, 0, 1)[:, None] * np.clip((DUR - t) / 1.6, 0, 1)[:, None]


campur_simpan(POT, KAL, DUR, P, susun(), ROOT / "outputs" / "video" / "suara5.wav", DATA / "film5.json")
