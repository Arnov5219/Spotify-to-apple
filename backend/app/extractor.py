import os
import re
import json
import urllib.request
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
from .normalizer import normalize_title, normalize_artist

def extract_spotify_playlist_id(url: str) -> str:
    """
    Extracts the playlist ID from a Spotify playlist URL or URI.
    """
    if not url:
        return ""
    
    # Strip whitespace
    url = url.strip()
    
    # Check for URI
    if url.startswith("spotify:playlist:"):
        return url.split(":")[-1].split("?")[0]
        
    # Check for standard or embed URL
    # e.g., https://open.spotify.com/playlist/37i9dQZF1DXcBWIGo7h3r1?si=...
    # e.g., https://open.spotify.com/embed/playlist/37i9dQZF1DXcBWIGo7h3r1
    match = re.search(r"playlist/([a-zA-Z0-9]+)", url)
    if match:
        return match.group(1)
        
    return ""

def fetch_tracks_via_api(playlist_id: str, client_id: str, client_secret: str):
    """
    Fetches all playlist tracks using the official Spotify Web API with Client Credentials.
    """
    auth_manager = SpotifyClientCredentials(client_id=client_id, client_secret=client_secret)
    sp = spotipy.Spotify(auth_manager=auth_manager)
    
    # Fetch playlist details to get the name
    playlist_details = sp.playlist(playlist_id, fields="name")
    playlist_name = playlist_details.get("name", "Spotify Playlist")
    
    tracks_list = []
    results = sp.playlist_tracks(playlist_id)
    
    while results:
        for item in results.get("items", []):
            track = item.get("track")
            if not track:
                continue
            
            title = track.get("name", "")
            artists = ", ".join([a.get("name", "") for a in track.get("artists", [])])
            duration_ms = track.get("duration_ms", 0)
            
            tracks_list.append({
                "title": title,
                "artist": artists,
                "duration_ms": duration_ms,
                "normalized_title": normalize_title(title),
                "normalized_artist": normalize_artist(artists)
            })
            
        results = sp.next(results) if results.get("next") else None
        
    return {
        "name": playlist_name,
        "tracks": tracks_list
    }

def fetch_tracks_via_embed(playlist_id: str):
    """
    Fetches playlist tracks by scraping the public Spotify embed page.
    """
    embed_url = f"https://open.spotify.com/embed/playlist/{playlist_id}"
    req = urllib.request.Request(embed_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"})
    
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            html = response.read().decode("utf-8")
    except Exception as e:
        raise ValueError(f"Failed to fetch Spotify embed page: {str(e)}")
        
    idx = html.find("__NEXT_DATA__")
    if idx == -1:
        raise ValueError("Could not locate playlist data in Spotify HTML embed page.")
        
    start = html.find(">", idx) + 1
    end = html.find("</script>", start)
    content = html[start:end].strip()
    
    try:
        data = json.loads(content)
        entity = data["props"]["pageProps"]["state"]["data"]["entity"]
        playlist_name = entity.get("title", "Spotify Playlist")
        raw_tracks = entity.get("trackList", [])
        
        tracks_list = []
        for t in raw_tracks:
            title = t.get("title", "")
            artists = t.get("subtitle", "")  # subtitle usually contains artist names
            duration_ms = t.get("duration", 0)
            
            tracks_list.append({
                "title": title,
                "artist": artists,
                "duration_ms": duration_ms,
                "normalized_title": normalize_title(title),
                "normalized_artist": normalize_artist(artists)
            })
            
        return {
            "name": playlist_name,
            "tracks": tracks_list
        }
    except Exception as e:
        raise ValueError(f"Failed to parse Spotify embed page data: {str(e)}")

def extract_spotify_playlist(url: str):
    """
    Main extraction function. Decides whether to use Spotify API or Public Embed.
    """
    playlist_id = extract_spotify_playlist_id(url)
    if not playlist_id:
        raise ValueError("Invalid Spotify playlist URL or URI.")
        
    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET")
    
    if client_id and client_secret:
        try:
            return fetch_tracks_via_api(playlist_id, client_id, client_secret)
        except Exception as api_err:
            # Fallback to embed page scraping if API authentication fails
            print(f"Spotify API error, falling back to embed: {str(api_err)}")
            return fetch_tracks_via_embed(playlist_id)
    else:
        return fetch_tracks_via_embed(playlist_id)
