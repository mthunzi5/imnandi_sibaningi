"""
Utility functions for the sports app
"""
from datetime import datetime
import pytz

# South African timezone
SAST = pytz.timezone('Africa/Johannesburg')

def get_sast_now():
    """Get current time in South African Standard Time (SAST)"""
    return datetime.now(SAST)

def convert_to_sast(utc_datetime):
    """Convert UTC datetime to SAST"""
    if utc_datetime is None:
        return None
    
    # If it's a naive datetime, assume it's UTC
    if utc_datetime.tzinfo is None:
        utc_datetime = pytz.UTC.localize(utc_datetime)
    
    # Convert to SAST
    return utc_datetime.astimezone(SAST)

def format_sast_time(dt):
    """Format datetime in SAST timezone for display"""
    if dt is None:
        return ""
    
    sast_dt = convert_to_sast(dt)
    return sast_dt.strftime('%H:%M:%S')

def format_sast_datetime(dt):
    """Format datetime in SAST timezone for display with date"""
    if dt is None:
        return ""
    
    sast_dt = convert_to_sast(dt)
    return sast_dt.strftime('%Y-%m-%d %H:%M:%S')