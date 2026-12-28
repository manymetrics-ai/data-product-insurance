"""Extraction checks for SFCR figures (DS-9).

Reads sfcr_cells.csv and sets validation_status for every cell:
  passed            every check that covers the cell matches
  reviewed          a misread was corrected; the checks pass with the corrected value
  failed:<check>    at least one check that covers the cell does not match
  unchecked         no check covers the cell

Checks (thousand EUR, tolerance 3 for rounding):
  line_sum           sum of lines equals the printed Total (S.05.01)
  gross_net          gross direct + accepted - ceded = net, per line (S.05.01)
  expenses_total     expenses incurred + other technical expenses = total expenses (S.05.01)
  scr_modules        sum of risk modules = basic SCR (S.25.01)
  scr_total          basic SCR + operational + deferred taxes = SCR (S.25.01)
  scr_match          SCR in S.25.01 = SCR in S.23.01
  solvency_ratio     eligible own funds / SCR = printed ratio (S.23.01)
  dgsfp_match        eligible own funds and SCR equal the DGSFP book (dgsfp_insurers.csv, if present next to the file)
  own_funds          capital + share premium + reconciliation reserve + net DTA = eligible own funds (S.23.01, when all items are present)

Usage:  python checks.py sfcr_cells.csv            (report; exit 1 if any cell fails)
        python checks.py sfcr_cells.csv --write    (also writes the status column)
"""
import csv
import os
import sys

PATH = None
from collections import defaultdict

TOL = 3.0


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def key(r):
    return (r["entity"], r["reference_year"], r["source_report_year"], r["template"])


