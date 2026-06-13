import urllib.request, json

data = json.dumps({"username": "admin", "password": "001100Memo@"}).encode()
req = urllib.request.Request("http://localhost:5000/api/auth/login", data=data, 
    headers={"Content-Type": "application/json"})
try:
    resp = urllib.request.urlopen(req)
    print("Status:", resp.status)
    print("Body:", resp.read().decode())
except urllib.error.HTTPError as e:
    print("Error status:", e.code)
    print("Error body:", e.read().decode())
except Exception as e:
    print("Exception:", e)
