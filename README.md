# Last-Mile Percentile

[Open Last-Mile Percentile](https://coolcode.ca/lastmilepercentile/) to compare a download or upload speed with a distribution of voluntary tests on a particular Canadian network.

<!-- coolcode:guide -->
Run the optional M-Lab test or enter a speed in Mbps. At 100 Mbps a 1 GB download takes 80 seconds. Try another size in Measure Bench or replay it against dial-up in Slow Web. Choose a month, city and network to compare with other tests. The orange line marks your speed alongside the published cutoffs. For example, P25 to P50 places your speed between the lower quarter and the median of the selected tests.
The separate single-day chart normally covers Sunday and Wednesday downloads, collected two days later on Tuesdays and Fridays. Browsing the saved samples never triggers a Google query. Search a city, network name or AS number. Each bar represents at least 100 voluntary tests.
Download filtered groups as CSV. New samples include the middle half of speeds and, where available, the typical shortest round trip to the test server.
<!-- /coolcode:guide -->

The initial September 2026 edition places 100 Mbps between P25 and P50 for TELUS AS852 in Langley, BC (6,331 download tests) and between P50 and P75 for Eastlink AS11260 in Halifax, NS (4,898). Upload and download sample counts are independent. Your number stays in browser memory. An optional visitor-started NDT7 speed test fills the comparison speed. M-Lab publishes the test address and measurements. Manual comparisons work offline after the monthly file loads.

The bundled Apache-2.0 M-Lab client and worker files in `web/ndt/` are from [ndt7-js commit 1b6da4c](https://github.com/m-lab/ndt7-js/tree/1b6da4cd7743fba0b3bbff5d78815abcc95c87d1). Run the test only after reading the consent text.

## Simulate a transfer

Select **Simulate download** or **Simulate upload** after testing, or edit the speed and direction above the transfer card. The estimate uses 8,000 megabits per decimal GB at constant throughput. The network comparison and the estimate are independent. A missing comparison group never blocks a simulation.

Each link carries a single numeric field such as `#download-mbps=125.2` or `#upload-mbps=20` to the chosen tool. Browser requests omit fragments. No city, network, address, month or test identifier travels with the rate. Treat copied links as visible to anyone who receives them. Both destinations accept 0.0001 through 100,000 Mbps (Slow Web’s simulator range), rounded here to at most six decimal places. The optional NDT test has its own disclosure above.

## Homepage integration

Link to `#test` for the consent panel or `#inputs` for a manual comparison. A
known reading can arrive as `#speed=250&direction=download` or with
`direction=upload`. The browser reads the fragment and replaces it with
`#inputs`. The initial request excludes the fragment. Check the selected
city and provider before interpreting the comparison.

V2 can open `/lastmilepercentile/embed/` in a same-origin iframe. The build
reuses the full page’s disclosure, controls and test client. Loading either
page leaves the test idle until the visitor agrees and starts it. The embed
posts only its height to the same-origin parent using `coolcode-speed-height`.
Selecting a measured direction opens that reading in the full comparison.
The embed is excluded from search. Each city preset publishes both directions
and source links in its initial HTML. Each available direction shows its test count, median and middle half (P25 through P75). Links jump to the manual comparison or optional test on the same page. Coverage on the main page counts distinct
province/city pairs and network numbers in the latest month, combining directions.

Run the checks below and `python3 tests/browser_smoke.py` with Playwright and
Chromium. The browser checks use simulated measurements. Push to main for the
existing refresh, validation and Pages deployment. Sync the marked guide in the hub.

## Reading the measurements

[Try the Hamilton comparison](https://coolcode.ca/lastmilepercentile/#hamilton). Move the slider to see how repeating a single result can change the median without changing any of five simulated connection speeds. The example uses invented speeds and leaves the published percentiles untouched. The monthly aggregates cannot establish the cause of a change or provide a median per connection.

The August–October 2026 table uses the six AS577 Hamilton, ON records from the 2026-12-22 extract. `scripts/hamilton.json` preserves the test counts, full-precision P50s and source references as the selectable months change. Percentage changes compare the unrounded August and September medians. October is included for context. The tests check each archived value against the bundled month when the source checksum matches.

M-Lab publishes speed estimates at P1, P5, P10, P25, P50, P75, P90, P95 and P99. Below P1 and above P99 are open-ended bands. Equal thresholds are labelled together. The classifier compares full source precision, while chart labels round to two decimal places. Hover over a number to see its original value. A sample describes voluntary tests, can include repeat testers and cannot guarantee a plan speed or an exact personal percentile. IP-based city assignment is approximate.

## Data and operation

The extract includes Canadian province/city/ASN groups with a known city and network and at least 100 valid tests in one direction. The page keeps the three most recent months for which both directions have been published. The date and source Parquet link are shown on the page. Missing groups do not meet the selection or are absent upstream. Network labels follow M-Lab.

[Monthly Stats source](https://www.measurementlab.net/kb/monthly-stats-dataset/) · [Public file manifest](https://storage.googleapis.com/mlab-sandbox-iqb-us-central1/manifest/v0/manifest.json)

A weekly GitHub Actions check downloads the six source files, verifies their SHA-256 checksums against the manifest, builds and tests the refreshed site, and publishes it to Pages. A failed check leaves the previous deployment live. The repository includes a reproducible initial edition for offline builds. To recreate the current edition locally, install Python 3.12 and pyarrow 19.0.1, then run the following commands.

```sh
python scripts/refresh.py
node --test tests/*.test.mjs
python -m unittest discover -s tests
python scripts/build.py
python -m http.server --directory dist 8000
```

<!-- schedule-reliability -->
## Schedule reliability

GitHub Actions schedules refreshes through [nightly.yml](.github/workflows/nightly.yml) and [pages.yml](.github/workflows/pages.yml). GitHub can disable public schedules after 60 days of inactivity. The weekly [schedule guard](.github/workflows/schedule-guard.yml) asks GitHub to keep the listed workflows and the guard itself enabled. It can restore workflows disabled for inactivity, respects manual disables and never collects data.

The [CoolCode VPS watchdog](https://github.com/jsdyer/jsdyer.github.io/tree/main/services/refresh-watchdog) checks the central registry every five minutes. With GitHub App access, it can request an overdue run through GitHub Actions after a grace period. A dispatch alone does not confirm publication. Compare the [run history](https://github.com/jsdyer/lastmilepercentile/actions) with the published timestamps in the [target list](https://github.com/jsdyer/jsdyer.github.io/blob/main/services/refresh-watchdog/targets.json).
<!-- /schedule-reliability -->

The ready-to-use Vancouver comparisons open [TELUS AS852](https://coolcode.ca/lastmilepercentile/vancouver-telus/) and [Novus AS40029](https://coolcode.ca/lastmilepercentile/vancouver-novus/). Each preset publishes the month, both sample counts, median speeds and the two original M-Lab data files before JavaScript runs.

## Optional daily Canadian downloads

Run `bash scripts/connect-google.sh` in Cloud Shell for coolcode-data. Review its IAM changes first. Use the printed provider name as Actions repository variable `MLAB_PROVIDER`. The dedicated pool must remain exclusive to this workflow. No private key is needed. Run nightly.yml manually in preview mode to verify M-Lab access and inspect estimated bytes. Then run publish once and verify Pages. Set repository variable `MLAB_TWICE_WEEKLY=true` to repeat on Tuesdays and Fridays at 12:17 UTC. Delete that variable to stop scheduled queries. The separate [Pages workflow](.github/workflows/pages.yml) checks for complete M-Lab months each Tuesday at 07:23 UTC.

Every run checks the partition two UTC dates back. The live query has a 64 GiB maximum billed per job. Project usage and pricing still apply across jobs. No billing settings are changed. The default automatic dispatch follows the same enable switch, so a watchdog retry can recover a missed run. An already saved day is skipped before submitting the billable job. Only Canadian city, province, network number, test count and approximate median Mbps survive aggregation, for groups of at least 100 tests. Failed or incomplete results leave the previous file alone. The page keeps 30 available days, with older versions in Git. When available, each row shows the previous saved median for that same province, city and network number. Samples can be several days apart and involve different testers. Repeated tests and inferred locations limit comparisons. Late data may change after capture.

The first five columns in each saved row are province, city, ASN, test count and approximate median Mbps. New rows append the 25th and 75th percentiles from the same quantile array. Missing historical ranges stay blank in the CSV. When at least 100 tests have a positive a.MinRTT in milliseconds, two more fields give that count and the approximate median of those per-test minima. Earlier dates have no inferred delay. No extra table or test date is read.

### Estimate other ideas without running a query

In Actions, open Canadian M-Lab daily medians, choose Run workflow and select `ideas`. The log compares the usual download plan with variants, an upload comparison, Canadian Google Trends partitions and one year of Canadian NOAA station temperatures. Each request sets BigQuery dryRun. This mode cannot publish data, change the regular schedule or run a billable query. The estimates describe input sizes. They do not verify row coverage, reuse rights or remaining monthly allowance.