def run(rows):
    val = {}
    for i, r in enumerate(rows):
        val[(key(r), r["row_code"], r["column_code"])] = (i, float(r["value"]))
    results = defaultdict(list)  # row index -> [(check, ok)]

    def mark(cells, check, ok):
        for c in cells:
            if c in val:
                results[val[c][0]].append((check, ok))

    groups = defaultdict(set)
    for r in rows:
        groups[key(r)].add(r["row_code"])
    for k, rcodes in groups.items():
        tpl = k[3]
        cols = sorted({c for (kk, _, c) in val if kk == k})
        get = lambda rc, c: val.get((k, rc, c), (None, 0.0))[1]
        has = lambda rc, c: (k, rc, c) in val
        if tpl == "S.05.01":
            lines = [c for c in cols if c != "C0200"]
            for rc in rcodes:
                if not has(rc, "C0200") or rc in ("R1210", "R1300"):
                    continue
                total = get(rc, "C0200")
                s = sum(get(rc, c) for c in lines)
                ok = abs(s - total) <= TOL
                if not ok and rc in ("R0110", "R0210", "R0310"):  # some reports add non-proportional accepted to the gross total
                    extra = {"R0110": "R0130", "R0210": "R0230", "R0310": "R0330"}[rc]
                    ok = abs(s + sum(get(extra, c) for c in lines) - total) <= TOL
                mark([(k, rc, c) for c in cols], "line_sum", ok)
            for g, a, n_acc, ced, net in (("R0110", "R0120", "R0130", "R0140", "R0200"),
                                          ("R0210", "R0220", "R0230", "R0240", "R0300"),
                                          ("R0310", "R0320", "R0330", "R0340", "R0400")):
                for c in cols:
                    if not has(net, c):
                        continue
                    ok = abs(get(g, c) + get(a, c) + get(n_acc, c) - get(ced, c) - get(net, c)) <= TOL
                    mark([(k, x, c) for x in (g, a, n_acc, ced, net)], "gross_net", ok)
            for c in cols:
                if has("R1300", c) and has("R1210", c) and has("R0550", c):
                    ok = abs(get("R0550", c) + get("R1210", c) - get("R1300", c)) <= TOL
                    mark([(k, x, c) for x in ("R0550", "R1210", "R1300")], "expenses_total", ok)
                elif has("R1300", c) and has("R0550", c) and not has("R1210", c):
                    ok = abs(get("R0550", c) - get("R1300", c)) <= TOL
                    mark([(k, x, c) for x in ("R0550", "R1300")], "expenses_total", ok)
        if tpl == "S.25.01":
            c = "C0110"
            mods = ["R0010", "R0020", "R0030", "R0040", "R0050", "R0060"]
            if has("R0100", c):
                ok = abs(sum(get(m, c) for m in mods) - get("R0100", c)) <= TOL
                mark([(k, m, c) for m in mods + ["R0100"]], "scr_modules", ok)
            if has("R0200", c):
                ok = abs(get("R0100", c) + get("R0130", c) + get("R0150", c) - get("R0200", c)) <= TOL
                mark([(k, m, c) for m in ("R0100", "R0130", "R0150", "R0200")], "scr_total", ok)
                k23 = (k[0], k[1], k[2], "S.23.01")
                if (k23, "R0580", "C0010") in val:
                    ok = abs(val[(k23, "R0580", "C0010")][1] - get("R0200", c)) <= TOL
                    mark([(k, "R0200", c), (k23, "R0580", "C0010")], "scr_match", ok)
        if tpl == "S.23.01":
            c = "C0010"
            comps = [x for x in ("R0010", "R0030", "R0130", "R0160") if has(x, c)]
            if has("R0540", c) and "R0010" in comps and "R0130" in comps:
                ok = abs(sum(get(x, c) for x in comps) - get("R0540", c)) <= TOL
                mark([(k, x, c) for x in comps + ["R0540"]], "own_funds", ok)
            for of, req, ratio in (("R0540", "R0580", "R0620"), ("R0550", "R0600", "R0640")):
                if has(of, c) and has(req, c) and has(ratio, c):
                    r = get(of, c) / get(req, c)
                    printed = get(ratio, c)
                    printed = printed / 100 if printed > 10 else printed
                    ok = abs(r - printed) <= 0.006  # printed ratios are rounded
                    mark([(k, x, c) for x in (of, req, ratio)], "solvency_ratio", ok)
    dg = os.path.join(os.path.dirname(os.path.abspath(PATH)), "dgsfp_insurers.csv") if PATH else ""
    if dg and os.path.exists(dg):
        ref = {(x["dgsfp_key"], x["year"]): x for x in load(dg)}
        for k23, rc, c in list(val):
            if k23[3] != "S.23.01" or rc not in ("R0540", "R0580"):
                continue
            i = val[(k23, rc, c)][0]
            x = ref.get((rows[i]["dgsfp_key"], rows[i]["reference_year"]))
            if x:
                col = "eligible_own_funds_scr" if rc == "R0540" else "scr"
                ok = abs(float(x[col]) - val[(k23, rc, c)][1]) <= 2
                results[i].append(("dgsfp_match", ok))
    status = []
    for i, r in enumerate(rows):
        res = results.get(i, [])
        failed = sorted({ch for ch, ok in res if not ok})
        if failed:
            status.append("failed:" + ",".join(failed))
        elif not res:
            status.append("unchecked")
        elif r.get("reviewed_note"):
            status.append("reviewed")
        else:
            status.append("passed")
    return status


def main():
    global PATH
    path = sys.argv[1]
    PATH = path
    rows = load(path)
    status = run(rows)
    counts = defaultdict(int)
    for s in status:
        counts[s.split(":")[0]] += 1
    for i, s in enumerate(status):
        if s.startswith("failed"):
            r = rows[i]
            print("FAILED", r["entity"], r["reference_year"], r["template"], r["row_code"], r["column_code"], r["value"], s)
    print(dict(counts))
    if "--write" in sys.argv:
        for r, s in zip(rows, status):
            r["validation_status"] = s
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    sys.exit(1 if counts.get("failed") else 0)


if __name__ == "__main__":
    main()
