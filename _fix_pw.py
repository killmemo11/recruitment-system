import sqlite3
db = sqlite3.connect('recruits.db')
h = '$2b$12$U2Bh.QOfgIjxaz/WYcrJLuXAVGUFzomcn9cqCVibLM0aSxeo1nR4q'
db.execute("UPDATE users SET password=? WHERE username=?", (h, 'admin'))
db.commit()
rows = db.execute("SELECT username,password FROM users").fetchall()
for r in rows:
    print(r)
db.close()
