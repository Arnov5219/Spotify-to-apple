import React, { useState, useEffect } from 'react';
import './App.css';

const API_BASE = import.meta.env.DEV ? 'http://localhost:8000' : '';

function App() {
  const [spotifyUrl, setSpotifyUrl] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [results, setResults] = useState(null);
  const [selectedMatch, setSelectedMatch] = useState(null);
  const [activeTab, setActiveTab] = useState('matched'); // 'matched' or 'unmatched'
  
  // Database stats state
  const [stats, setStats] = useState({
    playlists_count: 0,
    songs_count: 0,
    crawler: { is_running: false, message: 'Idle' }
  });

  // Fetch DB and crawler stats
  const fetchStats = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/status`);
      if (response.ok) {
        const data = await response.json();
        setStats(data);
      }
    } catch (err) {
      console.error('Error fetching stats:', err);
    }
  };

  // Poll database stats on mount and while crawler is running
  useEffect(() => {
    fetchStats();
    
    // Poll every 4 seconds
    const interval = setInterval(() => {
      fetchStats();
    }, 4000);
    
    return () => clearInterval(interval);
  }, []);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!spotifyUrl.trim()) return;

    setIsLoading(true);
    setError(null);
    setResults(null);

    try {
      const response = await fetch(`${API_BASE}/api/find-playlist`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ spotify_url: spotifyUrl }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || 'Failed to match playlist. Please try again.');
      }

      setResults(data);
      // Trigger stats refresh in case a crawl was happening
      fetchStats();
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  const triggerSeedCrawl = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/crawl-seed`, { method: 'POST' });
      if (response.ok) {
        fetchStats();
      }
    } catch (err) {
      console.error('Failed to trigger crawler:', err);
    }
  };

  const handleOpenModal = (match) => {
    setSelectedMatch(match);
    setActiveTab('matched');
  };

  const handleCloseModal = () => {
    setSelectedMatch(null);
  };

  // Circular progress calculations
  const radius = 28;
  const circumference = 2 * Math.PI * radius;

  return (
    <div className="container app-wrapper">
      {/* App Header */}
      <header className="app-header">
        <h1 className="app-logo">
          <span className="logo-icon">➔</span>
          <span className="text-gradient">Spotify to Apple</span>
        </h1>
        <p className="app-subtitle">
          Find public Apple Music playlists with the highest song overlap to your Spotify playlist, without using the Apple Music API or requiring any logins.
        </p>

        {/* Database Status Widget */}
        <div className="stats-badge">
          <span className={`stats-dot ${stats.crawler.is_running ? 'crawling' : ''}`}></span>
          <span>
            {stats.crawler.is_running ? (
              <span style={{ color: '#ff8589' }}>
                Crawler Active: {stats.crawler.message} ({stats.playlists_count} playlists, {stats.songs_count} songs)
              </span>
            ) : (
              <span>
                Index: <strong>{stats.playlists_count}</strong> playlists &middot; <strong>{stats.songs_count}</strong> songs
              </span>
            )}
          </span>
          {!stats.crawler.is_running && stats.playlists_count === 0 && (
            <button 
              className="action-btn" 
              style={{ padding: '2px 8px', fontSize: '0.75rem', marginLeft: '10px' }} 
              onClick={triggerSeedCrawl}
            >
              Seed DB
            </button>
          )}
        </div>
      </header>

      {/* Database Empty Banner Warning */}
      {!isLoading && stats.playlists_count === 0 && (
        <div className="alert-banner info animate-float">
          <strong>Database is currently empty!</strong> The background task is seeding {stats.crawler.is_running ? "popular Apple Music playlists" : "the database"}. Searches will return matches as soon as the index compiles. Please wait a minute and refresh.
        </div>
      )}

      {/* Input Form Section */}
      <div className="glass-panel search-card animate-float">
        <form onSubmit={handleSearch}>
          <div className="input-group">
            <span className="input-icon">♫</span>
            <input
              type="text"
              className="search-input"
              placeholder="Paste a public Spotify playlist URL..."
              value={spotifyUrl}
              onChange={(e) => setSpotifyUrl(e.target.value)}
              disabled={isLoading}
            />
            <button type="submit" className="search-button" disabled={isLoading || !spotifyUrl.trim()}>
              {isLoading ? 'Searching...' : 'Find Playlist'}
            </button>
          </div>
        </form>
      </div>

      {/* Loading animation indicator */}
      {isLoading && (
        <div className="loading-container animate-float">
          <div className="spinner"></div>
          <div className="loading-text">Extracting Spotify playlist & matching songs...</div>
        </div>
      )}

      {/* Error alert banner */}
      {error && (
        <div className="alert-banner animate-float" style={{ animationDelay: '0.1s' }}>
          <strong>Error:</strong> {error}
        </div>
      )}

      {/* Results Section */}
      {!isLoading && results && (
        <div className="results-section animate-float">
          <div className="results-header">
            <h2 className="spotify-playlist-title">{results.spotify_playlist_name}</h2>
            <div className="spotify-playlist-subtitle">
              Spotify Source &middot; {results.total_tracks} tracks found
            </div>
          </div>

          {results.matches.length === 0 ? (
            <div className="glass-panel" style={{ padding: '40px', color: 'var(--text-muted)' }}>
              No matching Apple Music playlists found in our index. 
              {stats.playlists_count < 10 && " The database is still seeding. Please try again in a few moments."}
            </div>
          ) : (
            <div className="match-list">
              {results.matches.map((match, index) => {
                const percentage = match.match_percentage;
                const strokeDashoffset = circumference - (percentage / 100) * circumference;
                
                return (
                  <div key={match.playlist_id} className={`glass-panel match-card rank-${index + 1}`}>
                    <div className="match-rank-badge">MATCH #{index + 1}</div>
                    
                    {/* Match Text Details */}
                    <div className="match-info">
                      <h3 className="match-name">{match.playlist_name}</h3>
                      <div className="match-stats">
                        <span>Score: <strong>{match.match_count}</strong> / {results.total_tracks} songs matched</span>
                        <span>&bull;</span>
                        <span>Playlist size: {match.total_apple_songs} songs</span>
                      </div>
                    </div>

                    {/* Action buttons & Circular matching circle */}
                    <div className="match-actions">
                      <button className="action-btn" onClick={() => handleOpenModal(match)}>
                        Compare Tracks
                      </button>
                      <a 
                        href={match.playlist_url} 
                        target="_blank" 
                        rel="noopener noreferrer" 
                        className="action-btn primary"
                      >
                        Open Apple Music
                      </a>
                      
                      {/* Circular Match Percentage Progress indicator */}
                      <div className="circle-score-wrapper">
                        <svg className="circle-svg">
                          <circle className="circle-bg" cx="35" cy="35" r={radius} />
                          <circle 
                            className="circle-progress" 
                            cx="35" 
                            cy="35" 
                            r={radius} 
                            strokeDasharray={circumference}
                            strokeDashoffset={strokeDashoffset}
                          />
                        </svg>
                        <span className="circle-text">{Math.round(percentage)}%</span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Comparison Modal Dialog */}
      {selectedMatch && (
        <div className="modal-overlay" onClick={handleCloseModal}>
          <div className="glass-panel modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <h3 className="modal-title">Track Comparison</h3>
                <p className="modal-subtitle">
                  {selectedMatch.playlist_name} &bull; {selectedMatch.match_count} of {results.total_tracks} songs match
                </p>
              </div>
              <button className="close-btn" onClick={handleCloseModal}>&times;</button>
            </div>

            {/* Comparison Modal Tabs */}
            <div className="modal-tabs">
              <button 
                className={`tab-btn ${activeTab === 'matched' ? 'active' : ''}`}
                onClick={() => setActiveTab('matched')}
              >
                Matched Songs ({selectedMatch.matched_tracks.length})
              </button>
              <button 
                className={`tab-btn unmatched ${activeTab === 'unmatched' ? 'active' : ''}`}
                onClick={() => setActiveTab('unmatched')}
              >
                Unmatched Spotify Songs ({selectedMatch.unmatched_tracks.length})
              </button>
            </div>

            {/* Scrollable list of tracks */}
            <div className="track-list-scroll">
              {activeTab === 'matched' ? (
                selectedMatch.matched_tracks.length === 0 ? (
                  <div className="empty-state">No matching songs.</div>
                ) : (
                  selectedMatch.matched_tracks.map((track, i) => (
                    <div key={i} className="track-item-row">
                      <span className="track-icon match">✔</span>
                      <div className="track-meta">
                        <span className="track-title">{track.title}</span>
                        <span className="track-artist">{track.artist}</span>
                      </div>
                    </div>
                  ))
                )
              ) : (
                selectedMatch.unmatched_tracks.length === 0 ? (
                  <div className="empty-state">All tracks are matched!</div>
                ) : (
                  selectedMatch.unmatched_tracks.map((track, i) => (
                    <div key={i} className="track-item-row">
                      <span className="track-icon unmatch">✗</span>
                      <div className="track-meta">
                        <span className="track-title">{track.title}</span>
                        <span className="track-artist">{track.artist}</span>
                      </div>
                    </div>
                  ))
                )
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
