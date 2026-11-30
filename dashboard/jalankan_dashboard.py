"""Runner utama Dashboard Deteksi Pohon Durian (YOLO11).

Mode:
  (bawaan)  Jalankan server Dashboard Monitoring Drone (USB-to-HDMI) & Upload Video
            di http://127.0.0.1:8080 lalu buka otomatis di browser default Windows.
  --peta    Bangun & buka peta sebaran durian offline (outputs/dashboard/dashboard_baseh.html).
  --demo    Bangun & buka peta sebaran durian contoh data sintetis (dashboard_contoh.html).

Contoh:
    python dashboard/jalankan_dashboard.py
    python dashboard/jalankan_dashboard.py --model models/yolo11n.pt --port 8080
    python dashboard/jalankan_dashboard.py --peta
"""
import argparse
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DASH = Path(__file__).resolve().parent


def buka_browser(target: str) -> None:
    if os.name == "nt" and not target.startswith(("http://", "https://")):
        os.startfile(target)  # noqa: S606 - buka di browser default Windows
    else:
        webbrowser.open(target)


def main() -> None:
    parser = argparse.ArgumentParser(description="Jalankan Dashboard Deteksi Pohon Durian (YOLO11)")
    parser.add_argument("--port", type=int, default=8080, help="port server dashboard live (default: 8080)")
    parser.add_argument("--host", default="127.0.0.1", help="host server dashboard live (default: 127.0.0.1)")
    parser.add_argument("--model", default=None, help="bobot YOLO11 default (mis. models/yolo11n.pt atau best.pt)")
    parser.add_argument("--peta", action="store_true", help="bangun & buka peta offline Desa Baseh (HTML)")
    parser.add_argument("--demo", action="store_true", help="bangun & buka peta offline contoh data sintetis")
    parser.add_argument("--tanpa-buka", action="store_true", help="jangan buka browser otomatis")
    args = parser.parse_args()

    if args.peta or args.demo:
        out_dir = ROOT / "outputs" / "dashboard"
        html_file = out_dir / ("dashboard_contoh.html" if args.demo else "dashboard_baseh.html")
        script = DASH / ("buat_demo_dashboard.py" if args.demo else "buat_dashboard.py")
        subprocess.run([sys.executable, str(script)], cwd=ROOT, check=True)
        print(f"Siap dibuka: {html_file}")
        if not args.tanpa_buka:
            buka_browser(str(html_file))
        return

    sys.path.insert(0, str(DASH))
    from server_dashboard import jalankan_server  # noqa: E402

    jalankan_server(
        host=args.host,
        port=args.port,
        default_model=args.model,
        buka_browser=not args.tanpa_buka,
    )


if __name__ == "__main__":
    main()
