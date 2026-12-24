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


MAX_IMAGE_PIXELS = 6_000_000
IMAGE_SIGNATURES = {".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff"}

# OpenCV reads the pixel limit when its codec library is first loaded.
os.environ["OPENCV_IO_MAX_IMAGE_PIXELS"] = str(MAX_IMAGE_PIXELS)


def normalize_image(content, extension):
    import cv2
    import numpy as np

    if not content.startswith(IMAGE_SIGNATURES[extension]):
        raise ValueError
    try:
        image = cv2.imdecode(np.frombuffer(content, dtype=np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if image is None or image.shape[0] * image.shape[1] > MAX_IMAGE_PIXELS:
            raise ValueError
        success, normalized = cv2.imencode(".png", image)
    except cv2.error as exc:
        raise ValueError from exc
    if not success:
        raise ValueError
    return normalized.tobytes()


def recognize(content, extension):
    normalized = normalize_image(content, extension)
    result = subprocess.run(["tesseract", "stdin", "stdout", "tsv"], input=normalized,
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
