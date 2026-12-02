import feedparser
import functools
import re
import pathlib
import sys
import urllib.request
from urllib.parse import quote

root = pathlib.Path(__file__).parent.resolve()
ARXIV_RSS_URL = 'https://rss.arxiv.org/rss/math.NA'


def fetch_rss_feed(url, num_entries=5):
    feed = feedparser.parse(url)
    entries = feed.entries if num_entries == 0 else feed.entries[:num_entries]

    return [
        {
            'title': entry['title'],
            'link': entry['link'],
            'published': entry.get('published', ''),
            'status': _entry_status(entry),
            'version': _entry_version(entry),
        }
        for entry in entries
    ]


WITHDRAWN_RE = re.compile(r'\bwithdrawn\b|\bwithdrawal\b', re.IGNORECASE)
ARXIV_ID_PATTERN = r'(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[a-z]{2})?/\d{7})'
ARXIV_VERSION_RE = re.compile(
    r'\b({})v(\d+)\b'.format(ARXIV_ID_PATTERN),
    re.IGNORECASE,
)
ARXIV_ID_RE = re.compile(
    r'\b({})(?:v\d+)?\b'.format(ARXIV_ID_PATTERN),
    re.IGNORECASE,
)


def _normalize_arxiv_id(paper_id):
    paper_id = paper_id.lower()
    if '/' in paper_id:
        subject, identifier = paper_id.split('/', 1)
        subject = subject.split('.', 1)[0]
        return '{}/{}'.format(subject, identifier)
    return paper_id


def _entry_version(entry):
    entry_id = entry.get('id', '')
    match = ARXIV_VERSION_RE.search(entry_id)
    if match:
        return match.group(2)

    identifier = ARXIV_ID_RE.search(' '.join([entry_id, entry.get('link', '')]))
    if not identifier:
        return None

    paper_id = identifier.group(1).lower()
    for match in ARXIV_VERSION_RE.finditer(entry.get('summary', '')):
        if _normalize_arxiv_id(match.group(1)) == _normalize_arxiv_id(paper_id):
            return match.group(2)
    return None


def _is_withdrawn(text):
    return bool(WITHDRAWN_RE.search(text or ''))


def _withdrawn_via_abs_page(link):
    # Neither the RSS feed nor the API reflects withdrawals; the abs page does.
    if not re.match(r'https?://(?:export\.)?arxiv\.org/abs/', link or ''):
        return False
    try:
        req = urllib.request.Request(link, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode('utf-8', 'replace')
    except Exception:
        return False
    return bool(
        re.search(r'This paper has been withdrawn|\(withdrawn\)', html, re.IGNORECASE)
    )


def _entry_status(entry):
    status = entry.get('arxiv_announce_type', '')
    # Withdrawn papers are announced as replacements.
    text = ' '.join([entry.get('summary', ''), entry.get('title', '')])
    if _is_withdrawn(text):
        return 'withdrawn'
    if status.startswith('replace') and _withdrawn_via_abs_page(entry.get('link')):
        return 'withdrawn'
    return status


STATUS_BADGES = {
    'new': ('new', '2ea44f'),
    'cross': ('cross--list', '0969da'),
    'replace': ('update', 'bf8700'),
    'replace-cross': ('update', 'bf8700'),
    'retract': ('retract', 'cf222e'),
    'withdrawn': ('withdrawn', 'cf222e'),
}


def status_badge(status, version=None):
    status = (status or '').strip().lower()
    label, color = STATUS_BADGES.get(
        status, ((status or '').strip(), '6e7781')
    )
    if not label:
        return ''
    if status in ('replace', 'replace-cross') and version:
        label = 'update v{}'.format(version)
    return '<img alt="{0}" src="https://img.shields.io/badge/-{1}-{2}?style=flat-square"> '.format(
        label, quote(label, safe='-'), color
    )


@functools.lru_cache(maxsize=None)
def _chunk_pattern(marker):
    return re.compile(
        r'<!\-\- {} starts \-\->.*<!\-\- {} ends \-\->'.format(marker, marker),
        re.DOTALL,
    )


def replace_chunk(content, marker, chunk, inline=False):
    r = _chunk_pattern(marker)
    if not inline:
        chunk = '\n{}\n'.format(chunk)
    chunk = '<!-- {} starts -->{}<!-- {} ends -->'.format(marker, chunk, marker)
    chunk = chunk.replace('\\', '')

    return r.sub(chunk, content)


if __name__ == '__main__':
    readme = root / 'README.md'
    readme_contents = readme.read_text()

    try:
        entries = fetch_rss_feed('https://api.quantamagazine.org/feed/')
        print('Recent Posts on Quanta-Magazine\n')
        entries_md = '\n'.join(
            '* <a href="{link}">{title}</a> - {published}'.format(**entry)
            for entry in entries
        )
        readme_contents = replace_chunk(readme_contents, 'quanta', entries_md)
    except Exception as e:
        print('Error fetching Quanta feed: {}'.format(e), file=sys.stderr)

    try:
        entries = fetch_rss_feed(ARXIV_RSS_URL, 0)
        print('Recent Posts on Arxiv Math.NA\n')
        entries_md = '\n'.join(
            (
                '* {badge}<a href="{link}">{title}</a> - {published}'
                if entry['published']
                else '* {badge}<a href="{link}">{title}</a>'
            ).format(
                badge=status_badge(entry['status'], entry['version']), **entry
            )
            for entry in entries
        )
        readme_contents = replace_chunk(readme_contents, 'arxiv-math-na', entries_md)
    except Exception as e:
        print('Error fetching arXiv feed: {}'.format(e), file=sys.stderr)

    readme.write_text(readme_contents)
    print('Done!')
