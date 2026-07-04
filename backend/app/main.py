from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session
import os

from .database import engine, Base, get_db
from .extractor import extract_spotify_playlist
from .engine import match_spotify_playlist
from .discovery import start_background_crawler, get_crawler_status
from .models import Playlist, Song

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Spotify to Apple Music Playlist Finder")

# Configure CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify frontend domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup event to trigger seed crawling if database is empty
@app.on_event("startup")
def startup_event():
    db = next(get_db())
    try:
        playlist_count = db.query(Playlist).count()
        if playlist_count == 0:
            print("Database is empty. Starting background crawler to index seed playlists...")
            start_background_crawler()
    finally:
        db.close()

class PlaylistRequest(BaseModel):
    spotify_url: str

@app.post("/api/find-playlist")
def find_playlist(request: PlaylistRequest, db: Session = Depends(get_db)):
    url = request.spotify_url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="Spotify URL cannot be empty.")
        
    try:
        # 1. Extract Spotify playlist tracks
        print(f"Extracting Spotify playlist tracks for URL: {url}")
        spotify_data = extract_spotify_playlist(url)
        spotify_tracks = spotify_data["tracks"]
        playlist_name = spotify_data["name"]
        
        print(f"Extracted Spotify playlist '{playlist_name}' with {len(spotify_tracks)} tracks.")
        
        # 2. Run matching engine
        matches = match_spotify_playlist(db, spotify_tracks)
        
        # Check if database has zero playlists
        db_playlist_count = db.query(Playlist).count()
        
        return {
            "spotify_playlist_name": playlist_name,
            "total_tracks": len(spotify_tracks),
            "matches": matches,
            "db_playlist_count": db_playlist_count,
            "is_db_empty": db_playlist_count == 0
        }
        
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))
    except Exception as e:
        print(f"Error in find-playlist API: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/api/status")
def get_status(db: Session = Depends(get_db)):
    try:
        playlist_count = db.query(Playlist).count()
        song_count = db.query(Song).count()
        crawler_state = get_crawler_status()
        
        return {
            "playlists_count": playlist_count,
            "songs_count": song_count,
            "crawler": crawler_state
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/crawl-seed")
def trigger_crawl():
    started = start_background_crawler()
    if started:
        return {"status": "started", "message": "Background crawler started successfully."}
    else:
        return {"status": "ignored", "message": "Crawler is already running."}

# Serve static frontend files if built frontend directory exists
frontend_build_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "frontend", "dist")
if os.path.exists(frontend_build_path):
    app.mount("/", StaticFiles(directory=frontend_build_path, html=True), name="static")
else:
    @app.get("/")
    def read_root():
        return {"message": "FastAPI backend running. Build the React frontend to serve it here."}
