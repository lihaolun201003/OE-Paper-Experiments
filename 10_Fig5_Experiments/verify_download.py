"""Check an extracted copy against the published per-file manifest."""
import csv, hashlib, sys
from pathlib import Path
root=Path(sys.argv[1])
with Path(__file__).with_name("FILE_MANIFEST.csv").open(encoding="utf-8-sig",newline="") as handle:
    records=list(csv.DictReader(handle))
failed=[]
for row in records:
    p=root/row["path"]
    if not p.is_file() or p.stat().st_size!=int(row["bytes"]) or hashlib.sha256(p.read_bytes()).hexdigest()!=row["sha256"]:
        failed.append(row["path"])
for item in failed:print(item)
print("Checked",len(records),"files, mismatches",len(failed))
sys.exit(int(bool(failed)))
