"""Ambil frame dari video drone setiap N detik (untuk metode pengambilan data berbasis video, CD-1 subbab 1.2).

Contoh:
    python scripts/extract_frames.py data/raw/video_contoh/video1.mp4 --every 1.0
"""
import argparse
from pathlib import Path

import cv2

parser = argparse.ArgumentParser()
parser.add_argument("video", type=Path)
parser.add_argument("--every", type=float, default=1.0, help="jarak antar frame (detik)")
parser.add_argument("--out", type=Path, default=None, help="default: <folder video>/frames/<nama video>")
args = parser.parse_args()

out = args.out or args.video.parent / "frames" / args.video.stem
out.mkdir(parents=True, exist_ok=True)
cap = cv2.VideoCapture(str(args.video))
fps = cap.get(cv2.CAP_PROP_FPS)
n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
step = max(1, round(fps * args.every))

saved = 0
for i in range(0, n, step):
    cap.set(cv2.CAP_PROP_POS_FRAMES, i)
    ok, frame = cap.read()
    if not ok:
        break
    cv2.imwrite(str(out / f"{args.video.stem}_t{i / fps:06.2f}.jpg"), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
    saved += 1
print(f"{args.video.name}: {n / fps:.1f} s, {fps:.1f} fps -> {saved} frame disimpan di {out}")
