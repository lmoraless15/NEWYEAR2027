"""Servidor local para abrir evento.html en el iPhone por Wi-Fi.

Uso: python servidor.py
Safari exige respuestas parciales (Range) para reproducir video, y el
servidor incluido en Python no las ofrece. Solo publica evento.html y media/.
"""
import os
import re
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

BASE = os.path.dirname(os.path.abspath(__file__))
PUERTO = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
TIPOS = {".html": "text/html; charset=utf-8", ".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png", ".webmanifest": "application/manifest+json"}


class Servidor(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_HEAD(self):
        self.responder(False)

    def do_GET(self):
        self.responder(True)

    def responder(self, cuerpo):
        ruta = unquote(urlsplit(self.path).path)
        if ruta == "/":
            ruta = "/evento.html"
        ext = os.path.splitext(ruta)[1].lower()
        permitido = ruta in ("/evento.html", "/evento.webmanifest") or re.fullmatch(r"/media/[\w-]+\.\w+", ruta)
        archivo = os.path.join(BASE, *ruta.strip("/").split("/"))
        if not permitido or ext not in TIPOS or not os.path.isfile(archivo):
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        total = os.path.getsize(archivo)
        inicio, fin, codigo = 0, total - 1, 200
        rango = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if rango and (rango[1] or rango[2]):
            if rango[1]:
                inicio = int(rango[1])
                fin = min(int(rango[2]), fin) if rango[2] else fin
            else:
                inicio = max(0, total - int(rango[2]))
            codigo = 206
            if inicio > fin:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{total}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

        self.send_response(codigo)
        self.send_header("Content-Type", TIPOS[ext])
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fin - inicio + 1))
        self.send_header("Cache-Control", "no-cache" if ext == ".html" else "max-age=3600")
        if codigo == 206:
            self.send_header("Content-Range", f"bytes {inicio}-{fin}/{total}")
        self.end_headers()
        if not cuerpo:
            return
        try:
            with open(archivo, "rb") as f:
                f.seek(inicio)
                resta = fin - inicio + 1
                while resta > 0:
                    bloque = f.read(min(262144, resta))
                    if not bloque:
                        break
                    self.wfile.write(bloque)
                    resta -= len(bloque)
        except (ConnectionError, TimeoutError):
            self.close_connection = True  # Safari cancela descargas al saltar en el video

    def log_message(self, *_):
        pass


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))  # no envía datos; solo elige la interfaz de red
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    print(f"En esta PC:    http://localhost:{PUERTO}/evento.html")
    print(f"En el iPhone:  http://{ip_local()}:{PUERTO}/evento.html  (misma red Wi-Fi)")
    print("Ctrl+C para detener.", flush=True)
    try:
        ThreadingHTTPServer(("0.0.0.0", PUERTO), Servidor).serve_forever()
    except KeyboardInterrupt:
        pass
