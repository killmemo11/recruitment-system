import urllib.request
import urllib.parse
import json
import http.cookiejar
import re

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

# 1. Fetch login page to get CSRF token
login_page_url = "http://127.0.0.1:5000/"
print("Fetching login page...")
try:
    with opener.open(login_page_url) as resp:
        html = resp.read().decode("utf-8")
        # Find CSRF token using regex
        match = re.search(r'meta name="csrf-token" content="([^"]+)"', html)
        if match:
            csrf_token = match.group(1)
            print("Found CSRF Token:", csrf_token)
        else:
            csrf_token = None
            print("CSRF Token not found in HTML!")
except Exception as e:
    print("Failed to fetch login page:", e)
    csrf_token = None

# 2. Log in using default credentials and CSRF token
if csrf_token:
    login_url = "http://127.0.0.1:5000/api/auth/login"
    payload = json.dumps({"username": "admin", "password": "Admin@RF2024"}).encode("utf-8")
    
    req = urllib.request.Request(
        login_url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "X-CSRFToken": csrf_token
        }
    )
    
    try:
        print("Attempting login with CSRF token...")
        with opener.open(req) as resp:
            print("Login status:", resp.status)
            login_res = json.loads(resp.read().decode("utf-8"))
            print("Login response:", login_res)
    except Exception as e:
        print("Login failed:", e)

    # 3. Get candidate profile 1
    candidate_url = "http://127.0.0.1:5000/api/candidates/1"
    req_cand = urllib.request.Request(candidate_url)
    
    try:
        print("Attempting to get candidate 1...")
        with opener.open(req_cand) as resp:
            print("Candidate status:", resp.status)
            candidate_res = json.loads(resp.read().decode("utf-8"))
            print("Candidate response success:", candidate_res.get("success"))
            print("Candidate data structure keys:", list(candidate_res.get("data", {}).keys()))
            print("Candidate scorecards:", candidate_res.get("data", {}).get("scorecards"))
    except Exception as e:
        print("Failed to get candidate:", e)
else:
    print("Aborted because CSRF token was not found.")
