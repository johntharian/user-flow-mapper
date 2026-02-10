import unittest
from app.crawler.crawl_service import _normalize_url, _is_internal

class TestNormalizeUrl(unittest.TestCase):
    def test_basic_url(self):
        self.assertEqual(_normalize_url("http://example.com/foo"), "http://example.com/foo")

    def test_trailing_slash(self):
        self.assertEqual(_normalize_url("http://example.com/foo/"), "http://example.com/foo")

    def test_root_path(self):
        self.assertEqual(_normalize_url("http://example.com"), "http://example.com/")
        self.assertEqual(_normalize_url("http://example.com/"), "http://example.com/")

    def test_query_parameters(self):
        self.assertEqual(_normalize_url("http://example.com/foo?bar=baz"), "http://example.com/foo")

    def test_fragment(self):
        self.assertEqual(_normalize_url("http://example.com/foo#anchor"), "http://example.com/foo")

    def test_https(self):
        self.assertEqual(_normalize_url("https://example.com/foo"), "https://example.com/foo")

    def test_multiple_slashes(self):
        self.assertEqual(_normalize_url("http://example.com/foo//"), "http://example.com/foo")

    def test_empty_path(self):
        self.assertEqual(_normalize_url("http://example.com"), "http://example.com/")


if __name__ == "__main__":
    unittest.main()
