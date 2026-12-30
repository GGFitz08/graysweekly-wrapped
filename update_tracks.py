import base64
from datetime import datetime, timedelta, timezone
import json
import os
import urllib.parse
import requests

CLIENT_ID = os.environ["SPOTIFY_CLIENT_ID"]
CLIENT_SECRET = os.environ["SPOTIFY_CLIENT_SECRET"]
REFRESH_TOKEN = os.environ["SPOTIFY_REFRESH_TOKEN"]


def get_access_token():
    creds = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    resp = requests.post(
        "https://accounts.spotify.com/api/token",
        headers={"Authorization": f"Basic {creds}"},
        data={
            "grant_type": "refresh_token",
            "refresh_token": REFRESH_TOKEN,
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def get_apple_music_url(title, artist):
    query = urllib.parse.quote(f"{title} {artist}")
    url = f"https://itunes.apple.com/search?term={query}&entity=song&limit=1"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if results:
            return results[0].get("trackViewUrl")
    except requests.RequestException:
        pass
    return None


def main():
    token = get_access_token()
    resp = requests.get(
        "https://api.spotify.com/v1/me/player/recently-played",
        headers={"Authorization": f"Bearer {token}"},
        params={"limit": 50},
        timeout=15,
    )
    resp.raise_for_status()
    items = resp.json().get("items", [])

    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    counts = {}

    for entry in items:
        played_at_str = entry.get("played_at")
        track = entry.get("track")
        if not played_at_str or not track:
            continue

        played_at = datetime.fromisoformat(played_at_str.replace("Z", "+00:00"))
        if played_at < cutoff:
            continue

        track_id = track["id"]
        if track_id not in counts:
            counts[track_id] = {
                "track": track,
                "plays": 0,
                "last_played": played_at_str,
            }
        counts[track_id]["plays"] += 1
        if played_at_str > counts[track_id]["last_played"]:
            counts[track_id]["last_played"] = played_at_str

    ranked = sorted(
        counts.values(),
        key=lambda x: (-x["plays"], x["last_played"]),
    )[:10]

    tracks = []
    for row in ranked:
        item = row["track"]
        title = item["name"]
        artists = ", ".join(a["name"] for a in item["artists"])
        album_art = item["album"]["images"][0]["url"] if item["album"]["images"] else ""
        spotify_url = item["external_urls"]["spotify"]
        apple_music_url = get_apple_music_url(title, item["artists"][0]["name"])

        tracks.append({
            "title": title,
            "artist": artists,
            "album_art": album_art,
            "spotify_url": spotify_url,
            "apple_music_url": apple_music_url,
        })

    output = {
        "updated_at": datetime.now(timezone.utc).strftime("%B %d, %Y"),
        "tracks": tracks,
    }

    with open("top_tracks.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)


if __name__ == "__main__":
    main()
