"""Require every measured application branch and report untested paths by module."""
import json
import sys
from pathlib import Path

report = json.loads(Path("runtime/coverage.json").read_bytes())
if not report["meta"]["branch_coverage"] or not report["totals"]["num_branches"]:
    sys.exit("Enable branch measurement before running the coverage gate.")
expected = {
    path.as_posix()
    for package in ("auditfletch", "governance", "processor")
    for path in Path(package).rglob("*.py")
    if "migrations" not in path.parts and path.name != "tests.py" and not path.name.startswith("test_")
}
measured = {Path(name).as_posix() for name in report["files"]}
if expected != measured:
    sys.exit(f"Coverage file list differs from application sources: {sorted(expected ^ measured)}")
misses = {path: data["missing_branches"] for path, data in report["files"].items() if data["missing_branches"]}
for path, missing in misses.items():
    print(path, missing)
if misses:
    sys.exit("Application branches still need tests.")
print(f"Covered all {report['totals']['num_branches']} measured application branches.")
