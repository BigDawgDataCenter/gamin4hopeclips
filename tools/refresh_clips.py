#!/usr/bin/env python3
"""Keep the clip wall (clips.json) current from the clips channel's own public feed.

Run by .github/workflows/refresh-clips.yml. Nothing else writes clips.json, so the wall works with every other
machine switched off.

Every run: add each public upload in the channel's feed that the wall does not have yet (id, title, publish time,
the game when the title or a hashtag names one, and "kind": "best" for a Best of the Week), then drop any entry
YouTube no longer shows publicly (taken down, set private or deleted). Entries edited by hand keep their fields.
The file is rewritten only when something changed. Newest 60 kept.

Limits: the feed lists the newest 15 uploads. A channel with no feed (404) counts as "nothing new"; any other
failure stops the run so it shows up red on the Actions tab.
"""
import datetime
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

CHANNEL = 'UC9ty4uXmSQ0M97GB4oq-HOw'   # youtube.com/@gamin4hopeclips
WALL, KEEP = 'clips.json', 60
NS = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015',
      'media': 'http://search.yahoo.com/mrss/'}
GAMES = (('Deadlock', re.compile(r'\bdeadlock\b', re.I)),
         ('Overwatch 2', re.compile(r'\boverwatch\s?2?\b', re.I)),
         ('Apex Legends', re.compile(r'\bapex\s?legends\b|#apex\b', re.I)))
BEST = re.compile(r'\bbest of the week\b|#bestof\b|#compilation\b', re.I)


def get(url, tries=3):
    """The page at url. A 4xx answer is raised at once; anything else is tried again before giving up."""
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'clip-wall-refresh'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as err:
            if 400 <= err.code < 500 or attempt == tries - 1:
                raise
        except Exception:
            if attempt == tries - 1:
                raise
        time.sleep(5 * (attempt + 1))


def parse_feed(xml_bytes):
    """The uploads in a channel feed, as wall entries."""
    found = []
    for e in ET.fromstring(xml_bytes).findall('a:entry', NS):
        vid, title = e.findtext('yt:videoId', '', NS), (e.findtext('a:title', '', NS) or '').strip()
        about = e.findtext('media:group/media:description', '', NS) or ''
        if not re.fullmatch(r'[\w-]{11}', vid or '') or not title:
            continue
        try:
            t = datetime.datetime.fromisoformat(e.findtext('a:published', '', NS)).astimezone(datetime.timezone.utc)
        except ValueError:
            continue
        words = title + ' ' + about
        clip = {'id': vid, 'title': title, 'game': next((g for g, tell in GAMES if tell.search(words)), ''),
                'date': t.strftime('%Y-%m-%dT%H:%M:%SZ')}
        if BEST.search(words):
            clip['kind'] = 'best'
        found.append(clip)
    return found


def merge(clips, found, public):
    """(the new wall, ids added, ids dropped). `public(id)` is asked only about entries the feed no longer lists."""
    clips = [c for c in clips if isinstance(c, dict) and c.get('id')]
    have, in_feed = {c['id'] for c in clips}, {c['id'] for c in found}
    added = [c for c in found if c['id'] not in have]
    gone = [c['id'] for c in clips if c['id'] not in in_feed and not public(c['id'])]
    clips = [c for c in clips if c['id'] not in gone] + added
    clips.sort(key=lambda c: str(c.get('date', '')), reverse=True)
    return clips[:KEEP], [c['id'] for c in added], gone


def is_public(vid):
    """False only when YouTube says the video is not publicly viewable; unsure keeps it."""
    try:
        get(f'https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v={vid}', tries=1)
        return True
    except urllib.error.HTTPError as err:
        return err.code not in (401, 403, 404)
    except Exception:
        return True


def render(clips):
    if not clips:
        return '{"clips": []}\n'
    return '{"clips": [\n' + ',\n'.join('  ' + json.dumps(c, ensure_ascii=False) for c in clips) + '\n]}\n'


def main():
    try:
        found = parse_feed(get(f'https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}'))
    except urllib.error.HTTPError as err:
        if err.code != 404:
            raise
        found = []
        print('The channel has no feed right now.')
    try:
        with open(WALL, encoding='utf-8') as f:
            before = json.load(f).get('clips', [])
    except (OSError, ValueError, AttributeError):
        before = []
    clips, added, gone = merge(before, found, is_public)
    if not added and not gone:
        print('The wall is current:', len(clips), 'clips')
        return
    with open(WALL, 'w', encoding='utf-8') as f:
        f.write(render(clips))
    print('Added', added, 'removed', gone)


if __name__ == '__main__':
    main()
