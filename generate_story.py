
import os
import json
import urllib.request
from datetime import datetime

API_KEY = os.environ["GEMINI_API_KEY"]
MODEL = "gemini-3.8-flash"

prompt = """
तुम एक प्रोफेशनल हिंदी YouTube Shorts कहानी लेखक हो।

एक नई, ओरिजिनल, इमोशनल और सीख देने वाली कहानी लिखो।

वीडियो की लंबाई 60 से 90 सेकंड हो।
कहानी गरीब और अमीर, इंसान और जानवर,
या जिंदगी की सीख पर आधारित हो सकती है।

कहानी में:
1. पहले 3 सेकंड में जबरदस्त Hook हो।
2. कहानी में भावनात्मक मोड़ हो।
3. अंत में गहरी जिंदगी की सीख हो।
4. भाषा आसान और शुद्ध हिंदी हो।
5. कहानी कॉपी की हुई न हो।

जवाब केवल JSON में देना:
{
 "title": "कहानी का नाम",
 "hook": "शुरुआती हुक",
 "narration": "पूरी कहानी",
 "lesson": "सीख",
 "scenes": [
  {"scene": 1, "description": "दृश्य का विवरण"},
  {"scene": 2, "description": "दृश्य का विवरण"},
  {"scene": 3, "description": "दृश्य का विवरण"},
  {"scene": 4, "description": "दृश्य का विवरण"},
  {"scene": 5, "description": "दृश्य का विवरण"},
  {"scene": 6, "description": "दृश्य का विवरण"}
 ]
}
"""

url = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODEL}:generateContent"
)

payload = {
    "contents": [{
        "parts": [{"text": prompt}]
    }],
    "generationConfig": {
        "responseMimeType": "application/json",
        "temperature": 0.9,
        "maxOutputTokens": 4096
    }
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY
    },
    method="POST"
)

with urllib.request.urlopen(request, timeout=120) as response:
    result = json.loads(response.read().decode("utf-8"))

text = result["candidates"][0]["content"]["parts"][0]["text"]
story = json.loads(text)

os.makedirs("output", exist_ok=True)

with open("output/story.json", "w", encoding="utf-8") as f:
    json.dump(story, f, ensure_ascii=False, indent=2)

print("SUCCESS: Gemini story generated!")
print("Title:", story["title"])
print("Story saved in output/story.json")
