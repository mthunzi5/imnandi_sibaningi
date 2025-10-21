from flask import Blueprint, render_template, jsonify
from database import get_db

public_bp = Blueprint('public', __name__)

@public_bp.route('/fixtures')
def fixtures():
    conn = get_db()
    
    # Get all fixtures with team names
    fixtures = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name,
               m.team1_score, m.team2_score, m.match_status
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        LEFT JOIN matches m ON f.id = m.fixture_id
        ORDER BY f.match_date ASC
    ''').fetchall()
    
    conn.close()
    return render_template('public/fixtures.html', fixtures=fixtures)

@public_bp.route('/live_matches')
def live_matches():
    conn = get_db()
    
    # Get live matches
    live_matches = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name,
               m.id as match_id, m.team1_score, m.team2_score, m.match_status, m.started_at,
               u.username as admin_name
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        JOIN matches m ON f.id = m.fixture_id
        JOIN users u ON m.match_admin_id = u.id
        WHERE f.status = 'live'
        ORDER BY m.started_at DESC
    ''').fetchall()
    
    conn.close()
    return render_template('public/live_matches.html', live_matches=live_matches)

@public_bp.route('/match/<int:match_id>/details')
def match_details(match_id):
    conn = get_db()
    
    # Get match details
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
        return render_template('404.html'), 404
    
    # Get match events
    events = conn.execute('''
        SELECT me.*, t.name as team_name, p.name as player_name
        FROM match_events me
        LEFT JOIN teams t ON me.team_id = t.id
        LEFT JOIN players p ON me.player_id = p.id
        WHERE me.match_id = ?
        ORDER BY me.created_at DESC
    ''', (match_id,)).fetchall()
    
    # Get team starting lineups and reserves separately
    team1_starting = conn.execute('''
        SELECT p.*, sl.is_captain, sl.position_type as lineup_position
        FROM players p
        JOIN starting_lineup sl ON p.id = sl.player_id AND sl.fixture_id = ?
        WHERE p.team_id = ? AND p.is_active = 1 AND sl.status = 'starting'
        ORDER BY sl.position_type, p.number
    ''', (match['fixture_id'], match['team1_id'])).fetchall()
    
    team1_reserves = conn.execute('''
        SELECT p.*, sl.is_captain, sl.position_type as lineup_position
        FROM players p
        JOIN starting_lineup sl ON p.id = sl.player_id AND sl.fixture_id = ?
        WHERE p.team_id = ? AND p.is_active = 1 AND sl.status = 'bench'
        ORDER BY p.number
    ''', (match['fixture_id'], match['team1_id'])).fetchall()
    
    team2_starting = conn.execute('''
        SELECT p.*, sl.is_captain, sl.position_type as lineup_position
        FROM players p
        JOIN starting_lineup sl ON p.id = sl.player_id AND sl.fixture_id = ?
        WHERE p.team_id = ? AND p.is_active = 1 AND sl.status = 'starting'
        ORDER BY sl.position_type, p.number
    ''', (match['fixture_id'], match['team2_id'])).fetchall()
    
    team2_reserves = conn.execute('''
        SELECT p.*, sl.is_captain, sl.position_type as lineup_position
        FROM players p
        JOIN starting_lineup sl ON p.id = sl.player_id AND sl.fixture_id = ?
        WHERE p.team_id = ? AND p.is_active = 1 AND sl.status = 'bench'
        ORDER BY p.number
    ''', (match['fixture_id'], match['team2_id'])).fetchall()
    
    # Fallback to all players if no lineup is set
    if not team1_starting and not team1_reserves:
        team1_starting = conn.execute('''
            SELECT p.*, 0 as is_captain, NULL as lineup_position
            FROM players p
            WHERE p.team_id = ? AND p.is_active = 1
            ORDER BY p.number
        ''', (match['team1_id'],)).fetchall()
    
    if not team2_starting and not team2_reserves:
        team2_starting = conn.execute('''
            SELECT p.*, 0 as is_captain, NULL as lineup_position
            FROM players p
            WHERE p.team_id = ? AND p.is_active = 1
            ORDER BY p.number
        ''', (match['team2_id'],)).fetchall()
    
    conn.close()
    return render_template('public/match_details.html', 
                         match=match, events=events,
                         team1_starting=team1_starting,
                         team1_reserves=team1_reserves,
                         team2_starting=team2_starting,
                         team2_reserves=team2_reserves)

