"""Test apply with proper CSRF support"""
import urllib.request, json, http.cookiejar, sys, re

BASE = "http://localhost:5000"
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

def api_csrf(method, path, data=None):
    """Make API call with CSRF token"""
    # Get CSRF token from login page
    html = opener.open(f"{BASE}/").read().decode()
    csrf = re.search(r'<meta name="csrf-token" content="([^"]+)"', html).group(1)
    
    body = json.dumps(data).encode() if data else None
    headers = {"Content-Type": "application/json", "X-CSRFToken": csrf}
    req = urllib.request.Request(f"{BASE}/api{path}", data=body, headers=headers)
    req.method = method
    resp = opener.open(req)
    return json.loads(resp.read().decode())

# Login
api_csrf("POST", "/auth/login", {"username": "admin", "password": "001100Memo@"})
print("Login OK")

# Create job
job = api_csrf("POST", "/jobs", {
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

# Test apply - get CSRF token again (cookies should have session)
html2 = opener.open(f"{BASE}/").read().decode()
csrf2 = re.search(r'<meta name="csrf-token" content="([^"]+)"', html2).group(1)
print(f"CSRF2: {csrf2[:30]}...")

apply_data = json.dumps({
    "name": "Test Bad", "email": "bad@test.com", "job_title": "Senior Test Engineer",
    "phone": "01000000000", "english_level": "Basic", "experience_years": 0,
    "education_level": "High School", "driving_license": 0, "location_pref": "Remote",
    "cover": "testing", "source": "Portal"
}).encode()

req = urllib.request.Request(f"{BASE}/api/apply", data=apply_data,
    headers={"Content-Type": "application/json", "X-CSRFToken": csrf2})
try:
    resp = opener.open(req)
    result = json.loads(resp.read().decode())
    print(f"Apply result: {json.dumps(result, indent=2)}")
except urllib.error.HTTPError as e:
    print(f"Apply HTTP Error {e.code}: {e.read().decode()}")

# DB check
import sqlite3
db = sqlite3.connect("recruits.db")
c = db.execute("SELECT name, stage, auto_rejected, reject_reason FROM candidates WHERE email=?", ("bad@test.com",)).fetchone()
if c:
    print(f"DB: name={c[0]} stage={c[1]} auto={c[2]} reason={c[3]}")
else:
    print("No candidate found in DB")
