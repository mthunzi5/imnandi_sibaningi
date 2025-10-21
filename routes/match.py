from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from database import get_db
from datetime import datetime
from functools import wraps
import time
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import get_sast_now

match_bp = Blueprint('match', __name__)

def match_admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') not in ['admin', 'match_admin']:
            flash('Match admin access required.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def calculate_match_time(start_time, match_status=None, halftime_start=None, halftime_end=None, total_pause_time=0):
    """Calculate elapsed time in minutes since match start, accounting for halftime pauses"""
    if not start_time:
        return 0
    
    try:
        if isinstance(start_time, str):
            start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
        else:
            start_dt = start_time
        
        now = datetime.now()
        elapsed_seconds = (now - start_dt).total_seconds()
        
        # Handle halftime pause
        if match_status == 'halftime' and halftime_start:
            # During halftime - subtract time since halftime started
            if isinstance(halftime_start, str):
                halftime_start_dt = datetime.fromisoformat(halftime_start.replace('Z', '+00:00'))
            else:
                halftime_start_dt = halftime_start
            
            # Time played = time until halftime started
            elapsed_seconds = (halftime_start_dt - start_dt).total_seconds()
        
        elif halftime_start and halftime_end:
            # After halftime - subtract the halftime duration
            if isinstance(halftime_start, str):
                halftime_start_dt = datetime.fromisoformat(halftime_start.replace('Z', '+00:00'))
            else:
                halftime_start_dt = halftime_start
                
            if isinstance(halftime_end, str):
                halftime_end_dt = datetime.fromisoformat(halftime_end.replace('Z', '+00:00'))
            else:
                halftime_end_dt = halftime_end
            
            # Subtract halftime duration
            halftime_duration = (halftime_end_dt - halftime_start_dt).total_seconds()
            elapsed_seconds -= halftime_duration
        
        # Subtract any additional pause time
        elapsed_seconds -= total_pause_time
        
        return max(0, int(elapsed_seconds / 60))
    except:
        return 0

def match_admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') not in ['admin', 'match_admin']:
            flash('Match admin access required.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@match_bp.route('/dashboard')
@match_admin_required
def dashboard():
    conn = get_db()
    
    # Get fixtures available for match management
    fixtures = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name,
               m.id as match_id, m.match_status, m.team1_score, m.team2_score,
               m.match_admin_id
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        LEFT JOIN matches m ON f.id = m.fixture_id
        WHERE f.status IN ('scheduled', 'live')
        ORDER BY f.match_date ASC
    ''').fetchall()
    
    conn.close()
    return render_template('match/dashboard.html', fixtures=fixtures)

@match_bp.route('/start/<int:fixture_id>')
@match_admin_required
def start_match(fixture_id):
    user_id = session.get('user_id')
    
    conn = get_db()
    
    # Check if fixture exists and is not already started
    fixture = conn.execute('''
        SELECT f.*, m.id as match_id 
        FROM fixtures f
        LEFT JOIN matches m ON f.id = m.fixture_id
        WHERE f.id = ? AND f.status = 'scheduled'
    ''', (fixture_id,)).fetchone()
    
    if not fixture:
        flash('Fixture not found or already started.', 'error')
        return redirect(url_for('match.dashboard'))
    
    if fixture['match_id']:
        flash('Match already exists for this fixture.', 'error')
        return redirect(url_for('match.dashboard'))
    
    try:
        # Create match record with actual start time
        cursor = conn.cursor()
        current_time = datetime.now()
        cursor.execute('''
            INSERT INTO matches (fixture_id, match_admin_id, started_at, actual_start_time, match_status)
            VALUES (?, ?, ?, ?, ?)
        ''', (fixture_id, user_id, current_time, current_time, 'first_half'))
        
        match_id = cursor.lastrowid
        
        # Update fixture status to live
        conn.execute('''
            UPDATE fixtures SET status = 'live' WHERE id = ?
        ''', (fixture_id,))
        
        # Log match start event
        conn.execute('''
            INSERT INTO match_events (match_id, event_type, description)
            VALUES (?, ?, ?)
        ''', (match_id, 'status_change', 'Match started'))
        
        conn.commit()
        flash('Match started successfully!', 'success')
        return redirect(url_for('match.manage', match_id=match_id))
        
    except Exception as e:
        flash(f'Error starting match: {str(e)}', 'error')
        return redirect(url_for('match.dashboard'))
    finally:
        conn.close()

@match_bp.route('/manage/<int:match_id>')
@match_admin_required
def manage(match_id):
    user_id = session.get('user_id')
    
    conn = get_db()
    
    # Get match details with halftime tracking
    match = conn.execute('''
        SELECT m.*, f.*, t1.name as team1_name, t2.name as team2_name,
               u.username as admin_name
        FROM matches m
        JOIN fixtures f ON m.fixture_id = f.id
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        JOIN users u ON m.match_admin_id = u.id
        WHERE m.id = ?
    ''', (match_id,)).fetchone()
    
    if not match:
        flash('Match not found.', 'error')
        return redirect(url_for('match.dashboard'))
    
    # Check if user has permission to manage this match
    if session.get('role') != 'admin' and match['match_admin_id'] != user_id:
        flash('You can only manage matches you started.', 'error')
        return redirect(url_for('match.dashboard'))
    
    # Get match events
    events = conn.execute('''
        SELECT me.*, t.name as team_name, p.name as player_name
        FROM match_events me
        LEFT JOIN teams t ON me.team_id = t.id
        LEFT JOIN players p ON me.player_id = p.id
        WHERE me.match_id = ?
        ORDER BY me.created_at DESC
    ''', (match_id,)).fetchall()
    
    # Get players for both teams - separated by starting XI and bench
    team1_starting = conn.execute('''
        SELECT p.*, sl.is_captain, sl.status
        FROM players p
        JOIN starting_lineup sl ON p.id = sl.player_id
        WHERE sl.fixture_id = ? AND sl.team_id = ? AND p.is_active = 1 
        AND sl.status IN ('starting', 'substitute')
        ORDER BY sl.position_type
    ''', (match['fixture_id'], match['team1_id'])).fetchall()
    
    team1_bench = conn.execute('''
        SELECT p.*, sl.is_captain, sl.status
        FROM players p
        JOIN starting_lineup sl ON p.id = sl.player_id
        WHERE sl.fixture_id = ? AND sl.team_id = ? AND p.is_active = 1 
        AND sl.status = 'bench'
        ORDER BY sl.position_type
    ''', (match['fixture_id'], match['team1_id'])).fetchall()

    team2_starting = conn.execute('''
        SELECT p.*, sl.is_captain, sl.status
        FROM players p
        JOIN starting_lineup sl ON p.id = sl.player_id
        WHERE sl.fixture_id = ? AND sl.team_id = ? AND p.is_active = 1 
        AND sl.status IN ('starting', 'substitute')
        ORDER BY sl.position_type
    ''', (match['fixture_id'], match['team2_id'])).fetchall()
    
    team2_bench = conn.execute('''
        SELECT p.*, sl.is_captain, sl.status
        FROM players p
        JOIN starting_lineup sl ON p.id = sl.player_id
        WHERE sl.fixture_id = ? AND sl.team_id = ? AND p.is_active = 1 
        AND sl.status = 'bench'
        ORDER BY sl.position_type
    ''', (match['fixture_id'], match['team2_id'])).fetchall()

    # Combine for backward compatibility (all players for events)
    team1_players = list(team1_starting) + list(team1_bench)
    team2_players = list(team2_starting) + list(team2_bench)

    # If no starting lineup, fall back to all active players
    if not team1_players:
        team1_players = conn.execute('''
            SELECT *, 0 as is_captain, 'starting' as status FROM players WHERE team_id = ? AND is_active = 1
            ORDER BY number
        ''', (match['team1_id'],)).fetchall()
        team1_starting = team1_players[:11] if len(team1_players) >= 11 else team1_players
        team1_bench = team1_players[11:] if len(team1_players) > 11 else []
    
    if not team2_players:
        team2_players = conn.execute('''
            SELECT *, 0 as is_captain, 'starting' as status FROM players WHERE team_id = ? AND is_active = 1
            ORDER BY number
        ''', (match['team2_id'],)).fetchall()
        team2_starting = team2_players[:11] if len(team2_players) >= 11 else team2_players
        team2_bench = team2_players[11:] if len(team2_players) > 11 else []

    # Calculate current match time
    current_match_time = calculate_match_time(match['actual_start_time']) if match['actual_start_time'] else 0
    
    conn.close()
    return render_template('match/manage.html', 
                         match=match, events=events,
                         team1_players=team1_players, 
                         team2_players=team2_players,
                         team1_starting=team1_starting,
                         team1_bench=team1_bench,
                         team2_starting=team2_starting,
                         team2_bench=team2_bench,
                         current_match_time=current_match_time)

@match_bp.route('/update_score/<int:match_id>', methods=['POST'])
@match_admin_required
def update_score(match_id):
    user_id = session.get('user_id')
    
    conn = get_db()
    
    # Check match permission
    match = conn.execute('''
        SELECT * FROM matches WHERE id = ? AND match_admin_id = ?
    ''', (match_id, user_id)).fetchone()
    
    if not match and session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Permission denied'})
    
    team1_score = int(request.form.get('team1_score', 0))
    team2_score = int(request.form.get('team2_score', 0))
    
    try:
        conn.execute('''
            UPDATE matches 
            SET team1_score = ?, team2_score = ?, last_updated = ?
            WHERE id = ?
        ''', (team1_score, team2_score, datetime.now(), match_id))
        conn.commit()
        
        flash('Score updated successfully!', 'success')
        return redirect(url_for('match.manage', match_id=match_id))
    except Exception as e:
        flash(f'Error updating score: {str(e)}', 'error')
        return redirect(url_for('match.manage', match_id=match_id))
    finally:
        conn.close()

@match_bp.route('/update_status/<int:match_id>', methods=['POST'])
@match_admin_required
def update_status(match_id):
    user_id = session.get('user_id')
    
    conn = get_db()
    
    # Check match permission
    match = conn.execute('''
        SELECT * FROM matches m 
        JOIN fixtures f ON m.fixture_id = f.id
        WHERE m.id = ? AND m.match_admin_id = ?
    ''', (match_id, user_id)).fetchone()
    
    if not match and session.get('role') != 'admin':
        flash('Permission denied.', 'error')
        return redirect(url_for('match.dashboard'))
    
    new_status = request.form.get('status')
    current_time = datetime.now()
    
    try:
        # Handle halftime tracking
        if new_status == 'halftime':
            # Mark halftime start
            conn.execute('''
                UPDATE matches 
                SET match_status = ?, last_updated = ?, halftime_start = ?
                WHERE id = ?
            ''', (new_status, current_time, current_time, match_id))
        elif new_status == 'second_half' and match['match_status'] == 'halftime':
            # Mark halftime end and resume timer
            conn.execute('''
                UPDATE matches 
                SET match_status = ?, last_updated = ?, halftime_end = ?
                WHERE id = ?
            ''', (new_status, current_time, current_time, match_id))
        else:
            # Regular status update
            conn.execute('''
                UPDATE matches 
                SET match_status = ?, last_updated = ?
                WHERE id = ?
            ''', (new_status, current_time, match_id))
        
        # If match is ended, update fixture status
        if new_status == 'full_time':
            conn.execute('''
                UPDATE fixtures SET status = 'completed' WHERE id = ?
            ''', (match['fixture_id'],))
            
            conn.execute('''
                UPDATE matches SET ended_at = ? WHERE id = ?
            ''', (current_time, match_id))
        
        # Log status change event
        conn.execute('''
            INSERT INTO match_events (match_id, event_type, description)
            VALUES (?, ?, ?)
        ''', (match_id, 'status_change', f'Status changed to {new_status}'))
        
        conn.commit()
        flash('Match status updated successfully!', 'success')
        return redirect(url_for('match.manage', match_id=match_id))
    except Exception as e:
        flash(f'Error updating status: {str(e)}', 'error')
        return redirect(url_for('match.manage', match_id=match_id))
    finally:
        conn.close()

@match_bp.route('/add_event/<int:match_id>', methods=['POST'])
@match_admin_required
def add_event(match_id):
    user_id = session.get('user_id')
    
    conn = get_db()
    
    # Check match permission and get match details with halftime info
    match = conn.execute('''
        SELECT * FROM matches WHERE id = ? AND match_admin_id = ?
    ''', (match_id, user_id)).fetchone()
    
    if not match and session.get('role') != 'admin':
        flash('Permission denied.', 'error')
        return redirect(url_for('match.dashboard'))
    
    # Get match details if admin
    if not match and session.get('role') == 'admin':
        match = conn.execute('''
            SELECT * FROM matches WHERE id = ?
        ''', (match_id,)).fetchone()
    
    event_type = request.form.get('event_type')
    team_id = request.form.get('team_id') or None
    player_id = request.form.get('player_id') or None
    description = request.form.get('description', '')
    
    # Handle substitution data
    player_out_id = request.form.get('player_out') or None
    player_in_id = request.form.get('player_in') or None
    
    # Automatically calculate current match minute with halftime consideration
    current_minute = calculate_match_time(
        match['actual_start_time'],
        match['match_status'],
        match['halftime_start'],
        match['halftime_end'],
        match['total_pause_time'] or 0
    ) if match['actual_start_time'] else 0
    
    try:
        # Handle substitution events differently
        if event_type == 'substitution' and player_out_id and player_in_id:
            # Get player names for description
            player_out = conn.execute('SELECT name FROM players WHERE id = ?', (player_out_id,)).fetchone()
            player_in = conn.execute('SELECT name FROM players WHERE id = ?', (player_in_id,)).fetchone()
            
            sub_description = f"{player_in['name']} in for {player_out['name']}"
            if description:
                sub_description += f" - {description}"
            
            # Insert substitution event with both players referenced
            conn.execute('''
                INSERT INTO match_events (match_id, event_type, team_id, player_id, minute, description, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (match_id, event_type, team_id, player_out_id, current_minute, sub_description, get_sast_now()))
            
            # Update starting lineup status if the data exists
            fixture = conn.execute('''
                SELECT f.id FROM fixtures f
                JOIN matches m ON f.id = m.fixture_id
                WHERE m.id = ?
            ''', (match_id,)).fetchone()
            
            if fixture:
                # Mark player out as substituted
                conn.execute('''
                    UPDATE starting_lineup 
                    SET status = 'substituted', substitution_minute = ?
                    WHERE fixture_id = ? AND team_id = ? AND player_id = ?
                ''', (current_minute, fixture['id'], team_id, player_out_id))
                
                # Mark player in as substituted on
                conn.execute('''
                    UPDATE starting_lineup 
                    SET status = 'substitute', substitution_minute = ?
                    WHERE fixture_id = ? AND team_id = ? AND player_id = ?
                ''', (current_minute, fixture['id'], team_id, player_in_id))
        
        else:
            # Regular event
            conn.execute('''
                INSERT INTO match_events (match_id, event_type, team_id, player_id, minute, description, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (match_id, event_type, team_id, player_id, current_minute, description, get_sast_now()))
        
        # If it's a goal, update the score
        if event_type == 'goal' and team_id:
            fixture = conn.execute('''
                SELECT f.team1_id, f.team2_id FROM fixtures f
                JOIN matches m ON f.id = m.fixture_id
                WHERE m.id = ?
            ''', (match_id,)).fetchone()
            
            if int(team_id) == fixture['team1_id']:
                conn.execute('''
                    UPDATE matches SET team1_score = team1_score + 1, last_updated = ?
                    WHERE id = ?
                ''', (get_sast_now(), match_id))
            elif int(team_id) == fixture['team2_id']:
                conn.execute('''
                    UPDATE matches SET team2_score = team2_score + 1, last_updated = ?
                    WHERE id = ?
                ''', (get_sast_now(), match_id))
        
        conn.commit()
        flash('Event added successfully!', 'success')
        return redirect(url_for('match.manage', match_id=match_id))
    except Exception as e:
        flash(f'Error adding event: {str(e)}', 'error')
        return redirect(url_for('match.manage', match_id=match_id))
    finally:
        conn.close()

@match_bp.route('/end_match/<int:match_id>', methods=['POST'])
@match_admin_required
def end_match(match_id):
    user_id = session.get('user_id')
    
    conn = get_db()
    
    # Check match permission
    match = conn.execute('''
        SELECT m.*, f.id as fixture_id FROM matches m
        JOIN fixtures f ON m.fixture_id = f.id
        WHERE m.id = ? AND m.match_admin_id = ?
    ''', (match_id, user_id)).fetchone()
    
    if not match and session.get('role') != 'admin':
        flash('Permission denied.', 'error')
        return redirect(url_for('match.dashboard'))
    
    try:
        # End the match
        conn.execute('''
            UPDATE matches 
            SET match_status = 'full_time', ended_at = ?, last_updated = ?
            WHERE id = ?
        ''', (datetime.now(), datetime.now(), match_id))
        
        # Update fixture status
        conn.execute('''
            UPDATE fixtures SET status = 'completed' WHERE id = ?
        ''', (match['fixture_id'],))
        
        # Log the end event
        conn.execute('''
            INSERT INTO match_events (match_id, event_type, description)
            VALUES (?, ?, ?)
        ''', (match_id, 'status_change', 'Match ended'))
        
        conn.commit()
        flash('Match ended successfully!', 'success')
        return redirect(url_for('match.dashboard'))
        
    except Exception as e:
        flash(f'Error ending match: {str(e)}', 'error')
        return redirect(url_for('match.manage', match_id=match_id))
    finally:
        conn.close()

@match_bp.route('/current_time/<int:match_id>')
@match_admin_required
def get_current_match_time(match_id):
    """Get current match time for live updates"""
    conn = get_db()
    
    match = conn.execute('''
        SELECT * FROM matches WHERE id = ?
    ''', (match_id,)).fetchone()
    
    conn.close()
    
    if not match:
        return jsonify({'error': 'Match not found'}), 404
    
    current_time = calculate_match_time(
        match['actual_start_time'],
        match['match_status'],
        match['halftime_start'],
        match['halftime_end'],
        match['total_pause_time'] or 0
    ) if match['actual_start_time'] else 0
    
    return jsonify({
        'current_minute': current_time,
        'status': match['match_status'],
        'is_live': match['match_status'] not in ['full_time', 'cancelled'],
        'is_paused': match['match_status'] == 'halftime'
    })

@match_bp.route('/public_time/<int:match_id>')
def get_public_match_time(match_id):
    """Get current match time for public viewing (no auth required)"""
    conn = get_db()
    
    match = conn.execute('''
        SELECT * FROM matches WHERE id = ?
    ''', (match_id,)).fetchone()
    
    conn.close()
    
    if not match:
        return jsonify({'error': 'Match not found'}), 404
    
    current_time = calculate_match_time(
        match['actual_start_time'],
        match['match_status'],
        match['halftime_start'],
        match['halftime_end'],
        match['total_pause_time'] or 0
    ) if match['actual_start_time'] else 0
    
    return jsonify({
        'current_minute': current_time,
        'status': match['match_status'],
        'is_live': match['match_status'] not in ['full_time', 'cancelled'],
        'is_paused': match['match_status'] == 'halftime'
    })