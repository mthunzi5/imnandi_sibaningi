from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.utils import secure_filename
from database import get_db
from functools import wraps
import os
import json

team_bp = Blueprint('team', __name__)

def team_admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') not in ['admin', 'team_admin']:
            flash('Team admin access required.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def team_edit_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'team_admin':
            flash('Only assigned team administrators can modify team data.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@team_bp.route('/dashboard')
@team_admin_required
def dashboard():
    user_id = session.get('user_id')
    role = session.get('role')
    
    conn = get_db()
    
    # Get teams based on role
    if role == 'admin':
        # Admins can view all teams (read-only)
        teams = conn.execute('''
            SELECT t.*, u.username as admin_name 
            FROM teams t
            LEFT JOIN users u ON t.team_admin_id = u.id
            WHERE t.is_active = 1
            ORDER BY t.name
        ''').fetchall()
    else:
        # Team admins can only see their assigned teams
        teams = conn.execute('''
            SELECT * FROM teams WHERE team_admin_id = ? AND is_active = 1
            ORDER BY name
        ''', (user_id,)).fetchall()
    
    conn.close()
    return render_template('team/dashboard.html', teams=teams, is_admin_view=(role == 'admin'))

@team_bp.route('/<int:team_id>/players')
@team_admin_required
def players(team_id):
    user_id = session.get('user_id')
    role = session.get('role')
    
    conn = get_db()
    
    # Get team info
    team = conn.execute('SELECT * FROM teams WHERE id = ? AND is_active = 1', (team_id,)).fetchone()
    
    if not team:
        flash('Team not found.', 'error')
        return redirect(url_for('team.dashboard'))
    
    # Check access permissions
    can_edit = False
    if role == 'admin':
        # Admin can view but not edit
        can_edit = False
    elif role == 'team_admin':
        # Team admin can edit only if assigned to this team
        if team['team_admin_id'] == user_id:
            can_edit = True
        else:
            flash('Access denied. You can only manage teams assigned to you.', 'error')
            return redirect(url_for('team.dashboard'))
    
    # Get players
    players = conn.execute('''
        SELECT * FROM players WHERE team_id = ? AND is_active = 1
        ORDER BY number
    ''', (team_id,)).fetchall()
    
    conn.close()
    return render_template('team/players.html', team=team, players=players, can_edit=can_edit, is_admin_view=(role == 'admin'))

@team_bp.route('/player/add', methods=['POST'])
@team_edit_required
def add_player():
    user_id = session.get('user_id')
    team_id = request.form.get('team_id')
    
    if not team_id:
        flash('Team ID is required.', 'error')
        return redirect(url_for('team.dashboard'))
    
    team_id = int(team_id)
    conn = get_db()
    
    # Check if user has access to this team (only assigned team admin)
    team = conn.execute('''
        SELECT * FROM teams WHERE id = ? AND team_admin_id = ? AND is_active = 1
    ''', (team_id, user_id)).fetchone()
    
    if not team:
        flash('Access denied. You can only add players to teams assigned to you.', 'error')
        return redirect(url_for('team.dashboard'))
    
    # Check player count limit
    player_count = conn.execute('''
        SELECT COUNT(*) FROM players WHERE team_id = ? AND is_active = 1
    ''', (team_id,)).fetchone()[0]
    
    if player_count >= 20:
        flash('Cannot add more players. Maximum 20 players per team.', 'error')
        return redirect(url_for('team.players', team_id=team_id))
    
    name = request.form['name']
    position = request.form['position']
    number = int(request.form['number'])
    
    # Check if number is already taken
    existing_player = conn.execute('''
        SELECT id FROM players WHERE team_id = ? AND number = ? AND is_active = 1
    ''', (team_id, number)).fetchone()
    
    if existing_player:
        flash(f'Jersey number {number} is already taken.', 'error')
        return redirect(url_for('team.players', team_id=team_id))
    
    # Handle image upload
    image_filename = None
    if 'image' in request.files and request.files['image'].filename:
        file = request.files['image']
        if file and file.filename:
            filename = secure_filename(f"player_{team_id}_{number}_{file.filename}")
            file_path = os.path.join('static/uploads', filename)
            file.save(file_path)
            image_filename = filename
    
    try:
        conn.execute('''
            INSERT INTO players (name, position, number, image_filename, team_id, created_at)
            VALUES (?, ?, ?, ?, ?, datetime('now'))
        ''', (name, position, number, image_filename, team_id))
        conn.commit()
        flash(f'Player "{name}" added successfully!', 'success')
    except Exception as e:
        flash(f'Error adding player: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('team.players', team_id=team_id))

@team_bp.route('/player/<int:player_id>/edit', methods=['POST'])
@team_edit_required
def edit_player(player_id):
    user_id = session.get('user_id')
    
    conn = get_db()
    
    # Get player and team info
    player = conn.execute('''
        SELECT p.*, t.team_admin_id, t.id as team_id
        FROM players p
        JOIN teams t ON p.team_id = t.id
        WHERE p.id = ? AND p.is_active = 1
    ''', (player_id,)).fetchone()
    
    if not player:
        flash('Player not found.', 'error')
        return redirect(url_for('team.dashboard'))
    
    # Check if user has access to this team (only assigned team admin)
    if player['team_admin_id'] != user_id:
        flash('Access denied. You can only edit players from teams assigned to you.', 'error')
        return redirect(url_for('team.dashboard'))
    
    name = request.form['name']
    position = request.form['position']
    number = int(request.form['number'])
    
    # Check if number is already taken by another player
    existing_player = conn.execute('''
        SELECT id FROM players WHERE team_id = ? AND number = ? AND id != ? AND is_active = 1
    ''', (player['team_id'], number, player_id)).fetchone()
    
    if existing_player:
        flash(f'Jersey number {number} is already taken.', 'error')
        return redirect(url_for('team.players', team_id=player['team_id']))
    
    # Handle image upload
    image_filename = player['image_filename']
    if 'image' in request.files and request.files['image'].filename:
        file = request.files['image']
        if file and file.filename:
            filename = secure_filename(f"player_{player['team_id']}_{number}_{file.filename}")
            file_path = os.path.join('static/uploads', filename)
            file.save(file_path)
            image_filename = filename
    
    try:
        conn.execute('''
            UPDATE players 
            SET name = ?, position = ?, number = ?, image_filename = ?
            WHERE id = ?
        ''', (name, position, number, image_filename, player_id))
        conn.commit()
        flash(f'Player "{name}" updated successfully!', 'success')
    except Exception as e:
        flash(f'Error updating player: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('team.players', team_id=player['team_id']))

@team_bp.route('/player/<int:player_id>/delete', methods=['POST'])
@team_edit_required
def delete_player(player_id):
    user_id = session.get('user_id')
    
    conn = get_db()
    
    # Get player and team info
    player = conn.execute('''
        SELECT p.*, t.team_admin_id, t.id as team_id
        FROM players p
        JOIN teams t ON p.team_id = t.id
        WHERE p.id = ? AND p.is_active = 1
    ''', (player_id,)).fetchone()
    
    if not player:
        flash('Player not found.', 'error')
        return redirect(url_for('team.dashboard'))
    
    # Check if user has access to this team (only assigned team admin)
    if player['team_admin_id'] != user_id:
        flash('Access denied. You can only delete players from teams assigned to you.', 'error')
        return redirect(url_for('team.dashboard'))
    
    try:
        conn.execute('''
            UPDATE players SET is_active = 0 WHERE id = ?
        ''', (player_id,))
        conn.commit()
        flash(f'Player "{player["name"]}" deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting player: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('team.players', team_id=player['team_id']))

@team_bp.route('/fixtures')
@team_admin_required
def fixtures():
    user_id = session.get('user_id')
    role = session.get('role')
    
    conn = get_db()
    
    # Get fixtures for teams assigned to this team admin
    if role == 'admin':
        # Admins can view all fixtures
        fixtures = conn.execute('''
            SELECT f.*, t1.name as team1_name, t2.name as team2_name,
                   m.id as match_id, m.match_status
            FROM fixtures f
            JOIN teams t1 ON f.team1_id = t1.id
            JOIN teams t2 ON f.team2_id = t2.id
            LEFT JOIN matches m ON f.id = m.fixture_id
            WHERE f.status != 'cancelled'
            ORDER BY f.match_date ASC
        ''').fetchall()
    else:
        # Team admins see only their team's fixtures
        fixtures = conn.execute('''
            SELECT f.*, t1.name as team1_name, t2.name as team2_name,
                   m.id as match_id, m.match_status,
                   CASE WHEN f.team1_id IN (SELECT id FROM teams WHERE team_admin_id = ?) 
                        THEN f.team1_id 
                        ELSE f.team2_id END as my_team_id
            FROM fixtures f
            JOIN teams t1 ON f.team1_id = t1.id
            JOIN teams t2 ON f.team2_id = t2.id
            LEFT JOIN matches m ON f.id = m.fixture_id
            WHERE (f.team1_id IN (SELECT id FROM teams WHERE team_admin_id = ?) 
                   OR f.team2_id IN (SELECT id FROM teams WHERE team_admin_id = ?))
                   AND f.status != 'cancelled'
            ORDER BY f.match_date ASC
        ''', (user_id, user_id, user_id)).fetchall()
    
    conn.close()
    return render_template('team/fixtures.html', fixtures=fixtures)

@team_bp.route('/lineup/<int:fixture_id>')
@team_admin_required
def manage_lineup(fixture_id):
    user_id = session.get('user_id')
    role = session.get('role')
    
    conn = get_db()
    
    # Get fixture details
    fixture = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name,
               m.id as match_id, m.match_status
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        LEFT JOIN matches m ON f.id = m.fixture_id
        WHERE f.id = ?
    ''', (fixture_id,)).fetchone()
    
    if not fixture:
        flash('Fixture not found.', 'error')
        return redirect(url_for('team.fixtures'))
    
    # Check if user has permission to manage this fixture
    if role != 'admin':
        user_teams = conn.execute('''
            SELECT id FROM teams WHERE team_admin_id = ?
        ''', (user_id,)).fetchall()
        user_team_ids = [team['id'] for team in user_teams]
        
        if fixture['team1_id'] not in user_team_ids and fixture['team2_id'] not in user_team_ids:
            flash('You can only manage lineups for your assigned teams.', 'error')
            return redirect(url_for('team.fixtures'))
    
    # Determine which team this user manages
    my_team_id = None
    if role == 'admin':
        # For admin, we need to know which team they want to manage
        my_team_id = request.args.get('team_id', type=int)
        if not my_team_id or my_team_id not in [fixture['team1_id'], fixture['team2_id']]:
            my_team_id = fixture['team1_id']  # Default to team1
    else:
        user_teams = conn.execute('''
            SELECT id FROM teams WHERE team_admin_id = ?
        ''', (user_id,)).fetchall()
        user_team_ids = [team['id'] for team in user_teams]
        
        if fixture['team1_id'] in user_team_ids:
            my_team_id = fixture['team1_id']
        elif fixture['team2_id'] in user_team_ids:
            my_team_id = fixture['team2_id']
    
    # Get available players for the team
    players = conn.execute('''
        SELECT * FROM players 
        WHERE team_id = ? AND is_active = 1
        ORDER BY number
    ''', (my_team_id,)).fetchall()
    
    # Get current starting lineup and reserves
    starting_xi = conn.execute('''
        SELECT sl.*, p.name, p.number, p.image_filename
        FROM starting_lineup sl
        JOIN players p ON sl.player_id = p.id
        WHERE sl.fixture_id = ? AND sl.team_id = ? AND sl.status = 'starting'
        ORDER BY sl.position_type, sl.id
    ''', (fixture_id, my_team_id)).fetchall()
    
    reserves = conn.execute('''
        SELECT sl.*, p.name, p.number, p.image_filename
        FROM starting_lineup sl
        JOIN players p ON sl.player_id = p.id
        WHERE sl.fixture_id = ? AND sl.team_id = ? AND sl.status = 'bench'
        ORDER BY sl.id
    ''', (fixture_id, my_team_id)).fetchall()
    
    # Check if match has started (lineup locked)
    lineup_locked = False
    if fixture['match_id'] is not None:
        # Check if the actual match has started
        match = conn.execute('''
            SELECT match_status FROM matches WHERE id = ?
        ''', (fixture['match_id'],)).fetchone()
        if match and match['match_status'] != 'not_started':
            lineup_locked = True
    
    conn.close()
    return render_template('team/lineup.html', 
                         fixture=fixture, 
                         players=players, 
                         lineup=starting_xi,
                         starting_xi=starting_xi,
                         reserves=reserves,
                         my_team_id=my_team_id,
                         lineup_locked=lineup_locked)

@team_bp.route('/lineup/<int:fixture_id>/save', methods=['POST'])
@team_admin_required
def save_lineup(fixture_id):
    user_id = session.get('user_id')
    role = session.get('role')
    
    conn = get_db()
    
    # Check if match has already started
    match = conn.execute('''
        SELECT match_status FROM matches WHERE fixture_id = ?
    ''', (fixture_id,)).fetchone()
    
    if match and match['match_status'] != 'not_started':
        flash('Cannot modify lineup after match has started.', 'error')
        return redirect(url_for('team.manage_lineup', fixture_id=fixture_id))
    
    # Get fixture and team details
    fixture = conn.execute('''
        SELECT team1_id, team2_id FROM fixtures WHERE id = ?
    ''', (fixture_id,)).fetchone()
    
    # Determine which team this user manages
    my_team_id = None
    if role == 'admin':
        my_team_id = request.form.get('team_id', type=int)
    else:
        user_teams = conn.execute('''
            SELECT id FROM teams WHERE team_admin_id = ?
        ''', (user_id,)).fetchall()
        user_team_ids = [team['id'] for team in user_teams]
        
        if fixture['team1_id'] in user_team_ids:
            my_team_id = fixture['team1_id']
        elif fixture['team2_id'] in user_team_ids:
            my_team_id = fixture['team2_id']
    
    if not my_team_id:
        flash('You do not have permission to manage this team\'s lineup.', 'error')
        return redirect(url_for('team.manage_lineup', fixture_id=fixture_id))
    
    # Get starting lineup and reserves from hidden inputs
    starting_players_str = request.form.get('starting_players', '')
    reserve_players_str = request.form.get('reserve_players', '')
    positions_data_str = request.form.get('positions_data', '{}')
    captain_id = request.form.get('captain')
    
    # Parse comma-separated player IDs
    starting_players = [pid.strip() for pid in starting_players_str.split(',') if pid.strip()]
    reserve_players = [pid.strip() for pid in reserve_players_str.split(',') if pid.strip()]
    
    # Parse positions data from JSON
    try:
        positions_data = json.loads(positions_data_str) if positions_data_str else {}
    except json.JSONDecodeError:
        positions_data = {}
    
    # Validate starting XI count (exactly 11)
    if len(starting_players) != 11:
        flash(f'Exactly 11 players must be selected for the starting lineup. You selected {len(starting_players)} players.', 'error')
        return redirect(url_for('team.manage_lineup', fixture_id=fixture_id))
    
    # Validate reserves count (max 4)
    if len(reserve_players) > 4:
        flash(f'Maximum 4 reserve players allowed. You selected {len(reserve_players)} reserves.', 'error')
        return redirect(url_for('team.manage_lineup', fixture_id=fixture_id))
    
    # Check for overlap between starting and reserves
    if set(starting_players) & set(reserve_players):
        flash('A player cannot be both in starting lineup and reserves.', 'error')
        return redirect(url_for('team.manage_lineup', fixture_id=fixture_id))
    
    # Total squad = starting + reserves
    total_squad = starting_players + reserve_players
    
    # Validate positions for starting XI
    positions = {}
    position_counts = {'GK': 0, 'DEF': 0, 'MID': 0, 'FWD': 0}
    
    # Validate positions for starting XI using positions data
    for player_id in starting_players:
        position = positions_data.get(player_id)
        if not position:
            flash(f'All starting players must have assigned positions. Player {player_id} has no position.', 'error')
            return redirect(url_for('team.manage_lineup', fixture_id=fixture_id))
        
        positions[player_id] = position
        position_counts[position] += 1
    
    # Validate formation (must have exactly 1 goalkeeper)
    if position_counts['GK'] != 1:
        flash('Starting lineup must have exactly 1 goalkeeper.', 'error')
        return redirect(url_for('team.manage_lineup', fixture_id=fixture_id))
    
    # Validate captain is among starting players
    if captain_id and captain_id not in starting_players:
        flash('Captain must be selected from the starting XI.', 'error')
        return redirect(url_for('team.manage_lineup', fixture_id=fixture_id))
    
    try:
        # Clear existing lineup
        conn.execute('''
            DELETE FROM starting_lineup 
            WHERE fixture_id = ? AND team_id = ?
        ''', (fixture_id, my_team_id))
        
        # Add starting XI
        for position, player_id in enumerate(starting_players, 1):
            is_captain = 1 if player_id == captain_id else 0
            position_type = positions[player_id]
            
            conn.execute('''
                INSERT INTO starting_lineup (fixture_id, team_id, player_id, is_captain, position_type, status)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (fixture_id, my_team_id, player_id, is_captain, position_type, 'starting'))
        
        # Add reserves
        for position, player_id in enumerate(reserve_players, 12):  # Start from position 12
            is_captain = 1 if player_id == captain_id else 0
            
            conn.execute('''
                INSERT INTO starting_lineup (fixture_id, team_id, player_id, is_captain, position_type, status)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (fixture_id, my_team_id, player_id, is_captain, 'SUB', 'bench'))
        
        conn.commit()
        flash(f'Squad saved successfully! ({len(starting_players)} starting XI, {len(reserve_players)} reserves)', 'success')
    except Exception as e:
        flash(f'Error saving lineup: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('team.manage_lineup', fixture_id=fixture_id))

@team_bp.route('/fixture/<int:fixture_id>/delete', methods=['POST'])
@team_admin_required
def delete_fixture(fixture_id):
    conn = get_db()
    
    # Get user's team IDs
    user_teams = conn.execute('''
        SELECT team_id FROM team_admin WHERE user_id = ?
    ''', (session['user_id'],)).fetchall()
    
    team_ids = [team['team_id'] for team in user_teams]
    
    if not team_ids:
        flash('You are not authorized to manage any teams.', 'error')
        return redirect(url_for('team.fixtures'))
    
    # Check if the fixture involves any of the user's teams
    fixture = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        WHERE f.id = ? AND (f.team1_id IN ({}) OR f.team2_id IN ({}))
    '''.format(','.join('?' * len(team_ids)), ','.join('?' * len(team_ids))), 
    (fixture_id, *team_ids, *team_ids)).fetchone()
    
    if not fixture:
        flash('Fixture not found or you do not have permission to delete it.', 'error')
        return redirect(url_for('team.fixtures'))
    
    # Only allow deletion if fixture is completed (team admins can only delete completed fixtures)
    if fixture['status'] != 'completed':
        flash('You can only delete completed fixtures. Contact admin to delete scheduled or cancelled fixtures.', 'error')
        return redirect(url_for('team.fixtures'))
    
    try:
        # Get match ID if it exists
        match = conn.execute('SELECT id FROM matches WHERE fixture_id = ?', (fixture_id,)).fetchone()
        match_id = match['id'] if match else None
        
        # Delete all associated data in the correct order (children first)
        if match_id:
            # Delete match events
            conn.execute('DELETE FROM match_events WHERE match_id = ?', (match_id,))
            
            # Delete matches
            conn.execute('DELETE FROM matches WHERE id = ?', (match_id,))
        
        # Delete starting lineups
        conn.execute('DELETE FROM starting_lineup WHERE fixture_id = ?', (fixture_id,))
        
        # Finally delete the fixture
        conn.execute('DELETE FROM fixtures WHERE id = ?', (fixture_id,))
        
        conn.commit()
        flash(f'Fixture "{fixture["team1_name"]} vs {fixture["team2_name"]}" deleted successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error deleting fixture: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('team.fixtures'))

@team_bp.route('/lineup/<int:fixture_id>/clear', methods=['POST'])
@team_admin_required
def clear_lineup(fixture_id):
    conn = get_db()
    
    # Get user's team IDs
    user_teams = conn.execute('''
        SELECT team_id FROM team_admin WHERE user_id = ?
    ''', (session['user_id'],)).fetchall()
    
    team_ids = [team['team_id'] for team in user_teams]
    
    if not team_ids:
        return jsonify({'success': False, 'message': 'You are not authorized to manage any teams.'})
    
    # Check if the fixture involves any of the user's teams
    fixture = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        WHERE f.id = ? AND (f.team1_id IN ({}) OR f.team2_id IN ({}))
    '''.format(','.join('?' * len(team_ids)), ','.join('?' * len(team_ids))), 
    (fixture_id, *team_ids, *team_ids)).fetchone()
    
    if not fixture:
        return jsonify({'success': False, 'message': 'Fixture not found or you do not have permission to manage it.'})
    
    # Check if match has started (lineup should be locked)
    match = conn.execute('SELECT id FROM matches WHERE fixture_id = ?', (fixture_id,)).fetchone()
    if match:
        return jsonify({'success': False, 'message': 'Cannot clear lineup after match has started.'})
    
    try:
        # Clear all lineups for this fixture and user's teams
        conn.execute('''
            DELETE FROM starting_lineup 
            WHERE fixture_id = ? AND team_id IN ({})
        '''.format(','.join('?' * len(team_ids))), (fixture_id, *team_ids))
        
        conn.commit()
        return jsonify({'success': True, 'message': 'Lineup cleared successfully!'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'message': f'Error clearing lineup: {str(e)}'})
    finally:
        conn.close()