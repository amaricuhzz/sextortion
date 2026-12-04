import os
import time
import requests
import spotipy
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv
from lyrics import get_lyrics, pick_line

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
ENDPOINT = "https://discord.com/api/v9/users/@me/settings"

sp = spotipy.Spotify(
    auth_manager=SpotifyOAuth(
        scope="user-read-currently-playing user-read-playback-state"
    )
)


def set_status(text, emoji="🎵"):
    headers = {
        "Authorization": DISCORD_TOKEN,
        "Content-Type": "application/json",
    }

    if text:
        payload = {
            "custom_status": {
                "text": text[:128],
                "emoji_name": emoji,
            }
        }
    else:
        payload = {"custom_status": None}

    try:
        resp = requests.patch(ENDPOINT, headers=headers, json=payload, timeout=5)
        if resp.status_code == 429:
            retry_after = resp.json().get("retry_after", 5)
            print(f"[Rate Limit] Sleeping {retry_after}s...")
            time.sleep(retry_after)
            return False
        if resp.status_code == 200:
            return True
        print(f"[Discord Error {resp.status_code}] {resp.text}")
    except Exception as err:
        print(f"[Network Error] {err}")
    return False


def run():
    if not DISCORD_TOKEN:
        print("Missing DISCORD_TOKEN in .env")
        return

    print("Running lyrics sync...")
    prev_text = None
    last_poll = 0.0
    base_progress = 0
    is_playing = False
    current_item = None

    try:
        while True:
            now = time.monotonic()

            if now - last_poll >= 2.5:
                try:
                    state = sp.current_playback()
                    last_poll = now
                    if state and state.get("is_playing") and state.get("item"):
                        is_playing = True
                        current_item = state["item"]
                        base_progress = state["progress_ms"]
                    else:
                        is_playing = False
                        current_item = None
                except Exception as err:
                    print(f"[Spotify Error] {err}")
                    time.sleep(2)
                    continue

            if not is_playing or not current_item:
                if prev_text is not None:
                    if set_status(None):
                        print("Cleared status.")
                        prev_text = None
                time.sleep(0.5)
                continue

            elapsed_ms = int((now - last_poll) * 1000)
            live_progress = base_progress + elapsed_ms

            track_id = current_item["id"]
            track = current_item["name"]
            artist = current_item["artists"][0]["name"]
            album = current_item["album"]["name"]
            duration = current_item["duration_ms"] / 1000

            lyrics = get_lyrics(track_id, track, artist, album, duration)
            if lyrics:
                line = pick_line(lyrics, live_progress)
                display = line if line else f"{track} - {artist}"
            else:
                display = f"{track} - {artist}"

            if display != prev_text:
                if set_status(display):
                    print(f"Status: {display}")
                    prev_text = display

            time.sleep(0.25)
    except KeyboardInterrupt:
        set_status(None)
        print("\nStopped.")


if __name__ == "__main__":
    run()
