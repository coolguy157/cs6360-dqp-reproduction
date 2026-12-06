"""
Parse SQLancer timed-run logs under timed_runs/logs/ into a Table 5 summary.
"""

import json
from pathlib import Path
import re

LOGS_DIR = Path(__file__).resolve().parent / "logs"
SUMMARY_MD = Path(__file__).resolve().parent / "table5_summary.md"


def parse_run(run_dir: Path) -> dict | None:
    meta_file = run_dir / "meta.json"
    stdout_file = run_dir / "stdout.log"
    if not meta_file.exists() or not stdout_file.exists():
        return None
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    text = stdout_file.read_text(encoding="utf-8", errors="ignore")

    # SQLancer prints periodic progress lines like: Executed 12345 queries (123 queries/s)...
    exec_matches = re.findall(r"Executed\s+(\d+)\s+queries", text)
    queries = int(exec_matches[-1]) if exec_matches else 0
    elapsed_h = max(meta.get("elapsed_s", 1) / 3600.0, 1e-6)
    qph = round(queries / elapsed_h, 1)

    # Count bug/mismatch log files produced by SQLancer in run_dir/logs/ (exclude *-cur.log execution traces)
    bug_logs = (
        [p for p in (run_dir / "logs").rglob("*.log") if not p.name.endswith("-cur.log")]
        if (run_dir / "logs").exists()
        else []
    )
    return {
        "dbms": meta["dbms"],
        "oracle": meta["oracle"],
        "elapsed_s": meta["elapsed_s"],
        "queries": queries,
        "queries_per_hour": qph,
        "mismatches_raised": len(bug_logs),
    }


def main() -> None:
    rows = []
    if LOGS_DIR.exists():
        for run_dir in sorted(LOGS_DIR.glob("*/*")):
            parsed = parse_run(run_dir)
            if parsed:
                rows.append(parsed)

    lines = [
        "# Timed Run Summary (Table 5 Draft)",
        "",
        "| DBMS | Oracle | Elapsed (s) | Queries | Queries / hour | Mismatches raised |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(
            f"| {r['dbms']} | {r['oracle']} | {r['elapsed_s']} | {r['queries']} | {r['queries_per_hour']} | {r['mismatches_raised']} |"
        )
    SUMMARY_MD.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
