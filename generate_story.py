
import os
import json
import time
import socket
import urllib.request
import urllib.error

from datetime import datetime

# =====================================
# GEMINI API SETTINGS
# =====================================

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

MODEL = "gemini-3.8-flash"

if not API_KEY:
    raise ValueError("GEMINI_API_KEY GitHub Secret missing!")

# =====================================
# STORY PROMPT
# =====================================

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

# =====================================
# GEMINI API URL
# =====================================

url = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODEL}:generateContent"
)

# =====================================
# API PAYLOAD
# =====================================

payload = {
    "contents": [
        {
            "parts": [
                {"text": prompt}
            ]
        }
    ],
    "generationConfig": {
        "responseMimeType": "application/json",
        "temperature": 0.9,
        "maxOutputTokens": 4096
    }
}

# =====================================
# CREATE API REQUEST
# =====================================

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY
    },
    method="POST"
)

# =====================================
# AUTOMATIC RETRY SYSTEM
# =====================================

result = None

MAX_RETRIES = 4

for attempt in range(MAX_RETRIES):

    try:

        print(
            f"Gemini API Request: Attempt "
            f"{attempt + 1}/{MAX_RETRIES}"
        )

        with urllib.request.urlopen(
            request,
            timeout=300
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

        print("Gemini API Response Received!")
        break

    except urllib.error.HTTPError as e:

        print(f"HTTP Error: {e.code}")

        if e.code not in (429, 500, 502, 503, 504):
            raise

        if attempt == MAX_RETRIES - 1:
            print("All Retry Attempts Failed!")
            raise

        wait_time = 5 * (2 ** attempt)

        print(
            f"Retrying after {wait_time} seconds..."
        )

        time.sleep(wait_time)

    except (
        urllib.error.URLError,
        TimeoutError,
        socket.timeout
    ) as e:

        print(f"Connection/Timeout Error: {e}")

        if attempt == MAX_RETRIES - 1:
            print("All Retry Attempts Failed!")
            raise

        wait_time = 5 * (2 ** attempt)

        print(
            f"Retrying after {wait_time} seconds..."
        )

        time.sleep(wait_time)

# =====================================
# EXTRACT GENERATED STORY
# =====================================

if result is None:
    raise RuntimeError("Gemini API returned no response!")

try:

    text = (
        result["candidates"][0]
        ["content"]["parts"][0]["text"]
    )

    story = json.loads(text)

except (KeyError, IndexError, TypeError, json.JSONDecodeError) as e:

    print("Invalid Gemini Response:", e)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise

# =====================================
# SAVE STORY JSON
# =====================================

os.makedirs("output", exist_ok=True)

with open(
    "output/story.json",
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        story,
        f,
        ensure_ascii=False,
        indent=2
    )

# =====================================
# SUCCESS MESSAGE
# =====================================

print("SUCCESS: Gemini story generated!")

print("Title:", story["title"])

print("Story saved in output/story.json")
