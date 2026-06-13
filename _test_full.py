"""Full integration test - gets CSRF from login page"""
import urllib.request, json, http.cookiejar, sys, re

BASE = "http://localhost:5000"
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

def api(method, path, data=None):
    body = json.dumps(data).encode() if data else None
    headers = {"Content-Type": "application/json"}
    req = urllib.request.Request(f"{BASE}/api{path}", data=body, headers=headers)
    req.method = method
    resp = opener.open(req)
    return json.loads(resp.read().decode())

def api_with_csrf(method, path, data=None):
    body = json.dumps(data).encode() if data else None
    html = opener.open(f"{BASE}/").read().decode()
    csrf = re.search(r'<meta name="csrf-token" content="([^"]+)"', html).group(1)
    headers = {"Content-Type": "application/json", "X-CSRFToken": csrf}
    req = urllib.request.Request(f"{BASE}/api{path}", data=body, headers=headers)
    req.method = method
    resp = opener.open(req)
    return json.loads(resp.read().decode())

# Login (now CSRF-exempt)
login = api("POST", "/auth/login", {"username": "admin", "password": "001100Memo@"})
print("Login OK:", login["success"])

# Create job (needs CSRF)
job = api_with_csrf("POST", "/jobs", {
    "title": "Senior Test Engineer",
    "department_id": 1, "type": "Full-Time", "technical": 1,
    "status": "active", "role_purpose": "Testing", "key_responsibilities": "Testing",
    "qualifications": "Degree", "location": "Cairo", "experience_level": "Senior",
    "salary_range": "20-30k", "vacancies": 2, "closing_date": "2026-12-31",
    "hide_fields": [], "min_english": "Fluent", "min_experience": 3,
    "min_education": "Bachelor", "require_driving_license": True, "location_pref": "Local"
})
jid = job["data"]["id"]
print(f"Job created: id={jid}")

# Apply (already CSRF-exempt @limit)
apply = api("POST", "/apply", {
    "name": "Test Bad", "email": "bad@test.com", "job_title": "Senior Test Engineer",
    "phone": "01000000000", "english_level": "Basic", "experience_years": 0,
    "education_level": "High School", "driving_license": 0, "location_pref": "Remote",
    "cover": "testing", "source": "Portal"
})
ar = apply.get("data", {})
print(f"Auto-rejected: {ar.get('auto_rejected')}, reason: {ar.get('reason')}")
assert ar.get("auto_rejected"), "Expected auto-rejection!"
print("✅ Auto-rejection works!")

# DB check
import sqlite3
db = sqlite3.connect("recruits.db")
c = db.execute("SELECT name, stage, auto_rejected, reject_reason FROM candidates WHERE email=?", ("bad@test.com",)).fetchone()
print(f"DB: name={c[0]} stage={c[1]} auto={c[2]} reason={c[3]}")
assert c[1] == 'rejected' and c[2] == 1
print("✅ All checks passed!")
