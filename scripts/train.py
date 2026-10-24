"""Latih YOLO11 untuk deteksi pohon durian.

Contoh:
    python scripts/train.py --model yolo11s.pt --epochs 100 --imgsz 640
"""
import argparse
from pathlib import Path

from ultralytics import YOLO


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="yolo11s.pt", help="bobot awal (yolo11n/s/m.pt)")
    parser.add_argument("--data", default="datasets/durian/data.yaml")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    # batch=-1: Ultralytics memilih batch otomatis sesuai VRAM (RTX 4050 = 6 GB)
    parser.add_argument("--batch", type=int, default=-1)
    # proses pembaca data paralel; kecilkan (0-2) kalau laptop terasa berat saat training
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--name", default="durian")
    args = parser.parse_args()

    model = YOLO(f"models/{args.model}")
    model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=0,
        workers=args.workers,
        project=str(Path("runs/train").resolve()),
        name=args.name,
        patience=30,
        # citra udara tegak lurus: arah atas/bawah tidak bermakna
        flipud=0.5,
        degrees=90,
    )
    model.val(data=args.data, split="test")


# Windows: proses workers menjalankan ulang skrip ini dari awal, sehingga training wajib di dalam guard ini
if __name__ == "__main__":
    main()
