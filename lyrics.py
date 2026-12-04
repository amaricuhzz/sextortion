import re
import requests

lyrics_store = {}


def parse_lrc(raw_lrc):
    entries = []
    regex = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)")
    for line in raw_lrc.splitlines():
        match = regex.match(line.strip())
        if match:
            mins = int(match.group(1))
            secs = float(match.group(2))
            text = match.group(3).strip()
            ms = int((mins * 60 + secs) * 1000)
            if text:
                entries.append((ms, text))
    entries.sort(key=lambda item: item[0])
    return entries


def get_lyrics(track_id, track, artist, album, duration_sec):
    if track_id in lyrics_store:
        return lyrics_store[track_id]

    clean_track = re.sub(r"\s*\(.*?\)|\s*\[.*?\]", "", track).strip()

    for query_track in [track, clean_track]:
        try:
            resp = requests.get(
                "https://lrclib.net/api/get",
                params={
                    "track_name": query_track,
                    "artist_name": artist,
                    "album_name": album,
                    "duration": int(duration_sec),
                },
                timeout=5,
            )
            if resp.status_code == 200:
                synced = resp.json().get("syncedLyrics")
                if synced:
                    parsed = parse_lrc(synced)
                    lyrics_store[track_id] = parsed
                    return parsed
        except Exception:
            pass

    try:
        resp = requests.get(
            "https://lrclib.net/api/search",
            params={"track_name": clean_track, "artist_name": artist},
            timeout=5,
        )
        if resp.status_code == 200:
            for item in resp.json():
                synced = item.get("syncedLyrics")
                if synced and abs(item.get("duration", 0) - duration_sec) <= 5:
                    parsed = parse_lrc(synced)
                    lyrics_store[track_id] = parsed
                    return parsed
    except Exception:
        pass

    lyrics_store[track_id] = None
    return None


def pick_line(lyrics_list, position_ms, offset_ms=150):
    active = None
    for ts_ms, line in lyrics_list:
        if position_ms >= ts_ms - offset_ms:
            active = line
        else:
            break
    return active
