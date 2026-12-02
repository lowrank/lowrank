import unittest
from unittest.mock import patch

from build_profile import ARXIV_RSS_URL, _entry_version, fetch_rss_feed, status_badge


class EntryVersionTests(unittest.TestCase):
    def test_uses_version_from_entry_id(self):
        entry = {
            'id': 'oai:arXiv.org:2611.00793v2',
            'summary': 'Related work: arXiv:2203.01250v3',
        }

        self.assertEqual(_entry_version(entry), '2')

    def test_ignores_versions_for_other_papers_in_summary(self):
        entry = {
            'id': 'oai:arXiv.org:2611.00793',
            'summary': 'Related work: arXiv:2203.01250v3',
        }

        self.assertIsNone(_entry_version(entry))
        badge = status_badge('replace', _entry_version(entry))
        self.assertIn('alt="update"', badge)
        self.assertNotIn('update v3', badge)

    def test_uses_matching_version_from_summary(self):
        entry = {
            'id': 'oai:arXiv.org:2611.00793',
            'summary': 'This is arXiv:2611.00793v4.',
        }

        self.assertEqual(_entry_version(entry), '4')

    def test_uses_link_identifier_when_entry_id_has_none(self):
        entry = {
            'id': 'announcement',
            'link': 'https://arxiv.org/abs/2611.00793',
            'summary': 'This is arXiv:2611.00793v4.',
        }

        self.assertEqual(_entry_version(entry), '4')

    def test_uses_link_identifier_with_version_suffix(self):
        entry = {
            'id': 'announcement',
            'link': 'https://arxiv.org/abs/2611.00793v4',
            'summary': 'This is arXiv:2611.00793v4.',
        }

        self.assertEqual(_entry_version(entry), '4')

    def test_normalizes_legacy_subject_class_in_summary(self):
        entry = {
            'id': 'oai:arXiv.org:math/0611800',
            'summary': 'This is arXiv:math.CA/0611800v2.',
        }

        self.assertEqual(_entry_version(entry), '2')


class ArxivFeedTests(unittest.TestCase):
    @patch('build_profile.feedparser.parse')
    def test_fetches_the_current_arxiv_rss_endpoint(self, parse):
        parse.return_value.entries = [{
            'title': 'A paper',
            'link': 'https://arxiv.org/abs/2611.00793',
        }]

        entries = fetch_rss_feed(ARXIV_RSS_URL, 0)

        parse.assert_called_once_with('https://rss.arxiv.org/rss/math.NA')
        self.assertEqual(len(entries), 1)


if __name__ == '__main__':
    unittest.main()
