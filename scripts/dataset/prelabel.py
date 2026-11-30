"""Buat LABEL AWAL otomatis untuk tile, lalu paketkan untuk diimpor ke CVAT dan dikoreksi penganotasi.

Tiga sumber label awal:
  --contoh   YOLOE visual prompt: tandai beberapa pohon (5-10 box) di SATU tile dengan CVAT/editor
             lain, ekspor ke .txt YOLO, lalu YOLOE mencari pohon yang mirip di semua tile.
  --text     YOLOE prompt teks (mis. "tree crown"); hasilnya kurang baik untuk citra udara
             (lihat percobaan video), hanya sebagai cadangan.
  --model    model YOLO11 hasil training sebelumnya (best.pt), untuk iterasi anotasi berikutnya.

Label awal BUKAN ground truth: semua box wajib diperiksa sesuai docs/pedoman_anotasi.md.

Contoh:
    python scripts/prelabel.py data/tiles/blok_A --contoh data/labels/blok_A/blok_A_r000000_c000768.txt
    python scripts/prelabel.py data/tiles/blok_B --model runs/train/durian/weights/best.pt
Impor ke CVAT: Task -> Actions -> Upload annotations -> format "YOLO 1.1" -> pilih file .zip hasil skrip ini.
"""
import argparse
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

parser = argparse.ArgumentParser()
parser.add_argument("tiles", type=Path, help="folder tile JPG (hasil tile_orthomosaic.py)")
src = parser.add_mutually_exclusive_group(required=True)
src.add_argument("--contoh", type=Path, help="label .txt YOLO berisi beberapa contoh pohon pada satu tile")
src.add_argument("--text", help="prompt teks untuk YOLOE, mis. 'tree crown'")
src.add_argument("--model", help="bobot YOLO11 hasil training (best.pt)")
parser.add_argument("--yoloe", default="models/yoloe-11s-seg.pt")
# ambang rendah: menghapus box salah lebih cepat daripada menggambar box yang terlewat
parser.add_argument("--conf", type=float, default=0.1)
parser.add_argument("--imgsz", type=int, default=1280)
parser.add_argument("--names", nargs="+", default=["durian", "pohon_lain"],
                    help="nama kelas sesuai urutan id di label (sama dengan datasets/durian/data.yaml)")
parser.add_argument("--min-px", type=float, default=0, help="buang box yang sisi rata-ratanya < ini (piksel)")
parser.add_argument("--max-px", type=float, default=0, help="buang box yang sisi rata-ratanya > ini (0 = tanpa batas)")
parser.add_argument("--dedup-ios", type=float, default=0.6,
                    help="buang box yang irisannya > nilai ini x luasnya sendiri dengan box lain ber-confidence lebih tinggi")
parser.add_argument("--contoh-gambar", type=Path, default=None,
                    help="gambar untuk --contoh jika tidak berada di folder tiles (mis. contoh dari area lain)")
parser.add_argument("--out", type=Path, default=Path("data/labels_awal"))
args = parser.parse_args()

