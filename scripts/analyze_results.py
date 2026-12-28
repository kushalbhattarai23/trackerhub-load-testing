#!/usr/bin/env python3
"""Summarise the data.csv that the test plans write (timestamp, action, entity, identifier, details, response_code).

    python scripts/analyze_results.py jmeter/data.csv                 # print the summary
    python scripts/analyze_results.py jmeter/data.csv -o results/summary.md

Only counts are printed (no emails or ids), so the output is safe to share. A new run is detected whenever
there is a gap of more than --gap seconds between two logged requests.

What it can and cannot tell you: data.csv holds the HTTP status of each step, not how long it took. So it shows
which requests were accepted or refused as load grew, but says nothing about response times.
"""
import argparse
import collections
import csv
import re
from datetime import datetime

EMAIL = re.compile(r"[\w.+-]+@[\w.-]+")


def load(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8", errors="replace")))
    for r in rows:
        r["t"] = datetime.strptime(r["timestamp"], "%Y-%m-%d %H:%M:%S")
    return rows


def split_runs(rows, gap):
    runs = [[rows[0]]]
    for r in rows[1:]:
        if (r["t"] - runs[-1][-1]["t"]).total_seconds() > gap:
            runs.append([r])
        else:
            runs[-1].append(r)
    return runs


def pct(a, b):
    return f"{100 * a // b}%" if b else "n/a"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_file")
    ap.add_argument("--gap", type=int, default=90, help="seconds of silence that start a new run")
    ap.add_argument("-o", "--output", help="also write the summary to this markdown file")
    a = ap.parse_args()

    rows = load(a.csv_file)
    out = []
    p = out.append
    p(f"# Results summary\n\n{len(rows)} logged requests, {rows[0]['timestamp']} to {rows[-1]['timestamp']}.\n")

    p("## Runs\n")
    p("| Run | Start | Length | User flows started | Flows that got past login | Sign-up/login calls | Refused with 429 | Distinct accounts |")
    p("|---|---|---|---|---|---|---|---|")
    for i, g in enumerate(split_runs(rows, a.gap), 1):
        flows = [r for r in g if r["action"] == "create_wallet"]
        ok = sum(1 for r in flows if r["response_code"] == "201")
        auth = [r for r in g if r["action"] in ("signup", "login")]
        tooMany = sum(1 for r in auth if r["response_code"] == "429")
        accounts = {m for r in g for m in EMAIL.findall(r["details"])}
        mins = (g[-1]["t"] - g[0]["t"]).total_seconds() / 60
        p(f"| {i} | {g[0]['t']:%H:%M:%S} | {mins:.1f} min | {len(flows)} | {ok} ({pct(ok, len(flows))}) | {len(auth)} | {tooMany} ({pct(tooMany, len(auth))}) | {len(accounts)} |")

    p("\n## HTTP status codes\n")
    p("| Code | Count |\n|---|---|")
    for code, n in collections.Counter(r["response_code"] for r in rows).most_common():
        p(f"| {code} | {n} |")

    p("\n## Each step and what it returned\n")
    table = collections.defaultdict(collections.Counter)
    for r in rows:
        table[r["action"]][r["response_code"]] += 1
    p("| Step | Total | Status codes |\n|---|---|---|")
    for action, c in sorted(table.items(), key=lambda kv: -sum(kv[1].values())):
        codes = ", ".join(f"{k} x{v}" for k, v in c.most_common())
        p(f"| {action} | {sum(c.values())} | {codes} |")

    text = "\n".join(out) + "\n"
    print(text)
    if a.output:
        open(a.output, "w", encoding="utf-8").write(text)
        print(f"written to {a.output}")


if __name__ == "__main__":
    main()
