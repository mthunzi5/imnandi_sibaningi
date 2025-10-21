from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash
from database import get_db
from functools import wraps

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'admin':
            flash('Admin access required.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    conn = get_db()
    
    # Get statistics
    stats = {
        'total_teams': conn.execute('SELECT COUNT(*) FROM teams WHERE is_active = 1').fetchone()[0],
        'total_players': conn.execute('SELECT COUNT(*) FROM players WHERE is_active = 1').fetchone()[0],
        'total_fixtures': conn.execute('SELECT COUNT(*) FROM fixtures').fetchone()[0],
        'live_matches': conn.execute('SELECT COUNT(*) FROM matches m JOIN fixtures f ON m.fixture_id = f.id WHERE f.status = "live"').fetchone()[0]
    }
    
    # Get recent activity
    recent_fixtures = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        ORDER BY f.created_at DESC
        LIMIT 5
    ''').fetchall()
    
    conn.close()
    return render_template('admin/dashboard.html', stats=stats, recent_fixtures=recent_fixtures)

@admin_bp.route('/teams')
@admin_required
def teams():
    conn = get_db()
    teams = conn.execute('''
        SELECT t.*, u.username as admin_name
        FROM teams t
        LEFT JOIN users u ON t.team_admin_id = u.id
        WHERE t.is_active = 1
        ORDER BY t.name
    ''').fetchall()
    conn.close()
    return render_template('admin/teams.html', teams=teams)

@admin_bp.route('/teams/add', methods=['GET', 'POST'])
@admin_required
def add_team():
    if request.method == 'POST':
        name = request.form['name']
        sport = request.form['sport']
        team_admin_id = request.form.get('team_admin_id') or None
        
        conn = get_db()
        try:
            conn.execute('''
                INSERT INTO teams (name, sport, team_admin_id)
                VALUES (?, ?, ?)
            ''', (name, sport, team_admin_id))
            conn.commit()
            flash(f'Team "{name}" added successfully!', 'success')
            return redirect(url_for('admin.teams'))
        except Exception as e:
            flash(f'Error adding team: {str(e)}', 'error')
        finally:
            conn.close()
    
    # Get team admins for dropdown
    conn = get_db()
    team_admins = conn.execute('''
        SELECT id, username FROM users 
        WHERE role = 'team_admin' AND is_active = 1
        ORDER BY username
    ''').fetchall()
    conn.close()
    
    return render_template('admin/add_team.html', team_admins=team_admins)

@admin_bp.route('/users')
@admin_required
def users():
    conn = get_db()
    users = conn.execute('''
        SELECT * FROM users 
        WHERE is_active = 1
        ORDER BY role, username
    ''').fetchall()
    conn.close()
    return render_template('admin/users.html', users=users)

@admin_bp.route('/users/add', methods=['GET', 'POST'])
@admin_required
def add_user():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        
        password_hash = generate_password_hash(password)
        
        conn = get_db()
        try:
            conn.execute('''
                INSERT INTO users (username, email, password_hash, role)
                VALUES (?, ?, ?, ?)
            ''', (username, email, password_hash, role))
            conn.commit()
            flash(f'User "{username}" added successfully!', 'success')
            return redirect(url_for('admin.users'))
        except Exception as e:
            flash(f'Error adding user: {str(e)}', 'error')
        finally:
            conn.close()
    
    return render_template('admin/add_user.html')

@admin_bp.route('/fixtures')
@admin_required
def fixtures():
    conn = get_db()
    fixtures = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        ORDER BY f.match_date DESC
    ''').fetchall()
    conn.close()
    return render_template('admin/fixtures.html', fixtures=fixtures)