images = sorted(p for p in args.tiles.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
if not images:
    raise SystemExit(f"Tidak ada gambar di {args.tiles}")

if args.model:
    from ultralytics import YOLO
    model = YOLO(args.model)
else:
    from ultralytics import YOLOE
    model = YOLOE(args.yoloe)
    if args.text:
        model.set_classes([args.text], model.get_text_pe([args.text]))
    else:
        from ultralytics.models.yolo.yoloe import YOLOEVPSegPredictor

        ref = args.contoh_gambar or next((p for p in images if p.stem == args.contoh.stem), None)
        if ref is None:
            raise SystemExit(f"Tile untuk {args.contoh.name} tidak ada di {args.tiles}; berikan --contoh-gambar")
        w, h = Image.open(ref).size
        rows = np.array([l.split()[:5] for l in args.contoh.read_text().splitlines() if l.strip()], float)
        if not len(rows):
            raise SystemExit(f"{args.contoh} kosong; tandai minimal 3 pohon sebagai contoh")
        cls, xc, yc, bw, bh = rows.T
        cls = cls.astype(int)
        # YOLOE butuh id kelas berurutan 0..n-1 pada contoh; semua kelas di --names harus punya contoh
        missing = sorted(set(range(len(args.names))) - set(cls))
        if missing:
            raise SystemExit(f"Contoh belum memuat kelas {[args.names[m] for m in missing]}")
        boxes = np.stack([(xc - bw / 2) * w, (yc - bh / 2) * h, (xc + bw / 2) * w, (yc + bh / 2) * h], axis=1)
        # dengan refer_image, YOLOE menyimpan embedding visual contoh sebagai kelas model,
        # sehingga predict berikutnya (tanpa visual_prompts) mencari objek yang mirip di semua tile
        model.predict(str(ref), refer_image=str(ref), predictor=YOLOEVPSegPredictor, imgsz=args.imgsz,
                      visual_prompts={"bboxes": boxes, "cls": cls}, verbose=False)
        print(f"Contoh dari {Path(ref).name}: " + ", ".join(f"{(cls == k).sum()} {n}" for k, n in enumerate(args.names)))

def filter_boxes(xyxy, conf):
    """Indeks box yang dipertahankan: ukuran wajar untuk satu tajuk dan tidak menumpuk pada box lain."""
    side = ((xyxy[:, 2] - xyxy[:, 0]) + (xyxy[:, 3] - xyxy[:, 1])) / 2
    ok = side >= args.min_px
    if args.max_px:
        ok &= side <= args.max_px
    keep = []
    area = (xyxy[:, 2] - xyxy[:, 0]) * (xyxy[:, 3] - xyxy[:, 1])
    for i in np.argsort(-conf):
        if not ok[i]:
            continue
        if keep:
            k = np.array(keep)
            iw = np.clip(np.minimum(xyxy[i, 2], xyxy[k, 2]) - np.maximum(xyxy[i, 0], xyxy[k, 0]), 0, None)
            ih = np.clip(np.minimum(xyxy[i, 3], xyxy[k, 3]) - np.maximum(xyxy[i, 1], xyxy[k, 1]), 0, None)
            # box besar yang membungkus beberapa tajuk juga terbuang karena irisannya besar terhadap box kecil
            if (iw * ih / np.minimum(area[i], area[k]) > args.dedup_ios).any():
                continue
        keep.append(i)
    return np.array(sorted(keep), dtype=int)


out = args.out / args.tiles.name
out.mkdir(parents=True, exist_ok=True)
total = 0
for i in range(0, len(images), 16):
    batch = images[i:i + 16]
    for img, r in zip(batch, model.predict([str(p) for p in batch], conf=args.conf, imgsz=args.imgsz,
                                           verbose=False, max_det=1000)):
        xywhn = r.boxes.xywhn.cpu().numpy()
        cls = r.boxes.cls.cpu().numpy().astype(int)
        keep = filter_boxes(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())
        xywhn, cls = xywhn[keep], cls[keep]
        (out / f"{img.stem}.txt").write_text("".join(f"{c} {x:.6f} {y:.6f} {w:.6f} {h:.6f}\n"
                                                     for c, (x, y, w, h) in zip(cls, xywhn)))
        total += len(xywhn)
    print(f"\rLabel awal: {min(i + 16, len(images))}/{len(images)} tile", end="")
print(f"\n{total} box untuk {len(images)} tile -> {out}")

# paket YOLO 1.1 untuk CVAT (nama file gambar harus sama dengan yang diunggah ke task CVAT)
zip_path = args.out / f"{args.tiles.name}_cvat_yolo1.1.zip"
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("obj.names", "".join(f"{n}\n" for n in args.names))
    z.writestr("obj.data", f"classes = {len(args.names)}\nnames = obj.names\ntrain = train.txt\n")
    z.writestr("train.txt", "".join(f"obj_train_data/{p.name}\n" for p in images))
    for p in images:
        z.write(out / f"{p.stem}.txt", f"obj_train_data/{p.stem}.txt")
print(f"Paket CVAT: {zip_path}")
