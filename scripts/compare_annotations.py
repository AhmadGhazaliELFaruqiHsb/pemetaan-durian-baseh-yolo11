"""Bandingkan anotasi dua penganotasi pada tile yang sama (uji konsistensi, pedoman anotasi bagian 4).

Box dicocokkan per tile secara greedy berdasarkan IoU. Anotasi A dianggap acuan, sehingga
presisi = porsi box B yang cocok dengan A, dan recall = porsi box A yang ditemukan B.

Contoh:
    python scripts/compare_annotations.py data/labels_A/blok_A data/labels_B/blok_A --iou 0.5
"""
import argparse
from pathlib import Path

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("a", type=Path, help="folder label penganotasi A (.txt YOLO)")
parser.add_argument("b", type=Path, help="folder label penganotasi B")
parser.add_argument("--iou", type=float, default=0.5)
parser.add_argument("--top", type=int, default=10, help="tampilkan N tile dengan perbedaan terbesar")
args = parser.parse_args()


def load(path):
    """Box (x0, y0, x1, y1, kelas) dari file label YOLO."""
    rows = [l.split() for l in path.read_text().splitlines() if l.strip()]
    if not rows:
        return np.zeros((0, 5))
    cls, xc, yc, w, h = np.array([r[:5] for r in rows], float).T
    return np.stack([xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2, cls], axis=1)


def iou_matrix(p, q):
    iw = np.clip(np.minimum(p[:, None, 2], q[None, :, 2]) - np.maximum(p[:, None, 0], q[None, :, 0]), 0, None)
    ih = np.clip(np.minimum(p[:, None, 3], q[None, :, 3]) - np.maximum(p[:, None, 1], q[None, :, 1]), 0, None)
    inter = iw * ih
    area = lambda x: (x[:, 2] - x[:, 0]) * (x[:, 3] - x[:, 1])
    return inter / (area(p)[:, None] + area(q)[None, :] - inter)


common = sorted({f.name for f in args.a.glob("*.txt")} & {f.name for f in args.b.glob("*.txt")})
if not common:
    raise SystemExit("Tidak ada file label yang sama di kedua folder.")

tp = n_a = n_b = 0
per_tile = []
for name in common:
    a, b = load(args.a / name), load(args.b / name)
    matched = 0
    if len(a) and len(b):
        m = iou_matrix(a, b)
        m[a[:, None, 4] != b[None, :, 4]] = 0  # hanya cocok jika kelasnya sama
        while m.size and m.max() >= args.iou:
            i, j = np.unravel_index(m.argmax(), m.shape)
            matched += 1
            m[i, :] = -1
            m[:, j] = -1
    tp += matched
    n_a += len(a)
    n_b += len(b)
    per_tile.append((len(a) + len(b) - 2 * matched, name, len(a), len(b), matched))

precision = tp / n_b if n_b else 1.0
recall = tp / n_a if n_a else 1.0
f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
count_diff = abs(n_a - n_b) / n_a if n_a else 0.0

print(f"Tile dibandingkan : {len(common)}")
print(f"Jumlah pohon      : A = {n_a}, B = {n_b} (selisih {count_diff:.1%})")
print(f"Cocok (IoU>={args.iou}) : {tp}")
print(f"Presisi {precision:.3f} | Recall {recall:.3f} | F1 {f1:.3f}")
print(f"\nTile dengan perbedaan terbesar (bahas bersama):")
for diff, name, na, nb, m in sorted(per_tile, reverse=True)[:args.top]:
    if diff:
        print(f"  {name}: A={na}, B={nb}, cocok={m}")
