"""
Tests for the content extractor module.

Verifies extraction of page metadata (title, headings, forms, buttons),
outgoing link classification, and snapshot-to-summary conversion.
"""

import unittest
from app.core.content_extractor import (
    extract_page_summary,
    extract_summaries_from_snapshots,
    _get_link_location,
)
from app.crawler.crawl_service import PageSnapshot


BASE_URL = "https://example.com"


# ============================================================================
# Test: Title extraction
# ============================================================================

class TestTitleExtraction(unittest.TestCase):

    def test_extracts_title_from_title_tag(self):
        html = "<html><head><title>My Page Title</title></head><body></body></html>"
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        self.assertEqual(summary.title, "My Page Title")

    def test_returns_none_when_no_title(self):
        html = "<html><head></head><body><p>Hello</p></body></html>"
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        self.assertIsNone(summary.title)

    def test_truncates_long_title(self):
        long_title = "A" * 200
        html = f"<html><head><title>{long_title}</title></head><body></body></html>"
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        self.assertEqual(len(summary.title), 100)


# ============================================================================
# Test: Heading extraction
# ============================================================================

class TestHeadingExtraction(unittest.TestCase):

    def test_extracts_h1_and_h2(self):
        html = """
        <html><body>
            <h1>Main Title</h1>
            <h2>Section One</h2>
            <h3>Subsection (should be ignored)</h3>
            <h2>Section Two</h2>
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        self.assertEqual(summary.content.headings, ["Main Title", "Section One", "Section Two"])

    def test_skips_empty_headings(self):
        html = "<html><body><h1></h1><h2>Valid</h2></body></html>"
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        self.assertEqual(summary.content.headings, ["Valid"])

    def test_skips_very_long_headings(self):
        long_heading = "B" * 150
        html = f"<html><body><h1>{long_heading}</h1><h2>Short</h2></body></html>"
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        # Only the short heading should be included (long one >= 100 chars is skipped)
        self.assertEqual(summary.content.headings, ["Short"])


# ============================================================================
# Test: Form field extraction
# ============================================================================

class TestFormExtraction(unittest.TestCase):

    def test_extracts_input_names(self):
        html = """
        <html><body>
            <form>
                <input type="text" name="username" />
                <input type="password" name="password" />
                <input type="submit" value="Login" />
            </form>
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/login", BASE_URL)
        self.assertIn("username", summary.content.forms)
        self.assertIn("password", summary.content.forms)

    def test_skips_hidden_submit_button_inputs(self):
        html = """
        <html><body>
            <input type="hidden" name="csrf" />
            <input type="submit" value="Go" />
            <input type="button" value="Cancel" />
            <input type="text" name="email" />
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/form", BASE_URL)
        self.assertIn("email", summary.content.forms)
        self.assertNotIn("csrf", summary.content.forms)

    def test_extracts_placeholder_when_no_name(self):
        html = '<html><body><input type="text" placeholder="Search..." /></body></html>'
        summary = extract_page_summary(html, f"{BASE_URL}/search", BASE_URL)
        self.assertIn("Search...", summary.content.forms)

    def test_extracts_labels(self):
        html = """
        <html><body>
            <label>First Name</label>
            <input type="text" name="first_name" />
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/form", BASE_URL)
        # Both the input name and label should appear
        self.assertIn("first_name", summary.content.forms)
        self.assertIn("First Name", summary.content.forms)

    def test_deduplicates_form_fields(self):
        html = """
        <html><body>
            <label>email</label>
            <input type="text" name="email" />
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/form", BASE_URL)
        # "email" should appear only once
        self.assertEqual(summary.content.forms.count("email"), 1)


# ============================================================================
# Test: Button extraction
# ============================================================================

class TestButtonExtraction(unittest.TestCase):

    def test_extracts_button_tags(self):
        html = """
        <html><body>
            <button>Add to Cart</button>
            <button>Buy Now</button>
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/product", BASE_URL)
        self.assertEqual(summary.content.buttons, ["Add to Cart", "Buy Now"])

    def test_extracts_input_submit_buttons(self):
        html = '<html><body><input type="submit" value="Submit Form" /></body></html>'
        summary = extract_page_summary(html, f"{BASE_URL}/form", BASE_URL)
        self.assertIn("Submit Form", summary.content.buttons)

    def test_deduplicates_buttons(self):
        html = """
        <html><body>
            <button>Save</button>
            <button>Save</button>
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        self.assertEqual(summary.content.buttons.count("Save"), 1)


# ============================================================================
# Test: Meta description extraction
# ============================================================================

class TestMetaDescriptionExtraction(unittest.TestCase):

    def test_extracts_meta_description(self):
        html = """
        <html>
        <head><meta name="description" content="A great product page" /></head>
        <body></body>
        </html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        self.assertEqual(summary.content.meta_description, "A great product page")

    def test_returns_none_when_no_meta(self):
        html = "<html><head></head><body></body></html>"
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        self.assertIsNone(summary.content.meta_description)

    def test_truncates_long_description(self):
        long_desc = "X" * 500
        html = f'<html><head><meta name="description" content="{long_desc}" /></head><body></body></html>'
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        self.assertEqual(len(summary.content.meta_description), 200)


