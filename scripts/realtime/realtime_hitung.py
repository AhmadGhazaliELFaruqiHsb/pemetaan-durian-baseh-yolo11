"""Hitung pohon secara real-time dari video drone: YOLO11 + tracking + garis hitung.

Sumber video:
  - stream RTMP dari DJI RC 2 (DJI Fly -> Live Streaming -> RTMP) lewat server MediaMTX di laptop,
    mis. rtmp://127.0.0.1:1935/drone  (lihat docs/panduan_realtime.md)
  - file video (MP4) untuk uji atau olah setelah mendarat
  - webcam / capture card: angka indeks, mis. 0 atau 1

Setiap pohon diberi ID oleh tracker (ByteTrack) dan dihitung SATU KALI saat titik tengahnya melewati
garis hitung di tengah layar. Jumlah ini adalah PERKIRAAN cepat untuk pemantauan; pohon yang terlihat lagi
di jalur terbang berikutnya akan terhitung ulang. Hitungan akurat dan berkoordinat tetap dari mode
pemetaan (orthomosaic + fusi CHM, proses_blok.py).

Tampilan (--gaya):
  kotak   (bawaan) kotak tipis tanpa tulisan: MERAH = durian (kelas yang dihitung),
          BIRU MUDA = pohon lain; angka besar "N pohon" berwarna kuning di kiri atas.
          Kotak yang baru saja terhitung tampil lebih tebal sesaat.
  lengkap tampilan lama Ultralytics (nama kelas + skor di setiap kotak, garis kuning, panel hitam).

Cara menghitung (--hitung):
  garis   (bawaan) jumlah kumulatif pohon yang melewati garis hitung (untuk drone yang terbang lurus).
  layar   jumlah pohon yang sedang terlihat di layar (untuk drone yang diam/melayang atau foto).

Mendeteksi benda lain:
  - model bawaan YOLO11 (80 benda umum: person, car, motorcycle, ...):
      --model models/yolo11n.pt --kelas person --satuan orang
  - YOLOE dengan nama benda bebas (bahasa Inggris), tanpa melatih model:
      --model models/yoloe-11s-seg.pt --teks "palm tree, banana plant" --kelas "palm tree" --satuan kelapa
    Kalau --kelas tidak diisi, semua benda di --teks ikut dihitung.

Tombol saat jendela tampil: q = keluar, r = reset hitungan.

Contoh:
    python scripts/realtime_hitung.py --source rtmp://127.0.0.1:1935/drone --model runs/train/durian/weights/best.pt
    python scripts/realtime_hitung.py --source data/raw/20261106/DJI_0001.MP4 --model best.pt --simpan
    python scripts/realtime_hitung.py --source 1 --model best.pt --hitung layar
    python scripts/realtime_hitung.py --source video.mp4 --model best.pt --gaya lengkap
"""
import argparse
import csv
import time
from datetime import datetime
from pathlib import Path

import cv2
import torch
from ultralytics import YOLO

MERAH = (0, 0, 255)        # BGR: durian / kelas yang dihitung
BIRU_MUDA = (255, 255, 0)  # BGR: pohon lain
KUNING = (0, 255, 255)


def teks_bergaris(img, teks, org, skala, warna, tebal):
    """Tulisan dengan garis tepi hitam supaya tetap terbaca di atas daun/langit."""
    cv2.putText(img, teks, org, cv2.FONT_HERSHEY_DUPLEX, skala, (0, 0, 0), tebal + 4, cv2.LINE_AA)
    cv2.putText(img, teks, org, cv2.FONT_HERSHEY_DUPLEX, skala, warna, tebal, cv2.LINE_AA)


