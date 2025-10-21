# Team Access Control Implementation

## Overview
The team management system now implements a read-only view for administrators while maintaining strict edit control for assigned team administrators. System administrators can view all teams and players but cannot modify team-specific data.

## Access Control Rules

### System Administrators (Admin Role)
- **Can View**: All teams and their players (read-only access)
- **Cannot Perform**: Add/Edit/Delete players, team modifications
- **UI Indicators**: "System Administrator - Read Only" badge, "View Players" buttons
- **Access Level**: Full system oversight without team interference

### Team Administrators
- **Can View**: All teams (read-only) + their assigned teams (full access)
- **Can Edit**: Only teams specifically assigned to them via `team_admin_id`
- **Can Perform**: 
  - Add/Edit/Delete players for their assigned teams only
  - Manage player information and photos
  - Full team management for assigned teams
- **UI Indicators**: "Team Administrator" badge, "Manage Players" buttons

### Match Administrators
- **Cannot Access**: Team management functions
- **Redirected To**: Match management dashboard
- **Can Perform**: 
  - Manage live matches
  - Update scores and match events

## Technical Implementation

### Dual Access Decorators
```python
@team_admin_required  # Allows both admin (read) and team_admin (read/write)
def players(team_id):
    # View access for admins, edit access for assigned team admins

@team_edit_required   # Only allows team_admin role
def add_player():
    # Edit operations restricted to assigned team administrators
```

### Permission Logic
```python
# Admin: can_edit = False (read-only)
# Team Admin assigned to team: can_edit = True
# Team Admin not assigned: Access denied
if role == 'admin':
    can_edit = False  # Read-only access
elif role == 'team_admin' and team['team_admin_id'] == user_id:
    can_edit = True   # Full access to assigned team
```

### Template Conditional Rendering
```html
{% if can_edit %}
    <!-- Show edit/add/delete buttons -->
{% else %}
    <!-- Show "View Only" message -->
{% endif %}
```

## User Interface Changes

### Navigation Menu
- **Admin**: Added "View All Teams" link for read-only team browsing
- **Team Admin**: Retains "My Teams" for assigned team management

### Dashboard Views
- **Admin**: "All Teams Overview" with read-only indicators
- **Team Admin**: "My Assigned Teams" with management capabilities

### Player Management
- **Admin View**: 
  - "View Players" buttons (no add/edit/delete)
  - "System Administrator - Read Only" badge
  - "View Only - Contact team administrator" messages
- **Team Admin View**:
  - "Manage Players" buttons with full functionality
  - "Team Administrator" badge
  - Add/Edit/Delete player capabilities

## Database Queries

### Admin Read Access
```sql
-- View all teams with admin information
SELECT t.*, u.username as admin_name 
FROM teams t LEFT JOIN users u ON t.team_admin_id = u.id
WHERE t.is_active = 1
```

### Team Admin Edit Access
```sql
-- Verify team ownership before edit operations
SELECT * FROM teams WHERE id = ? AND team_admin_id = ? AND is_active = 1
```

## Error Messages
- **Read-Only Operations**: "Only assigned team administrators can modify team data."
- **Unauthorized Edit**: "Access denied. You can only manage teams assigned to you."
- **Clear Guidance**: "View Only - Contact team administrator to make changes"

## Benefits
1. **Administrative Oversight**: Admins can view all team data for system monitoring
2. **Data Protection**: Teams remain protected from unauthorized modifications
3. **Clear Role Distinction**: Visual indicators show read vs. write access
4. **Operational Transparency**: Admins can see team composition without interference
5. **Preserved Accountability**: All modifications still traceable to assigned team admin
6. **Improved User Experience**: Appropriate functionality based on role and permissions

## Access Control Matrix

| Role | View All Teams | Edit Assigned Teams | Add/Edit/Delete Players | View Players |
|------|---------------|-------------------|----------------------|-------------|
| Admin | ✅ Read-Only | ❌ No Access | ❌ No Access | ✅ Read-Only |
| Team Admin | ✅ Read-Only | ✅ Assigned Only | ✅ Assigned Only | ✅ Full Access |
| Match Admin | ❌ No Access | ❌ No Access | ❌ No Access | ❌ No Access |

## Testing Access Control
1. **Admin Login**: Verify read-only access to all teams and players
2. **Team Admin Login**: Verify edit access only to assigned teams
3. **Cross-Team Access**: Test team admin cannot edit other teams
4. **UI Elements**: Confirm buttons/modals appear based on permissions
5. **Direct URL Access**: Verify proper blocking of unauthorized edit operations