@admin_bp.route('/fixtures/add', methods=['GET', 'POST'])
@admin_required
def add_fixture():
    if request.method == 'POST':
        team1_id = request.form['team1_id']
        team2_id = request.form['team2_id']
        match_date = request.form['match_date']
        venue = request.form['venue']
        sport = request.form['sport']
        
        if team1_id == team2_id:
            flash('A team cannot play against itself!', 'error')
        else:
            conn = get_db()
            try:
                conn.execute('''
                    INSERT INTO fixtures (team1_id, team2_id, match_date, venue, sport)
                    VALUES (?, ?, ?, ?, ?)
                ''', (team1_id, team2_id, match_date, venue, sport))
                conn.commit()
                flash('Fixture added successfully!', 'success')
                return redirect(url_for('admin.fixtures'))
            except Exception as e:
                flash(f'Error adding fixture: {str(e)}', 'error')
            finally:
                conn.close()
    
    # Get teams for dropdown
    conn = get_db()
    soccer_teams = conn.execute('''
        SELECT id, name FROM teams 
        WHERE sport = 'soccer' AND is_active = 1
        ORDER BY name
    ''').fetchall()
    netball_teams = conn.execute('''
        SELECT id, name FROM teams 
        WHERE sport = 'netball' AND is_active = 1
        ORDER BY name
    ''').fetchall()
    conn.close()
    
    return render_template('admin/add_fixture.html', 
                         soccer_teams=soccer_teams, 
                         netball_teams=netball_teams)

