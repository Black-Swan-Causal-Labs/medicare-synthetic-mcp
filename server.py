"""Read-only local demonstration for CMS DE-SynPUF Sample 1."""

import json, duckdb, re
from pathlib import Path
import os

project = Path(__file__).resolve().parent
if not (project / "setup.sh").exists():
    project = Path(os.environ.get("MEDICARE_SYNTHETIC_HOME", Path.home() / "medicare-synthetic-mcp"))
    if not (project / "prepared" / "manifest.json").is_file():
        raise SystemExit("Prepare Sample 1 first using setup.sh in ~/medicare-synthetic-mcp.")
os.chdir(project)
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from functools import lru_cache

READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)

warning = "Synthetic CMS DE-SynPUF Sample 1 only. Counts test code definitions and cannot estimate actual disease frequency or study recruitment."
app = FastMCP("Medicare Synthetic Claims • Sample 1", instructions=warning)


@lru_cache(maxsize=2)
def observed(carrier):
    with duckdb.connect(config={"threads": 4}) as db:
        out = set()
        for tab, n in [("ip", 10), ("op", 10), ("ca", 8), ("cb", 8)]:
            if not carrier and tab.startswith("c"):
                continue
            cols = ",".join("ICD9_DGNS_CD_" + str(i) for i in range(1, n + 1))
            out.update(
                x
                for x, in db.execute(
                    f"select distinct unnest([{cols}]) from 'prepared/{tab}.parquet'"
                ).fetchall()
                if x
            )
        return out


def check_codes(values, carrier=True):
    if not 1 <= len(values) <= 50:
        raise ValueError("Supply 1–50 exact ICD-9-CM codes.")
    codes = set()
    for raw in values:
        v = raw.upper().strip()
        if not re.fullmatch(
            r"(?:[0-9]{3}|V[0-9]{2})(?:[.]?[0-9]{1,2})?|E[0-9]{3}(?:[.]?[0-9])?", v
        ):
            raise ValueError(
                f"{v!r} is incompatible with the ICD-9-CM format used here. Check for ICD-10-CM or misplaced decimals. No automatic conversion."
            )
        if v == "E119":
            raise ValueError(
                "E119 looks like ICD-10-CM E11.9 without the decimal. This sample uses "
                "ICD-9-CM. Confirm the intended ICD-9-CM code list before screening. "
                "No automatic conversion or cohort count was performed."
            )
        # Screen external-cause categories before accepting a mixed list.
        if v.startswith("E") and not (0 <= int(v[1:4]) <= 30 or 800 <= int(v[1:4]) <= 999):
            raise ValueError(
                f"{v!r} falls outside supported ICD-9-CM E-code ranges. "
                "Check for undotted ICD-10-CM. No cohort count was performed."
            )
        codes.add(v.replace(".", ""))
    pool = observed(carrier)
    notes = []
    for code in sorted(codes):
        longer = sorted(x for x in pool if x.startswith(code) and x != code)
        if code[0] in "EV" and len(code) >= 4:
            notes.append(
                f"{code}: E/V formats may overlap with undotted ICD-10-CM. "
                "Confirm the coding system. Only exact ICD-9-CM strings are searched."
            )
        if code not in pool:
            notes.append(
                f"{code}: no exact match in selected numbered fields. This does not establish disease absence."
            )
        if longer:
            notes.append(
                f"{code}: exact matching only. More specific observed codes include {', '.join(longer[:6])}. Review and specify intended codes explicitly."
            )
    return sorted(codes), notes


def load():
    if not all(
        Path(f).is_file()
        for f in ["profile.json", "prepared/manifest.json"]
        + [f"prepared/{t}.parquet" for t in "b08 b09 b10 ca cb ip op rx".split()]
    ):
        raise ValueError(
            "Prepared Sample 1 files missing. Run bash setup.sh from the project directory and restart the server."
        )
    p = json.loads(Path("profile.json").read_text())
    if json.loads(Path("prepared/manifest.json").read_text()) != {
        k: {i: v[i] for i in ("csv", "sha256", "rows", "fields")}
        for k, v in p["tables"].items()
        if k != "carrier"
    }:
        raise ValueError("Rebuild profile")
    return p


@app.tool(annotations=READ)
def describe_dataset() -> dict[str, object]:
    """Count unique beneficiaries across years and summarize each source. Carrier combines ca and cb."""
    p = load()
    return dict(
        warning=warning,
        unique_people=p["unique_people"],
        tables={
            k: {i: j for i, j in v.items() if i != "blank_or_null"}
            for k, v in p["tables"].items()
        },
    )


@app.tool(annotations=READ)
def profile_missingness(table: str) -> dict[str, object]:
    """Count trimmed blanks and nulls by field. Use ca and cb separately for carrier. Empty optional slots may be expected."""
    if table not in "b08 b09 b10 ca cb ip op rx".split():
        raise ValueError(
            "Choose b08, b09, b10, ip, op, ca, cb or rx. Check carrier halves separately."
        )
    t = load()["tables"][table]
    return dict(
        warning=warning,
        table=table,
        denominator_rows=t["records"],
        blank_or_null=t["blank_or_null"],
        note="No sentinel recoding. Empty positions and conditionally applicable dates require separate interpretation.",
    )


