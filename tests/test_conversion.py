"""Exercise the optional analytics build without changing production settings."""
import html
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build
from security_policy import digest


class ConversionTests(unittest.TestCase):
    def test_analytics(self):
        config = json.loads((build.ROOT / "config/site.json").read_text("utf-8"))
        config.update(analytics_id="G-TEST123", google_verification="sample")
        original = Path.read_text

        def read(path, *args, **kwargs):
            if path == build.ROOT / "config/site.json":
                return json.dumps(config)
            return original(path, *args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, "read_text", read):
            build.build(Path(tmp))
            page = (Path(tmp) / "index.html").read_text("utf-8")
            self.assertIn('name="google-site-verification" content="sample"', page)
            self.assertIn("gtag/js?id=G-TEST123", page)
            csp = html.unescape(re.search('Content-Security-Policy" content="([^"]+)', page)[1])
            for script in re.findall(r"<script(?: [^>]*)?>(.*?)</script>", page, re.S):
                if script:
                    self.assertIn(digest(script.encode()), csp)
            connect = re.search("connect-src [^;]+", csp)[0]
            for domain in ("*.google-analytics.com", "*.analytics.google.com", "*.googletagmanager.com"):
                self.assertIn("https://" + domain, connect)

    def test_contact_fields(self):
        for page in ("contact.html", "es/contacto.html"):
            text = (build.ROOT / page).read_text("utf-8")
            for field in ("phone", "city", "email"):
                tag = re.search(f'<input [^>]*name="{field}"[^>]*>', text)[0]
                self.assertEqual(" required" in tag, field != "email")
