from sqlalchemy.orm import Session
from sqlalchemy import func
from .models import Playlist, Song, playlist_song_association
from .normalizer import check_artist_match

def match_spotify_playlist(db: Session, spotify_tracks: list) -> list:
    """
    Compares input Spotify tracks with Apple Music playlists in database.
    Ranks playlists by matched song count.
    
    spotify_tracks: list of dicts with keys:
        'title', 'artist', 'normalized_title', 'normalized_artist', 'duration_ms'
    """
    if not spotify_tracks:
        return []
        
    total_spotify_songs = len(spotify_tracks)
    
    # 1. Map input Spotify tracks by normalized title for quick lookup
    # A single title could map to multiple tracks (e.g. if the playlist has duplicates)
    spotify_by_title = {}
    for track in spotify_tracks:
        title = track["normalized_title"]
        if title not in spotify_by_title:
            spotify_by_title[title] = []
        spotify_by_title[title].append(track)
        
    # 2. Fetch all database songs that share a normalized title with any input track
    db_songs = db.query(Song).filter(Song.normalized_title.in_(list(spotify_by_title.keys()))).all()
    
    # 3. Filter DB songs by artist match to reduce false positives
    # Map matched_song_id -> spotify_track_info
    matched_db_songs = {}  # DB song ID -> matching input Spotify track
    matched_song_ids = set()
    
    for db_song in db_songs:
        candidates = spotify_by_title.get(db_song.normalized_title, [])
        for s_track in candidates:
            if check_artist_match(s_track["normalized_artist"], db_song.normalized_artist):
                matched_db_songs[db_song.id] = s_track
                matched_song_ids.add(db_song.id)
                break  # match found for this DB song
                
    if not matched_song_ids:
        return []
        
    # 4. Inverted index query: count how many matching song IDs belong to each playlist
    playlist_matches = db.query(
        playlist_song_association.c.playlist_id,
        func.count(playlist_song_association.c.song_id).label("match_count")
    ).filter(
        playlist_song_association.c.song_id.in_(list(matched_song_ids))
    ).group_by(
        playlist_song_association.c.playlist_id
    ).order_by(
        func.count(playlist_song_association.c.song_id).desc()
    ).all()
    
    # 5. Build results list and detailed breakdown
    results = []
    
    for pl_match in playlist_matches[:5]:  # Get top 5 matches
        playlist_id = pl_match.playlist_id
        match_count = pl_match.match_count
        
        # Load playlist details
        playlist = db.query(Playlist).filter(Playlist.id == playlist_id).first()
        if not playlist:
            continue
            
        # Get total tracks in this Apple Music playlist
        total_apple_songs = db.query(playlist_song_association).filter(
            playlist_song_association.c.playlist_id == playlist_id
        ).count()
        
        # Get the list of matching song names and artists
        # We can query all song IDs linked to this playlist that are also in matched_song_ids
        matched_songs_in_playlist = db.query(Song).join(
            playlist_song_association, Song.id == playlist_song_association.c.song_id
        ).filter(
            playlist_song_association.c.playlist_id == playlist_id,
            Song.id.in_(list(matched_song_ids))
        ).all()
        
        matched_details = []
        matched_spotify_uris = set()
        for song in matched_songs_in_playlist:
            matched_details.append({
                "title": song.title,
                "artist": song.artist
            })
            # Try to track the corresponding Spotify track name to find unmatched
            s_track = matched_db_songs.get(song.id)
            if s_track:
                matched_spotify_uris.add((s_track["title"].lower(), s_track["artist"].lower()))
                
        # Determine unmatched tracks
        unmatched_details = []
        for s_track in spotify_tracks:
            track_key = (s_track["title"].lower(), s_track["artist"].lower())
            if track_key not in matched_spotify_uris:
                unmatched_details.append({
                    "title": s_track["title"],
                    "artist": s_track["artist"]
                })
                
        match_percentage = round((match_count / total_spotify_songs) * 100, 1)
        
        results.append({
            "playlist_id": playlist.id,
            "playlist_name": playlist.name,
            "playlist_url": playlist.url,
            "match_count": match_count,
            "total_apple_songs": total_apple_songs,
            "match_percentage": match_percentage,
            "matched_tracks": matched_details,
            "unmatched_tracks": unmatched_details
        })
        
    return results