@app.tool(annotations=READ)
def screen_diagnoses(codes: list[str]) -> dict[str, object]:
    """Exact ICD-9-CM screening in numbered diagnosis fields only. Compare one vs two distinct claim start dates in 2008–10. No enrollment or age filter."""
    load()
    codes, notes = check_codes(codes)
    with duckdb.connect(config={"threads": 4}) as c:
        sources = []
        for t, n in [("ip", 10), ("op", 10), ("ca", 8), ("cb", 8)]:
            conditions = " OR ".join(
                f"ICD9_DGNS_CD_{i} in (" + ",".join("?" for _ in codes) + ")"
                for i in range(1, n + 1)
            )
            sources.append(
                f"select DESYNPUF_ID id,try_strptime(CLM_FROM_DT,'%Y%m%d') dt,'{t}' src from 'prepared/{t}.parquet' where "
                + conditions
            )
        c.execute(
            "create temp table matches as " + " union all ".join(sources), codes * 36
        )
        c.execute(
            "create temp view dated as select * from matches where year(dt) between 2008 and 2010"
        )

        def one(q):
            return c.execute(q).fetchone()[0]

        if not one("select count(*) from dated"):
            notes.append(
                "No eligible dates. Check exact codes, sources and date coverage."
            )
        return dict(
            warning=warning,
            match_notes=notes,
            codes=codes,
            definition="Numbered diagnosis fields only. Distinct CLM_FROM_DT dates across inpatient, outpatient and carrier. All ages, no enrollment restriction. Screening only.",
            matching_rows=one("select count(*) from matches"),
            excluded_date_rows=one("select count(*) from matches")
            - one("select count(*) from dated"),
            without_carrier=one(
                "select count(distinct id) from dated where src in ('ip','op')"
            ),
            one_or_more=one("select count(distinct id) from dated"),
            two_or_more=one(
                "select count(*) from (select id from dated group by id having count(distinct dt)>=2)"
            ),
        )


@app.tool(annotations=READ)
def cohort_feasibility(
    codes: list[str],
    gap_days: int = 30,
    minimum_age: int = 0,
    include_carrier: bool = True,
) -> dict[str, object]:
    """Compare one date, two dates and two dates separated by at least gap_days. Age at first match. Returns aggregate counts, missingness and calendar room for follow-up, not confirmed cases."""
    load()
    if not 1 <= gap_days <= 1095 or not 0 <= minimum_age <= 110:
        raise ValueError("Use gap 1–1095 and age 0–110")
    codes, notes = check_codes(codes, include_carrier)
    with duckdb.connect(config={"threads": 4}) as c:
        parts = []
        params = []
        for t, n in [("ip", 10), ("op", 10), ("ca", 8), ("cb", 8)]:
            if t.startswith("c") and not include_carrier:
                continue
            clause = " OR ".join(
                f"ICD9_DGNS_CD_{i} in (" + ",".join("?" for _ in codes) + ")"
                for i in range(1, n + 1)
            )
            parts.append(
                f"select DESYNPUF_ID id,try_strptime(CLM_FROM_DT,'%Y%m%d') dt from 'prepared/{t}.parquet' where "
                + clause
            )
            params += codes * n
        c.execute("create temp table hits as " + " union all ".join(parts), params)
        c.execute(
            """create temp table summary as with d as (select distinct id,dt from hits where year(dt) between 2008 and 2010),
   f as (select id,min(dt) first_dt from d group by id),
   a as (select id,first_dt,min(dt) filter(where dt>first_dt) second_dt,min(dt) filter(where dt>=first_dt+? * interval 1 day) confirm_dt from d join f using(id) group by id,first_dt)
   select a.*,year(age(first_dt,try_strptime(b.BENE_BIRTH_DT,'%Y%m%d'))) age_first,b.BENE_SEX_IDENT_CD sex
   from a left join 'prepared/b08.parquet' b on a.id=b.DESYNPUF_ID""",
            [gap_days],
        )
        result = {}
        for field in ["first_dt", "second_dt", "confirm_dt"]:
            r = c.execute(
                f"""select count(*) people, median(age_first) median_age_at_first,count(*) filter(where age_first>=65) age65plus,count(*) filter(where age_first is null) missing_age,count(*) filter(where sex is null) missing_sex,count(*) filter(where {field}<=date '2010-12-31'-90) calendar_room_90days from summary where {field} is not null and (?=0 or age_first>=?)""",
                [minimum_age, minimum_age],
            )
            result[field] = dict(zip([x[0] for x in r.description], r.fetchone()))
        for k, row in result.items():
            if not row["people"]:
                notes.append(
                    f"{k}: zero eligible beneficiaries under this rule. Check sources, dates, age and spacing."
                )
        return dict(
            warning=warning,
            match_notes=notes,
            codes=codes,
            gap_days=gap_days,
            minimum_age=minimum_age,
            include_carrier=include_carrier,
            definition="Numbered ICD-9 diagnosis slots. Distinct 2008–10 claim starts. First match, second distinct date, then earliest date at least gap_days after first. Age at first using 2008 summary. Zero age threshold includes unknown ages.",
            limitations="Calendar room is not continuous enrollment or survival. No clinical validation. No severity score evaluated.",
            excluded_date_rows=c.execute(
                "select count(*) from hits where dt is null or year(dt) not between 2008 and 2010"
            ).fetchone()[0],
            cohorts=result,
        )


if __name__ == "__main__":
    app.run(transport="stdio")
