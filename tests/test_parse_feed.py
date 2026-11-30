"""Feed discovery refreshes the snapshot unless an offline path is supplied."""
import importlib
import json
import pathlib
import sys
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'scripts'))
parser = importlib.import_module('1_parse_feed')

FEED = '''<rss><channel><item>
<title>#332 - New episode</title>
<pubDate>Sun, 29 Nov 2026 05:00:00 +0000</pubDate>
<enclosure url="https://podcast.npo.nl/file/de-ongelooflijke-podcast/148639/new.mp3"/>
</item></channel></rss>'''


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(parser, 'ROOT', tmp_path)
    monkeypatch.setattr(parser, 'OUT_INTERMEDIATE', tmp_path / 'data/intermediate')
    monkeypatch.setattr(parser, 'OUT_FEED', tmp_path / 'data/feed')
    monkeypatch.setattr(sys, 'argv', ['1_parse_feed.py'])
    return tmp_path


def test_default_refreshes_feed_and_discovers_new_episode(workspace, monkeypatch):
    destination = workspace / 'data/raw/feed.xml'
    destination.parent.mkdir(parents=True)
    destination.write_text('<rss><channel/></rss>', encoding='utf-8')

    def download(path):
        assert path == destination
        path.write_text(FEED, encoding='utf-8')
        return 1

    fetch = Mock(side_effect=download)
    monkeypatch.setattr(parser, 'fetch_feed', fetch)
    parser.main()
    fetch.assert_called_once_with(destination)
    episode = json.loads((workspace / 'data/feed/332.json').read_text(encoding='utf-8'))
    assert episode['n'] == 332
    assert episode['npo'] == '148639'
    assert json.loads((workspace / 'data/intermediate/raw.json').read_text(encoding='utf-8'))[0]['n'] == 332


def test_explicit_path_parses_offline(workspace, monkeypatch):
    source = workspace / 'saved.xml'
    source.write_text(FEED, encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['1_parse_feed.py', str(source)])
    fetch = Mock(side_effect=AssertionError('Offline parsing must not download'))
    monkeypatch.setattr(parser, 'fetch_feed', fetch)
    parser.main()
    fetch.assert_not_called()
    assert (workspace / 'data/feed/332.json').exists()


def test_download_failure_stops_before_parsing_stale_feed(workspace, monkeypatch):
    source = workspace / 'data/raw/feed.xml'
    source.parent.mkdir(parents=True)
    source.write_text(FEED, encoding='utf-8')
    monkeypatch.setattr(parser, 'fetch_feed', Mock(side_effect=RuntimeError('Download failed')))
    with pytest.raises(RuntimeError, match='Download failed'):
        parser.main()
    assert not (workspace / 'data/intermediate/raw.json').exists()
    assert not (workspace / 'data/feed').exists()
    assert source.read_text(encoding='utf-8') == FEED