def gambar_kotak(frame, boxes, target, baru_dihitung, skala_garis):
    """Gaya 'kotak': kotak tipis tanpa tulisan, warna menurut kelas."""
    view = frame.copy()
    if boxes is None or len(boxes) == 0:
        return view
    xyxy = boxes.xyxy.int().tolist()
    cls = boxes.cls.int().tolist()
    ids = boxes.id.int().tolist() if boxes.id is not None else [None] * len(xyxy)
    for (x0, y0, x1, y1), c, tid in zip(xyxy, cls, ids):
        warna = MERAH if c in target else BIRU_MUDA
        tebal = skala_garis * 3 if tid is not None and tid in baru_dihitung else skala_garis
        cv2.rectangle(view, (x0, y0), (x1, y1), warna, tebal)
    return view


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="URL RTMP/RTSP, path video, atau indeks kamera (0)")
    parser.add_argument("--model", required=True, help="bobot YOLO11 (.pt, atau .engine hasil ekspor TensorRT)")
    parser.add_argument("--kelas", nargs="+", default=None,
                        help="nama kelas yang dihitung (bawaan: durian, atau semua benda di --teks)")
    parser.add_argument("--teks", default=None,
                        help="YOLOE: nama benda yang dicari, bahasa Inggris, dipisah koma, mis. 'person, palm tree'")
    parser.add_argument("--conf", type=float, default=0.4,
                        help="ambang keyakinan; kotak di bawah ini tidak ditampilkan/dihitung")
    parser.add_argument("--boleh-tumpuk", action="store_true",
                        help="matikan NMS lintas kelas (bawaan: satu pohon hanya boleh punya satu kotak)")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--tracker", default="bytetrack.yaml")
    parser.add_argument("--garis", choices=["horizontal", "vertikal"], default="horizontal",
                        help="horizontal untuk drone yang maju ke depan (objek bergerak atas-bawah)")
    parser.add_argument("--posisi-garis", type=float, default=0.5, help="posisi garis hitung (0-1 dari tepi)")
    parser.add_argument("--gaya", choices=["kotak", "lengkap"], default="kotak", help="gaya tampilan")
    parser.add_argument("--hitung", choices=["garis", "layar"], default="garis",
                        help="garis = kumulatif lewat garis; layar = jumlah yang terlihat sekarang")
    parser.add_argument("--tampil-garis", action="store_true", help="gaya kotak: tampilkan garis hitung kuning")
    parser.add_argument("--hanya-target", action="store_true",
                        help="hanya deteksi kelas yang dihitung (pohon lain tidak ditampilkan)")
    parser.add_argument("--satuan", default="pohon", help="kata setelah angka, mis. 'pohon' atau 'durian'")
    parser.add_argument("--no-show", action="store_true", help="tanpa jendela tampilan (mis. uji di server)")
    parser.add_argument("--simpan", action="store_true", help="simpan video hasil (beranotasi)")
    parser.add_argument("--out", type=Path, default=Path("outputs/realtime"))
    args = parser.parse_args()

    if args.teks:
        from ultralytics import YOLOE
        daftar = [k.strip() for k in args.teks.split(",") if k.strip()]
        model = YOLOE(args.model)
        model.set_classes(daftar, model.get_text_pe(daftar))
        if args.kelas is None:
            args.kelas = daftar
    else:
        model = YOLO(args.model)
    if args.kelas is None:
        args.kelas = ["durian"]
    names = model.names
    target = {i for i, n in names.items() if n in args.kelas}
    if not target:
        raise SystemExit(f"Kelas {args.kelas} tidak ada di model. Kelas model: {list(names.values())}")
    device = 0 if torch.cuda.is_available() else "cpu"
    # FP16 di GPU ~2x lebih cepat; model .engine (TensorRT) sudah membawa presisinya sendiri
    speed_kw = {"quantize": "fp16"} if device == 0 and not str(args.model).endswith(".engine") else {}
    classes = sorted(target) if args.hanya_target else None

    source = int(args.source) if args.source.isdigit() else args.source
    is_stream = isinstance(source, int) or "://" in str(source)
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        raise SystemExit(f"Tidak bisa membuka sumber video: {args.source}")

    args.out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = args.out / f"hitung_{stamp}.csv"
    log = open(log_path, "w", newline="", encoding="utf-8")
    logw = csv.writer(log)
    logw.writerow(["waktu", "detik", "frame", "jumlah_dihitung", "terdeteksi_di_layar", "fps"])
    writer = None

    last_pos = {}  # id track -> posisi titik tengah terhadap garis (-1 sebelum, +1 sesudah)
    counted = set()
    baru = {}      # id track -> frame saat dihitung (untuk efek kotak tebal sesaat)
    frame_i, t0, fps, last_log, retries = 0, time.time(), 0.0, -1, 0
    print(f"Mulai: {args.source} | kelas {args.kelas} | device {device} | gaya {args.gaya} | "
          f"hitung {args.hitung} | q = keluar, r = reset")
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                if is_stream and retries < 30:
                    # stream RTMP bisa putus sesaat (sinyal RC 2 / Wi-Fi): coba sambung ulang
                    retries += 1
                    print(f"\rStream terputus, menyambung ulang ({retries}/30) ...", end="")
                    time.sleep(1)
                    cap.release()
                    cap = cv2.VideoCapture(source)
                    continue
                break
            retries = 0
            tic = time.time()
            r = model.track(frame, persist=True, conf=args.conf, imgsz=args.imgsz, classes=classes,
                            agnostic_nms=not args.boleh_tumpuk,
                            tracker=args.tracker, device=device, verbose=False, **speed_kw)[0]
            h, w = frame.shape[:2]
            line = (h if args.garis == "horizontal" else w) * args.posisi_garis

            n_screen = 0
            if r.boxes is not None and len(r.boxes):
                cls_all = r.boxes.cls.int().tolist()
                n_screen = sum(1 for c in cls_all if c in target)
                if r.boxes.id is not None:
                    ids = r.boxes.id.int().tolist()
                    xyxy = r.boxes.xyxy.tolist()
                    for tid, c_id, (x0, y0, x1, y1) in zip(ids, cls_all, xyxy):
                        if c_id not in target:
                            continue
                        c = (y0 + y1) / 2 if args.garis == "horizontal" else (x0 + x1) / 2
                        pos = -1 if c < line else 1
                        if tid in last_pos and last_pos[tid] != pos and tid not in counted:
                            counted.add(tid)  # melewati garis (arah mana pun) -> dihitung sekali
                            baru[tid] = frame_i
                        last_pos[tid] = pos

            dt = time.time() - tic
            fps = 0.9 * fps + 0.1 * (1 / dt) if fps else 1 / dt
            frame_i += 1
            jumlah = len(counted) if args.hitung == "garis" else n_screen

            p0, p1 = ((0, int(line)), (w, int(line))) if args.garis == "horizontal" else ((int(line), 0), (int(line), h))
            if args.gaya == "kotak":
                skala = max(1, round(w / 1280))  # tebal garis & huruf menyesuaikan resolusi
                baru_dihitung = {t for t, f in baru.items() if frame_i - f <= 15}
                view = gambar_kotak(frame, r.boxes, target, baru_dihitung, skala)
                if args.tampil_garis and args.hitung == "garis":
                    cv2.line(view, p0, p1, KUNING, skala)
                teks_bergaris(view, f"{jumlah} {args.satuan}", (16, int(52 * skala)), 1.5 * skala, KUNING, 2 * skala)
                teks_bergaris(view, f"di layar: {n_screen}  |  {fps:.0f} FPS", (18, int(84 * skala)),
                              0.6 * skala, (255, 255, 255), max(1, skala))
            else:
                view = r.plot(line_width=2, font_size=12)
                cv2.line(view, p0, p1, KUNING, 2)
                cv2.rectangle(view, (0, 0), (430, 70), (0, 0, 0), -1)
                cv2.putText(view, f"Pohon dihitung: {jumlah}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                cv2.putText(view, f"Di layar: {n_screen}  |  {fps:.0f} FPS", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                            (255, 255, 255), 2)

            elapsed = time.time() - t0
            if int(elapsed) != last_log:
                last_log = int(elapsed)
                logw.writerow([datetime.now().strftime("%H:%M:%S"), last_log, frame_i, len(counted), n_screen,
                               round(fps, 1)])
                log.flush()
            if args.simpan:
                if writer is None:
                    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30
                    writer = cv2.VideoWriter(str(args.out / f"hitung_{stamp}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"),
                                             src_fps, (view.shape[1], view.shape[0]))
                writer.write(view)
            if not args.no_show:
                cv2.imshow("Hitung pohon real-time (q = keluar, r = reset)", view)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                if key == ord("r"):
                    counted.clear()
                    last_pos.clear()
                    baru.clear()
                # jendela ditutup dengan tombol X: berhenti dengan rapi supaya video tetap tersimpan
                if cv2.getWindowProperty("Hitung pohon real-time (q = keluar, r = reset)", cv2.WND_PROP_VISIBLE) < 1:
                    break
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        if writer:
            writer.release()
        log.close()
        cv2.destroyAllWindows()
    if args.hitung == "garis":
        print(f"\nSelesai: {len(counted)} {args.satuan} dihitung dari {frame_i} frame, rata-rata {fps:.0f} FPS")
    else:
        print(f"\nSelesai: {frame_i} frame, rata-rata {fps:.0f} FPS (mode layar: jumlah per detik ada di log CSV)")
    print(f"Log: {log_path}" + (f" | Video: {args.out / f'hitung_{stamp}.mp4'}" if args.simpan else ""))


if __name__ == "__main__":
    main()
