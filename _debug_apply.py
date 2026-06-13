"""Debug apply endpoint"""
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

# Login
api("POST", "/auth/login", {"username": "admin", "password": "001100Memo@"})

# Try apply directly, capture the full response
body = json.dumps({
    "name": "Test Debug", "email": "debug@test.com", "job_title": "Senior Test Engineer",
    "phone": "01000000000", "english_level": "Basic", "experience_years": 0,
    "education_level": "High School", "driving_license": 0, "location_pref": "Remote",
    "cover": "testing", "source": "Portal"
}).encode()

req = urllib.request.Request(f"{BASE}/api/apply", data=body,
    headers={"Content-Type": "application/json"})
req.method = "POST"
try:
    resp = opener.open(req)
    print("Status:", resp.status)
    print("Body:", resp.read().decode())
except urllib.error.HTTPError as e:
    print("HTTP Error:", e.code)
    print("Response:", e.read().decode())
except Exception as e:
    print("Other error:", type(e).__name__, e)
