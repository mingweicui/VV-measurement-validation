#!/usr/bin/env python3
"""Data-acquisition time from measurement CSV 'Created' timestamps (MCVV-SPH).

PURPOSE
    Estimate the real hands-on acquisition workload of the MCVV-SPH study from the
    per-row 'Created' timestamps embedded in the exported measurement CSVs. Read-only:
    reads measurements/ only, writes summaries to analysis/. Does not modify any CSV.

INCLUSION / EXCLUSION RULE (important)
    Only CSVs whose Created date is one of the three ORIGINAL acquisition days
        {2026-06-19, 2026-06-20, 2026-06-21}
    are counted. CSVs dated 2026-06-22 are EXCLUDED: those are after-the-fact
    re-exports of measurements whose original-round CSV was forgotten at export time
    (targets 077 / 013 / 032 / 090). They do not represent the original-round task
    load, so including them would inflate / distort the per-session timing. The number
    of excluded 06-22 files is reported in the summary.

TIMING DEFINITION (caliber)
    - A "session" == one batch folder (R?-?B?). Its span = (latest Created) - (earliest
      Created) across ALL rows of ALL included CSVs in that batch, in minutes. This span
      includes the short within-session pauses between marker placements / measurements,
      which ARE part of real operating time and are kept.
    - Per-round work time = SUM of that round's session spans. Between-session rest (the
      gaps BETWEEN batches) is NOT accumulated — summing per-session spans rather than a
      single round-wide min->max is exactly how between-batch breaks are excluded.
    - Total acquisition time = sum of all session spans (hours).
    - Mean time per measurement = total session-span minutes / number of included CSVs.

OUTPUTS (to analysis/)
    - acquisition_time_by_session.csv : round, batch, n_csv, start, end, span_min
    - acquisition_time_summary.md     : per-round work time, total, mean per measurement,
                                        excluded 06-22 count, included count.

Standard library only (csv, glob, datetime). Paths are resolved relative to this script,
so it is reusable from anywhere. Same project layout / style as analyze_vv_sph.py.
"""
import os, csv, glob, re
from datetime import datetime
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
MEAS = os.path.abspath(os.path.join(HERE, "..", "measurements"))
ANA = os.path.abspath(os.path.join(HERE, "..", "analysis"))
os.makedirs(ANA, exist_ok=True)

INCLUDE_DAYS = {"2026-06-19", "2026-06-20", "2026-06-21"}   # original 3 acquisition days
EXCLUDE_DAY = "2026-06-22"                                  # after-the-fact re-exports
TS_FMT = "%Y-%m-%d %H:%M:%S"
DIR_RE = re.compile(r"^R(\d+)-")


def csv_created_times(path):
    """All parseable 'Created' datetimes from a CSV's data rows (Type,Markers,Value,Created)."""
    out = []
    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    for r in rows[1:]:
        if len(r) < 4 or not r[3].strip():
            continue
        try:
            out.append(datetime.strptime(r[3].strip(), TS_FMT))
        except ValueError:
            pass
    return out


