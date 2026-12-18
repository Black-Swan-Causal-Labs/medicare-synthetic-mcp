# Synthetic Medicare MCP

[![DOI: 10.5281/zenodo.25368566](https://zenodo.org/badge/DOI/10.5281/zenodo.25368566.svg)](https://doi.org/10.5281/zenodo.25368566)

**Black Swan Causal Labs · Research preview · v2.2**

Who makes it into the cohort when you require a second diagnosis date? This local Model Context Protocol server uses DuckDB to answer that question with CMS DE-SynPUF Sample 1 (2008–2010). Four read-only tools return aggregates. The repository includes code and aggregate benchmarks only.

**Synthetic data only.** Use this project to test study logic. These counts cannot establish prevalence, clinical validity, recruitment potential or treatment effects in real Medicare populations. This is an independent project with no CMS endorsement.

## Try a question

> Use medicare-synthetic to screen myasthenia gravis using both 358.00 and 358.01. Compare one qualifying claim start date, two distinct dates and two dates at least 30 days apart. Repeat without carrier claims. Explain what changed.

| Synthetic beneficiaries, all ages | ≥1 date | ≥2 dates | ≥30 days apart |
|---|---:|---:|---:|
| Myasthenia gravis codes, all sources | 1,411 | 18 | 17 |
| Same codes, excluding carrier | 341 | 0 | 0 |
| Atrial fibrillation code 427.31, all sources | 53,069 | 28,506 | 27,608 |

A zero here means no one met the specified rule in the selected synthetic sources. The table illustrates sensitivity to source selection and date requirements.

## Tools

| Tool | Use |
|---|---|
| `describe_dataset` | Inspect source sizes, date ranges where available and links to annual beneficiary summaries. |
| `profile_missingness` | Count null and blank fields by table. For example, 11,253 of 790,790 outpatient rows lack a claim start date. Optional empty diagnosis slots can be expected. |
| `screen_diagnoses` | Search exact ICD-9-CM codes and inspect match notes and exclusions. |
| `cohort_feasibility` | Compare date rules, minimum age, carrier inclusion, demographics and calendar time remaining. |

## Local setup

1. Download all eight **Sample 1** ZIPs from [CMS](https://www.cms.gov/data-research/statistics-trends-and-reports/medicare-claims-synthetic-public-use-files). Keep the three annual beneficiary summaries, inpatient, outpatient, prescription drug events and both carrier parts together in a separate directory. Leave them zipped.
2. Install Python 3.12 or uv. Allow 4 GB of free space and internet access for dependencies. Use a fresh writable folder for the project.
3. Run the following commands in Bash, replacing the last path with your ZIP directory.

```bash
git clone https://github.com/Black-Swan-Causal-Labs/medicare-synthetic-mcp.git
cd medicare-synthetic-mcp
bash setup.sh "/absolute/path/to/Sample 1"
```

Setup checks SHA-256 fingerprints of the uncompressed CSVs, builds local Parquet files, profiles the tables and runs the MCP tests. Repeating setup rebuilds working data. Keep the project in place.

4. In Claude Desktop, open Settings → Developer → Edit Config. Back up the configuration and merge the generated `medicare-synthetic` entry from `desktop-entry.json` into the existing `mcpServers` object. Preserve other entries. Fully quit and reopen the app. Other stdio clients can use the same command and arguments.
5. In a fresh chat, ask for the unique beneficiary count. Expect 116,352 across the three years. To disconnect, remove only this server entry and restart the client.

The server reads local files. Your MCP client may share prompts and aggregate tool results with its model provider. Keep local configuration, raw claims and prepared files out of version control. Never substitute identifiable data.

## Interpretation and verification

- Diagnosis queries use numbered diagnosis fields in inpatient, outpatient and optionally carrier claims. Admitting and line diagnoses are excluded. Multiple matches on one claim start date count once per beneficiary. Missing or out-of-window dates cannot qualify.
- Age at first match uses the 2008 summary. A minimum of zero includes unknown age. Calendar time remaining does not demonstrate continuous enrollment.
- Exact matching removes decimal points. Review match notes for categories such as 250. The server rejects unsupported formats and E categories outside E000–E030 and E800–E999, including mixed lists containing E785. Some E and V codes remain ambiguous across coding systems. These are format checks only. Confirm each code against the appropriate historical codebook.
- Table names are b08, b09, b10 (annual summaries), ip, op, ca and cb (carrier parts), and rx. The combined carrier summary duplicates the two parts.
- Run `.venv/bin/python test_client.py` from the project root to repeat the checks. Compare `verified.json` with [reference results](reference/verified.json). For a separate count from extracted CSVs, run `.venv/bin/python independent.py "/path/to/extracted/csvs"`.
- All four tools in v2.1 were tested in Claude Desktop on Apple silicon on December 17, 2026. The v2.2 E-code changes were tested through the Python MCP client on Linux.

## License

[MIT](LICENSE) applies to the code. Obtain the synthetic data directly from CMS.

## MCP bundle

For hosts with MCPB 0.4 and uv support, run steps 1–3 above from your home directory so the prepared project is at `~/medicare-synthetic-mcp`. Install the release's `medicare-synthetic.mcpb` instead of adding the manual client entry. For a different prepared project location, set `MEDICARE_SYNTHETIC_HOME` to its absolute path in the host environment. The bundle contains no claims and does not download CMS data. Avoid enabling two copies in one client.

Run `python3 bundle.py` to rebuild the archive and its registry metadata. Compare the archive digest with the SHA-256 value in `server.json`.
