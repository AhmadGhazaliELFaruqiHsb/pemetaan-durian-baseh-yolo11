"""Bandingkan beberapa varian YOLO11 secara adil untuk CD-3 (dataset, split, dan epoch sama).

Setiap konfigurasi "model:imgsz" dilatih (atau dipakai ulang kalau sudah ada), lalu diuji pada split TEST:
  - metrik deteksi : presisi, recall, mAP50, mAP50-95 (kelas durian dan rata-rata semua kelas)
  - galat hitung   : jumlah durian terdeteksi vs label per gambar (MAE, galat total %), yang sebenarnya
                     dibutuhkan mitra, bukan hanya mAP
  - kecepatan      : ms per gambar (inferensi) dan FPS, ukuran model (juta parameter)
Hasil: outputs/bandingkan_model/perbandingan.csv dan perbandingan.md (tabel siap tempel ke laporan).

Contoh:
    python scripts/bandingkan_model.py --konfig yolo11n:640 yolo11s:640 yolo11s:1024 yolo11m:640 --epochs 100
    python scripts/bandingkan_model.py --konfig yolo11s:1024 --tanpa-latih   (hanya uji model yang sudah dilatih)
"""
import argparse
import csv
from pathlib import Path

import numpy as np
import torch
import yaml
from ultralytics import YOLO


def count_labels(label_path, cls_id):
    if not label_path.exists():
        return 0
    return sum(1 for l in label_path.read_text().splitlines() if l.strip() and int(l.split()[0]) == cls_id)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--konfig", nargs="+", default=["yolo11n:640", "yolo11s:640", "yolo11s:1024", "yolo11m:640"],
                        help="daftar model:imgsz")
    parser.add_argument("--data", default="datasets/durian/data.yaml")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch", type=int, default=-1)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--kelas", default="durian", help="kelas yang dihitung untuk galat hitung")
    parser.add_argument("--conf", type=float, default=0.25, help="ambang confidence untuk galat hitung")
    parser.add_argument("--tanpa-latih", action="store_true", help="pakai runs/bandingkan/<nama>/weights/best.pt yang ada")
    parser.add_argument("--awalan", default="bandingkan", help="awalan nama run")
    parser.add_argument("--out", type=Path, default=Path("outputs/bandingkan_model"))
    args = parser.parse_args()

    data = yaml.safe_load(Path(args.data).read_text())
    root = Path(args.data).parent if not data.get("path") else Path(data["path"])
    names = data["names"]
    cls_id = next(int(k) for k, v in names.items() if v == args.kelas)
    test_imgs = sorted((root / data["test"]).glob("*.jpg")) + sorted((root / data["test"]).glob("*.png"))
    if not test_imgs:
        raise SystemExit(f"Split test kosong di {root / data['test']}; jalankan split_by_area.py dulu")
    device = 0 if torch.cuda.is_available() else "cpu"
    runs = Path("runs/bandingkan").resolve()

    rows = []
    for konf in args.konfig:
        model_name, imgsz = konf.split(":")
        imgsz = int(imgsz)
        run_name = f"{args.awalan}_{model_name}_{imgsz}"
        best = runs / run_name / "weights" / "best.pt"
        if not args.tanpa_latih:
            print(f"\n=== Latih {run_name} ({args.epochs} epoch) ===")
            YOLO(f"models/{model_name}.pt").train(
                data=args.data, epochs=args.epochs, imgsz=imgsz, batch=args.batch, device=device,
                workers=args.workers, project=str(runs), name=run_name, exist_ok=True, patience=30,
                flipud=0.5, degrees=90, plots=False, verbose=False)
        if not best.exists():
            print(f"Lewati {run_name}: {best} tidak ada")
            continue

        model = YOLO(best)
        m = model.val(data=args.data, split="test", imgsz=imgsz, device=device, workers=args.workers,
                      plots=False, verbose=False, project=str(runs), name=f"{run_name}_test", exist_ok=True)
        # metrik kelas durian (indeks dalam daftar kelas yang muncul di test)
        ci = list(m.box.ap_class_index).index(cls_id) if cls_id in m.box.ap_class_index else None
        p_d, r_d, ap50_d, ap_d = (m.box.class_result(ci) if ci is not None else (np.nan,) * 4)

        # galat hitung per gambar + kecepatan
        errs, n_pred, n_true, t_inf = [], 0, 0, []
        for i in range(0, len(test_imgs), 8):
            batch = test_imgs[i:i + 8]
            for img, r in zip(batch, model.predict([str(p) for p in batch], imgsz=imgsz, conf=args.conf,
                                                    device=device, verbose=False)):
                pred = int((r.boxes.cls.cpu().numpy() == cls_id).sum())
                true = count_labels(root / data["test"].replace("images", "labels") / f"{img.stem}.txt", cls_id)
                errs.append(pred - true)
                n_pred += pred
                n_true += true
                t_inf.append(r.speed["inference"])
        ms = float(np.median(t_inf))
        rows.append({
            "konfigurasi": konf, "param_juta": round(sum(p.numel() for p in model.model.parameters()) / 1e6, 1),
            "presisi_durian": round(float(p_d), 3), "recall_durian": round(float(r_d), 3),
            "mAP50_durian": round(float(ap50_d), 3), "mAP50_95_durian": round(float(ap_d), 3),
            "mAP50_semua": round(float(m.box.map50), 3),
            "MAE_hitung_per_gambar": round(float(np.mean(np.abs(errs))), 2),
            "galat_total_pct": round(100 * (n_pred - n_true) / n_true, 1) if n_true else None,
            "ms_per_gambar": round(ms, 1), "FPS": round(1000 / ms, 1) if ms else None,
        })

    if not rows:
        raise SystemExit("Tidak ada model yang bisa diuji.")
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "perbandingan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    head = list(rows[0])
    md = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    md += ["| " + " | ".join(str(r[h]) for h in head) + " |" for r in rows]
    note = (f"\nSplit test: {len(test_imgs)} gambar, {args.epochs} epoch, conf {args.conf}. "
            f"Kecepatan diukur di {torch.cuda.get_device_name(0) if device == 0 else 'CPU'} "
            "(pastikan laptop di mode performa).\n")
    (args.out / "perbandingan.md").write_text("\n".join(md) + "\n" + note, encoding="utf-8")
    print("\n" + "\n".join(md) + note)
    print(f"Tabel: {args.out / 'perbandingan.csv'} dan perbandingan.md")


# Windows: proses workers menjalankan ulang skrip ini dari awal, sehingga kode wajib di dalam guard ini
if __name__ == "__main__":
    main()
