"""Render ready-to-use city/network comparisons from the exact bundled snapshot."""
from html import escape
from pathlib import Path
import json
import re

from search_metadata import add_search_metadata

EXAMPLES = (
    ("halifax-eastlink", "NS", "Halifax", "11260", "Eastlink"),
    ("langley-telus", "BC", "Langley", "852", "TELUS"),
    ("vancouver-telus", "BC", "Vancouver", "852", "TELUS"),
    ("vancouver-novus", "BC", "Vancouver", "40029", "Novus"),
)


def hamilton_rows():
    """Keep this dated comparison available after the three-month window rolls."""
    case = json.loads(Path(__file__).with_name("hamilton.json").read_text())
    months = case["months"]
    directions = ("download", "upload")
    rows = []
    for month, name in (("2026-08", "August"), ("2026-09", "September"), ("2026-10", "October")):
        cells = []
        for direction in directions:
            record = months[month][direction]
            url = escape(record["url"], quote=True)
            cells.append(f'<td><strong>{record["median"]:,.2f}</strong>'
                         f'<a href="{url}" aria-label="{record["tests"]:,} {direction} tests, '
                         f'{name} 2026, M-Lab Parquet">{record["tests"]:,} tests</a></td>')
        rows.append(f'<tr><th scope="row">{name}</th>{"".join(cells)}</tr>')
    changes = []
    for direction in directions:
        change = 100 * (months["2026-09"][direction]["median"] / months["2026-08"][direction]["median"] - 1)
        changes.append(f'<td>{change:+.1f}%</td>')
    rows.append(f'<tr class="change"><th scope="row">Aug to Sep</th>{"".join(changes)}</tr>')
    return "".join(rows)


def build_examples(stage, page, tool):
    page = page.replace("<!-- hamilton-rows -->", hamilton_rows())
    status = json.loads((stage / "data/status.json").read_text())
    month = status["end"]
    directions = ("download", "upload")
    months = {m["month"]: m for m in status["months"]}
    rows = {
        direction: {(r[0], r[1], str(r[2])): r for r in json.loads((stage / f"data/{month}-{direction}.json").read_text())}
        for direction in directions
    }
    median = 5 + status["percentiles"].index(50)
    low, high = (5 + status["percentiles"].index(p) for p in (25, 75))
    for slug, region, city, asn, provider in EXAMPLES:
        heading = f"{provider} internet speeds in {city}"
        description = f"See median {provider} download and upload speeds in {city}, {region}, for {month}. Compare your speed with published M-Lab tests on AS{asn}."
        summaries = []
        medians = []
        for direction in directions:
            row = rows[direction].get((region, city, asn))
            source = escape(months[month]["sources"][direction]["url"], quote=True)
            if row:
                medians.append(f"{row[median]:,.2f} Mbps {direction}")
                value = (f'<strong>{row[median]:,.2f} Mbps</strong>Median of {row[4]:,} {direction} tests.'
                         f'<span>Middle half of tests · {row[low]:,.2f}–{row[high]:,.2f} Mbps</span>')
            else:
                value = f'No qualifying {direction} group was published.'
            summaries.append(f'<li>{direction.capitalize()} {value} '
                             f'<a href="{source}">M-Lab {direction} data (Parquet)</a></li>')
        if medians:
            description = (f"See median {provider} download and upload speeds in {city}, {region}. "
                           f"M-Lab recorded {' and '.join(medians)} in {month}. Compare your speed on AS{asn}.")
        snapshot = (f'<p>Voluntary M-Lab tests on {provider} (AS{asn}) in {city}, {region}, '
                    f'<time datetime="{month}">{month}</time>. One connection can contribute several tests.</p>'
                    f'<ul class="cohort-facts">{"".join(summaries)}</ul>'
                    '<p><a href="#inputs">Compare a speed in Mbps</a> · <a href="#test">Run a speed test</a></p>')
        variant = re.sub(r"<title>.*?</title>", f"<title>{heading} · CoolCode</title>", page)
        variant = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{description}">', variant)
        variant = re.sub(r"<h1>.*?</h1>", f"<h1>{heading}</h1>", variant)
        variant = variant.replace('<p>Compare your download or upload speed with other tests on the same network in your city.</p>', snapshot)
        variant = variant.replace('<!-- coverage -->', '<p><a href="../">Compare other Canadian cities and networks</a></p>')
        variant = variant.replace('<body ', f'<body data-region="{region}" data-city="{city}" data-asn="{asn}" ')
        variant = variant.replace('href="./', 'href="../').replace('src="./', 'src="../')
        target = stage / slug
        target.mkdir()
        (target/"index.html").write_text(add_search_metadata(variant, {
            **tool, "url":tool["url"]+slug+"/", "description":description, "title":heading}))

    places = {key[:2] for group in rows.values() for key in group}
    networks = {key[2] for group in rows.values() for key in group}
    coverage = (f'<p class="coverage">Latest comparison month · <time datetime="{month}">{month}</time>'
                f' · {len(places):,} Canadian locations · {len(networks):,} networks across both directions</p>')
    return page.replace('<!-- coverage -->', coverage)
