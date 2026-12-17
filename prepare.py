import duckdb, sys, zipfile, shutil, tempfile, json, hashlib
from pathlib import Path


def prepare(folder):
    d = Path(folder)
    db = duckdb.connect(config={"threads": 4, "memory_limit": "3GB"})
    files = {}
    out = Path("prepared")
    out.mkdir(exist_ok=True)
    for p in d.glob("*.zip"):
        with zipfile.ZipFile(p) as z:
            for member in z.namelist():
                if member.startswith("DE1_0_") and member.endswith(".csv"):
                    if member in files:
                        raise ValueError("Duplicate CSV " + member)
                    files[member] = p
    ref = json.loads(Path("reference/profile.json").read_text())["tables"]
    missing = [v["csv"] for v in ref.values() if "csv" in v and v["csv"] not in files]
    if missing:
        raise ValueError("Missing Sample 1 data: " + ", ".join(missing))
    (out / "manifest.json").unlink(missing_ok=True)
    manifest = {}
    for t, s in zip(
        ["b08", "b09", "b10", "ip", "op", "rx", "ca", "cb"],
        [str(y) + "_Beneficiary_Summary_File_Sample_1" for y in (2008, 2009, 2010)]
        + [
            "2008_to_2010_" + x + "_Sample_1"
            for x in [
                "Inpatient_Claims",
                "Outpatient_Claims",
                "Prescription_Drug_Events",
            ]
        ]
        + ["2008_to_2010_Carrier_Claims_Sample_1" + x for x in "AB"],
    ):
        name = "DE1_0_" + s + ".csv"
        p = files[name]
        print("Preparing", name, flush=True)
        target = out / (t + ".parquet")
        with tempfile.TemporaryDirectory() as tmp:
            csv = Path(tmp) / name
            with zipfile.ZipFile(p) as z, z.open(name) as a, csv.open("wb") as b:
                shutil.copyfileobj(a, b, 2**20)
            with csv.open("rb") as f:
                sha = hashlib.file_digest(f, "sha256").hexdigest()
            if sha != ref[t]["sha256"]:
                raise ValueError(
                    "CSV fingerprint differs from tested Sample 1: " + name
                )
            db.read_csv(str(csv), header=True, all_varchar=True).write_parquet(
                str(target) + ".tmp"
            )
            Path(str(target) + ".tmp").replace(target)
            r = db.read_parquet(str(target))
            manifest[t] = dict(
                csv=name,
                sha256=sha,
                rows=r.count("*").fetchall()[0][0],
                fields=len(r.columns),
            )
            print(t, manifest[t], flush=True)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    prepare(sys.argv[1])
