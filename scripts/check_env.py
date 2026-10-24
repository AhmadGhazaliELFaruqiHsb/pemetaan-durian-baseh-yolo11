"""Cek environment: PyTorch, CUDA/GPU, Ultralytics, SAHI, lalu uji inferensi YOLO11."""
from pathlib import Path

import torch
import ultralytics
import sahi
from ultralytics import YOLO

print(f"PyTorch      : {torch.__version__}")
print(f"CUDA tersedia: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    props = torch.cuda.get_device_properties(0)
    print(f"GPU          : {props.name} ({props.total_memory / 1024**3:.1f} GB)")
print(f"Ultralytics  : {ultralytics.__version__}")
print(f"SAHI         : {sahi.__version__}")

# Bobot awal hasil latih COCO, otomatis diunduh ke folder models/
model = YOLO("models/yolo11n.pt")
# project harus path absolut, kalau relatif Ultralytics menaruhnya di runs/detect/<project>
results = model.predict("data/raw/bus.jpg", device=0 if torch.cuda.is_available() else "cpu",
                        project=str(Path("runs").resolve()), name="cek_env", exist_ok=True, save=True)
for r in results:
    print(f"Terdeteksi {len(r.boxes)} objek, waktu inferensi {r.speed['inference']:.1f} ms")
