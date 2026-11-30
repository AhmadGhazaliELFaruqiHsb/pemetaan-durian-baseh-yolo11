"""Bangun dan jalankan Dashboard Sebaran Durian Desa Baseh di browser default.

Mode:
  (bawaan)  Bangun dashboard asli dari hasil proses_blok.py (outputs/*/info_blok.json)
            dan buka outputs/dashboard/dashboard_baseh.html di browser default.
  --demo    Bangun dashboard contoh dengan data sintetis (16 durian, 2 kebun, evaluasi)
            dan buka outputs/dashboard/dashboard_contoh.html di browser default.
  --serve   Jalankan server HTTP lokal (http://127.0.0.1:<port>) alih-alih membuka file://.

Contoh:
    python dashboard/jalankan_dashboard.py
    python dashboard/jalankan_dashboard.py --demo
    python dashboard/jalankan_dashboard.py --demo --serve --port 8080
"""
import argparse
import functools
import http.server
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
    parser = argparse.ArgumentParser(description="Bangun dan buka Dashboard Sebaran Durian Desa Baseh")
    parser.add_argument("--demo", action="store_true",
                        help="buat dashboard contoh (data sintetis) untuk melihat lapisan pohon dan evaluasi")
    parser.add_argument("--tanpa-bangun", action="store_true",
                        help="langsung buka file HTML yang sudah ada tanpa membangun ulang")
    parser.add_argument("--tanpa-buka", action="store_true",
                        help="bangun file HTML saja tanpa membuka browser")
    parser.add_argument("--serve", action="store_true",
                        help="sajikan lewat server HTTP lokal (http://127.0.0.1:<port>)")
    parser.add_argument("--port", type=int, default=8080, help="port server lokal saat --serve (default: 8080)")
    args = parser.parse_args()

    out_dir = ROOT / "outputs" / "dashboard"
    html_file = out_dir / ("dashboard_contoh.html" if args.demo else "dashboard_baseh.html")

    if not args.tanpa_bangun or not html_file.exists():
        script = DASH / ("buat_demo_dashboard.py" if args.demo else "buat_dashboard.py")
        subprocess.run([sys.executable, str(script)], cwd=ROOT, check=True)

    if not html_file.exists():
        raise SystemExit(f"File dashboard tidak ditemukan: {html_file}")

    if args.serve:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out_dir))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
        url = f"http://127.0.0.1:{args.port}/{html_file.name}"
        print(f"Dashboard berjalan di: {url}  (Tekan Ctrl+C untuk berhenti)")
        if not args.tanpa_buka:
            buka_browser(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nServer dashboard dihentikan.")
        finally:
            server.server_close()
    else:
        print(f"Siap dibuka: {html_file}")
        if not args.tanpa_buka:
            buka_browser(str(html_file))


if __name__ == "__main__":
    main()
