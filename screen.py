from pathlib import Path
import duckdb, json


def query(c, q):
    r = c.execute(q)
    return [dict(zip([k[0] for k in r.description], row)) for row in r.fetchall()]


def profile():
    c = duckdb.connect(config={"threads": 4, "memory_limit": "3GB"})
    m = json.loads(Path("prepared/manifest.json").read_text())
    for t in m:
        c.execute(f"create view {t} as select * from 'prepared/{t}.parquet'")
    c.execute(
        "create temp table people as select DESYNPUF_ID from b08 union select DESYNPUF_ID from b09 union select DESYNPUF_ID from b10"
    )
    c.execute("create view carrier as select * from ca union all select * from cb")
    for t in [*m, "carrier"]:
        if t == "carrier":
            m[t] = {"note": "Combined A and B. Do not add again."}
        cols = [r[0] for r in c.execute("describe " + t).fetchall()]
        dt = "SRVC_DT" if t == "rx" else "CLM_FROM_DT" if "CLM_ID" in cols else None
        extra = f", min({dt}) earliest,max({dt}) latest" if dt else ""
        m[t].update(
            query(
                c,
                f"""select count(*) records,count(distinct a.desynpuf_id) beneficiaries,count(*) filter(where p.desynpuf_id is null) unmatched_rows {extra} from {t} a left join people p using(desynpuf_id)""",
            )[0]
        )
        if t != "carrier":
            missing = c.execute(
                "select "
                + ",".join(
                    'count(*)-count(nullif(trim("' + col + "\"),''))" for col in cols
                )
                + " from "
                + t
            ).fetchone()
            m[t]["blank_or_null"] = dict(zip(cols, missing))
        print(
            t,
            m[t]["records"],
            m[t]["beneficiaries"],
            m[t]["unmatched_rows"],
            flush=True,
        )
    return dict(
        synthetic=True,
        unique_people=c.execute("select count(*) from people").fetchone()[0],
        tables=m,
    )


if __name__ == "__main__":
    Path("profile.json").write_text(json.dumps(profile(), indent=2))
