from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import os
import sqlite3
from functools import wraps
import pytz
from utils import get_sast_now, convert_to_sast, format_sast_time, format_sast_datetime, SAST

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dut-res-league-2025-secret-key-change-in-production')
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['DATABASE'] = 'sports_app.db'

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Custom Jinja2 filter to handle datetime formatting
@app.template_filter('datetime_format')
def datetime_format(value, format='%Y-%m-%d %H:%M'):
    if value is None:
        return 'N/A'
    if isinstance(value, str):
        try:
            # Try to parse the string as datetime
            if 'T' in value:
                dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
            else:
                # Handle SQLite datetime format
                dt = datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
            return dt.strftime(format)
        except:
            # If parsing fails, return the first 19 characters (standard datetime part)
            return value[:19] if len(value) >= 19 else value
    return value.strftime(format) if hasattr(value, 'strftime') else str(value)

def calculate_match_time_global(start_time, match_status=None, halftime_start=None, halftime_end=None, total_pause_time=0):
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

# Make live matches available to all templates
@app.context_processor
def inject_live_matches():
    """Inject live matches data into all templates"""
    try:
        from database import get_db
        conn = get_db()
        
        # Get live matches with time information and halftime data
        live_matches = conn.execute('''
            SELECT m.id, m.team1_score, m.team2_score, m.match_status, m.actual_start_time,
                   m.halftime_start, m.halftime_end, m.total_pause_time,
                   f.team1_id, f.team2_id, f.venue, f.sport,
                   t1.name as team1_name, t2.name as team2_name
            FROM matches m
            JOIN fixtures f ON m.fixture_id = f.id  
            JOIN teams t1 ON f.team1_id = t1.id
            JOIN teams t2 ON f.team2_id = t2.id
            WHERE m.match_status NOT IN ('full_time', 'cancelled')
            ORDER BY m.started_at ASC
        ''').fetchall()
        
        # Add current time to each match with halftime consideration
        live_matches_with_time = []
        for match in live_matches:
            match_dict = dict(match)
            match_dict['current_time'] = calculate_match_time_global(
                match['actual_start_time'],
                match['match_status'],
                match.get('halftime_start'),
                match.get('halftime_end'),
                match.get('total_pause_time', 0)
            )
            live_matches_with_time.append(match_dict)
        
        conn.close()
        
        return dict(global_live_matches=live_matches_with_time)
    except:
        return dict(global_live_matches=[])

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'admin':
            flash('Admin access required.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def match_admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') not in ['admin', 'match_admin']:
            flash('Match admin access required.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# Import routes
from routes.auth import auth_bp
from routes.admin import admin_bp
from routes.team import team_bp
from routes.match import match_bp
from routes.public import public_bp

# Register blueprints
app.register_blueprint(auth_bp, url_prefix='/auth')
app.register_blueprint(admin_bp, url_prefix='/admin')
app.register_blueprint(team_bp, url_prefix='/team')
app.register_blueprint(match_bp, url_prefix='/match')
app.register_blueprint(public_bp)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
@login_required
def dashboard():
    role = session.get('role')
    if role == 'admin':
        return redirect(url_for('admin.dashboard'))
    elif role == 'team_admin':
        return redirect(url_for('team.dashboard'))
    elif role == 'match_admin':
        return redirect(url_for('match.dashboard'))
    else:
        return redirect(url_for('index'))

if __name__ == '__main__':
    from database import init_db
    init_db()
    # For production deployment
    port = int(os.environ.get('PORT', 5000))
    debug_mode = os.environ.get('FLASK_ENV') == 'development'
    app.run(host='0.0.0.0', port=port, debug=debug_mode)