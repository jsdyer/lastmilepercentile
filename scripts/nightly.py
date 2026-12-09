"""One UTC partition, aggregate output only. Dry run before every real query."""

import datetime as dt, json, math, os, sys, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://bigquery.googleapis.com/bigquery/v2/projects/coolcode-data/"
CAP = 10 * 1024**3
SQL = """SELECT Client.Geo.Subdivision1ISOCode AS province, Client.Geo.City AS city,
 Client.Network.ASNumber AS network, COUNT(*) AS tests,
 APPROX_QUANTILES(a.MeanThroughputMbps, 100)[OFFSET(50)] AS mbps
FROM `measurement-lab.ndt.unified_downloads`
WHERE date = @day AND Client.Geo.CountryCode = 'CA'
 AND Client.Geo.City != '' AND Client.Geo.Subdivision1ISOCode != ''
 AND Client.Network.ASNumber > 0 AND a.MeanThroughputMbps >= 0
GROUP BY province, city, network HAVING COUNT(*) >= 100
ORDER BY tests DESC, province, city, network"""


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
        if not isinstance(r, list) or len(r) != 5:
            raise ValueError("Unexpected aggregate")
        p, c, n, t, m = r
        if (
            not all(type(x) == str and x.strip() and len(x) <= 150 for x in (p, c))
            or type(n) != int
            or not 0 < n < 2**32
            or type(t) != int
            or t < 100
            or type(m) not in (int, float)
            or not math.isfinite(m)
            or m < 0
            or (p, c, n) in seen
        ):
            raise ValueError("Invalid city/network summary")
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
    if not publish and size > CAP:
        # Public dataset and table names help identify smaller aggregate alternatives.
        for path in ["datasets?maxResults=500","datasets/ndt/tables?maxResults=500","datasets/ndt_intermediate/tables?maxResults=500","datasets/ndt_intermediate/tables/extended_ndt7_downloads"]:
            request=urllib.request.Request("https://bigquery.googleapis.com/bigquery/v2/projects/measurement-lab/"+path,headers={"Authorization":"Bearer "+os.environ["MLAB_TOKEN"]})
            try:
                with urllib.request.urlopen(request,timeout=30) as response:
                    meta=json.load(response)
                    print([r["id"] for r in meta.get("datasets",meta.get("tables",[]))])
                    print(meta.get("view",{}).get("query","")[-4000:])
            except urllib.error.HTTPError as exc:print(path,exc.code)
    if not 0 <= size <= CAP:
        raise ValueError("Outside cap. No live query submitted.")
    if not publish:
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
        p, c, n, t, m = [x["v"] for x in row["f"]]
        rows.append([p, c, int(n), int(t), round(float(m), 2)])
    validate(day, rows)
    print(len(rows), "Canadian city/network groups")
    Path("snapshot.json").write_text(json.dumps({day: rows}))


def merge():
    dest = ROOT / "web/data/nightly.json"
    days = json.loads(dest.read_text())
    fresh = json.loads(Path("snapshot.json").read_text())
    if len(fresh) != 1:
        raise ValueError("Expected one day")
    days.update(fresh)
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
