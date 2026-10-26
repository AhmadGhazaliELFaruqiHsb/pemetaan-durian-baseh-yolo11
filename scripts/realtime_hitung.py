"""Hitung pohon secara real-time dari video drone: YOLO11 + tracking + garis hitung.

Sumber video:
  - stream RTMP dari DJI RC 2 (DJI Fly -> Live Streaming -> RTMP) lewat server MediaMTX di laptop,
    mis. rtmp://127.0.0.1:1935/drone  (lihat docs/panduan_realtime.md)
  - file video (MP4) untuk uji atau olah setelah mendarat
  - webcam / capture card: angka indeks, mis. 0

Setiap pohon diberi ID oleh tracker (ByteTrack) dan dihitung SATU KALI saat titik tengahnya melewati
garis hitung di tengah layar. Jumlah ini adalah PERKIRAAN cepat untuk pemantauan; pohon yang terlihat lagi
di jalur terbang berikutnya akan terhitung ulang. Hitungan akurat dan berkoordinat tetap dari mode
pemetaan (orthomosaic + fusi CHM, proses_blok.py).

Tombol saat jendela tampil: q = keluar, r = reset hitungan.

Contoh:
    python scripts/realtime_hitung.py --source rtmp://127.0.0.1:1935/drone --model runs/train/durian/weights/best.pt
    python scripts/realtime_hitung.py --source data/raw/20261106/DJI_0001.MP4 --model best.pt --simpan
"""
import argparse
import csv
import time
from datetime import datetime
from pathlib import Path

import cv2
import torch
from ultralytics import YOLO


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="URL RTMP/RTSP, path video, atau indeks kamera (0)")
    parser.add_argument("--model", required=True, help="bobot YOLO11 (.pt, atau .engine hasil ekspor TensorRT)")
    parser.add_argument("--kelas", nargs="+", default=["durian"], help="nama kelas yang dihitung")
    parser.add_argument("--conf", type=float, default=0.35)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--tracker", default="bytetrack.yaml")
    parser.add_argument("--garis", choices=["horizontal", "vertikal"], default="horizontal",
                        help="horizontal untuk drone yang maju ke depan (objek bergerak atas-bawah)")
    parser.add_argument("--posisi-garis", type=float, default=0.5, help="posisi garis hitung (0-1 dari tepi)")
    parser.add_argument("--no-show", action="store_true", help="tanpa jendela tampilan (mis. uji di server)")
    parser.add_argument("--simpan", action="store_true", help="simpan video hasil (beranotasi)")
    parser.add_argument("--out", type=Path, default=Path("outputs/realtime"))
    args = parser.parse_args()

    model = YOLO(args.model)
    names = model.names
    target = {i for i, n in names.items() if n in args.kelas}
    if not target:
        raise SystemExit(f"Kelas {args.kelas} tidak ada di model. Kelas model: {list(names.values())}")
    device = 0 if torch.cuda.is_available() else "cpu"
    # FP16 di GPU ~2x lebih cepat; model .engine (TensorRT) sudah membawa presisinya sendiri
    speed_kw = {"quantize": "fp16"} if device == 0 and not str(args.model).endswith(".engine") else {}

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
    frame_i, t0, fps, last_log, retries = 0, time.time(), 0.0, -1, 0
    print(f"Mulai: {args.source} | kelas {args.kelas} | device {device} | q = keluar, r = reset")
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
        r = model.track(frame, persist=True, conf=args.conf, imgsz=args.imgsz, classes=sorted(target),
                        tracker=args.tracker, device=device, verbose=False, **speed_kw)[0]
        h, w = frame.shape[:2]
        line = (h if args.garis == "horizontal" else w) * args.posisi_garis

        n_screen = 0
        if r.boxes is not None and r.boxes.id is not None:
            ids = r.boxes.id.int().tolist()
            xyxy = r.boxes.xyxy.tolist()
            n_screen = len(ids)
            for tid, (x0, y0, x1, y1) in zip(ids, xyxy):
                c = (y0 + y1) / 2 if args.garis == "horizontal" else (x0 + x1) / 2
                pos = -1 if c < line else 1
                if tid in last_pos and last_pos[tid] != pos and tid not in counted:
                    counted.add(tid)  # melewati garis (arah mana pun) -> dihitung sekali
                last_pos[tid] = pos

        dt = time.time() - tic
        fps = 0.9 * fps + 0.1 * (1 / dt) if fps else 1 / dt
        frame_i += 1
        view = r.plot(line_width=2, font_size=12)
        p0, p1 = ((0, int(line)), (w, int(line))) if args.garis == "horizontal" else ((int(line), 0), (int(line), h))
        cv2.line(view, p0, p1, (0, 255, 255), 2)
        cv2.rectangle(view, (0, 0), (430, 70), (0, 0, 0), -1)
        cv2.putText(view, f"Pohon dihitung: {len(counted)}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
        cv2.putText(view, f"Di layar: {n_screen}  |  {fps:.0f} FPS", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    (255, 255, 255), 2)

        elapsed = time.time() - t0
        if int(elapsed) != last_log:
            last_log = int(elapsed)
            logw.writerow([datetime.now().strftime("%H:%M:%S"), last_log, frame_i, len(counted), n_screen, round(fps, 1)])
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

    cap.release()
    if writer:
        writer.release()
    log.close()
    cv2.destroyAllWindows()
    print(f"\nSelesai: {len(counted)} pohon dihitung dari {frame_i} frame, rata-rata {fps:.0f} FPS")
    print(f"Log: {log_path}" + (f" | Video: {args.out / f'hitung_{stamp}.mp4'}" if args.simpan else ""))


if __name__ == "__main__":
    main()
