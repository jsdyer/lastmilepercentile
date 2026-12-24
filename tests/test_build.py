import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build, metadata


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(ROOT / "web", self.root / "web")
        shutil.copyfile(ROOT / "tool.json", self.root / "tool.json")
        shutil.copyfile(ROOT / "README.md", self.root / "README.md")

    def edit(self, **changes):
        tool = json.loads((self.root / "tool.json").read_text())
        tool.update(changes)
        (self.root / "tool.json").write_text(json.dumps(tool))

    def test_build_is_scoped_to_web_and_escapes_metadata(self):
        (self.root / "private.txt").write_text("must not publish")
        self.edit(title='<img src=x onerror="bad()">')
        build(self.root)
        page = (self.root / "dist/index.html").read_text()
        self.assertIn('&lt;img', page)
        self.assertNotIn('<img', page)
        self.assertNotIn('{{', page)
        self.assertIn('href="./style.css"', page)
        self.assertFalse((self.root / "dist/private.txt").exists())
        self.assertTrue((self.root / "dist/.nojekyll").exists())

    def test_search_scope_and_embed(self):
        build(self.root)
        root = self.root / "dist"
        page = (root / "index.html").read_text()
        self.assertIn('Canadian locations', page)
        self.assertIn('networks across both directions', page)
        self.assertIn('id="test"', page)
        self.assertIn('href="./signal.svg"', page)
        variant = (root / "langley-telus/index.html").read_text()
        self.assertIn('median TELUS download and upload speeds', variant)
        self.assertIn('href="../signal.svg"', variant)
        self.assertNotIn('Canadian locations', variant)
        embed = (root / "embed/index.html").read_text()
        self.assertIn('content="noindex"', embed)
        self.assertIn('publishes the public IP', embed)
        self.assertNotIn('tool-metrics', embed)
        self.assertIn('href="../#inputs"', embed)

    def test_dated_hamilton_example(self):
        case = json.loads((ROOT / 'scripts/hamilton.json').read_text())
        data = self.root / 'web/data'
        status = json.loads((data / 'status.json').read_text())
        median = 5 + status['percentiles'].index(50)
        for m in status['months']:
            month = m['month']
            for direction, source in m['sources'].items():
                saved = case['months'].get(month, {}).get(direction)
                if saved and saved['sha256'] == source['sha256']:
                    records = json.loads((data / f'{month}-{direction}.json').read_text())
                    row, = [r for r in records if r[:3] == case['cohort']]
                    self.assertEqual(saved, {**source, 'tests': row[4], 'median': row[median]})
        # The case must survive a refresh that drops August and September.
        dropped = {'2026-08', '2026-09'}
        for month in dropped:
            for path in data.glob(f'{month}-*.json'):
                path.unlink()
        status['months'] = [m for m in status['months'] if m['month'] not in dropped]
        status['end'] = status['months'][0]['month']
        (data / 'status.json').write_text(json.dumps(status))
        build(self.root)
        page = (self.root / 'dist/index.html').read_text()
        self.assertIn('id="hamilton"', page)
        for text in ('Aug to Sep', '-71.3%', '-86.9%', '10,559 tests', '64.33', '20.17',
                     'October', '10,305 tests', '64.25', '7,988 tests', 'December 22, 2026'):
            self.assertIn(text, page)
        for group in case['months'].values():
            for record in group.values():
                self.assertIn(f'href="{record["url"]}"', page)

    def test_url_matches_tool_id(self):
        self.edit(url="/different/")
        with self.assertRaises(ValueError): metadata(self.root)

    def test_requires_a_source_sentence_and_a_guide_note(self):
        (self.root / "README.md").write_text("# A tool")
        with self.assertRaisesRegex(ValueError, "README note"):
            metadata(self.root)
        self.edit(data_info={"mode": "local", "detail": ""})
        with self.assertRaisesRegex(ValueError, "homepage card"):
            metadata(self.root)

    def test_browser_access_is_explicit(self):
        self.edit(access="install")
        with self.assertRaisesRegex(ValueError, "immediately usable"):
            metadata(self.root)

    def test_failed_build_keeps_existing_output(self):
        build(self.root)
        existing = (self.root / "dist/index.html").read_bytes()
        self.edit(source="javascript:bad()")
        with self.assertRaises(ValueError): build(self.root)
        self.assertEqual((self.root / "dist/index.html").read_bytes(), existing)


if __name__ == "__main__": unittest.main()
