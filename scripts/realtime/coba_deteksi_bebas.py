"""Coba deteksi benda apa saja dengan YOLO, dari webcam, capture card, atau file video.

Dua mode:
  coco : YOLO11 bawaan (models/yolo11n.pt), mengenal 80 benda umum
         (person, car, motorcycle, bottle, cell phone, chair, dog, ...).
  teks : YOLOE (models/yoloe-11s-seg.pt), mendeteksi benda apa pun yang namanya ditulis
         dalam bahasa Inggris, mis. "tree, palm tree, banana plant, house, person".

Contoh:
    python scripts/coba_deteksi_bebas.py --mode coco --source 0
    python scripts/coba_deteksi_bebas.py --mode teks --kelas "tree, palm tree, person" --source 0
    python scripts/coba_deteksi_bebas.py --mode coco --source data/raw/20261107/rekaman_avata_crop.mp4

Tombol saat jendela tampil: q = keluar, p = jeda/lanjut, s = simpan gambar layar.
"""
import argparse
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import cv2
import torch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["coco", "teks"], default="coco")
    parser.add_argument("--source", default="0", help="0 = webcam laptop, 1 = capture card, atau path video")
    parser.add_argument("--kelas", default="person, tree, palm tree, banana plant, house, car, motorcycle",
                        help="mode teks: nama benda dalam bahasa Inggris, dipisah koma")
    parser.add_argument("--conf", type=float, default=0.3)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--simpan", action="store_true", help="simpan video hasil ke outputs/coba")
    args = parser.parse_args()

    device = 0 if torch.cuda.is_available() else "cpu"
    if args.mode == "coco":
        from ultralytics import YOLO
        model = YOLO("models/yolo11n.pt")
        judul = "YOLO11 - 80 benda umum"
    else:
        from ultralytics import YOLOE
        kelas = [k.strip() for k in args.kelas.split(",") if k.strip()]
        model = YOLOE("models/yoloe-11s-seg.pt")
        model.set_classes(kelas, model.get_text_pe(kelas))
        judul = "YOLOE - " + ", ".join(kelas)
    print(f"Mode {args.mode} | device {device} | kelas: {list(model.names.values())[:12]}")

    source = int(args.source) if args.source.isdigit() else args.source
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        raise SystemExit(f"Tidak bisa membuka sumber: {args.source}. Coba 0 untuk webcam laptop.")

    out_dir = Path("outputs/coba")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    writer = None
    win = f"{judul}  (q = keluar, p = jeda, s = simpan gambar)"
    fps, paused, view = 0.0, False, None

    while True:
        if not paused:
            ok, frame = cap.read()
            if not ok:
                break
            tic = time.time()
            r = model.predict(frame, conf=args.conf, imgsz=args.imgsz, device=device, verbose=False)[0]
            dt = time.time() - tic
            fps = 0.9 * fps + 0.1 / max(dt, 1e-6) if fps else 1 / max(dt, 1e-6)
            view = r.plot(line_width=2, font_size=12)
            jumlah = Counter(model.names[int(c)] for c in r.boxes.cls) if r.boxes is not None else Counter()
            teks = ["  ".join(f"{k}: {v}" for k, v in jumlah.most_common(4)) or "tidak ada deteksi",
                    f"{fps:.0f} FPS | conf {args.conf}"]
            cv2.rectangle(view, (0, 0), (max(430, 14 * len(teks[0])), 66), (0, 0, 0), -1)
            for i, t in enumerate(teks):
                cv2.putText(view, t, (10, 26 + 30 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            if args.simpan:
                if writer is None:
                    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30
                    writer = cv2.VideoWriter(str(out_dir / f"coba_{args.mode}_{stamp}.mp4"),
                                             cv2.VideoWriter_fourcc(*"mp4v"), src_fps,
                                             (view.shape[1], view.shape[0]))
                writer.write(view)
        cv2.imshow(win, view)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("p"):
            paused = not paused
        if key == ord("s"):
            p = out_dir / f"layar_{datetime.now().strftime('%H%M%S')}.jpg"
            cv2.imwrite(str(p), view)
            print(f"Gambar disimpan: {p}")

    cap.release()
    if writer:
        writer.release()
    cv2.destroyAllWindows()
    print(f"Selesai. Hasil (kalau disimpan) ada di {out_dir}")


if __name__ == "__main__":
    main()
