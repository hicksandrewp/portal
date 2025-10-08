# setup_db.py — run once to create the SQLite DB and initial users
import sqlite3
from werkzeug.security import generate_password_hash

DB = 'models/users.db'
conn = sqlite3.connect(DB)
c = conn.cursor()

c.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    is_admin INTEGER DEFAULT 0,
    needs_pw_change INTEGER DEFAULT 0
)
''')

# helper add user
def add_user(username, password, is_admin=False, needs_pw_change=False):
    ph = generate_password_hash(password)
    c.execute('INSERT OR IGNORE INTO users (username,password_hash,is_admin,needs_pw_change) VALUES (?,?,?,?)',
              (username, ph, int(is_admin), int(needs_pw_change)))

# seed users per project spec
add_user('Andrew', 'b82R595d9', is_admin=True, needs_pw_change=False)
add_user('Eduardo', 'password123', is_admin=False, needs_pw_change=True)

conn.commit()
conn.close()
print('Database created at', DB)
```

---

### instance/config.py (DO NOT commit)

```
# create this file on the server (example)
SECRET_KEY = 'ZZ000000000000000000000'
PORT = 8000