def main():
    files = sorted(glob.glob(os.path.join(MEAS, "R?-?B?", "*.csv")))
    by_session = {}                 # batch -> dict(round,start,end,n_csv)
    excluded, included, no_ts = [], 0, []
    for p in files:
        times = csv_created_times(p)
        if not times:
            no_ts.append(os.path.basename(p)); continue
        day = max(times).strftime("%Y-%m-%d")     # CSV day = day of its last (measurement) row
        if day == EXCLUDE_DAY or day not in INCLUDE_DAYS:
            excluded.append((os.path.relpath(p, MEAS), day)); continue
        batch = os.path.basename(os.path.dirname(p))
        m = DIR_RE.match(batch)
        rnd = int(m.group(1)) if m else None
        s = by_session.setdefault(batch, dict(round=rnd, start=min(times), end=max(times), n_csv=0))
        s["start"] = min(s["start"], min(times))
        s["end"] = max(s["end"], max(times))
        s["n_csv"] += 1
        included += 1

    # ---- per-session rows ----
    sess_rows = []
    for batch in sorted(by_session):
        s = by_session[batch]
        span_min = (s["end"] - s["start"]).total_seconds() / 60.0
        sess_rows.append(dict(round=s["round"], batch=batch, n_csv=s["n_csv"],
                              start=s["start"].strftime(TS_FMT), end=s["end"].strftime(TS_FMT),
                              span_min=round(span_min, 2)))

    with open(os.path.join(ANA, "acquisition_time_by_session.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["round", "batch", "n_csv", "start", "end", "span_min"])
        w.writeheader(); w.writerows(sess_rows)

    # ---- per-round aggregation ----
    by_round = defaultdict(lambda: dict(span=0.0, n=0, start=None, end=None, sessions=0))
    for r in sess_rows:
        b = by_round[r["round"]]
        b["span"] += r["span_min"]; b["n"] += r["n_csv"]; b["sessions"] += 1
        st = datetime.strptime(r["start"], TS_FMT); en = datetime.strptime(r["end"], TS_FMT)
        b["start"] = st if b["start"] is None else min(b["start"], st)
        b["end"] = en if b["end"] is None else max(b["end"], en)

    total_span = sum(r["span_min"] for r in sess_rows)
    mean_per_meas = (total_span / included) if included else 0.0

    # ---- summary.md ----
    lines = []
    lines.append("# MCVV-SPH Data-Acquisition Time Summary\n")
    lines.append("Computed from measurement CSV `Created` timestamps (read-only).\n")
    lines.append(f"- **Included days:** {', '.join(sorted(INCLUDE_DAYS))} (original acquisition)")
    lines.append(f"- **Excluded (06-22 re-exports):** {len(excluded)} file(s) "
                 f"— {', '.join(os.path.basename(p) for p, _ in excluded) if excluded else 'none'}")
    lines.append(f"- **Included measurements (CSVs):** {included}")
    if no_ts:
        lines.append(f"- **CSVs with no parseable Created (skipped):** {len(no_ts)}")
    lines.append("- **Caliber:** session span = last−first Created within a batch (keeps "
                 "within-session pauses); per-round = sum of session spans (between-batch rest excluded).\n")
    lines.append("## Per-round work time\n")
    lines.append("| round | sessions | measurements | work_time_min | work_time_h | first | last |")
    lines.append("|---|---|---|---|---|---|---|")
    for rnd in sorted(by_round):
        b = by_round[rnd]
        lines.append(f"| R{rnd} | {b['sessions']} | {b['n']} | {round(b['span'],2)} | "
                     f"{round(b['span']/60.0,2)} | {b['start'].strftime(TS_FMT)} | {b['end'].strftime(TS_FMT)} |")
    lines.append("")
    lines.append("## Total\n")
    lines.append(f"- **Total acquisition time:** {round(total_span,2)} min = **{round(total_span/60.0,2)} h**")
    lines.append(f"- **Included measurements:** {included}")
    lines.append(f"- **Mean time per measurement:** {round(mean_per_meas,2)} min/measurement\n")
    with open(os.path.join(ANA, "acquisition_time_summary.md"), "w") as f:
        f.write("\n".join(lines) + "\n")

    # ---- console ----
    print(f"[acq-time] sessions: {len(sess_rows)} | included CSVs: {included} | "
          f"excluded 06-22: {len(excluded)} | no-ts skipped: {len(no_ts)}")
    for rnd in sorted(by_round):
        b = by_round[rnd]
        print(f"  R{rnd}: {b['sessions']} sessions, {b['n']} measurements, "
              f"{round(b['span']/60.0,2)} h ({round(b['span'],2)} min)")
    print(f"[acq-time] TOTAL {round(total_span/60.0,2)} h ({round(total_span,2)} min) | "
          f"mean {round(mean_per_meas,2)} min/measurement")
    print(f"[acq-time] -> analysis/acquisition_time_by_session.csv, acquisition_time_summary.md")
    if excluded:
        print("  excluded 06-22:", [os.path.basename(p) for p, _ in excluded])


if __name__ == "__main__":
    main()
