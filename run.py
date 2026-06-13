#!/usr/bin/env python3
"""RecruitFlow — Start the server"""
import subprocess, sys, os

def check_deps():
    try:
        import flask, flask_cors, flask_compress, flask_limiter, bcrypt, celery, redis, dotenv, flask_talisman, flask_wtf, puremagic, socketio, reportlab
    except ImportError:
        print("Installing dependencies from requirements.txt...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'])

check_deps()
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from app import app

print()
print("=======================================================")
print("  RecruitFlow — Recruitment Management System")
print("=======================================================\n")
print("  Open -> http://localhost:5000\n")
print("  +------------------------------------------+")
print("  |  Account    Password      Access         |")
print("  |  admin      001100Memo@   Full admin     |")
print("  +------------------------------------------+")
print()
print("  Ctrl+C to stop")

try:
    from extensions import socketio
    print("Starting server with Socket.IO...")
    socketio.run(app, debug=False, port=5000, host='0.0.0.0', allow_unsafe_werkzeug=True)
except Exception as e:
    print(f"Socket.IO failed to start ({e}), falling back to native Flask run...")
    app.run(debug=False, port=5000, host='0.0.0.0', allow_unsafe_werkzeug=True)
