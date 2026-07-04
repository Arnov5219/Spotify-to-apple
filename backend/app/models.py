from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Table, Index
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

# Association table for playlist -> song relationship (Inverted Index)
playlist_song_association = Table(
    "playlist_songs",
    Base.metadata,
    Column("playlist_id", String, ForeignKey("playlists.id", ondelete="CASCADE"), primary_key=True),
    Column("song_id", Integer, ForeignKey("songs.id", ondelete="CASCADE"), primary_key=True),
    # Index on song_id for fast inverted index query (Song -> Playlists)
    Index("idx_playlist_songs_song_id", "song_id"),
    Index("idx_playlist_songs_playlist_id", "playlist_id"),
)

class Playlist(Base):
    __tablename__ = "playlists"

    id = Column(String, primary_key=True, index=True)  # Apple Music playlist ID (e.g. pl.xxxx)
    name = Column(String, nullable=False)
    url = Column(String, nullable=False)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    songs = relationship("Song", secondary=playlist_song_association, back_populates="playlists")

class Song(Base):
    __tablename__ = "songs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    title = Column(String, nullable=False)
    artist = Column(String, nullable=False)
    normalized_title = Column(String, nullable=False, index=True)
    normalized_artist = Column(String, nullable=False, index=True)
    duration_ms = Column(Integer, nullable=True)

    # Relationships
    playlists = relationship("Playlist", secondary=playlist_song_association, back_populates="songs")
