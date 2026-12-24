"""Exercise a real, offline scanner against two harmless UTF-8 documents."""

from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def qualify():
    with TemporaryDirectory(dir=Path("runtime")) as folder:
        corpus = Path(folder).resolve()
        marked = b"Place this normal sample in the synthetic review queue.\n"
        (corpus / "review.txt").write_bytes(marked)
        (corpus / "normal.txt").write_text("Quarterly access check.\n", encoding="utf-8")
        signature = f"{sha256(marked).hexdigest()}:{len(marked)}:Local.Qualification.Marker\n"
        (corpus / "fixture.hsb").write_text(signature, encoding="ascii")
        result = subprocess.run([
            "docker", "run", "--rm", "--network", "none", "--read-only",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m",
            "--volume", f"{corpus}:/specimens:ro", "--entrypoint", "clamscan", "clamav/clamav:stable",
            "--database=/specimens/fixture.hsb", "--no-summary",
            "/specimens/review.txt", "/specimens/normal.txt",
        ], capture_output=True, text=True, timeout=120)
        assert result.returncode == 1, result.stderr[:256]
        assert "review.txt: Local.Qualification.Marker" in result.stdout
        assert "normal.txt: OK" in result.stdout
        print(result.stdout.strip())


if __name__ == "__main__":
    qualify()
