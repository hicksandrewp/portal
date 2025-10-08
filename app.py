import os
from datetime import date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import check_password_hash, generate_password_hash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
import sqlite3

# Config
app = Flask(__name__, instance_relative_config=True)
app.config.from_pyfile('config.py')

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

DBPATH = os.path.join(os.path.dirname(__file__), 'models', 'users.db')

# Simple user loader using sqlite
class User(UserMixin):
    def __init__(self, id, username, is_admin=False, needs_pw_change=False):
        self.id = id
        self.username = username
        self.is_admin = bool(is_admin)
        self.needs_pw_change = bool(needs_pw_change)

@login_manager.user_loader
def load_user(user_id):
    conn = sqlite3.connect(DBPATH)
    c = conn.cursor()
    c.execute('SELECT id,username,is_admin,needs_pw_change FROM users WHERE id=?', (user_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    return User(row[0], row[1], row[2], row[3])

# utility functions
def get_user_by_username(username):
    conn = sqlite3.connect(DBPATH)
    c = conn.cursor()
    c.execute('SELECT id,username,password_hash,is_admin,needs_pw_change FROM users WHERE username=?', (username,))
    row = c.fetchone()
    conn.close()
    return row

def set_password(user_id, new_password):
    ph = generate_password_hash(new_password)
    conn = sqlite3.connect(DBPATH)
    c = conn.cursor()
    c.execute('UPDATE users SET password_hash=?, needs_pw_change=0 WHERE id=?', (ph, user_id))
    conn.commit()
    conn.close()

def list_users():
    conn = sqlite3.connect(DBPATH)
    c = conn.cursor()
    c.execute('SELECT id,username,is_admin,needs_pw_change FROM users')
    rows = c.fetchall()
    conn.close()
    return rows

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        row = get_user_by_username(username)
        if not row:
            flash('Invalid credentials', 'danger')
            return redirect(url_for('login'))
        user_id, uname, ph, is_admin, needs_pw_change = row
        if check_password_hash(ph, password):
            user = User(user_id, uname, is_admin, needs_pw_change)
            login_user(user)
            if needs_pw_change:
                flash('Please change your password (Eduardo).', 'warning')
                return redirect(url_for('change_password'))
            return redirect(url_for('portal'))
        else:
            flash('Invalid credentials', 'danger')
            return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/change-password', methods=['GET','POST'])
@login_required
def change_password():
    if request.method == 'POST':
        newpw = request.form['password']
        set_password(current_user.id, newpw)
        flash('Password updated.', 'success')
        return redirect(url_for('portal'))
    return render_template('change_password.html')

@app.route('/portal')
@login_required
def portal():
    icons = [
        {'id':'car','title':'Car Sharing Schedule','url':url_for('car_schedule')},
        {'id':'andrew','title':'Andrew Work Schedule','url':'#'},
        {'id':'eduardo','title':'Eduardo Work Schedule','url':'#'},
    ]
    return render_template('portal.html', icons=icons)

@app.route('/admin', methods=['GET','POST'])
@login_required
def admin():
    if not current_user.is_admin:
        flash('Admin access required', 'danger')
        return redirect(url_for('portal'))
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'reset_pw':
            uid = request.form.get('user_id')
            set_password(uid, 'tempChangeMe123')
            flash('Password reset to temporary for user id '+uid, 'info')
        elif action == 'delete_user':
            uid = request.form.get('user_id')
            conn = sqlite3.connect(DBPATH)
            c = conn.cursor()
            c.execute('DELETE FROM users WHERE id=?', (uid,))
            conn.commit(); conn.close()
            flash('User deleted: '+uid, 'info')
        elif action == 'add_user':
            newu = request.form.get('new_username')
            newpw = request.form.get('new_password')
            conn = sqlite3.connect(DBPATH)
            c = conn.cursor()
            ph = generate_password_hash(newpw)
            c.execute('INSERT INTO users (username,password_hash,is_admin,needs_pw_change) VALUES (?,?,0,0)', (newu, ph))
            conn.commit(); conn.close()
            flash('User added: '+newu, 'success')
    users = list_users()
    return render_template('admin.html', users=users)

# Car schedule logic
def make_schedule(start_week_sat, starter_name, months):
    import calendar
    from datetime import date, timedelta
    schedules={}
    for y,m in months:
        first = date(y,m,1)
        last = date(y,m,calendar.monthrange(y,m)[1])
        day = first
        while day <= last:
            schedules[day]=None
            day += timedelta(days=1)
    def week_sat_for(d):
        sat = d
        while sat.weekday() != 5: # Saturday
            sat -= timedelta(days=1)
        return sat
    for d in list(schedules.keys()):
        sat = week_sat_for(d)
        delta = (sat - start_week_sat).days//7
        owner = starter_name if (delta%2==0) else ( 'Eduardo' if starter_name=='Andrew' else 'Andrew')
        wd = d.weekday()
        if wd in (5,6,1,3):
            schedules[d]=owner
        else:
            schedules[d]= ('Eduardo' if owner=='Andrew' else 'Andrew')
    return schedules

@app.route('/car-schedule')
@login_required
def car_schedule():
    # Start date: weekend that includes Saturday Oct 11, 2025 (per spec)
    start_week_sat = date(2025,10,11)
    # random choice saved server-side: we pick Andrew for now (seeded during DB setup).
    starter = 'Andrew'
    months = [(2025,10),(2025,11)]
    sched = make_schedule(start_week_sat, starter, months)
    # render calendar data grouped by month
    cal = {}
    for y,m in months:
        import calendar
        month_days = []
        # build list of weeks where each week is Sat->Fri (some entries None for days outside month)
        # find first Saturday on or before the 1st of month
        first = date(y,m,1)
        # find Saturday <= first
        sat = first
        while sat.weekday() != 5:
            sat -= timedelta(days=1)
        weeks = []
        cur = sat
        lastday = date(y,m,calendar.monthrange(y,m)[1])
        while cur <= lastday:
            week = []
            for i in range(7):
                d = cur + timedelta(days=i)
                if d.month==m:
                    owner = sched.get(d)
                    week.append({'day':d.day,'owner':owner})
                else:
                    week.append(None)
            weeks.append(week)
            cur += timedelta(days=7)
        cal[f"{y}-{m}"] = weeks
    return render_template('car_schedule.html', cal=cal, starter=starter)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=True)
```