"""Release metadata helpers used to avoid false cross-seed matches.

Size-only matching is unreliable for WEB-DL releases: different release
groups often package the exact same stream, so their sizes are identical.
We therefore compare the metadata guessit can extract from the local torrent
name with the metadata extracted from each search result title.

The comparison is deliberately conservative: a field only rejects a match
when it is known on *both* sides and contradicts.  If guessit fails to parse
a field on either side we fall back to the old size-only behaviour rather
than risking a missed match.
"""
import re

from guessit import guessit

_BRACKET_TAIL_RE = re.compile(r'\s*\[[^\]]*\]\s*$')
_LANG_TAIL_RE = re.compile(
    r'(?:\.(?:chs|cht|eng|gb|big5|chn|sc|tc|中字|简繁|双语|国语|粤语))+$',
    re.IGNORECASE)
_CODEC_LIKE_RE = re.compile(r'^(?:h\.?26[45]|x\.?26[45]|avc|hevc)$', re.IGNORECASE)

_VIDEO_CODEC_ALIASES = {
    'h264': 'h264', 'avc': 'h264', 'x264': 'h264',
    'h265': 'h265', 'hevc': 'h265', 'x265': 'h265',
    'mpeg2': 'mpeg2', 'mpeg4': 'mpeg4',
    'vc1': 'vc1', 'vp9': 'vp9', 'vp8': 'vp8',
    'av1': 'av1', 'xvid': 'xvid', 'divx': 'divx',
}

_AUDIO_ALIASES = {
    'aac': 'aac',
    'flac': 'flac',
    'opus': 'opus',
    'lpcm': 'lpcm',
    'pcm': 'pcm',
    'mp3': 'mp3',
    'vorbis': 'vorbis',
    'dolby digital plus': 'ddp',
    'dolby digital': 'dd',
    'dolby truehd': 'truehd',
    'dolby atmos': 'atmos',
    'dts': 'dts',
    'dts hd': 'dtshd',
    'dts hd ma': 'dtshd',
    'dts hd master audio': 'dtshd',
    'dts x': 'dtsx',
    'dts es': 'dtses',
    'ac3': 'dd',
    'eac3': 'ddp',
    'truehd': 'truehd',
    'atmos': 'atmos',
}

_METADATA_LABELS = {
    'resolution': 'resolution',
    'source': 'source',
    'video_codec': 'video codec',
    'audio': 'audio codec',
    'channels': 'audio channels',
    'group': 'release group',
    'edition': 'edition',
    'remux': 'remux',
    'year': 'year',
    'season': 'season',
    'episode': 'episode',
}

# Order is only for deterministic reporting; every field is independent.
_COMPARE_FIELDS = (
    'resolution', 'source', 'video_codec', 'audio', 'channels',
    'remux', 'group', 'edition', 'year', 'season', 'episode',
)


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return list(value)
    return [value]


def normalize_group(group):
    """Normalise a guessit release_group into a comparable token."""
    if not group:
        return ''
    g = str(group).strip()
    # Jackett / P2P bot tags such as "GROUP[rarbg]" or "GROUP [English]".
    while True:
        stripped = _BRACKET_TAIL_RE.sub('', g).strip()
        if stripped == g:
            break
        g = stripped
    # Some naming styles produce "H264@GROUP" or "GROUP@TRACKER".
    if '@' in g:
        parts = [p for p in g.split('@') if p]
        while parts and _CODEC_LIKE_RE.match(parts[0].strip()):
            parts.pop(0)
        if parts:
            g = parts[0]
    g = _LANG_TAIL_RE.sub('', g)
    g = g.strip(' .-_')
    return g.lower()


