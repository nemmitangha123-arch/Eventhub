"""
EventHub - Event Management Platform
A Flask application for managing events and registrations
Beginner-friendly code for college viva
"""

from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from datetime import datetime

# Create Flask app
app = Flask(__name__)
app.secret_key = 'eventhub_secret_key_2024'

# Database file name
DB = 'eventhub.db'


def get_db_connection():
    """Create and return a database connection with Row factory"""
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Initialize database with all required tables"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Users table - stores both organizers and participants
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('organizer', 'participant')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Events table - stores event information
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organizer_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            event_date DATE NOT NULL,
            capacity INTEGER NOT NULL,
            registration_mode TEXT NOT NULL CHECK(registration_mode IN ('Open', 'Approval')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (organizer_id) REFERENCES users(id)
        )
    ''')
    
    # Registrations table - stores participant registrations
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS registrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            participant_id INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('approved', 'pending', 'rejected')),
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (event_id) REFERENCES events(id),
            FOREIGN KEY (participant_id) REFERENCES users(id),
            UNIQUE(event_id, participant_id)
        )
    ''')
    
    conn.commit()
    conn.close()
    print("Database initialized successfully!")


# Initialize database on startup
init_database()


# ==================== ROUTES ====================

@app.route('/')
def index():
    """Home page - landing page"""
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login - authenticates users"""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        
        conn = get_db_connection()
        user = conn.execute(
            'SELECT * FROM users WHERE username = ? AND password = ? AND role = ?',
            (username, password, role)
        ).fetchone()
        conn.close()
        
        if user:
            # Store user info in session
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            
            if role == 'organizer':
                return redirect(url_for('organizer_dashboard'))
            else:
                return redirect(url_for('participant_events'))
        else:
            flash('Invalid credentials. Please check your username, password, and role.', 'error')
    
    return render_template('login.html')


@app.route('/register_user', methods=['GET', 'POST'])
def register_user():
    """User registration - creates new user account"""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        
        try:
            conn = get_db_connection()
            conn.execute(
                'INSERT INTO users (username, password, role) VALUES (?, ?, ?)',
                (username, password, role)
            )
            conn.commit()
            conn.close()
            
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists. Please choose another.', 'error')
    
    return render_template('register_user.html')


@app.route('/logout')
def logout():
    """User logout - clears session"""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


# ==================== ORGANIZER ROUTES ====================

@app.route('/organizer/dashboard')
def organizer_dashboard():
    """Organizer dashboard - shows stats and events"""
    if 'user_id' not in session or session.get('role') != 'organizer':
        flash('Please login as organizer first.', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Get all events created by this organizer with registration counts
    events = conn.execute('''
        SELECT e.*, 
               (SELECT COUNT(*) FROM registrations WHERE event_id = e.id) as total_regs,
               (SELECT COUNT(*) FROM registrations WHERE event_id = e.id AND status = 'approved') as approved_count,
               (SELECT COUNT(*) FROM registrations WHERE event_id = e.id AND status = 'pending') as pending_count
        FROM events e 
        WHERE e.organizer_id = ?
        ORDER BY e.event_date DESC
    ''', (session['user_id'],)).fetchall()
    
    # Calculate overall stats
    total_events = len(events)
    total_registrations = sum(e['total_regs'] for e in events)
    total_approved = sum(e['approved_count'] for e in events)
    total_pending = sum(e['pending_count'] for e in events)
    
    conn.close()
    
    return render_template('dashboard.html', 
                           events=events,
                           total_events=total_events,
                           total_registrations=total_registrations,
                           total_approved=total_approved,
                           total_pending=total_pending)


@app.route('/organizer/create_event', methods=['GET', 'POST'])
def create_event():
    """Create new event - form to add event"""
    if 'user_id' not in session or session.get('role') != 'organizer':
        flash('Please login as organizer first.', 'error')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        event_date = request.form['event_date']
        capacity = int(request.form['capacity'])
        registration_mode = request.form['registration_mode']
        
        conn = get_db_connection()
        conn.execute('''
            INSERT INTO events (organizer_id, title, description, event_date, capacity, registration_mode)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], title, description, event_date, capacity, registration_mode))
        conn.commit()
        conn.close()
        
        flash('Event created successfully!', 'success')
        return redirect(url_for('organizer_dashboard'))
    
    return render_template('create_event.html')


@app.route('/organizer/event/<int:event_id>')
def view_event_registrations(event_id):
    """View registrations for a specific event"""
    if 'user_id' not in session or session.get('role') != 'organizer':
        flash('Please login as organizer first.', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Get event details
    event = conn.execute('SELECT * FROM events WHERE id = ?', (event_id,)).fetchone()
    
    # Get registrations for this event
    registrations = conn.execute('''
        SELECT r.*, u.username, u.role
        FROM registrations r
        JOIN users u ON r.participant_id = u.id
        WHERE r.event_id = ?
        ORDER BY r.registered_at DESC
    ''', (event_id,)).fetchall()
    
    conn.close()
    
    return render_template('event_registrations.html', event=event, registrations=registrations)


@app.route('/organizer/approve/<int:reg_id>/<status>')
def manage_registration(reg_id, status):
    """Approve or reject a registration"""
    if 'user_id' not in session or session.get('role') != 'organizer':
        flash('Please login as organizer first.', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Get the registration to find the event
    registration = conn.execute('SELECT event_id FROM registrations WHERE id = ?', (reg_id,)).fetchone()
    
    if registration:
        conn.execute('UPDATE registrations SET status = ? WHERE id = ?', (status, reg_id))
        conn.commit()
        flash(f'Registration {status} successfully!', 'success')
    
    conn.close()
    
    return redirect(url_for('view_event_registrations', event_id=registration['event_id']))


@app.route('/organizer/delete_event/<int:event_id>')
def delete_event(event_id):
    """Delete an event and its registrations"""
    if 'user_id' not in session or session.get('role') != 'organizer':
        flash('Please login as organizer first.', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Delete all registrations for this event first
    conn.execute('DELETE FROM registrations WHERE event_id = ?', (event_id,))
    # Delete the event
    conn.execute('DELETE FROM events WHERE id = ?', (event_id,))
    conn.commit()
    conn.close()
    
    flash('Event deleted successfully!', 'success')
    return redirect(url_for('organizer_dashboard'))


# ==================== PARTICIPANT ROUTES ====================

@app.route('/participant/events')
def participant_events():
    """View all available events for participants"""
    if 'user_id' not in session or session.get('role') != 'participant':
        flash('Please login as participant first.', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Get all upcoming events with registration count and user's registration status
    events = conn.execute('''
        SELECT e.*, 
               (SELECT COUNT(*) FROM registrations WHERE event_id = e.id AND status = 'approved') as approved_count,
               (SELECT status FROM registrations WHERE event_id = e.id AND participant_id = ?) as my_status
        FROM events e
        WHERE e.event_date >= date('now')
        ORDER BY e.event_date ASC
    ''', (session['user_id'],)).fetchall()
    
    conn.close()
    
    return render_template('participant.html', events=events)


@app.route('/participant/register/<int:event_id>', methods=['POST'])
def register_for_event(event_id):
    """Register for an event"""
    if 'user_id' not in session or session.get('role') != 'participant':
        flash('Please login as participant first.', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Get event details
    event = conn.execute('SELECT * FROM events WHERE id = ?', (event_id,)).fetchone()
    
    if not event:
        flash('Event not found.', 'error')
        conn.close()
        return redirect(url_for('participant_events'))
    
    # Check if already registered
    existing = conn.execute(
        'SELECT * FROM registrations WHERE event_id = ? AND participant_id = ?',
        (event_id, session['user_id'])
    ).fetchone()
    
    if existing:
        flash('You have already registered for this event.', 'info')
        conn.close()
        return redirect(url_for('participant_events'))
    
    # Check capacity - prevent registrations when full
    approved_count = conn.execute(
        'SELECT COUNT(*) FROM registrations WHERE event_id = ? AND status = ?',
        (event_id, 'approved')
    ).fetchone()[0]
    
    if approved_count >= event['capacity']:
        flash('Event is full. Registration closed.', 'error')
        conn.close()
        return redirect(url_for('participant_events'))
    
    # Determine status based on registration mode
    # Open mode = auto approved, Approval mode = pending
    status = 'approved' if event['registration_mode'] == 'Open' else 'pending'
    
    # Create registration
    conn.execute(
        'INSERT INTO registrations (event_id, participant_id, status) VALUES (?, ?, ?)',
        (event_id, session['user_id'], status)
    )
    conn.commit()
    conn.close()
    
    if status == 'approved':
        flash('Registration successful! You are now registered.', 'success')
    else:
        flash('Registration submitted! Your registration is pending approval.', 'info')
    
    return redirect(url_for('participant_events'))


@app.route('/participant/my_registrations')
def my_registrations():
    """View participant's own registrations"""
    if 'user_id' not in session or session.get('role') != 'participant':
        flash('Please login as participant first.', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Get participant's registrations
    registrations = conn.execute('''
        SELECT r.*, e.title, e.event_date, e.registration_mode
        FROM registrations r
        JOIN events e ON r.event_id = e.id
        WHERE r.participant_id = ?
        ORDER BY r.registered_at DESC
    ''', (session['user_id'],)).fetchall()
    
    conn.close()
    
    return render_template('my_registrations.html', registrations=registrations)


# ==================== LEGACY ROUTES (for compatibility) ====================

@app.route('/organizer')
def organizer():
    """Legacy organizer route - redirect to dashboard"""
    if 'user_id' not in session or session.get('role') != 'organizer':
        flash('Please login as organizer first.', 'error')
        return redirect(url_for('login'))
    return redirect(url_for('organizer_dashboard'))


@app.route('/participant')
def participant():
    """Legacy participant route - redirect to events"""
    if 'user_id' not in session or session.get('role') != 'participant':
        flash('Please login as participant first.', 'error')
        return redirect(url_for('login'))
    return redirect(url_for('participant_events'))


# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(e):
    return render_template('error.html', error='Page not found'), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('error.html', error='Server error'), 500


# ==================== MAIN ====================

if __name__ == '__main__':
    app.run(debug=True)