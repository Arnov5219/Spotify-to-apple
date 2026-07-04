import os
import sys
import pytest

# Add backend directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.normalizer import normalize_title, normalize_artist, check_artist_match
from app.extractor import extract_spotify_playlist_id

def test_normalize_title():
    assert normalize_title("Believer (Remastered 2020)") == "believer"
    assert normalize_title("Starboy - Radio Edit") == "starboy"
    assert normalize_title("Enemy (with JID) - from the series Arcane") == "enemy"
    assert normalize_title("Tauba Tauba (From \"Bad Newz\")") == "tauba tauba"
    assert normalize_title("Haan Main Galat (From \"Love Aaj Kal\")") == "haan main galat"
    assert normalize_title("Something Special!") == "something special"

def test_normalize_artist():
    assert normalize_artist("Karan Aujla") == "karan aujla"
    assert normalize_artist("Vishal Mishra & Raj Shekhar") == "raj shekhar, vishal mishra"
    assert normalize_artist("Pritam, Arijit Singh & Shashwat Singh") == "arijit singh, pritam, shashwat singh"
    assert normalize_artist("Vishal Dadlani & Sachin-Jigar") == "sachin-jigar, vishal dadlani"

def test_check_artist_match():
    # Direct match
    assert check_artist_match("arijit singh", "arijit singh") is True
    # Substring match
    assert check_artist_match("arijit singh, pritam", "arijit singh") is True
    # Reverse order/overlap match
    assert check_artist_match("arijit singh, pritam", "pritam, vishal") is True
    # No match
    assert check_artist_match("coldplay", "taylor swift") is False

def test_extract_spotify_playlist_id():
    assert extract_spotify_playlist_id("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGo7h3r1?si=abc") == "37i9dQZF1DXcBWIGo7h3r1"
    assert extract_spotify_playlist_id("https://open.spotify.com/embed/playlist/37i9dQZF1DX10zKzsJ2jva") == "37i9dQZF1DX10zKzsJ2jva"
    assert extract_spotify_playlist_id("spotify:playlist:37i9dQZF1DXcBWIGo7h3r1") == "37i9dQZF1DXcBWIGo7h3r1"
