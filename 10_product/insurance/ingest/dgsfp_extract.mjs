// DS-19. Reads the DGSFP "Libro de balances y cuentas" (Access .mdb) and writes dgsfp_insurers.csv:
// one row per insurer and year with the non-life technical account (all lines together, RAMO 99,
// total operations) and the solvency position (S.23.01). Values in thousand EUR.
// Usage: npm install mdb-reader@3 && node dgsfp_extract.mjs "BALANCES Y CUENTAS 2016_2025.mdb" 2023 2025
import MDBReader from "mdb-reader";
import { readFileSync, writeFileSync } from "fs";
const [file, y0, y1] = process.argv.slice(2);
const r = new MDBReader(readFileSync(file));
const yr = (d) => (d instanceof Date ? d.toISOString() : String(d)).slice(0, 4);
const inRange = (y) => y >= y0 && y <= y1;
const names = {};
for (const e of r.getTable("D0101t").getData()) names[e.CLAVE.trim()] = e.NOMBRE?.trim();
const rows = {};
const k = (c, y) => `${c}|${y}`;
for (const d of r.getTable("D0401T").getData()) {
  const y = yr(d.TRIMESTRE); if (d.operacion !== 1 || d.RAMO !== 99 || !inRange(y)) continue;
  const c = d.CLAVE.trim();
  rows[k(c, y)] = { ...(rows[k(c, y)] || {}), dgsfp_key: c, year: y,
    nl_direct_premiums_written: d.PT1, nl_premiums_earned_net: d.PT8, nl_other_technical_income: d.PT18,
    nl_claims_net: d.PT26, nl_operating_expenses_net: d.PT34, nl_other_technical_expenses: d.PT40 };
}
for (const s of r.getTable("DS230101_01t").getData()) {
  const y = yr(s.Periodo); if (!inRange(y)) continue;
  const c = s.Clave.trim();
  rows[k(c, y)] = { ...(rows[k(c, y)] || {}), dgsfp_key: c, year: y,
    eligible_own_funds_scr: s.R0540C0010, scr: s.R0580C0010, mcr: s.R0600C0010, solvency_ratio: s.R0620C0010 };
}
const cols = ["dgsfp_key", "name", "year", "nl_direct_premiums_written", "nl_premiums_earned_net", "nl_claims_net",
  "nl_operating_expenses_net", "nl_other_technical_expenses", "nl_other_technical_income",
  "eligible_own_funds_scr", "scr", "mcr", "solvency_ratio"];
const fmt = (c, v) => v == null ? "" : (c === "solvency_ratio" ? Number(v).toFixed(6) : (typeof v === "number" ? (v / 1000).toFixed(2) : `"${String(v).replace(/"/g, '""')}"`));
const out = [cols.join(",")];
for (const row of Object.values(rows).sort((a, b) => (a.dgsfp_key + a.year).localeCompare(b.dgsfp_key + b.year))) {
  row.name = names[row.dgsfp_key] || "";
  out.push(cols.map((c) => (c === "year" || c === "dgsfp_key") ? row[c] : fmt(c, row[c])).join(","));
}
writeFileSync("dgsfp_insurers.csv", out.join("\n") + "\n");
console.log(out.length - 1, "rows");
