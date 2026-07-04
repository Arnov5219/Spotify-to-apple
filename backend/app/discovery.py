import os
import json
import time
import threading
from sqlalchemy.orm import Session
from duckduckgo_search import DDGS
from .database import SessionLocal
from .scraper import scrape_apple_playlist_details, save_apple_playlist_to_db, extract_apple_playlist_id
from .models import Playlist

# Lock to prevent multiple concurrent crawl operations
crawl_lock = threading.Lock()
is_crawling_running = False
crawler_status_message = "Idle"

def load_seed_playlists():
    """
    Loads seed playlists from seed_playlists.json.
    """
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    seeds_path = os.path.join(backend_dir, "seed_playlists.json")
    if not os.path.exists(seeds_path):
        return []
    try:
        with open(seeds_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading seeds: {e}")
        return []

def crawl_seed_playlists(db: Session):
    """
    Crawls and scrapes all seed playlists to populate the database.
    """
    global crawler_status_message
    seeds = load_seed_playlists()
    total = len(seeds)
    print(f"Starting seed crawl of {total} playlists...")
    
    success_count = 0
    for idx, seed in enumerate(seeds):
        url = seed.get("url")
        name = seed.get("name", "Unknown")
        if not url:
            continue
            
        crawler_status_message = f"Crawling seed {idx + 1}/{total}: {name}"
        print(f"[{idx+1}/{total}] Scraping: {name} ({url})")
        
        try:
            details = scrape_apple_playlist_details(url)
            save_apple_playlist_to_db(db, details)
            success_count += 1
            print(f"Successfully saved seed: {details['name']} with {len(details['tracks'])} songs")
            # Rate limiting delay
            time.sleep(1.5)
        except Exception as e:
            print(f"Failed to scrape seed playlist {name}: {str(e)}")
            
    print(f"Seed crawl complete! Successfully indexed {success_count}/{total} playlists.")
    crawler_status_message = f"Seed crawl complete! Indexed {success_count}/{total} playlists."

def discover_playlists_from_search(db: Session, keywords=None):
    """
    Discovers new Apple Music playlists by searching DuckDuckGo.
    """
    global crawler_status_message
    if not keywords:
        keywords = ["essentials", "hits", "top 100", "party", "chill", "workout", "romance", "hip hop", "pop", "bollywood"]
        
    print("Starting search discovery...")
    discovered_urls = []
    
    with DDGS() as ddgs:
        for kw in keywords:
            crawler_status_message = f"Searching DuckDuckGo for: '{kw}' playlists"
            query = f"site:music.apple.com/in/playlist/ {kw}"
            print(f"Searching: {query}")
            try:
                # Retrieve up to 20 search results for the keyword
                results = ddgs.text(query, max_results=20)
                for r in results:
                    href = r.get("href", "")
                    if "/playlist/" in href:
                        discovered_urls.append(href)
                # Rate limit safety
                time.sleep(2)
            except Exception as e:
                print(f"DuckDuckGo search failed for '{kw}': {str(e)}")
                time.sleep(5)
                
    # Filter unique URLs and ignore those already in DB
    discovered_urls = list(set(discovered_urls))
    new_urls = []
    for url in discovered_urls:
        pl_id = extract_apple_playlist_id(url)
        if pl_id:
            exists = db.query(Playlist).filter(Playlist.id == pl_id).first()
            if not exists:
                new_urls.append(url)
                
    total_new = len(new_urls)
    print(f"Discovered {total_new} new playlist URLs to index.")
    
    indexed_count = 0
    for idx, url in enumerate(new_urls):
        crawler_status_message = f"Scraping discovered playlist {idx + 1}/{total_new}"
        print(f"[{idx+1}/{total_new}] Scraping discovered: {url}")
        try:
            details = scrape_apple_playlist_details(url)
            save_apple_playlist_to_db(db, details)
            indexed_count += 1
            print(f"Successfully indexed: {details['name']} ({len(details['tracks'])} songs)")
            time.sleep(2.0)
        except Exception as e:
            print(f"Failed to scrape discovered playlist {url}: {str(e)}")
            
    print(f"Search discovery complete! Indexed {indexed_count} new playlists.")
    crawler_status_message = f"Search discovery complete! Indexed {indexed_count} new playlists."

def run_crawler_pipeline():
    """
    Crawls seeds if DB is empty, then optionally runs search-based discovery.
    Runs inside a background thread.
    """
    global is_crawling_running, crawler_status_message
    
    # Acquire lock
    if not crawl_lock.acquire(blocking=False):
        print("Crawler is already running.")
        return
        
    is_crawling_running = True
    db = SessionLocal()
    try:
        # Check if database has playlists
        existing_count = db.query(Playlist).count()
        if existing_count == 0:
            crawl_seed_playlists(db)
        else:
            crawler_status_message = "Database has existing data. Starting discovery update..."
            print("Database has existing data, skipping seeds and proceeding to discovery...")
            
        # Run search discovery to gather more playlists
        discover_playlists_from_search(db)
        
    except Exception as e:
        print(f"Error in crawler background process: {str(e)}")
        crawler_status_message = f"Crawler stopped due to error: {str(e)}"
    finally:
        db.close()
        is_crawling_running = False
        crawl_lock.release()
        if "complete" not in crawler_status_message:
            crawler_status_message = "Idle"

def start_background_crawler():
    """
    Spawns the background crawler thread.
    """
    if is_crawling_running:
        return False
    thread = threading.Thread(target=run_crawler_pipeline)
    thread.daemon = True
    thread.start()
    return True

def get_crawler_status():
    """
    Returns the current running status of the crawler.
    """
    return {
        "is_running": is_crawling_running,
        "message": crawler_status_message
    }
