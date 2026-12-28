
import os
import sys
import json
import math
import subprocess
import asyncio
import textwrap

# Install free Python libraries
subprocess.check_call([
    sys.executable, "-m", "pip", "install", "pillow", "edge-tts"
])

from PIL import Image, ImageDraw, ImageFont
import edge_tts

WIDTH = 720
HEIGHT = 1280
FPS = 24

BASE = os.path.dirname(os.path.abspath(__file__))
STORY_FILE = os.path.join(BASE, "output", "story.json")
OUTPUT_DIR = os.path.join(BASE, "output")
TEMP_DIR = os.path.join(OUTPUT_DIR, "video_temp")

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)


def run(cmd):
    subprocess.run(cmd, check=True)


def get_font(size):
    paths = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]

    for path in paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


def draw_cartoon(scene, index, total):
    img = Image.new("RGB", (WIDTH, HEIGHT), "#9bd8ff")
    draw = ImageDraw.Draw(img)

    # Sky and background
    draw.rectangle((0, 700, WIDTH, HEIGHT), fill="#72bd65")
    draw.ellipse((520, 80, 650, 210), fill="#ffd45c")

    # Background buildings
    draw.rectangle((20, 350, 200, 800), fill="#e7a36b")
    draw.rectangle((520, 330, 700, 800), fill="#d88c65")

    # Windows
    for x in [45, 110, 550, 620]:
        draw.rectangle((x, 400, x+35, 465), fill="#bceaff")
        draw.rectangle((x, 510, x+35, 575), fill="#bceaff")

    # Cartoon character
    cx = 350
    cy = 670

    # Body
    draw.rounded_rectangle(
        (cx-65, cy+80, cx+65, cy+330),
        radius=35,
        fill="#2878cf"
    )

    # Head
    draw.ellipse(
        (cx-65, cy-50, cx+65, cy+80),
        fill="#f5bd83",
        outline="#54301e",
        width=4
    )

    # Hair
    draw.arc(
        (cx-65, cy-70, cx+65, cy+60),
        180, 360,
        fill="#29201c",
        width=17
    )

    # Eyes
    draw.ellipse((cx-35, cy+5, cx-20, cy+20), fill="black")
    draw.ellipse((cx+20, cy+5, cx+35, cy+20), fill="black")

    # Smile
    draw.arc(
        (cx-25, cy+15, cx+25, cy+55),
        0, 180,
        fill="#7a291e",
        width=4
    )

    # Arms
    draw.line(
        (cx-55, cy+120, cx-120, cy+210),
        fill="#f5bd83",
        width=24
    )
    draw.line(
        (cx+55, cy+120, cx+120, cy+210),
        fill="#f5bd83",
        width=24
    )

    # Legs
    draw.line(
        (cx-30, cy+320, cx-50, cy+460),
        fill="#303b58",
        width=30
    )
    draw.line(
        (cx+30, cy+320, cx+50, cy+460),
        fill="#303b58",
        width=30
    )

    # Story scene panel
    draw.rounded_rectangle(
        (30, 70, 690, 300),
        radius=30,
        fill="white",
        outline="#303030",
        width=3
    )

    title_font = get_font(34)
    text_font = get_font(27)

    draw.text(
        (55, 95),
        "कहानी का दृश्य " + str(index + 1),
        font=title_font,
        fill="#d43b31"
    )

    description = scene.get("description", "")
    lines = textwrap.wrap(description, width=32)

    y = 165
    for line in lines[:3]:
        draw.text(
            (55, y),
            line,
            font=text_font,
            fill="#222222"
        )
        y += 45

    img.save(
        os.path.join(TEMP_DIR, f"scene_{index:03d}.png")
    )


async def create_voice(text):
    voice = edge_tts.Communicate(
        text=text,
        voice="hi-IN-SwaraNeural",
        rate="+0%"
    )

    await voice.save(
        os.path.join(OUTPUT_DIR, "voice.mp3")
    )


def get_duration(path):
    result = subprocess.check_output([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        path
    ])

    return float(result.decode().strip())


def create_video(story):
    scenes = story.get("scenes", [])

    if not scenes:
        raise ValueError("Story has no scenes!")

    for i, scene in enumerate(scenes):
        draw_cartoon(scene, i, len(scenes))

    narration = story.get("narration", "")

    if not narration:
        raise ValueError("Story narration is empty!")

    asyncio.run(create_voice(narration))

    audio_path = os.path.join(OUTPUT_DIR, "voice.mp3")
    audio_duration = get_duration(audio_path)

    scene_duration = audio_duration / len(scenes)

    clips = []

    for i in range(len(scenes)):
        image_path = os.path.join(
            TEMP_DIR, f"scene_{i:03d}.png"
        )

        clip_path = os.path.join(
            TEMP_DIR, f"clip_{i:03d}.mp4"
        )

        frames = math.ceil(scene_duration * FPS)

        run([
            "ffmpeg", "-y",
            "-loop", "1",
            "-i", image_path,
            "-t", str(scene_duration),
            "-vf",
            f"zoompan=z='min(zoom+0.0008,1.08)':d={frames}:s=720x1280:fps={FPS},format=yuv420p",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-pix_fmt", "yuv420p",
            clip_path
        ])

        clips.append(clip_path)

    list_file = os.path.join(TEMP_DIR, "clips.txt")

    with open(list_file, "w") as f:
        for clip in clips:
            f.write(f"file '{clip}'\n")

    silent_video = os.path.join(TEMP_DIR, "silent.mp4")

    run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", list_file,
        "-c", "copy",
        silent_video
    ])

    final_video = os.path.join(
        OUTPUT_DIR, "youtube-short.mp4"
    )

    run([
        "ffmpeg", "-y",
        "-i", silent_video,
        "-i", audio_path,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac",
        "-shortest",
        "-movflags", "+faststart",
        final_video
    ])

    print("SUCCESS: Video generated!")
    print("Video:", final_video)


if __name__ == "__main__":

    print("Starting 2D Cartoon Video Generator...")

    if not os.path.exists(STORY_FILE):
        raise FileNotFoundError("output/story.json not found!")

    with open(STORY_FILE, "r", encoding="utf-8") as f:
        story = json.load(f)

    create_video(story)
    
