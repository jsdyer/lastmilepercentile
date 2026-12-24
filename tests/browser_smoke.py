"""Exercise the built starter at a project subpath in Chromium."""
import os
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check_embed(page, base):
    outbound = []
    page.on("request", lambda request: outbound.append(request.url) if request.url.startswith('https:') else None)
    page.set_viewport_size({"width": 320, "height": 820})
    page.goto(base + '#test')
    assert page.locator('#test').is_visible()
    page.goto(base + '#speed=217.56&direction=upload')
    page.wait_for_function("location.hash === '#inputs' && document.querySelector('#result-text').textContent.includes('217.56 Mbps upload')")
    assert page.locator('#marker').is_visible()
    assert page.get_attribute('#modem','href') == '/slowweb/#upload-mbps=217.56'
    assert page.get_attribute('#bench','href') == '/measurebench/#upload-mbps=217.56'
    page.fill('#speed','0')
    assert page.is_hidden('#file-links')
    assert page.get_attribute('#bench','href') is None
    page.fill('#speed','100')
    assert '1 min 20 s' in page.inner_text('#file-time')
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(base + '#speed=-2')
    page.wait_for_function("document.querySelector('#speed').value === ''")
    page.route(base + "host/", lambda route: route.fulfill(content_type="text/html", body="<!doctype html><body></body>"))
    page.goto(base + "host/")
    page.evaluate("""() => {
      window.sizes = [];
      addEventListener('message', e => {
        if(e.data.type === 'coolcode-speed-height') sizes.push(e.data);
      });
      document.body.replaceChildren(document.createElement('iframe'));
      document.querySelector('iframe').src='../embed/';
    }""")
    page.wait_for_function('sizes.length > 0')
    frame = page.frames[1]
    assert frame.locator('#test-start').is_visible()
    assert 'publishes the public IP' in frame.locator('#test').inner_text()
    assert frame.locator('#test-state').inner_text() == ''
    assert not outbound, outbound
    frame.evaluate("""() => { window.ndt7.test=async (cfg,handlers)=>{
      if (!cfg.userAcceptedDataPolicy || !cfg.downloadworkerfile.endsWith('/example-tool/ndt/ndt7-download-worker.js')) throw Error('test configuration');
      handlers.downloadComplete({LastClientMeasurement:{MeanClientMbps:125.2}});
      handlers.uploadComplete({LastServerMeasurement:{TCPInfo:{ElapsedTime:2000,BytesReceived:15000}}});
      return 0;
    }; }""")
    frame.locator('#test-start').click()
    page.wait_for_function('sizes.at(-1).height > sizes[0].height')
    assert page.evaluate("sizes.every(s => Object.keys(s).length === 2 && Number.isInteger(s.height))")
    assert frame.locator('#test-links a').count() == 2
    frame.get_by_text('Compare upload →').click()
    page.wait_for_function("location.hash === '#inputs' && document.querySelector('#result-text')?.textContent.includes('60 Mbps upload')")
    assert not outbound, outbound


