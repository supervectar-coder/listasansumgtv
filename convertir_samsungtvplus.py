#!/usr/bin/env python3
"""
Convierte una lista M3U con enlaces jmp2.uk siguiendo redirecciones HTTP.
No puede resolver enlaces que requieran DRM, JavaScript, cookies privadas
o una sesión autenticada. Las URLs finales pueden ser temporales.
"""
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

PLAYLIST_URL = (
    "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/"
    "refs/heads/main/playlists/samsungtvplus_es.m3u"
)
OUTPUT_FILE = "samsungtvplus_es_convertida.m3u"
REPORT_FILE = "samsungtvplus_es_informe.txt"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
}
TIMEOUT = (12, 25)


def get_attr(line, name):
    m = re.search(r'(?:^|\s)' + re.escape(name) + r'="([^"]*)"', line, re.I)
    return m.group(1) if m else ""


def resolve_url(session, url):
    # GET con streaming: sigue redirecciones, pero no descarga el vídeo completo.
    response = session.get(
        url, headers=HEADERS, allow_redirects=True,
        stream=True, timeout=TIMEOUT
    )
    final_url = response.url
    status = response.status_code
    content_type = response.headers.get("Content-Type", "")
    response.close()
    return final_url, status, content_type


def main():
    session = requests.Session()
    print("Descargando lista M3U...")
    r = session.get(PLAYLIST_URL, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    original = r.text.lstrip("\ufeff")

    if not original.lstrip().startswith("#EXTM3U"):
        raise RuntimeError("La URL no ha devuelto una lista M3U válida.")

    output = []
    report = []
    current_name = "Canal desconocido"
    total = 0
    resolved = 0

    for line in original.splitlines():
        stripped = line.strip()

        if stripped.startswith("#EXTINF"):
            comma = stripped.find(",")
            current_name = stripped[comma + 1:].strip() if comma >= 0 else "Canal sin nombre"
            output.append(line)
            continue

        if stripped.startswith("http://") or stripped.startswith("https://"):
            total += 1
            print(f"[{total}] {current_name}: consultando...", flush=True)
            try:
                final_url, status, content_type = resolve_url(session, stripped)
                host = urlparse(final_url).netloc.lower()
                original_host = urlparse(stripped).netloc.lower()

                # Solo se considera transformado si el servidor redirigió
                # a otra URL. Si no, se conserva el enlace original.
                changed = final_url != stripped
                if status < 400 and changed:
                    output.append(final_url)
                    resolved += 1
                    state = f"REDIRIGIDO ({status}, {content_type or 'tipo no indicado'})"
                elif status < 400:
                    output.append(stripped)
                    state = f"SIN REDIRECCIÓN ({status}, {content_type or 'tipo no indicado'})"
                else:
                    output.append(stripped)
                    state = f"ERROR HTTP {status}; se conserva el original"

                report.append(f"{current_name}\n  Estado: {state}\n  URL original: {stripped}\n  URL final: {final_url}\n")
                print("    " + state)
            except requests.RequestException as e:
                output.append(stripped)
                state = f"NO RESUELTO: {e}"
                report.append(f"{current_name}\n  Estado: {state}\n  URL original: {stripped}\n")
                print("    " + state)
            time.sleep(0.15)
            continue

        output.append(line)

    Path(OUTPUT_FILE).write_text("\n".join(output) + "\n", encoding="utf-8")
    Path(REPORT_FILE).write_text(
        f"Canales examinados: {total}\nRedirecciones seguidas: {resolved}\n\n"
        + "\n".join(report),
        encoding="utf-8"
    )

    print("\nProceso terminado.")
    print(f"Canales examinados: {total}")
    print(f"Redirecciones seguidas: {resolved}")
    print(f"Lista: {OUTPUT_FILE}")
    print(f"Informe: {REPORT_FILE}")
    if sys.stdin.isatty():
        input("\nPulsa Intro para cerrar...")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nERROR: {exc}")
        if sys.stdin.isatty():
            input("Pulsa Intro para cerrar...")
