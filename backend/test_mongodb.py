
from urllib.parse import urlsplit
from config import settings
from pymongo import MongoClient

uri = settings.MONGODB_URI.strip()

print("URI Loaded:", bool(uri))

if not uri:
    print("ERROR: MongoDB URI not loaded")
    raise SystemExit

parsed = urlsplit(uri)

print("URI Format:", parsed.scheme)
print("Cluster Host:", parsed.hostname)

if not parsed.hostname:
    print("ERROR: Cluster hostname missing in URI")
    raise SystemExit

try:
    client = MongoClient(uri, serverSelectionTimeoutMS=10000)
    client.admin.command("ping")
    print("SUCCESS: MongoDB Connected!")
except Exception as e:
    print("Connection Error:", e)
finally:
    if "client" in locals():
        client.close()
