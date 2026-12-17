import asyncio, sys, json, tempfile
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

root = Path(__file__).resolve().parent


async def test():
    with tempfile.TemporaryDirectory() as tmp:
        async with stdio_client(
            StdioServerParameters(
                command=sys.executable, args=[str(root / "server.py")], cwd=tmp
            )
        ) as streams:
            async with ClientSession(*streams) as client:
                await client.initialize()
                print([t.name for t in (await client.list_tools()).tools])

                async def call(name, **params):
                    r = await client.call_tool(name, params)
                    assert not r.isError, r.content
                    data = r.structuredContent or json.loads(r.content[0].text)
                    assert data["warning"].startswith("Synthetic")
                    return data

                assert (await call("describe_dataset"))["unique_people"] == 116352
                assert (await call("profile_missingness", table="op"))["blank_or_null"][
                    "CLM_FROM_DT"
                ] == 11253
                codes = ["358.00", "358.01"]
                assert (await call("screen_diagnoses", codes=codes))[
                    "one_or_more"
                ] == 1411
                output = []
                for age, carrier, expected in [
                    (0, True, [1411, 18, 17]),
                    (65, True, [1196, 15, 14]),
                    (0, False, [341, 0, 0]),
                ]:
                    r = await call(
                        "cohort_feasibility",
                        codes=codes,
                        minimum_age=age,
                        include_carrier=carrier,
                        gap_days=30,
                    )
                    vals = [
                        r["cohorts"][k]["people"]
                        for k in ("first_dt", "second_dt", "confirm_dt")
                    ]
                    print(age, carrier, vals)
                    assert all(a == b or b is None for a, b in zip(vals, expected))
                    output.append(r)
                assert (
                    await client.call_tool(
                        "cohort_feasibility", {"codes": codes, "gap_days": 0}
                    )
                ).isError
                assert all(
                    t.annotations.readOnlyHint
                    for t in (await client.list_tools()).tools
                )
                for code, expected in [
                    ("427.31", [53069, 28506, 27608]),
                    ("340", [6583, 987, 915]),
                    ("250.00", [70351, 49920, 48837]),
                ]:
                    r = await call("cohort_feasibility", codes=[code])
                    assert [
                        r["cohorts"][k]["people"]
                        for k in ("first_dt", "second_dt", "confirm_dt")
                    ] == expected
                    output.append(r)
                    print(code, expected)
                for tool in ("screen_diagnoses", "cohort_feasibility"):
                    for code in ("250", "358"):
                        r = await call(tool, codes=[code])
                        assert "More specific" in str(r["match_notes"])
                    for values in (["E119"], ["340", " e119 "]):
                        err = await client.call_tool(tool, {"codes": values})
                        assert err.isError and "E11.9" in str(err.content)
                    for values in (["E785"], ["250.00", " e785 "], ["E031"], ["E799"], ["E7850"]):
                        err = await client.call_tool(tool, {"codes": values})
                        assert err.isError and "ICD-10-CM" in str(err.content)
                    for code in ("E000", "E030", "E800", "E999", "E880.9", "V58.61"):
                        r = await call(tool, codes=[code])
                        assert "overlap" in str(r["match_notes"])
                    for code in ("G70.00", "E11.9", "25.000"):
                        assert (await client.call_tool(tool, {"codes": [code]})).isError
                assert (
                    await client.call_tool("profile_missingness", {"table": "carrier"})
                ).isError
                (root / "verified.json").write_text(json.dumps(output, indent=2))
                print("Sample 1 checks passed")


asyncio.run(test())