@public_bp.route('/teams')
def teams():
    conn = get_db()
    
    # Get all teams with additional stats
    teams = conn.execute('''
        SELECT t.*, u.username as admin_name,
               COUNT(DISTINCT p.id) as player_count,
               COUNT(DISTINCT CASE WHEN f1.id IS NOT NULL OR f2.id IS NOT NULL THEN 
                     CASE WHEN m.id IS NOT NULL THEN m.id END END) as matches_played
        FROM teams t
        LEFT JOIN users u ON t.team_admin_id = u.id
        LEFT JOIN players p ON t.id = p.team_id AND p.is_active = 1
        LEFT JOIN fixtures f1 ON t.id = f1.team1_id
        LEFT JOIN fixtures f2 ON t.id = f2.team2_id
        LEFT JOIN matches m ON (f1.id = m.fixture_id OR f2.id = m.fixture_id)
        WHERE t.is_active = 1
        GROUP BY t.id
        ORDER BY t.name
    ''').fetchall()
    
    # Separate teams by sport for statistics
    soccer_teams = [team for team in teams if team['sport'] == 'soccer']
    netball_teams = [team for team in teams if team['sport'] == 'netball']
    
    # Calculate total players
    total_players = sum(team['player_count'] or 0 for team in teams)
    
    conn.close()
    return render_template('public/teams.html', 
                         teams=teams,
                         soccer_teams=soccer_teams, 
                         netball_teams=netball_teams,
                         total_players=total_players)

@public_bp.route('/team/<int:team_id>')
def team_details(team_id):
    conn = get_db()
    
    # Get team details
    team = conn.execute('''
        SELECT t.*, u.username as admin_name
        FROM teams t
        LEFT JOIN users u ON t.team_admin_id = u.id
        WHERE t.id = ? AND t.is_active = 1
    ''', (team_id,)).fetchone()
    
    if not team:
        return render_template('404.html'), 404
    
    # Get team players
    players = conn.execute('''
        SELECT * FROM players WHERE team_id = ? AND is_active = 1
        ORDER BY number
    ''', (team_id,)).fetchall()
    
    # Get upcoming fixtures
    fixtures = conn.execute('''
        SELECT f.*, 
               CASE 
                   WHEN f.team1_id = ? THEN t2.name
                   ELSE t1.name
               END as opponent_name,
               m.team1_score, m.team2_score, m.match_status
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        LEFT JOIN matches m ON f.id = m.fixture_id
        WHERE (f.team1_id = ? OR f.team2_id = ?) AND f.status != 'cancelled'
        ORDER BY f.match_date ASC
        LIMIT 5
    ''', (team_id, team_id, team_id)).fetchall()
    
    conn.close()
    return render_template('public/team_details.html', 
                         team=team, players=players, fixtures=fixtures)

# API endpoints for real-time updates
@public_bp.route('/api/live_scores')
def api_live_scores():
    conn = get_db()
    
    live_matches = conn.execute('''
        SELECT f.id as fixture_id, f.sport, f.venue,
               t1.name as team1_name, t2.name as team2_name,
               m.id as match_id, m.team1_score, m.team2_score, 
               m.match_status, m.last_updated
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        JOIN matches m ON f.id = m.fixture_id
        WHERE f.status = 'live'
        ORDER BY m.last_updated DESC
    ''').fetchall()
    
    conn.close()
    
    return jsonify([dict(row) for row in live_matches])

@public_bp.route('/api/match/<int:match_id>/events')
def api_match_events(match_id):
    conn = get_db()
    
    events = conn.execute('''
        SELECT me.*, t.name as team_name, p.name as player_name
        FROM match_events me
        LEFT JOIN teams t ON me.team_id = t.id
        LEFT JOIN players p ON me.player_id = p.id
        WHERE me.match_id = ?
        ORDER BY me.created_at DESC
        LIMIT 10
    ''', (match_id,)).fetchall()
    
    conn.close()
    
    return jsonify([dict(row) for row in events])