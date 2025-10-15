"""
Test Census API Connection
"""
import requests

API_KEY = "cf0cf0b1ba60dae9be7be89bb470d5788ed8c4877c5"

print("Testing Census API...")
print()

# Test 1: Simple state query
print("Test 1: Get NY State population")
url1 = f"https://api.census.gov/data/2022/acs/acs5?get=NAME,B01003_001E&for=state:36&key={API_KEY}"
print(f"URL: {url1}")

try:
    response = requests.get(url1, timeout=10)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    print()
except Exception as e:
    print(f"Error: {e}")
    print()

# Test 2: Block group query for Manhattan
print("Test 2: Get Manhattan block groups")
url2 = (
    f"https://api.census.gov/data/2022/acs/acs5"
    f"?get=NAME,B01003_001E"
    f"&for=block%20group:*"
    f"&in=state:36%20county:061%20tract:*"
    f"&key={API_KEY}"
)
print(f"URL: {url2[:100]}...")

try:
    response = requests.get(url2, timeout=10)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"Records returned: {len(data) - 1}")  # -1 for header row
    print()
except Exception as e:
    print(f"Error: {e}")
    print()

print("=" * 60)
print("If you see status 200 and data, the API is working!")
print("If you see 403 or 'invalid key', the key needs activation.")
print("=" * 60)