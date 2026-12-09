"""One UTC partition, aggregate output only. Dry run before every real query."""

import datetime as dt, json, math, os, sys, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://bigquery.googleapis.com/bigquery/v2/projects/coolcode-data/"
CAP = 64 * 1024**3
SPEED_SQL = """WITH grouped AS (SELECT Client.Geo.Subdivision1ISOCode AS province, Client.Geo.City AS city,
 Client.Network.ASNumber AS network, COUNT(*) AS tests,
 APPROX_QUANTILES(a.MeanThroughputMbps, 100) AS speeds
FROM `measurement-lab.ndt.unified_downloads`
WHERE date = @day AND Client.Geo.CountryCode = 'CA'
 AND Client.Geo.City != '' AND Client.Geo.Subdivision1ISOCode != ''
 AND Client.Network.ASNumber > 0 AND a.MeanThroughputMbps >= 0
GROUP BY province, city, network HAVING COUNT(*) >= 100)
SELECT province, city, network, tests, speeds[OFFSET(50)] AS median_mbps,
 speeds[OFFSET(25)] AS low_mbps, speeds[OFFSET(75)] AS high_mbps FROM grouped
ORDER BY tests DESC, province, city, network"""


# Reuse the exact day, tests and grouping. Only one additional source field.
SQL = SPEED_SQL.replace(
    "AS speeds",
    """AS speeds, COUNTIF(a.MinRTT > 0) AS timed,
    APPROX_QUANTILES(IF(a.MinRTT > 0, a.MinRTT, NULL),100)[SAFE_OFFSET(50)] AS delay""",
).replace(
    "AS high_mbps FROM grouped",
    """AS high_mbps, IF(timed>=100,timed,NULL) AS timed_tests,
    IF(timed>=100,delay,NULL) AS median_min_rtt_ms FROM grouped""",
)


def post(path, body):
    req = urllib.request.Request(
        API + path,
        json.dumps(body).encode(),
        {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ["MLAB_TOKEN"],
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=95) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(
            f"BigQuery HTTP {e.code} " + json.load(e)["error"]["message"][:450]
        ) from None


def validate(day, rows):
    if dt.date.fromisoformat(day).isoformat() != day or not rows:
        raise ValueError("Expected a dated, nonempty aggregate")
    seen = set()
    for r in rows:
        if not isinstance(r, list) or len(r) not in (5, 7, 9):
            raise ValueError("Unexpected aggregate")
        p, c, n, t, m, *spread = r[:7]
        if (
            not all(type(x) == str and x.strip() and len(x) <= 150 for x in (p, c))
            or type(n) != int
            or not 0 < n < 2**32
            or type(t) != int
            or t < 100
            or type(m) not in (int, float)
            or not math.isfinite(m)
            or m < 0
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in spread)
            or (spread and not 0 <= spread[0] <= m <= spread[1])
            or (p, c, n) in seen
        ):
            raise ValueError("Invalid city/network summary")
        if len(r) == 9:
            timed, ms = r[7:]
            if (
                type(timed) != int
                or not 100 <= timed <= t
                or type(ms) not in (int, float)
                or not math.isfinite(ms)
                or ms < 0
            ):
                raise ValueError("Invalid delay summary")
        seen.add((p, c, n))


def collect(day, publish):
    # A literal UTC partition also lets the dry run prune views before execution.
    date = dt.date.fromisoformat(day).isoformat()
    q = dict(query=SQL.replace("@day", f"DATE '{date}'"), useLegacySql=False)
    preview = post(
        "jobs",
        {
            "jobReference": {
                "projectId": "coolcode-data",
                "location": "US",
                "jobId": "coolcode_preview_" + os.urandom(12).hex(),
            },
            "configuration": {"dryRun": True, "query": q},
        },
    )
    size = int(preview["statistics"]["totalBytesProcessed"])
    print(
        f"{day} dry run estimated {size:,} bytes. Hard limit {CAP:,} bytes per query."
    )
    if not 0 <= size <= CAP:
        raise ValueError("Outside cap. No live query submitted.")
    if not publish:
        return
    if day in json.loads((ROOT / "web/data/nightly.json").read_text()):
        print("Already collected this date. No additional query.")
        return
    res = post(
        "queries",
        dict(
            q,
            location="US",
            maximumBytesBilled=str(CAP),
            timeoutMs=75000,
            maxResults=10000,
            requestId=os.urandom(15).hex(),
        ),
    )
    if (
        not res.get("jobComplete")
        or res.get("errors")
        or res.get("pageToken")
        or len(res.get("rows", [])) != int(res.get("totalRows", -1))
    ):
        raise ValueError("Incomplete results")
    rows = []
    for row in res["rows"]:
        p, c, n, t, m, low, high, timed, ms = [x["v"] for x in row["f"]]
        rows.append(
            [p, c, int(n), int(t), *(round(float(v), 2) for v in (m, low, high))]
        )
        if timed is not None or ms is not None:
            if timed is None or ms is None:
                raise ValueError("Incomplete delay summary")
            rows[-1].extend([int(timed), round(float(ms), 2)])
    validate(day, rows)
    print(
        len(rows),
        "Canadian city/network groups",
        res.get("totalBytesBilled", "unknown"),
        "bytes billed",
        res.get("totalBytesProcessed", "unknown"),
        "processed",
    )
    Path("snapshot.json").write_text(json.dumps({day: rows}))


def merge():
    dest = ROOT / "web/data/nightly.json"
    days = json.loads(dest.read_text())
    fresh = json.loads(Path("snapshot.json").read_text())
    if len(fresh) != 1:
        raise ValueError("Expected one day")
    days.update(fresh)
    (dest.parent / "daily-check.json").write_text(
        json.dumps(
            dict(
                retrieved=dt.datetime.now(dt.timezone.utc).isoformat(),
                day=next(iter(fresh)),
            )
        )
        + "\n"
    )
    for k, v in days.items():
        validate(k, v)
    dest.write_text(
        json.dumps(
            {k: days[k] for k in sorted(days)[-30:]},
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    (mode,) = sys.argv[1:]
    if mode == "merge":
        merge()
    elif mode in ("preview", "publish"):
        collect(
            (
                dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=2)
            ).isoformat(),
            mode == "publish",
        )
    else:
        raise SystemExit("Use preview, publish or merge")
