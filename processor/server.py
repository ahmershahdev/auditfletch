"""The inspection service has no application credentials or database connection."""
import csv
import io
import json
import os
import secrets
import socket
import struct
import subprocess

from werkzeug.exceptions import Forbidden, MethodNotAllowed, NotFound, UnsupportedMediaType
from werkzeug.wrappers import Request, Response


def clean_stream(content):
    with socket.create_connection(("scanner", 3310), timeout=4) as client:
        client.settimeout(8)
        client.sendall(b"zINSTREAM\0")
        for offset in range(0, len(content), 65536):
            chunk = content[offset:offset + 65536]
            client.sendall(struct.pack("!I", len(chunk)) + chunk)
        client.sendall(bytes(4))
        response = client.recv(512)
        if response == b"stream: OK\0":
            return True
        if response.endswith(b" FOUND\0"):
            return False
        raise OSError("Inconclusive scanner response")


def recognize(content, extension):
    from PIL import Image

    with Image.open(io.BytesIO(content), formats=["PNG", "JPEG"]) as image:
        if image.format != {".jpg": "JPEG", ".png": "PNG"}[extension] or image.width * image.height > 6000000:
            raise ValueError
        image.load()
        normalized = io.BytesIO()
        image.convert("RGB").save(normalized, format="PNG")
    result = subprocess.run(["tesseract", "stdin", "stdout", "tsv"], input=normalized.getvalue(),
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=12, check=True)
    words = []
    scores = []
    for row in csv.DictReader(io.StringIO(result.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["text"]:
            words.append(row["text"])
            scores.append(float(row["conf"]))
    if not words:
        raise ValueError
    return " ".join(words), int(sum(scores) / len(scores))


def extract(content, extension):
    if extension in {".jpg", ".png"}:
        text, confidence = recognize(content, extension)
    else:
        text, confidence = content.decode("utf-8-sig"), 100
    if not text.strip() or len(text) > 1048576 or any(ord(c) < 32 and c not in "\r\n\t" for c in text):
        raise ValueError
    fields = {}
    if extension == ".json":
        obj = json.loads(text)
        if isinstance(obj, dict):
            fields = {k[:80]: str(v)[:240] for k, v in list(obj.items())[:40] if isinstance(v, (str, int, float))}
    elif extension == ".csv":
        reader = csv.reader(io.StringIO(text), strict=True)
        header = next(reader, [])
        if len(header) > 1000:
            raise ValueError
        count = 0
        for count, row in enumerate(reader, 1):
            if len(row) > 1000:
                raise ValueError
        fields = {"Rows": count, "Columns": len(header), "Headers": ", ".join(header)[:240]}
    else:
        for line in text.splitlines()[:40]:
            key, sep, value = line.partition(":")
            if sep and key.strip():
                fields[key.strip()[:80]] = value.strip()[:240]
    return {"state": "clean", "text": text, "confidence": confidence, "fields": fields}


def result(payload, status=200):
    return Response(json.dumps(payload), status=status, mimetype="application/json")


@Request.application
def app(request):
    if request.path != "/inspect":
        raise NotFound
    if request.method != "POST":
        raise MethodNotAllowed(valid_methods=["POST"])
    if "Origin" in request.headers or "Cookie" in request.headers:
        raise Forbidden

    key = os.getenv("INSPECTION_KEY", "")
    if len(key) < 32 or not secrets.compare_digest(key.encode(), request.headers.get("X-Inspection-Key", "").encode()):
        raise Forbidden
    extension = request.headers.get("X-Extension")
    if extension not in {".txt", ".csv", ".json", ".png", ".jpg"}:
        raise UnsupportedMediaType
    request.max_content_length = 1024 * 1024
    content = request.get_data(cache=False)
    try:
        if not clean_stream(content):
            return result({"state": "blocked"})
        return result(extract(content, extension))
    except (OSError, subprocess.SubprocessError):
        return result({"state": "unavailable"}, status=503)
    except (ValueError, csv.Error, RecursionError):
        return result({"state": "invalid"})
