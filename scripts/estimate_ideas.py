"""Compare fixed BigQuery plans. Every request is a dry run. No result data is read."""

import datetime as dt
import os
from scripts import nightly


def plans(day):
    date = dt.date.fromisoformat(day).isoformat()
    literal = f"DATE '{date}'"
    downloads = nightly.SQL.replace("@day", literal)
    yield "Current Canadian downloads", downloads
    yield "Worldwide groups without country filter", downloads.replace(
        " AND Client.Geo.CountryCode = 'CA'", ""
    )
    yield "Canadian download median only, no groups", f"""
        SELECT APPROX_QUANTILES(a.MeanThroughputMbps,100)[OFFSET(50)]
        FROM `measurement-lab.ndt.unified_downloads`
        WHERE date={literal} AND Client.Geo.CountryCode='CA' AND a.MeanThroughputMbps>=0"""
    yield "Same groups plus minimum round trip time", downloads.replace(
        "AS speeds",
        "AS speeds, APPROX_QUANTILES(IF(a.MinRTT > 0,a.MinRTT,NULL),100)[OFFSET(50)] AS median_min_rtt",
    ).replace(
        "SELECT province, city, network, tests,",
        "SELECT province, city, network, tests, median_min_rtt,",
    )
    yield "Canadian uploads separately", downloads.replace(
        "unified_downloads", "unified_uploads"
    )
    for table in ("international_top_terms", "international_top_rising_terms"):
        yield "Canada Google Trends " + table, f"""
            SELECT region_name, term, rank, week, score
            FROM `bigquery-public-data.google_trends.{table}`
            WHERE refresh_date={literal} AND country_code='CA'"""
    year = int(date[:4]) - 1
    yield f"NOAA Canadian daily station temperatures for {year}", f"""
        SELECT d.stn, d.wban, d.mo, d.da, d.temp, d.min, d.max, s.name
        FROM `bigquery-public-data.noaa_gsod.gsod{year}` d
        JOIN `bigquery-public-data.noaa_gsod.stations` s
          ON d.stn=s.usaf AND d.wban=s.wban
        WHERE s.country='CA'"""


def preview(day):
    print(f"Dry runs only. Reference date {day}. Estimates can change.")
    failed = []
    for title, sql in plans(day):
        try:
            result = nightly.post(
                "jobs",
                {
                    "jobReference": {
                        "projectId": "coolcode-data",
                        "location": "US",
                        "jobId": "coolcode_estimate_" + os.urandom(12).hex(),
                    },
                    "configuration": {
                        "dryRun": True,
                        "query": {"query": sql, "useLegacySql": False},
                    },
                },
            )
            size = int(result["statistics"]["totalBytesProcessed"])
            print(f"{title} | {size:,} bytes | {size/1024**3:.4f} GiB")
        except (SystemExit, KeyError, ValueError, OSError) as exc:
            print(f"Estimate unavailable for {title} ({str(exc)[:180]})")
            failed.append(title)
    if failed:
        raise SystemExit("Some estimates were unavailable")


if __name__ == "__main__":
    preview(
        (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=2)).isoformat()
    )
