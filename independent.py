"""Optional independent MG count verification from extracted original Sample 1 CSVs."""

import csv, sys, datetime as dt
from collections import defaultdict
from pathlib import Path

p = Path(sys.argv[1])


def date(s):
    return dt.datetime.strptime(s, "%Y%m%d").date()


with next(p.glob("*2008_Beneficiary*1.csv")).open() as f:
    births = {r["DESYNPUF_ID"]: date(r["BENE_BIRTH_DT"]) for r in csv.DictReader(f)}
hits = defaultdict(set)
for file in p.glob("*Claims*1*.csv"):
    with file.open() as f:
        header = next(csv.reader(f))
        cols = [i for i, x in enumerate(header) if x.startswith("ICD9_DGNS_CD_")]
        for line in f:
            if ",35800," not in line and ",35801," not in line:
                continue
            row = next(csv.reader([line]))
            if any(row[i] in ("35800", "35801") for i in cols):
                day = row[header.index("CLM_FROM_DT")]
                if day and "20080101" <= day <= "20101231":
                    hits[row[0]].add(date(day))
for threshold in [0, 65]:
    selected = []
    for person, days in hits.items():
        first = min(days)
        birth = births[person]
        age = (
            first.year
            - birth.year
            - ((first.month, first.day) < (birth.month, birth.day))
        )
        if age >= threshold:
            selected.append((max(days) - first).days)
    print(
        threshold,
        len(selected),
        sum(d > 0 for d in selected),
        sum(d >= 30 for d in selected),
    )