# ============================================================================
# Test: Outgoing link extraction and classification
# ============================================================================

class TestOutgoingLinkExtraction(unittest.TestCase):

    def test_extracts_internal_links(self):
        html = """
        <html><body>
            <a href="/products">Products</a>
            <a href="/about">About</a>
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/", BASE_URL)
        link_urls = [link.target_url for link in summary.outgoing_links]
        self.assertIn("/products", link_urls)
        self.assertIn("/about", link_urls)

    def test_filters_out_external_links(self):
        html = """
        <html><body>
            <a href="/internal">Internal</a>
            <a href="https://external.com/page">External</a>
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/", BASE_URL)
        link_urls = [link.target_url for link in summary.outgoing_links]
        self.assertIn("/internal", link_urls)
        # External link should not appear
        self.assertTrue(all("external" not in url for url in link_urls))

    def test_skips_anchor_and_javascript_links(self):
        html = """
        <html><body>
            <a href="#section">Anchor</a>
            <a href="javascript:void(0)">JS</a>
            <a href="/valid">Valid</a>
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/", BASE_URL)
        self.assertEqual(len(summary.outgoing_links), 1)
        self.assertEqual(summary.outgoing_links[0].target_url, "/valid")

    def test_skips_self_referencing_links(self):
        html = f'<html><body><a href="{BASE_URL}/">Home</a><a href="/other">Other</a></body></html>'
        summary = extract_page_summary(html, f"{BASE_URL}/", BASE_URL)
        link_urls = [link.target_url for link in summary.outgoing_links]
        self.assertEqual(link_urls, ["/other"])

    def test_deduplicates_links(self):
        html = """
        <html><body>
            <a href="/products">Products</a>
            <a href="/products">All Products</a>
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/", BASE_URL)
        self.assertEqual(len(summary.outgoing_links), 1)

    def test_classifies_nav_links(self):
        html = """
        <html><body>
            <nav><a href="/nav-link">Nav</a></nav>
            <main><a href="/content-link">Content</a></main>
            <footer><a href="/footer-link">Footer</a></footer>
        </body></html>
        """
        summary = extract_page_summary(html, f"{BASE_URL}/page", BASE_URL)
        locations = {link.target_url: link.location for link in summary.outgoing_links}

        self.assertEqual(locations.get("/nav-link"), "nav")
        self.assertEqual(locations.get("/content-link"), "main")
        self.assertEqual(locations.get("/footer-link"), "footer")

    def test_extracts_link_text(self):
        html = '<html><body><a href="/products">View All Products</a></body></html>'
        summary = extract_page_summary(html, f"{BASE_URL}/", BASE_URL)
        self.assertEqual(summary.outgoing_links[0].link_text, "View All Products")

    def test_resolves_relative_urls(self):
        html = '<html><body><a href="subpage">Subpage</a></body></html>'
        summary = extract_page_summary(html, f"{BASE_URL}/section/", BASE_URL)
        link_urls = [link.target_url for link in summary.outgoing_links]
        self.assertIn("/section/subpage", link_urls)


# ============================================================================
# Test: Link location detection
# ============================================================================

class TestGetLinkLocation(unittest.TestCase):

    def test_nav_tag(self):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup('<nav><a href="/x">X</a></nav>', "html.parser")
        link = soup.find("a")
        self.assertEqual(_get_link_location(link), "nav")

    def test_header_tag(self):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup('<header><a href="/x">X</a></header>', "html.parser")
        link = soup.find("a")
        self.assertEqual(_get_link_location(link), "header")

    def test_aside_tag(self):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup('<aside><a href="/x">X</a></aside>', "html.parser")
        link = soup.find("a")
        self.assertEqual(_get_link_location(link), "sidebar")

    def test_role_navigation(self):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup('<div role="navigation"><a href="/x">X</a></div>', "html.parser")
        link = soup.find("a")
        self.assertEqual(_get_link_location(link), "nav")

    def test_class_based_hero(self):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup('<div class="hero-section"><a href="/x">X</a></div>', "html.parser")
        link = soup.find("a")
        self.assertEqual(_get_link_location(link), "hero")

    def test_defaults_to_main(self):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup('<div><a href="/x">X</a></div>', "html.parser")
        link = soup.find("a")
        self.assertEqual(_get_link_location(link), "main")


