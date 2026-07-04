import re

def normalize_title(title: str) -> str:
    if not title:
        return ""
    
    # Lowercase
    title = title.lower()
    
    # 1. Remove parenthetical/bracketed content containing common metadata keywords
    # e.g., (feat. JID), (remastered 2020), [live at Wembley], (From "Movie")
    metadata_keywords = [
        "remaster", "deluxe", "edit", "live", "explicit", "version", 
        "feat", "with", "from", "soundtrack", "theme", "bonus", "original",
        "anniversary", "re-recorded", "mono", "stereo", "mix", "acoust"
    ]
    
    # Find all matches of (...) or [...]
    # We will remove them if they contain any metadata keyword
    def clean_brackets(match):
        content = match.group(0)
        if any(kw in content for kw in metadata_keywords):
            return ""
        return content

    title = re.sub(r"\([^)]*\)", clean_brackets, title)
    title = re.sub(r"\[[^\]]*\]", clean_brackets, title)
    
    # 2. Remove trailing metadata after '-'
    # e.g., "Starboy - Radio Edit" or "Enemy - From Arcane"
    if "-" in title or "–" in title:
        parts = re.split(r"[-–]", title, maxsplit=1)
        main_part = parts[0].strip()
        trail_part = parts[1].strip()
        if any(kw in trail_part for kw in metadata_keywords):
            title = main_part
            
    # 3. Clean up punctuation & special characters
    title = re.sub(r"[^\w\s]", "", title)
    
    # 4. Remove extra whitespaces
    title = " ".join(title.split())
    
    return title

def normalize_artist(artist: str) -> str:
    if not artist:
        return ""
    
    # Lowercase
    artist = artist.lower()
    
    # Replace separators like " & ", " and ", " featuring ", " feat. " with commas first
    artist = re.sub(r"\s+(and|&|featuring|feat\.?)\s+", ", ", artist)
    
    # Remove punctuation except commas and hyphens (since commas separate and hyphens are part of names)
    artist = re.sub(r"[^\w\s,-]", "", artist)
    
    # Split by comma to get individual artist names
    artists = [a.strip() for a in artist.split(",")]
    
    # Filter out empty strings
    artists = [a for a in artists if a]
    
    # Return normalized comma-separated list of sorted artists for consistency
    # e.g., "Arijit Singh, Pritam" vs "Pritam, Arijit Singh"
    return ", ".join(sorted(artists))

def check_artist_match(spotify_artists: str, apple_artists: str) -> bool:
    """
    Checks if there is a substantial match between the artists of Spotify and Apple Music songs.
    Returns True if at least one primary artist matches.
    """
    if not spotify_artists or not apple_artists:
        return False
        
    s_list = [s.strip() for s in spotify_artists.split(",") if s.strip()]
    a_list = [a.strip() for a in apple_artists.split(",") if a.strip()]
    
    # Check if any artist in Spotify's list matches any artist in Apple's list
    # Or matches as a substring (e.g. "shreya ghoshal" matches "shreya")
    for s in s_list:
        for a in a_list:
            if s == a or (len(s) > 3 and len(a) > 3 and (s in a or a in s)):
                return True
    return False
