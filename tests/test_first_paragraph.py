import unittest
from unittest.mock import patch

from app.utils import first_paragraph


def render(html):
    """Run first_paragraph() on the production path, mocking the DB-backed lookups."""
    with patch('app.utils.get_emoji_replacements', return_value={}), \
            patch('app.utils.fediverse_domains', return_value=[]):
        return first_paragraph(html)


class TestFirstParagraph(unittest.TestCase):

    def setUp(self):
        """Prevent the module-level emoji pattern cache from leaking between tests."""
        cache_patcher = patch('app.utils._emoji_pattern_cache', (0.0, None, None))
        cache_patcher.start()
        self.addCleanup(cache_patcher.stop)

    def test_single_paragraph(self):
        """A single paragraph is returned unchanged"""
        self.assertEqual(render('<p>Hello world</p>'), '<p>Hello world</p>')

    def test_first_of_multiple_paragraphs(self):
        """Only the first paragraph is used"""
        self.assertEqual(render('<p>First para</p><p>Second para</p>'), '<p>First para</p>')

    def test_no_paragraph_returns_empty(self):
        """HTML without any <p> tags returns an empty string"""
        self.assertEqual(render('<div>not a paragraph</div>'), '')
        self.assertEqual(render('plain text, no tags'), '')

    def test_empty_string(self):
        self.assertEqual(render(''), '')

    def test_inner_markup_becomes_plain_text(self):
        """first_paragraph uses .text, so links and formatting inside the paragraph are flattened"""
        self.assertEqual(render('<p>Hello <a href="https://example.com">link</a> <strong>bold</strong></p>'),
                         '<p>Hello link bold</p>')

    def test_paragraph_inside_details_is_ignored(self):
        """Paragraphs inside a spoiler <details> block are skipped"""
        html = '<details><summary>spoiler</summary><p>spoiler text</p></details><p>real first para</p>'
        self.assertEqual(render(html), '<p>real first para</p>')

    def test_all_paragraphs_in_details_returns_empty(self):
        html = '<details><p>only spoiler text</p></details>'
        self.assertEqual(render(html), '')

    def test_summary_first_paragraph_skipped(self):
        """A leading 'Summary' paragraph is skipped in favour of the next one"""
        self.assertEqual(render('<p>Summary</p><p>The real content</p>'), '<p>The real content</p>')

    def test_summary_asterisk_first_paragraph_skipped(self):
        self.assertEqual(render('<p>*Summary*</p><p>The real content</p>'), '<p>The real content</p>')

    def test_summary_with_surrounding_whitespace_skipped(self):
        self.assertEqual(render('<p>  Summary  </p><p>The real content</p>'), '<p>The real content</p>')

    def test_summary_is_case_sensitive(self):
        """'summary' lowercase does not trigger the skip (only exact 'Summary' does)"""
        self.assertEqual(render('<p>summary</p><p>The real content</p>'), '<p>summary</p>')

    def test_comments_first_paragraph_skipped(self):
        self.assertEqual(render('<p>Comments</p><p>The real content</p>'), '<p>The real content</p>')

    def test_cross_posted_first_paragraph_skipped(self):
        """A 'cross-posted from:' paragraph is skipped, case-insensitively"""
        html = '<p>Cross-Posted From: https://other.tld/post/123</p><p>The real content</p>'
        self.assertEqual(render(html), '<p>The real content</p>')

    def test_summary_as_only_paragraph_is_returned(self):
        """If 'Summary' is the only paragraph, it is returned rather than skipping to nothing"""
        self.assertEqual(render('<p>Summary</p>'), '<p>Summary</p>')

    def test_second_paragraph_text_is_sanitised(self):
        """The skipped-to paragraph still goes through allowlist_html; script contents are dropped"""
        self.assertEqual(render('<p>Summary</p><p>Text with <script>alert(1)</script>markup</p>'),
                         '<p>Text with markup</p>')


if __name__ == '__main__':
    unittest.main()
