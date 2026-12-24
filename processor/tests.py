import io
import os
import subprocess
from unittest import TestCase
from unittest.mock import patch

from PIL import Image
from werkzeug.test import Client

from .server import app, clean_stream, extract, recognize


class InspectionTests(TestCase):
    def test_scanner_response(self):
        with patch("processor.server.socket.create_connection") as connect:
            socket = connect.return_value.__enter__.return_value
            for response, expected in [(b"stream: OK\0", True), (b"stream: test FOUND\0", False)]:
                socket.recv.return_value = response
                self.assertIs(clean_stream(bytes(70000)), expected)
                socket.sendall.assert_called_with(bytes(4))
            socket.recv.return_value = b""
            with self.assertRaises(OSError):
                clean_stream(b"text")

    def test_supported_formats(self):
        self.assertIn("access", extract(b"role: access", ".txt")["fields"].values())
        self.assertEqual(extract(b"employee,access\nDemo,read", ".csv")["fields"]["Rows"], 1)
        self.assertEqual(extract(b'{"item":"safe","ignored":[]}', ".json")["fields"], {"item":"safe"})
        self.assertFalse(extract(b"[]", ".json")["fields"])
        for content, extension in [(b" ", ".txt"), (b"\0", ".txt"), (b"\xff", ".txt"),
                                  (b"{", ".json"), (b"," * 1002, ".csv"),
                                  (b"a\n" + b"," * 1002, ".csv"), (b"a" * 1048577, ".txt")]:
            with self.subTest(extension=extension, size=len(content)), self.assertRaises(ValueError):
                extract(content, extension)

    def test_confidence_and_empty_ocr(self):
        content = io.BytesIO()
        Image.new("RGB", (120, 40)).save(content, format="PNG")
        with patch("processor.server.subprocess.run") as ocr:
            ocr.return_value.stdout = b"text\tconf\nAudit\t80\n\t-1\ncheck\t90\n"
            result = extract(content.getvalue(), ".png")
            self.assertEqual(result["confidence"], 85)
            self.assertEqual(result["text"], "Audit check")
            with self.assertRaises(ValueError):
                recognize(content.getvalue(), ".jpg")
            ocr.return_value.stdout = b"text\tconf\n"
            with self.assertRaises(ValueError):
                recognize(content.getvalue(), ".png")

    @patch.dict(os.environ, {"INSPECTION_KEY": "test-only-" * 4})
    @patch("processor.server.clean_stream")
    def test_inspection_contract(self, scanner):
        client = Client(app, use_cookies=False)
        headers = {"X-Inspection-Key": os.environ["INSPECTION_KEY"], "X-Extension": ".txt"}
        self.assertEqual(client.post("/").status_code, 404)
        self.assertEqual(client.get("/inspect").status_code, 405)
        for field in ({"Origin": "https://example.test"}, {"Cookie": "context=demo"}):
            response = client.post("/inspect", headers={**headers, **field}, data=b"proof")
            self.assertEqual(response.status_code, 403)
        self.assertEqual(client.post("/inspect").status_code, 403)
        self.assertEqual(client.post("/inspect", headers={**headers, "X-Extension": ".bin"}).status_code, 415)
        self.assertEqual(client.post("/inspect", headers=headers, data=bytes(1048577)).status_code, 413)
        scanner.assert_not_called()
        scanner.return_value = False
        self.assertEqual(client.post("/inspect", headers=headers, data=b"blocked").json, {"state": "blocked"})
        scanner.return_value = True
        self.assertEqual(client.post("/inspect", headers=headers, data=b"\0").json["state"], "invalid")
        self.assertEqual(client.post("/inspect", headers=headers, data=b"proof").json["state"], "clean")
        for error in [TimeoutError(), subprocess.TimeoutExpired("tesseract", 12)]:
            scanner.side_effect = error
            self.assertEqual(client.post("/inspect", headers=headers, data=b"proof").status_code, 503)