def main():
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / "dist", Path(temporary) / "example-tool")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=temporary))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
                page = browser.new_page(viewport={"width": 1280, "height": 1000})
                # Browser checks use only local data. A speed test is always replaced with a fixture.
                page.route("https://**/*", lambda route: route.abort())
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}/example-tool/")
                page.locator("#band").wait_for()
                assert "tests on" in page.locator("#result-text").inner_text()
                daily=json.loads((ROOT/'dist/data/nightly.json').read_text())
                if daily:
                    day=max(daily)
                    first=daily[day][0]
                    page.wait_for_selector('#night-list .speedbar')
                    assert 'sample' in page.inner_text('#night-coverage')
                    assert page.input_value('#night-day')==day
                    assert page.locator('#night-list tr').count()==len(daily[day])
                    page.fill('#night-find','AS'+str(first[2]))
                    assert f'{first[4]:.2f}' in page.inner_text('#night-list')
                    assert 'Middle half' in page.inner_text('#night-list')
                    with page.expect_download() as download:
                        page.click('#night-csv')
                    import csv
                    with download.value.path().open() as handle:
                        exported=list(csv.DictReader(handle))
                    assert exported and all(x['asn']==str(first[2]) for x in exported)
                    page.fill('#night-find','nowhere-example-test')
                    assert 'No matching' in page.inner_text('#night-count')
                    page.fill('#night-find','')
                latest=page.locator("#month").input_value()
                if latest == "2026-09":
                    assert page.locator("#band").inner_text() == "Between P25 and P50"
                    assert "6,331" in page.locator("#result-text").inner_text()
                    page.select_option("#region","NS")
                    page.select_option("#city","Halifax")
                    page.select_option("#asn","11260")
                    assert "4,898" in page.locator("#result-text").inner_text()
                    assert page.locator("#band").inner_text() == "Between P50 and P75"
                page.select_option("#direction","upload")
                page.wait_for_function("document.querySelector('#result-text').textContent.includes('upload tests')")
                page.fill("#speed","0")
                assert page.locator("#band").inner_text().startswith(("Below", "At"))
                assert page.locator("#chart .bar").count()==9
                page.select_option("#month",index=1)
                page.locator("#results").wait_for()
                page.screenshot(path=str(screenshots / "desktop.png"), full_page=True)
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(screenshots / "mobile.png"), full_page=True)
                assert not errors, errors
                page.set_viewport_size({"width": 320, "height": 640})
                page.click('.examples a[href="#hamilton"]')
                assert page.locator('#hamilton table a').count() == 6
                october = page.locator('#hamilton tr').filter(has_text='October')
                assert october.locator('strong').all_text_contents() == ['64.25', '20.17']
                assert october.locator('a').all_text_contents() == ['10,305 tests', '7,988 tests']
                assert page.locator('#hamilton .change td').all_text_contents() == ['-71.3%', '-86.9%']
                assert 'Median 120 Mbps' in page.inner_text('#demo-result')
                page.press('#copies', 'ArrowRight')
                assert 'Median 100 Mbps' in page.inner_text('#demo-result')
                assert page.locator('#ordered mark').all_text_contents() == ['80', '120']
                page.press('#copies', 'End')
                assert 'Median 20 Mbps' in page.inner_text('#demo-result')
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                for period in ('2026-09', '2026-10'):
                    if not page.locator(f'#month option[value="{period}"]').count():
                        continue
                    page.select_option('#direction', 'upload')
                    page.select_option('#month', period)
                    # A previous selection may have no tests in this month.
                    page.locator('#region:enabled').wait_for()
                    page.select_option('#region', 'ON')
                    page.select_option('#city', 'Hamilton')
                    page.select_option('#asn', '577')
                    page.locator('#repeat-caution').wait_for(timeout=3000)
                    page.select_option('#direction', 'download')
                    page.wait_for_function("document.querySelector('#result-text').textContent.includes('download tests')")
                    assert page.is_visible('#repeat-caution')
                    page.select_option('#region', 'BC')
                    assert page.is_hidden('#repeat-caution')
                page.set_viewport_size({"width": 390, "height": 844})
                page.goto(f"http://127.0.0.1:{server.server_port}/example-tool/halifax-eastlink/")
                if latest == "2026-09":
                    page.wait_for_function("document.querySelector('#asn').value === '11260'")
                    assert "Halifax" in page.locator("#context").inner_text()
                page.evaluate("""() => { window.ndt7.test=async (cfg,handlers)=>{
                    if(!cfg.userAcceptedDataPolicy)throw Error('missing consent');
                    handlers.downloadComplete({LastClientMeasurement:{MeanClientMbps:125.2}});
                    handlers.uploadComplete({LastServerMeasurement:{TCPInfo:{ElapsedTime:2000,BytesReceived:15000}}});
                    return 0;
                }; }""")
                page.locator("#test-start").click()
                assert float(page.locator("#speed").input_value()) == 125.2
                page.locator("#direction").select_option("upload")
                assert float(page.locator("#speed").input_value()) == 60
                assert page.get_attribute('#bench','href') == '/measurebench/#upload-mbps=60'
                page.get_by_text("Simulate download", exact=False).click()
                assert page.get_attribute('#modem','href') == '/slowweb/#download-mbps=125.2'
                assert page.input_value("#direction") == "download"
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                status = json.loads((ROOT / "dist/data/status.json").read_text())
                month = status["end"]
                for slug, asn in [("vancouver-telus", "852"), ("vancouver-novus", "40029")]:
                    page.goto(f"http://127.0.0.1:{server.server_port}/example-tool/{slug}/")
                    assert page.locator('link[rel=canonical]').get_attribute('href') == f'https://coolcode.ca/lastmilepercentile/{slug}/'
                    assert page.locator('.intro .cohort-facts li').count() == 2
                    assert page.locator('.intro time').get_attribute('datetime') == month
                    page.locator('.intro a[href="#inputs"]').click()
                    assert page.url.endswith('#inputs')
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    assert not page.locator('.intro a[href*="home-internet"]').count()
                    assert page.locator('script[src="/assets/tool-metrics.js"]').count() == 1
                    for direction in ("download", "upload"):
                        page.locator('#direction').select_option(direction)
                        data = json.loads((ROOT / f"dist/data/{month}-{direction}.json").read_text())
                        row = next((r for r in data if r[0] == "BC" and r[1] == "Vancouver" and str(r[2]) == asn), None)
                        page.wait_for_function("asn => document.querySelector('#asn').value === asn && !document.querySelector('#city').disabled", arg=asn)
                        assert page.locator("#city").input_value() == "Vancouver"
                        if row:
                            sample = f"{row[4]:,} {direction} tests"
                            page.wait_for_function("sample => document.querySelector('#result-text').textContent.includes(sample)", arg=sample)
                            assert sample in page.locator('.cohort-facts').inner_text()
                        else:
                            assert "No qualifying" in page.locator('#status').inner_text()
                        source = next(x for x in status['months'] if x['month'] == month)['sources'][direction]['url']
                        assert page.locator('#source-file').get_attribute('href') == source
                        assert page.locator('.cohort-facts').get_by_role('link', name=f'M-Lab {direction} data (Parquet)').get_attribute('href') == source
                check_embed(page, f"http://127.0.0.1:{server.server_port}/example-tool/")
                assert not errors,errors
                browser.close()
            print("Browser checks passed for cohort selection, bands, upload, month and mobile layout")
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
