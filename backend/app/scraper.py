import re
import json
import urllib.request
from datetime import datetime
from sqlalchemy.orm import Session
from .database import SessionLocal
from .models import Playlist, Song
from .normalizer import normalize_title, normalize_artist

def extract_apple_playlist_id(url: str) -> str:
    """
    Extracts the playlist ID (pl.xxxx) from an Apple Music URL.
    """
    if not url:
        return ""
    
    url = url.strip()
    match = re.search(r"pl\.[a-zA-Z0-9]+", url)
    if match:
        return match.group(0)
    return ""

def scrape_apple_playlist_details(url: str):
    """
    Scrapes public Apple Music playlist HTML and extracts all tracks.
    """
    playlist_id = extract_apple_playlist_id(url)
    if not playlist_id:
        raise ValueError(f"Could not extract Apple Music playlist ID from URL: {url}")
        
    req = urllib.request.Request(
        url, 
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
    )
    
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            html = response.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        raise ValueError(f"Failed to fetch Apple Music playlist page ({e.code}): {e.reason}")
    except Exception as e:
        raise ValueError(f"Failed to fetch Apple Music playlist page: {str(e)}")
        
    # Search for the script tag containing the page JSON data
    idx = 0
    found_data = None
    playlist_name = "Apple Music Playlist"
    
    while True:
        idx = html.find("<script", idx)
        if idx == -1:
            break
        start = html.find(">", idx) + 1
        end = html.find("</script>", start)
        content = html[start:end].strip()
        
        # Look for the structured schema.org script first to get the official playlist name
        if 'application/ld+json' in html[idx:start] and '"@type":"MusicPlaylist"' in content:
            try:
                schema_data = json.loads(content)
                playlist_name = schema_data.get("name", playlist_name)
            except:
                pass
                
        # Look for the internal data block starting with {"data": and containing sections & playlist ID
        if content.startswith('{"data":') and '"sections"' in content and playlist_id in content:
            try:
                found_data = json.loads(content)
            except Exception as parse_err:
                print(f"Failed to parse JSON content: {str(parse_err)[:200]}")
        idx = end
        
    if not found_data:
        # Fallback: Let's see if we can parse from the schema.org metadata if present
        # This acts as a backup extractor!
        idx = html.find("application/ld+json")
        if idx != -1:
            start = html.find(">", idx) + 1
            end = html.find("</script>", start)
            content = html[start:end].strip()
            try:
                schema_data = json.loads(content)
                if schema_data.get("@type") == "MusicPlaylist" and "track" in schema_data:
                    tracks = []
                    for t in schema_data["track"]:
                        # Schema.org track doesn't list artistName directly at the top level in some formats,
                        # but let's try to extract from description or author or parse if possible
                        # If artist is not there, we fallback
                        title = t.get("name", "")
                        # Try to get artist
                        artist = ""
                        if "byArtist" in t and t["byArtist"]:
                            artist = t["byArtist"].get("name", "")
                        elif "author" in t and t["author"]:
                            artist = t["author"].get("name", "")
                            
                        # Extract duration
                        duration_str = t.get("duration", "PT0S")
                        # Parse ISO 8601 duration e.g. PT3M27S to ms
                        duration_ms = 0
                        dur_match = re.match(r"PT(?:(\d+)M)?(?:(\d+)S)?", duration_str)
                        if dur_match:
                            m = int(dur_match.group(1) or 0)
                            s = int(dur_match.group(2) or 0)
                            duration_ms = (m * 60 + s) * 1000
                            
                        tracks.append({
                            "title": title,
                            "artist": artist or "Unknown Artist",
                            "duration_ms": duration_ms
                        })
                    return {
                        "id": playlist_id,
                        "name": playlist_name,
                        "url": url,
                        "tracks": tracks
                    }
            except Exception as schema_err:
                print(f"Schema backup extraction failed: {str(schema_err)}")
                
        raise ValueError("Could not locate track data in Apple Music playlist page.")
        
    # Recursively extract songs from the JSON object
    extracted_tracks = {}
    
    def walk_json(x):
        if isinstance(x, dict):
            # A song item typically has 'title', 'artistName', and 'duration'
            if "title" in x and "artistName" in x and "duration" in x:
                title = x["title"]
                artist = x["artistName"]
                duration = x["duration"]  # integer ms
                
                track_key = (title.lower(), artist.lower(), duration)
                if track_key not in extracted_tracks:
                    extracted_tracks[track_key] = {
                        "title": title,
                        "artist": artist,
                        "duration_ms": duration
                    }
            for v in x.values():
                walk_json(v)
        elif isinstance(x, list):
            for v in x:
                walk_json(v)
                
    walk_json(found_data)
    
    # If recursive walk yielded 0, fall back to schema.org metadata if available
    if not extracted_tracks:
        raise ValueError("No tracks could be parsed from Apple Music JSON script tag.")
        
    return {
        "id": playlist_id,
        "name": playlist_name,
        "url": url,
        "tracks": list(extracted_tracks.values())
    }

def save_apple_playlist_to_db(db: Session, details: dict) -> Playlist:
    """
    Saves or updates Apple Music playlist details and its songs in the database.
    """
    playlist_id = details["id"]
    playlist = db.query(Playlist).filter(Playlist.id == playlist_id).first()
    
    if not playlist:
        playlist = Playlist(id=playlist_id, name=details["name"], url=details["url"])
        db.add(playlist)
    else:
        playlist.name = details["name"]
        playlist.url = details["url"]
        playlist.last_updated = datetime.utcnow()
        
    # Clear existing song associations for this playlist (to refresh)
    playlist.songs.clear()
    
    # Add songs
    for t in details["tracks"]:
        title = t["title"]
        artist = t["artist"]
        norm_title = normalize_title(title)
        norm_artist = normalize_artist(artist)
        duration_ms = t["duration_ms"]
        
        # Check if song already exists in global songs table to avoid duplicates
        song = db.query(Song).filter(
            Song.normalized_title == norm_title,
            Song.normalized_artist == norm_artist
        ).first()
        
        if not song:
            song = Song(
                title=title,
                artist=artist,
                normalized_title=norm_title,
                normalized_artist=norm_artist,
                duration_ms=duration_ms
            )
            db.add(song)
            db.flush()  # get autoincremented id
            
        playlist.songs.append(song)
        
    db.commit()
    db.refresh(playlist)
    return playlist
