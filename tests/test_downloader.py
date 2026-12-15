"""Offline regression tests for the original v2.1 downloader."""
import argparse
import csv
import hashlib
import io
import tempfile
import unittest
import zipfile
from email.message import Message
from pathlib import Path
from unittest.mock import patch

import download_survival_pdfs_v2_1 as d

PDF = b'%PDF-1.4\n% synthetic test fixture, not a real document\n%%EOF\n'

class Response(io.BytesIO):
    def __init__(self, data, url='https://example.org/file', length=None):
        super().__init__(data)
        self.url = url
        self.headers = Message()
        self.headers['Content-Length'] = str(len(data) if length is None else length)
        self.headers['Content-Type'] = 'text/html; charset=utf-8'
    def geturl(self):
        return self.url

class DownloaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def test_sources(self):
        self.assertEqual(len(d.ADDITIONAL), 64)
        self.assertEqual(len(d.LATEST), 5)
        self.assertEqual(len({d.clean_url(x[2]) for x in d.ADDITIONAL}), 64)
        self.assertTrue(all(x in d.ADDITIONAL for x in d.LATEST))

    def test_url(self):
        self.assertEqual(d.clean_url('https://example.org/a b.pdf#page=3'), 'https://example.org/a%20b.pdf')
        with self.assertRaises(ValueError):
            d.clean_url('file:///etc/passwd')

    def test_pdf_download_and_skip(self):
        path = self.root / 'docs' / 'file.pdf'
        with patch.object(d, 'request', return_value=Response(PDF)) as req:
            self.assertEqual(d.fetch_pdf('https://example.org/file', path, 1)[0], 'OK')
            self.assertEqual(d.fetch_pdf('https://example.org/file', path, 1)[0], 'SKIP')
            self.assertEqual(req.call_count, 1)
        self.assertEqual(path.read_bytes(), PDF)
        self.assertEqual(d.sha256(path), hashlib.sha256(PDF).hexdigest())

    def test_invalid_pdf(self):
        for data in (b'<html>error</html>', b'%PDF-1.4\nno end'):
            with self.subTest(data=data), patch.object(d, 'request', return_value=Response(data)):
                path = self.root / 'bad.pdf'
                with self.assertRaises(ValueError):
                    d.fetch_pdf('https://example.org/file', path, 1)
                self.assertFalse(path.exists())
                self.assertFalse(path.with_suffix('.pdf.part').exists())

    def test_incomplete_transfer(self):
        path = self.root / 'partial.pdf'
        with patch.object(d, 'request', return_value=Response(PDF, length=len(PDF)+20)):
            with self.assertRaises(OSError):
                d.fetch_pdf('https://example.org/file', path, 1)
        self.assertFalse(path.exists())

    def test_zip(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr('fixture.txt', 'test')
        path = self.root / 'bundle.zip'
        with patch.object(d, 'request', return_value=Response(buffer.getvalue())):
            self.assertEqual(d.fetch_zip('https://example.org/file', path, 1)[0], 'OK')
            self.assertEqual(d.fetch_zip('https://example.org/file', path, 1)[0], 'SKIP')
        self.assertTrue(zipfile.is_zipfile(path))
        self.assertFalse((self.root / 'fixture.txt').exists())

    def test_html_discovery(self):
        html = b'<a href="/files/manual.pdf#page=2">Manual PDF</a><a href="mailto:test@example.org">Email</a>'
        with patch.object(d, 'request', return_value=Response(html)):
            self.assertEqual(d.read_links('https://example.org/file'), [('https://example.org/files/manual.pdf', '  Manual PDF')])

    def test_new_only_discovery(self):
        args = argparse.Namespace(new_only=True, additional_only=False, original_only=False, include_zip=False)
        with patch.object(d, 'request', side_effect=AssertionError('unexpected network request')):
            jobs = d.discover(args)
        self.assertEqual(len(jobs), 5)
        self.assertTrue(all(not job[3] for job in jobs))

    def test_source_report(self):
        d.write_sources(self.root, None)
        with (self.root/'additional_sources.csv').open(encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 64)
        self.assertIn('MANUAL_NON_PDF_OR_INDEX', {row['mode'] for row in rows})

if __name__ == '__main__':
    unittest.main()