def normalize_source(source, other=None):
    if not source:
        return ''
    s = str(source).strip().lower()
    if 'web' in s:
        base = 'web'
    elif 'blu' in s:
        base = 'bluray'
    elif 'hdtv' in s:
        base = 'hdtv'
    elif 'hd-dvd' in s or 'hddvd' in s:
        base = 'hddvd'
    elif 'dvd' in s:
        base = 'dvd'
    elif 'cam' in s:
        base = 'cam'
    elif 'ts' in s:
        base = 'ts'
    else:
        base = re.sub(r'[^a-z0-9]', '', s)
    others = [str(o).strip().lower() for o in _as_list(other)]
    if any('rip' in o for o in others):
        if base == 'bluray':
            return 'bdrip'
        return base + 'rip'
    return base


def normalize_video_codec(codec):
    values = _as_list(codec)
    if not values:
        return ''
    key = re.sub(r'[\s.\-_]', '', str(values[0]).strip().lower())
    return _VIDEO_CODEC_ALIASES.get(key, key)


def normalize_audio(audio_codec):
    tokens = set()
    for item in _as_list(audio_codec):
        s = str(item).strip().lower()
        s = re.sub(r'[^a-z0-9]+', ' ', s).strip()
        if not s:
            continue
        tokens.add(_AUDIO_ALIASES.get(s, s.replace(' ', '')))
    return tuple(sorted(tokens))


def normalize_channels(channels):
    values = _as_list(channels)
    if not values:
        return ''
    s = str(values[0]).strip().lower()
    if re.fullmatch(r'\d+', s):
        s += '.0'
    return s


def normalize_resolution(resolution):
    if not resolution:
        return ''
    s = str(resolution).strip().lower()
    if s in ('4k', 'uhd'):
        return '2160p'
    return s


def normalize_edition(edition):
    values = _as_list(edition)
    if not values:
        return ''
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', str(values[0]).lower()).split())


def is_remux(other):
    """True when guessit flagged the release as a REMUX."""
    for item in _as_list(other):
        if 'remux' in str(item).strip().lower():
            return True
    return False


def _normalize_numbers(value):
    if value is None:
        return ()
    out = []
    for item in _as_list(value):
        if item is None:
            continue
        s = str(item).strip()
        m = re.fullmatch(r'[SsEe]?(\d+)', s)
        if m:
            out.append(int(m.group(1)))
        elif s:
            out.append(s.lower())
    try:
        return tuple(sorted(out))
    except TypeError:
        return tuple(sorted(str(x) for x in out))


def normalize_year(year):
    if year is None:
        return None
    m = re.search(r'(19|20)\d{2}', str(year))
    return int(m.group(0)) if m else None


def release_fingerprint(guessed):
    """Build a comparable metadata fingerprint from guessit output."""
    if not guessed:
        return {}
    return {
        'resolution': normalize_resolution(guessed.get('screen_size')),
        'source': normalize_source(guessed.get('source'), guessed.get('other')),
        'video_codec': normalize_video_codec(guessed.get('video_codec')),
        'audio': normalize_audio(guessed.get('audio_codec')),
        'channels': normalize_channels(guessed.get('audio_channels')),
        'group': normalize_group(guessed.get('release_group')),
        'edition': normalize_edition(guessed.get('edition')),
        'remux': is_remux(guessed.get('other')),
        'year': normalize_year(guessed.get('year')),
        'season': _normalize_numbers(guessed.get('season')),
        'episode': _normalize_numbers(guessed.get('episode')),
    }


def release_fingerprint_from_title(title):
    """Parse a release title and return its metadata fingerprint."""
    if not title:
        return {}
    try:
        guessed = guessit(title)
    except Exception:
        return {}
    return release_fingerprint(guessed)


def _known(value):
    if value is None:
        return False
    if isinstance(value, (str, tuple, list, set, dict)):
        return len(value) > 0
    return True


def compare_release_metadata(local_fp, remote_fp):
    """Return (matches, reason). Only contradictions of known fields reject."""
    if not local_fp or not remote_fp:
        return True, ''
    for field in _COMPARE_FIELDS:
        lv = local_fp.get(field)
        rv = remote_fp.get(field)
        if not _known(lv) or not _known(rv):
            continue
        if lv != rv:
            label = _METADATA_LABELS.get(field, field)
            return False, f'{label} mismatch (local={lv}, remote={rv})'
    return True, ''
