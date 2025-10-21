#!/usr/bin/env python3
"""
Script to update the starting_lineup table CHECK constraint
to allow substitution statuses.
"""

import sqlite3

def update_check_constraint():
    conn = sqlite3.connect('sports_app.db')
    conn.row_factory = sqlite3.Row
    
    try:
        print("Updating starting_lineup table CHECK constraint...")
        
        # Step 1: Create new table with updated constraint
        conn.execute('''
            CREATE TABLE starting_lineup_new (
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
        
        # Step 2: Copy data from old table
        conn.execute('''
            INSERT INTO starting_lineup_new 
            SELECT * FROM starting_lineup
        ''')
        
        # Step 3: Drop old table
        conn.execute('DROP TABLE starting_lineup')
        
        # Step 4: Rename new table
        conn.execute('ALTER TABLE starting_lineup_new RENAME TO starting_lineup')
        
        # Commit changes
        conn.commit()
        print("Successfully updated CHECK constraint!")
        print("The following statuses are now allowed: 'starting', 'bench', 'substituted', 'substitute'")
        
    except Exception as e:
        print(f"Error updating constraint: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == '__main__':
    update_check_constraint()