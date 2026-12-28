"""Checks for the market sources (DS-10).

dgsfp_insurers.csv  one row per insurer and year (DGSFP book of accounts):
  key_format       dgsfp_key is a DGSFP register key: C (insurer), E (branch), M (mutual), P (provident society), R (reinsurer) and 4 digits
  year_range       year between 2016 and the current year
  solvency_ratio   eligible own funds / SCR = solvency_ratio (tolerance 0.001)
  premiums_sign    non-life direct premiums written are not negative
eiopa_es_nonlife_pce.csv  Spain, non-life, S.05.01 items (EIOPA, EUR million):
  gross_net        gross direct + accepted - ceded = net, for written, earned and claims (tolerance 0.01)
  expenses_total   expenses incurred + balance of other technical expenses = total technical expenses (tolerance 0.01);
                   if not, only the published total (R1300) is quarantined and Gold uses R0550 + R1210

Each row gets check_status: passed | failed:<checks> | unchecked.
Usage: python market_checks.py <dgsfp_insurers.csv> <eiopa_es_nonlife_pce.csv>   (exit 1 never: failures go to quarantine)
"""
import csv
import re
import sys
from collections import defaultdict


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def num(x):
    return float(x) if x not in ("", None) else None


def check_dgsfp(rows, max_year=2026):
    out = []
    for r in rows:
        fails, n = [], 0
        n += 1
        if not re.fullmatch(r"[CEMPR]\d{4}", r["dgsfp_key"]):
            fails.append("key_format")
        n += 1
        if not (2016 <= int(r["year"]) <= max_year):
            fails.append("year_range")
        of, scr, ratio = num(r["eligible_own_funds_scr"]), num(r["scr"]), num(r["solvency_ratio"])
        if of is not None and scr and ratio is not None:
            n += 1
            if abs(of / scr - ratio) > 0.001:
                fails.append("solvency_ratio")
        p = num(r["nl_direct_premiums_written"])
        if p is not None:
            n += 1
            if p < 0:
                fails.append("premiums_sign")
        out.append("failed:" + ",".join(fails) if fails else ("passed" if n else "unchecked"))
    return out


def check_eiopa(rows):
    by = defaultdict(dict)
    for i, r in enumerate(rows):
        by[r["reference_year"]][r["item_code"]] = (i, num(r["value_meur"]))
    res = defaultdict(list)
    for y, d in by.items():
        g = lambda c: (d.get(c, (None, None))[1] or 0.0)
        for a, b, c_, ced, net in (("R0110", "R0120", "R0130", "R0140", "R0200"), ("R0210", "R0220", "R0230", "R0240", "R0300"),
                                   ("R0310", "R0320", "R0330", "R0340", "R0400")):
            ok = abs(g(a) + g(b) + g(c_) - g(ced) - g(net)) <= 0.01
            for x in (a, b, c_, ced, net):
                if x in d:
                    res[d[x][0]].append(("gross_net", ok))
        if all(x in d for x in ("R0550", "R1210", "R1300")):
            ok = abs(g("R0550") + g("R1210") - g("R1300")) <= 0.01
            res[d["R1300"][0]].append(("expenses_total", ok))  # only the published total is quarantined; its parts are kept
            for x in ("R0550", "R1210"):
                res[d[x][0]].append(("expenses_total", True))
    out = []
    for i in range(len(rows)):
        f = sorted({c for c, ok in res.get(i, []) if not ok})
        out.append("failed:" + ",".join(f) if f else ("passed" if res.get(i) else "unchecked"))
    return out


if __name__ == "__main__":
    dg, ei = load(sys.argv[1]), load(sys.argv[2])
    for name, st, rows, keyf in (("dgsfp", check_dgsfp(dg), dg, lambda r: (r["dgsfp_key"], r["year"])),
                                 ("eiopa", check_eiopa(ei), ei, lambda r: (r["reference_year"], r["item_code"]))):
        c = defaultdict(int)
        for s, r in zip(st, rows):
            c[s.split(":")[0]] += 1
            if s.startswith("failed"):
                print("FAILED", name, keyf(r), s)
        print(name, dict(c))
