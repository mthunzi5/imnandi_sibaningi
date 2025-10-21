# DUT Res League 🏆

A comprehensive Flask web application for managing school sports tournaments with team management, live match tracking, and real-time scoring.

## Features

### User Roles
- **Admin**: Full system access - manage teams, users, fixtures
- **Team Admin**: Manage team players (up to 20 per team)
- **Match Admin**: Control live matches and score updates

### Core Functionality
- **Team Management**: Soccer and Netball teams with player profiles
- **Fixture Scheduling**: Create and manage match fixtures
- **Live Match Updates**: Real-time score updates and match status
- **Player Management**: Upload player photos, positions, numbers
- **Public Access**: View fixtures, live matches, and team information

## Installation

1. **Clone or download the project**
2. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Initialize the database**:
   ```bash
   python database.py
   ```

4. **Run the application**:
   ```bash
   python app.py
   ```

5. **Access the application**:
   - Open your browser to `http://localhost:5000`
   - Default admin login: username: `admin`, password: `admin123`

## Project Structure

```
├── app.py                 # Main Flask application
├── database.py           # Database setup and initialization
├── requirements.txt      # Python dependencies
├── routes/              # Application routes
│   ├── auth.py          # Authentication routes
│   ├── admin.py         # Admin management routes
│   ├── team.py          # Team management routes
│   ├── match.py         # Match management routes
│   └── public.py        # Public viewing routes
├── templates/           # HTML templates
│   ├── base.html        # Base template with navbar/footer
│   ├── index.html       # Homepage
│   ├── auth/            # Authentication templates
│   ├── admin/           # Admin panel templates
│   ├── team/            # Team management templates
│   ├── match/           # Match management templates
│   └── public/          # Public viewing templates
└── static/              # Static files (CSS, JS, images)
    └── uploads/         # Player images upload directory
```

## Usage

### For Administrators
1. Login with admin credentials
2. Create teams for soccer and netball
3. Add team admins and match admins
4. Create fixtures between teams
5. Monitor live matches and system activity

### For Team Admins
1. Login with team admin credentials
2. Manage your assigned team's players
3. Add up to 20 players with photos and details
4. Update player information as needed

### For Match Admins
1. Login with match admin credentials
2. Start matches from scheduled fixtures
3. Update scores and match status in real-time
4. Add match events (goals, cards, etc.)

### For Public Users
- View all fixtures and schedules
- Watch live match updates
- Browse team information and players
- Access match history and results

## Database Schema

The application uses SQLite with the following main tables:
- `users` - User accounts and roles
- `teams` - Team information
- `players` - Player profiles and details
- `fixtures` - Match schedules
- `matches` - Live match data
- `match_events` - Match events and updates

## Security Features

- Password hashing with Werkzeug
- Session-based authentication
- Role-based access control
- File upload security
- SQL injection prevention

## API Endpoints

- `/api/live_scores` - Get current live match scores
- `/api/match/<id>/events` - Get match events

## Customization

You can customize the application by:
- Modifying the CSS in templates for styling
- Adding new sports types in the database schema
- Extending user roles and permissions
- Adding more match statistics and events

## Production Deployment

For production deployment:
1. Change the `SECRET_KEY` in `app.py`
2. Use a production WSGI server like Gunicorn
3. Configure a production database (PostgreSQL/MySQL)
4. Set up proper file upload limits and validation
5. Enable HTTPS and security headers

## Support

For support or feature requests, contact the development team.