# ============================================================================
# Test: Snapshot-to-summary conversion
# ============================================================================

class TestExtractSummariesFromSnapshots(unittest.TestCase):

    def test_converts_snapshots_with_html(self):
        html = "<html><head><title>Test Page</title></head><body><h1>Hello</h1></body></html>"
        snapshots = [
            PageSnapshot(url=f"{BASE_URL}/test", links=[], title="Test Page", depth=1, html=html),
        ]

        summaries = extract_summaries_from_snapshots(snapshots, BASE_URL)

        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0].title, "Test Page")
        self.assertEqual(summaries[0].content.headings, ["Hello"])

    def test_fallback_for_snapshots_without_html(self):
        snapshots = [
            PageSnapshot(url=f"{BASE_URL}/no-html", links=[], title="Fallback Title", depth=0),
        ]

        summaries = extract_summaries_from_snapshots(snapshots, BASE_URL)

        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0].url, "/no-html")
        self.assertEqual(summaries[0].title, "Fallback Title")

    def test_url_is_stored_as_path(self):
        html = "<html><body></body></html>"
        snapshots = [
            PageSnapshot(url=f"{BASE_URL}/deep/page", links=[], html=html),
        ]

        summaries = extract_summaries_from_snapshots(snapshots, BASE_URL)
        self.assertEqual(summaries[0].url, "/deep/page")

    def test_handles_empty_snapshots(self):
        summaries = extract_summaries_from_snapshots([], BASE_URL)
        self.assertEqual(summaries, [])


# ============================================================================
# Test: Full page extraction integration
# ============================================================================

class TestFullPageExtraction(unittest.TestCase):
    """Integration test using a realistic HTML page."""

    REALISTIC_HTML = """
    <html>
    <head>
        <title>Acme Store - Products</title>
        <meta name="description" content="Browse our wide selection of products" />
    </head>
    <body>
        <nav>
            <a href="/">Home</a>
            <a href="/products">Products</a>
            <a href="/about">About</a>
            <a href="/contact">Contact</a>
        </nav>

        <main>
            <h1>Our Products</h1>
            <h2>Featured Items</h2>

            <article>
                <a href="/products/widget-a">Widget A</a>
                <a href="/products/widget-b">Widget B</a>
            </article>

            <form>
                <label>Search Products</label>
                <input type="text" name="search" placeholder="Search..." />
                <button>Search</button>
                <input type="submit" value="Go" />
            </form>
        </main>

        <footer>
            <a href="/privacy">Privacy Policy</a>
            <a href="/terms">Terms of Service</a>
            <a href="https://twitter.com/acme">Follow us</a>
        </footer>
    </body>
    </html>
    """

    def test_realistic_page_extraction(self):
        summary = extract_page_summary(
            self.REALISTIC_HTML,
            f"{BASE_URL}/products",
            BASE_URL,
        )

        # Title
        self.assertEqual(summary.title, "Acme Store - Products")

        # Headings
        self.assertIn("Our Products", summary.content.headings)
        self.assertIn("Featured Items", summary.content.headings)

        # Forms
        self.assertIn("search", summary.content.forms)
        self.assertIn("Search Products", summary.content.forms)

        # Buttons
        self.assertIn("Search", summary.content.buttons)
        self.assertIn("Go", summary.content.buttons)

        # Meta
        self.assertEqual(summary.content.meta_description, "Browse our wide selection of products")

        # Links: external (twitter) should be filtered, self-links (/products) removed
        link_urls = [link.target_url for link in summary.outgoing_links]
        self.assertNotIn("https://twitter.com/acme", link_urls)

        # Nav links classified correctly
        locations = {link.target_url: link.location for link in summary.outgoing_links}
        self.assertEqual(locations.get("/"), "nav")
        self.assertEqual(locations.get("/about"), "nav")

        # Content links classified correctly
        self.assertEqual(locations.get("/products/widget-a"), "main")
        self.assertEqual(locations.get("/products/widget-b"), "main")

        # Footer links classified correctly
        self.assertEqual(locations.get("/privacy"), "footer")


if __name__ == "__main__":
    unittest.main()
