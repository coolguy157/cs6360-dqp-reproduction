"""
DQP Documented Bug Reproduction Harness (CS 6360 Group 1).

Starts Docker containers for affected MySQL, MariaDB, and TiDB versions,
runs documented optimizer bug SQLs under each plan control, captures EXPLAIN
plans, compares results as multisets (with confirmation re-run), and writes
results.json and table4_report.md.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import time
import pymysql


BASE_DIR = Path(__file__).resolve().parent
BUGS_FILE = BASE_DIR / "bugs.json"
RESULTS_FILE = BASE_DIR / "results.json"
REPORT_FILE = BASE_DIR / "table4_report.md"


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def container_config(image: str) -> tuple[int, list[str], str]:
    """Return (host_port, docker_run_args, db_user) for a DBMS Docker image."""
    if image.startswith("mysql:"):
        return (
            13306,
            [
                "-e", "MYSQL_ROOT_PASSWORD=dqp_pass",
                "-p", "13306:3306",
            ],
            "root",
        )
    if image.startswith("mariadb:"):
        return (
            13307,
            [
                "-e", "MARIADB_ROOT_PASSWORD=dqp_pass",
                "-p", "13307:3306",
            ],
            "root",
        )
    if image.startswith("pingcap/tidb:"):
        return (
            14000,
            ["-p", "14000:4000"],
            "root",
        )
    raise ValueError(f"Unsupported image: {image}")


def start_container(image: str) -> tuple[str, int, str]:
    """Start a fresh container for `image` and wait until it accepts SQL."""
    port, extra_args, user = container_config(image)
    password = "" if image.startswith("pingcap/tidb:") else "dqp_pass"
    safe_name = "dqp_repro_" + image.replace(":", "_").replace("/", "_")

    run_cmd(["docker", "rm", "-f", safe_name], check=False)
    print(f"[docker] Starting {image} on port {port}...", flush=True)
    run_cmd(["docker", "run", "-d", "--name", safe_name, *extra_args, image])

    deadline = time.time() + 120
    last_err = None
    while time.time() < deadline:
        try:
            conn = pymysql.connect(
                host="127.0.0.1",
                port=port,
                user=user,
                password=password,
                connect_timeout=3,
            )
            conn.close()
            print(f"[docker] {image} is ready.", flush=True)
            return safe_name, port, password
        except Exception as exc:
            last_err = exc
            time.sleep(2)

    logs = run_cmd(["docker", "logs", "--tail", "30", safe_name], check=False)
    raise RuntimeError(
        f"Timed out waiting for {image} on port {port}: {last_err}\n{logs.stdout}\n{logs.stderr}"
    )


def stop_container(name: str) -> None:
    run_cmd(["docker", "rm", "-f", name], check=False)


def normalize_rows(rows: tuple) -> Counter:
    """Represent a result set as a multiset of stringified rows."""
    return Counter(tuple("NULL" if v is None else str(v) for v in row) for row in rows)


def format_explain(cursor_desc, rows) -> str:
    if not rows:
        return "(empty)"
    headers = [col[0] for col in cursor_desc]
    str_rows = [[("NULL" if v is None else str(v)) for v in r] for r in rows]
    widths = [max(len(h), *(len(r[i]) for r in str_rows)) for i, h in enumerate(headers)]
    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    lines = [
        sep,
        "| " + " | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)) + " |",
        sep,
    ]
    for r in str_rows:
        lines.append("| " + " | ".join(r[i].ljust(widths[i]) for i, _ in enumerate(headers)) + " |")
    lines.append(sep)
    return "\n".join(lines)


def execute_variant(conn, variant: dict) -> dict:
    with conn.cursor() as cur:
        for stmt in variant.get("pre_sql", []):
            cur.execute(stmt)
        cur.execute(f"EXPLAIN {variant['query']}")
        explain_rows = cur.fetchall()
        explain_str = format_explain(cur.description, explain_rows)

        cur.execute(variant["query"])
        res_rows = cur.fetchall()
        for stmt in variant.get("post_sql", []):
            cur.execute(stmt)

    return {
        "label": variant["label"],
        "query": variant["query"],
        "explain_rows": [[("NULL" if v is None else str(v)) for v in r] for r in explain_rows],
        "explain_table": explain_str,
        "row_count": len(res_rows),
        "rows_sample": [[("NULL" if v is None else str(v)) for v in r] for r in res_rows[:15]],
        "multiset": normalize_rows(res_rows),
    }


def run_bug(bug: dict, port: int, password: str) -> dict:
    db_name = "repro_" + "".join(c if c.isalnum() else "_" for c in bug["id"]).lower()
    conn = pymysql.connect(
        host="127.0.0.1",
        port=port,
        user="root",
        password=password,
        autocommit=True,
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT VERSION()")
            server_version = cur.fetchone()[0]
            cur.execute(f"DROP DATABASE IF EXISTS `{db_name}`")
            cur.execute(f"CREATE DATABASE `{db_name}`")
            cur.execute(f"USE `{db_name}`")
            for stmt in bug["setup_sql"]:
                cur.execute(stmt)

        v_results = [execute_variant(conn, v) for v in bug["variants"]]
        v0, v1 = v_results[0], v_results[1]
        plans_differ = v0["explain_rows"] != v1["explain_rows"]
        results_differ = v0["multiset"] != v1["multiset"]

        confirmed = False
        if results_differ:
            r0 = execute_variant(conn, bug["variants"][0])
            r1 = execute_variant(conn, bug["variants"][1])
            confirmed = r0["multiset"] != r1["multiset"]

        for vr in v_results:
            vr["multiset"] = [
                {"row": list(k), "count": cnt} for k, cnt in sorted(vr["multiset"].items())
            ]

        return {
            "id": bug["id"],
            "link": bug["link"],
            "dbms": bug["dbms"],
            "affected_version": bug["affected_version"],
            "observed_server_version": server_version,
            "docker_image": bug["docker_image"],
            "title": bug["title"],
            "plans_differ": plans_differ,
            "results_differ": results_differ,
            "reproduced": confirmed,
            "variants": v_results,
            "error": None,
        }
    except Exception as exc:
        return {
            "id": bug["id"],
            "link": bug["link"],
            "dbms": bug["dbms"],
            "affected_version": bug["affected_version"],
            "docker_image": bug["docker_image"],
            "title": bug["title"],
            "plans_differ": False,
            "results_differ": False,
            "reproduced": False,
            "variants": [],
            "error": str(exc),
        }
    finally:
        conn.close()


def write_markdown_report(results: list[dict]) -> None:
    total = len(results)
    repro_count = sum(1 for r in results if r["reproduced"])

    lines = [
        "# Section 6.2 Bug Reproduction Report",
        "",
        f"**Summary:** Reproduced **{repro_count} of {total}** documented optimizer bugs across MySQL, MariaDB, and TiDB using Docker containers of the affected versions.",
        "",
        "## Table 4. Documented optimizer bugs we tried to reproduce",
        "",
        "| Bug ID / link | DBMS and affected version | Plan controls that disagree | Reproduced? | Notes |",
        "| --- | --- | --- | --- | --- |",
    ]

    for r in results:
        bug_link = f"[{r['id']}]({r['link']})"
        ver = f"{r['dbms']} {r['affected_version']}"
        if r["error"]:
            controls = "N/A"
            repro = "No"
            notes = f"Error: {r['error']}"
        else:
            v0, v1 = r["variants"][0], r["variants"][1]
            controls = f"`{v0['label']}` vs. `{v1['label']}`"
            repro = "Yes" if r["reproduced"] else "No"
            if r["reproduced"]:
                notes = (
                    f"{v0['row_count']} rows vs. {v1['row_count']} rows; "
                    f"EXPLAIN plans differ: {'Yes' if r['plans_differ'] else 'No'}."
                )
            else:
                notes = (
                    f"Both returned {v0['row_count']} rows; "
                    f"EXPLAIN plans differ: {'Yes' if r['plans_differ'] else 'No'}."
                )
        lines.append(f"| {bug_link} | {ver} | {controls} | {repro} | {notes} |")

    lines.extend([
        "",
        "## Table 6 Row (for Comparison with Original Paper)",
        "",
        f"- **Known TQS bugs reproduced:** `{repro_count} of {total}` tried",
        "",
    ])

    worked = next((r for r in results if r["reproduced"] and r["plans_differ"]), None)
    if worked:
        v0, v1 = worked["variants"][0], worked["variants"][1]
        lines.extend([
            f"## Worked Example ({worked['id']} — {worked['dbms']} {worked['affected_version']})",
            "",
            f"Bug: [{worked['id']}]({worked['link']}) ({worked['title']}).",
            "",
            f"- **Variant A (`{v0['label']}`)** returned **{v0['row_count']}** row(s):",
            "```sql",
            v0["query"],
            "```",
            "EXPLAIN output:",
            "```text",
            v0["explain_table"],
            "```",
            "",
            f"- **Variant B (`{v1['label']}`)** returned **{v1['row_count']}** row(s):",
            "```sql",
            v1["query"],
            "```",
            "EXPLAIN output:",
            "```text",
            v1["explain_table"],
            "```",
        ])

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep-containers", action="store_true")
    parser.add_argument("--filter-dbms", help="Optional DBMS filter (MySQL, MariaDB, TiDB)")
    args = parser.parse_args()

    bugs = json.loads(BUGS_FILE.read_text(encoding="utf-8"))
    if args.filter_dbms:
        bugs = [b for b in bugs if b["dbms"].lower() == args.filter_dbms.lower()]

    by_image: dict[str, list[dict]] = {}
    for b in bugs:
        by_image.setdefault(b["docker_image"], []).append(b)

    all_results: list[dict] = []
    for image, image_bugs in by_image.items():
        cname, port, password = start_container(image)
        try:
            for bug in image_bugs:
                print(f"[repro] Running {bug['id']} on {image}...", flush=True)
                res = run_bug(bug, port, password)
                status = "REPRODUCED" if res["reproduced"] else "NOT REPRODUCED"
                if res["error"]:
                    status = f"ERROR: {res['error']}"
                print(f"[repro]   -> {status}", flush=True)
                all_results.append(res)
        finally:
            if not args.keep_containers:
                stop_container(cname)

    RESULTS_FILE.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    write_markdown_report(all_results)
    print(f"\nWrote {RESULTS_FILE} and {REPORT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
