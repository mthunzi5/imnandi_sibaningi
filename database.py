import sqlite3
from datetime import datetime

DATABASE = 'sports_app.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    
    # Users table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin', 'team_admin', 'match_admin')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1
        )
    ''')
    
    # Teams table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            sport TEXT NOT NULL CHECK (sport IN ('soccer', 'netball')),
            team_admin_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            FOREIGN KEY (team_admin_id) REFERENCES users (id)
        )
    ''')
    
    # Players table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS players (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            position TEXT NOT NULL,
            number INTEGER NOT NULL,
            image_filename TEXT,
            team_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            FOREIGN KEY (team_id) REFERENCES teams (id),
            UNIQUE(team_id, number)
        )
    ''')
    
    # Add image_filename column if it doesn't exist (for migration)
    try:
        conn.execute('ALTER TABLE players ADD COLUMN image_filename TEXT;')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # Fixtures table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS fixtures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team1_id INTEGER NOT NULL,
            team2_id INTEGER NOT NULL,
            match_date TIMESTAMP NOT NULL,
            venue TEXT NOT NULL,
            sport TEXT NOT NULL,
            status TEXT DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'live', 'completed', 'cancelled')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (team1_id) REFERENCES teams (id),
            FOREIGN KEY (team2_id) REFERENCES teams (id)
        )
    ''')
    
    # Matches table (for live match management)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fixture_id INTEGER NOT NULL,
            match_admin_id INTEGER,
            team1_score INTEGER DEFAULT 0,
            team2_score INTEGER DEFAULT 0,
            match_status TEXT DEFAULT 'not_started' CHECK (match_status IN ('not_started', 'first_half', 'halftime', 'second_half', 'full_time')),
            started_at TIMESTAMP,
            ended_at TIMESTAMP,
            actual_start_time TIMESTAMP,
            halftime_start TIMESTAMP,
            halftime_end TIMESTAMP,
            total_pause_time INTEGER DEFAULT 0,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (fixture_id) REFERENCES fixtures (id),
            FOREIGN KEY (match_admin_id) REFERENCES users (id)
        )
    ''')
    
    # Match events table (for score updates, cards, etc.)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS match_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id INTEGER NOT NULL,
            event_type TEXT NOT NULL CHECK (event_type IN ('goal', 'card', 'substitution', 'status_change')),
            team_id INTEGER,
            player_id INTEGER,
            minute INTEGER,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (match_id) REFERENCES matches (id),
            FOREIGN KEY (team_id) REFERENCES teams (id),
            FOREIGN KEY (player_id) REFERENCES players (id)
        )
    ''')
    
    # Starting lineup table (for team lineups)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS starting_lineup (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fixture_id INTEGER NOT NULL,
            team_id INTEGER NOT NULL,
            player_id INTEGER NOT NULL,
            position_type TEXT DEFAULT 'FWD',
            status TEXT DEFAULT 'starting' CHECK (status IN ('starting', 'bench', 'substituted', 'substitute')),
            is_captain BOOLEAN DEFAULT 0,
            substitution_minute INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (fixture_id) REFERENCES fixtures (id),
            FOREIGN KEY (team_id) REFERENCES teams (id),
            FOREIGN KEY (player_id) REFERENCES players (id),
            UNIQUE(fixture_id, team_id, player_id)
        )
    ''')
    
    # Create default admin user
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM users WHERE role = "admin"')
    admin_count = cursor.fetchone()[0]
    
    if admin_count == 0:
        from werkzeug.security import generate_password_hash
        password_hash = generate_password_hash('admin123')
        cursor.execute('''
            INSERT INTO users (username, email, password_hash, role)
            VALUES (?, ?, ?, ?)
        ''', ('admin', 'admin@school.com', password_hash, 'admin'))
    
    conn.commit()
    conn.close()
    print("Database initialized successfully!")

if __name__ == '__main__':
    init_db()