@admin_bp.route('/team/<int:team_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_team(team_id):
    conn = get_db()
    
    if request.method == 'POST':
        name = request.form['name']
        sport = request.form['sport']
        team_admin_id = request.form.get('team_admin_id') or None
        
        try:
            conn.execute('''
                UPDATE teams 
                SET name = ?, sport = ?, team_admin_id = ?
                WHERE id = ?
            ''', (name, sport, team_admin_id, team_id))
            conn.commit()
            flash(f'Team "{name}" updated successfully!', 'success')
            return redirect(url_for('admin.teams'))
        except Exception as e:
            flash(f'Error updating team: {str(e)}', 'error')
        finally:
            conn.close()
    
    # GET request - show edit form
    team = conn.execute('SELECT * FROM teams WHERE id = ?', (team_id,)).fetchone()
    if not team:
        flash('Team not found.', 'error')
        return redirect(url_for('admin.teams'))
    
    # Get team admins for dropdown
    team_admins = conn.execute('''
        SELECT id, username FROM users 
        WHERE role = 'team_admin' AND is_active = 1
        ORDER BY username
    ''').fetchall()
    
    conn.close()
    return render_template('admin/edit_team.html', team=team, team_admins=team_admins)

@admin_bp.route('/team/<int:team_id>/delete', methods=['POST'])
@admin_required
def delete_team(team_id):
    conn = get_db()
    
    team = conn.execute('SELECT name FROM teams WHERE id = ?', (team_id,)).fetchone()
    if not team:
        flash('Team not found.', 'error')
        return redirect(url_for('admin.teams'))
    
    try:
        # Soft delete - set inactive instead of hard delete
        conn.execute('UPDATE teams SET is_active = 0 WHERE id = ?', (team_id,))
        # Also deactivate associated players
        conn.execute('UPDATE players SET is_active = 0 WHERE team_id = ?', (team_id,))
        conn.commit()
        flash(f'Team "{team["name"]}" deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting team: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('admin.teams'))

@admin_bp.route('/user/<int:user_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_user(user_id):
    conn = get_db()
    
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        role = request.form['role']
        password = request.form.get('password')
        
        try:
            if password:
                # Update with new password
                password_hash = generate_password_hash(password)
                conn.execute('''
                    UPDATE users 
                    SET username = ?, email = ?, role = ?, password_hash = ?
                    WHERE id = ?
                ''', (username, email, role, password_hash, user_id))
            else:
                # Update without changing password
                conn.execute('''
                    UPDATE users 
                    SET username = ?, email = ?, role = ?
                    WHERE id = ?
                ''', (username, email, role, user_id))
            
            conn.commit()
            flash(f'User "{username}" updated successfully!', 'success')
            return redirect(url_for('admin.users'))
        except Exception as e:
            flash(f'Error updating user: {str(e)}', 'error')
        finally:
            conn.close()
    
    # GET request - show edit form
    user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    if not user:
        flash('User not found.', 'error')
        return redirect(url_for('admin.users'))
    
    conn.close()
    return render_template('admin/edit_user.html', user=user)

@admin_bp.route('/user/<int:user_id>/delete', methods=['POST'])
@admin_required
def delete_user(user_id):
    conn = get_db()
    
    user = conn.execute('SELECT username FROM users WHERE id = ?', (user_id,)).fetchone()
    if not user:
        flash('User not found.', 'error')
        return redirect(url_for('admin.users'))
    
    # Prevent deleting the current admin
    if user_id == session.get('user_id'):
        flash('You cannot delete your own account!', 'error')
        return redirect(url_for('admin.users'))
    
    try:
        # Soft delete - set inactive
        conn.execute('UPDATE users SET is_active = 0 WHERE id = ?', (user_id,))
        # Remove team admin assignments
        conn.execute('UPDATE teams SET team_admin_id = NULL WHERE team_admin_id = ?', (user_id,))
        conn.commit()
        flash(f'User "{user["username"]}" deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting user: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('admin.users'))

@admin_bp.route('/fixture/<int:fixture_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_fixture(fixture_id):
    conn = get_db()
    
    if request.method == 'POST':
        team1_id = request.form['team1_id']
        team2_id = request.form['team2_id']
        match_date = request.form['match_date']
        venue = request.form['venue']
        sport = request.form['sport']
        status = request.form.get('status', 'scheduled')
        
        if team1_id == team2_id:
            flash('A team cannot play against itself!', 'error')
        else:
            try:
                conn.execute('''
                    UPDATE fixtures 
                    SET team1_id = ?, team2_id = ?, match_date = ?, venue = ?, sport = ?, status = ?
                    WHERE id = ?
                ''', (team1_id, team2_id, match_date, venue, sport, status, fixture_id))
                conn.commit()
                flash('Fixture updated successfully!', 'success')
                return redirect(url_for('admin.fixtures'))
            except Exception as e:
                flash(f'Error updating fixture: {str(e)}', 'error')
            finally:
                conn.close()
    
    # GET request - show edit form
    fixture = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        WHERE f.id = ?
    ''', (fixture_id,)).fetchone()
    
    if not fixture:
        flash('Fixture not found.', 'error')
        return redirect(url_for('admin.fixtures'))
    
    # Get teams for dropdown
    soccer_teams = conn.execute('''
        SELECT id, name FROM teams 
        WHERE sport = 'soccer' AND is_active = 1
        ORDER BY name
    ''').fetchall()
    netball_teams = conn.execute('''
        SELECT id, name FROM teams 
        WHERE sport = 'netball' AND is_active = 1
        ORDER BY name
    ''').fetchall()
    
    conn.close()
    return render_template('admin/edit_fixture.html', 
                         fixture=fixture,
                         soccer_teams=soccer_teams, 
                         netball_teams=netball_teams)

@admin_bp.route('/fixture/<int:fixture_id>/delete', methods=['POST'])
@admin_required
def delete_fixture(fixture_id):
    conn = get_db()
    
    fixture = conn.execute('''
        SELECT f.*, t1.name as team1_name, t2.name as team2_name
        FROM fixtures f
        JOIN teams t1 ON f.team1_id = t1.id
        JOIN teams t2 ON f.team2_id = t2.id
        WHERE f.id = ?
    ''', (fixture_id,)).fetchone()
    
    if not fixture:
        flash('Fixture not found.', 'error')
        return redirect(url_for('admin.fixtures'))
    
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
        flash(f'Fixture "{fixture["team1_name"]} vs {fixture["team2_name"]}" and all associated data deleted successfully!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error deleting fixture: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('admin.fixtures'))

@admin_bp.route('/fixture/<int:fixture_id>/cancel', methods=['POST'])
@admin_required
def cancel_fixture(fixture_id):
    conn = get_db()
    
    try:
        conn.execute('UPDATE fixtures SET status = "cancelled" WHERE id = ?', (fixture_id,))
        conn.commit()
        flash('Fixture cancelled successfully!', 'success')
    except Exception as e:
        flash(f'Error cancelling fixture: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('admin.fixtures'))

@admin_bp.route('/fixtures/bulk-delete', methods=['POST'])
@admin_required
def bulk_delete_fixtures():
    conn = get_db()
    
    fixture_ids = request.form.getlist('fixture_ids')
    if not fixture_ids:
        flash('No fixtures selected for deletion.', 'error')
        return redirect(url_for('admin.fixtures'))
    
    deleted_count = 0
    errors = []
    
    try:
        for fixture_id in fixture_ids:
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
                
                deleted_count += 1
            except Exception as e:
                errors.append(f'Error deleting fixture {fixture_id}: {str(e)}')
        
        conn.commit()
        
        if deleted_count > 0:
            flash(f'Successfully deleted {deleted_count} fixture(s) and all associated data!', 'success')
        
        if errors:
            for error in errors:
                flash(error, 'error')
                
    except Exception as e:
        conn.rollback()
        flash(f'Error during bulk deletion: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('admin.fixtures'))