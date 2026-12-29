
import os
import json
import asyncio
import subprocess
import shutil
import math
import random
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import edge_tts


# ---------------- SETTINGS ----------------

WIDTH = 1080
HEIGHT = 1920
FPS = 12

OUTPUT_DIR = Path("output")
FRAME_DIR = OUTPUT_DIR / "frames"

VIDEO_FILE = OUTPUT_DIR / "youtube-short.mp4"
VOICE_FILE = OUTPUT_DIR / "voice.mp3"
MUSIC_FILE = OUTPUT_DIR / "background-music.mp3"

VOICE = "hi-IN-SwaraNeural"

random.seed(12)


# ---------------- FONTS ----------------

def get_font(size):
    font_paths = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]

    for path in font_paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass

    return ImageFont.load_default()


# ---------------- HELPERS ----------------

def run(command):
    subprocess.run(command, check=True)


def get_duration(path):
    result = subprocess.check_output([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])

    return float(result.decode().strip())


def wrap_text(text, max_chars=24):
    words = str(text).split()
    lines = []
    current = ""

    for word in words:
        test = current + " " + word if current else word

        if len(test) <= max_chars:
            current = test
        else:
            if current:
                lines.append(current)
            current = word

    if current:
        lines.append(current)

    return lines


def draw_center_text(draw, text, y, font, fill, max_chars=24):
    lines = wrap_text(text, max_chars)

    for line in lines:
        box = draw.textbbox((0, 0), line, font=font)
        text_width = box[2] - box[0]

        x = (WIDTH - text_width) // 2

        draw.text(
            (x, y),
            line,
            font=font,
            fill=fill,
            stroke_width=2,
            stroke_fill=(25, 25, 25)
        )

        y += font.size + 18

    return y


# ---------------- CARTOON BACKGROUND ----------------

BACKGROUNDS = [
    ((45, 110, 170), (150, 210, 235)),
    ((255, 150, 80), (255, 220, 150)),
    ((65, 130, 95), (175, 220, 145)),
    ((100, 90, 160), (210, 170, 220)),
    ((50, 120, 150), (160, 220, 210)),
    ((170, 90, 100), (250, 190, 170))
]


def make_background(scene_index):
    top, bottom = BACKGROUNDS[scene_index % len(BACKGROUNDS)]

    img = Image.new("RGB", (WIDTH, HEIGHT))
    pixels = img.load()

    for y in range(HEIGHT):
        ratio = y / HEIGHT

        color = tuple(
            int(top[i] * (1 - ratio) + bottom[i] * ratio)
            for i in range(3)
        )

        for x in range(WIDTH):
            pixels[x, y] = color

    draw = ImageDraw.Draw(img)

    # Sun
    draw.ellipse(
        (760, 170, 980, 390),
        fill=(255, 230, 130)
    )

    # Clouds
    for x, y in [(100, 300), (500, 450), (800, 600)]:
        draw.ellipse((x, y, x + 180, y + 70), fill="white")
        draw.ellipse((x + 45, y - 35, x + 150, y + 65), fill="white")

    # Hills
    draw.polygon(
        [(0, 1100), (300, 750), (600, 1100)],
        fill=(65, 130, 85)
    )

    draw.polygon(
        [(350, 1100), (750, 700), (1080, 1100)],
        fill=(75, 145, 95)
    )

    # Ground
    draw.rectangle(
        (0, 1100, WIDTH, HEIGHT),
        fill=(65, 145, 75)
    )

    return img


# ---------------- CARTOON CHARACTER ----------------

def draw_character(draw, x, y, scale=1, talking=False, poor=False):
    s = scale

    # Legs
    draw.line(
        (x - 45*s, y + 230*s, x - 65*s, y + 370*s),
        fill=(35, 40, 60),
        width=int(28*s)
    )

    draw.line(
        (x + 45*s, y + 230*s, x + 65*s, y + 370*s),
        fill=(35, 40, 60),
        width=int(28*s)
    )

    # Shoes
    draw.ellipse(
        (x - 100*s, y + 345*s, x - 30*s, y + 390*s),
        fill=(35, 30, 25)
    )

    draw.ellipse(
        (x + 25*s, y + 345*s, x + 100*s, y + 390*s),
        fill=(35, 30, 25)
    )

    # Body
    body_color = (75, 100, 180) if not poor else (125, 90, 55)

    draw.rounded_rectangle(
        (x - 100*s, y + 80*s, x + 100*s, y + 260*s),
        radius=int(35*s),
        fill=body_color,
        outline=(30, 30, 30),
        width=max(2, int(5*s))
    )

    # Arms
    draw.line(
        (x - 90*s, y + 110*s, x - 160*s, y + 220*s),
        fill=(220, 165, 120),
        width=int(30*s)
    )

    draw.line(
        (x + 90*s, y + 110*s, x + 160*s, y + 220*s),
        fill=(220, 165, 120),
        width=int(30*s)
    )

    # Head
    draw.ellipse(
        (x - 95*s, y - 100*s, x + 95*s, y + 100*s),
        fill=(235, 185, 140),
        outline=(40, 30, 20),
        width=max(2, int(5*s))
    )

    # Hair
    draw.arc(
        (x - 95*s, y - 110*s, x + 95*s, y + 60*s),
        start=180,
        end=360,
        fill=(40, 25, 20),
        width=int(35*s)
    )

    # Eyes
    draw.ellipse(
        (x - 48*s, y - 15*s, x - 25*s, y + 10*s),
        fill="white"
    )

    draw.ellipse(
        (x + 25*s, y - 15*s, x + 48*s, y + 10*s),
        fill="white"
    )

    draw.ellipse(
        (x - 40*s, y - 5*s, x - 29*s, y + 8*s),
        fill="black"
    )

    draw.ellipse(
        (x + 32*s, y - 5*s, x + 43*s, y + 8*s),
        fill="black"
    )

    # Animated mouth
    if talking:
        draw.ellipse(
            (x - 22*s, y + 35*s, x + 22*s, y + 75*s),
            fill=(100, 20, 30)
        )
    else:
        draw.arc(
            (x - 35*s, y + 25*s, x + 35*s, y + 75*s),
            start=10,
            end=170,
            fill=(100, 30, 30),
            width=max(2, int(5*s))
        )


# ---------------- SCENE TEXT ----------------

def get_scene_text(scene):
    if isinstance(scene, str):
        return scene

    if isinstance(scene, dict):
        return (
            scene.get("narration")
            or scene.get("description")
            or scene.get("visual")
            or scene.get("text")
            or ""
        )

    return ""


# ---------------- CREATE FRAMES ----------------

def create_frames(story, duration):
    shutil.rmtree(FRAME_DIR, ignore_errors=True)
    FRAME_DIR.mkdir(parents=True, exist_ok=True)

    scenes = story.get("scenes", [])

    if not scenes:
        scenes = [
            {"description": "एक नई कहानी शुरू होती है।"}
        ]

    total_frames = max(1, int(duration * FPS))
    frames_per_scene = max(1, total_frames // len(scenes))

    title = story.get("title", "एक सीख देने वाली कहानी")
    hook = story.get("hook", "")

    title_font = get_font(72)
    hook_font = get_font(48)
    scene_font = get_font(43)

    frame_number = 0

    for scene_index, scene in enumerate(scenes):
        scene_text = get_scene_text(scene)

        if not scene_text:
            scene_text = title

        for local_frame in range(frames_per_scene):
            progress = local_frame / max(1, frames_per_scene)

            img = make_background(scene_index)
            draw = ImageDraw.Draw(img)

            # Camera movement
            movement = int(math.sin(progress * math.pi * 2) * 25)

            # Cartoon character
            talking = (local_frame // 3) % 2 == 0

            draw_character(
                draw,
                540 + movement,
                850,
                scale=1.25,
                talking=talking,
                poor=(scene_index % 2 == 0)
            )

            # Scene heading
            if scene_index == 0 and local_frame < FPS * 2:
                draw_center_text(
                    draw,
                    title,
                    100,
                    title_font,
                    (255, 255, 255),
                    18
                )

                if hook:
                    draw_center_text(
                        draw,
                        hook,
                        300,
                        hook_font,
                        (255, 245, 100),
                        22
                    )

            # Subtitle background
            draw.rounded_rectangle(
                (55, 1390, 1025, 1770),
                radius=35,
                fill=(15, 15, 25),
                outline=(255, 255, 255),
                width=4
            )

            draw_center_text(
                draw,
                scene_text,
                1460,
                scene_font,
                (255, 255, 255),
                27
            )

            # Small scene number
            draw.text(
                (75, 1820),
                f"SCENE {scene_index + 1}",
                font=get_font(30),
                fill=(255, 255, 255)
            )

            frame_path = FRAME_DIR / f"frame_{frame_number:06d}.png"
            img.save(frame_path)

            frame_number += 1

    print("Cartoon frames created:", frame_number)


# ---------------- GENERATE HINDI VOICE ----------------

async def create_voice(text):
    communicate = edge_tts.Communicate(
        text=text,
        voice=VOICE,
        rate="+0%",
        volume="+0%"
    )

    await communicate.save(str(VOICE_FILE))


# ---------------- BACKGROUND MUSIC ----------------

def create_music(duration):
    run([
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"sine=frequency=110:sample_rate=44100:duration={duration}",
        "-f", "lavfi",
        "-i", f"sine=frequency=165:sample_rate=44100:duration={duration}",
        "-filter_complex",
        "[0:a]volume=0.08[a0];"
        "[1:a]volume=0.05[a1];"
        "[a0][a1]amix=inputs=2:duration=longest,"
        "afade=t=in:st=0:d=2,"
        "afade=t=out:st=0:d=3",
        "-c:a", "libmp3lame",
        "-b:a", "128k",
        str(MUSIC_FILE)
    ])


# ---------------- RENDER VIDEO ----------------

def render_video(duration):
    run([
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", str(FRAME_DIR / "frame_%06d.png"),
        "-i", str(VOICE_FILE),
        "-i", str(MUSIC_FILE),

        "-filter_complex",
        "[1:a]volume=1.0[voice];"
        "[2:a]volume=0.12[music];"
        "[voice][music]amix=inputs=2:duration=first:"
        "dropout_transition=2[audio]",

        "-map", "0:v",
        "-map", "[audio]",

        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",

        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",

        str(VIDEO_FILE)
    ])


# ---------------- MAIN ----------------

def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    story_path = OUTPUT_DIR / "story.json"

    if not story_path.exists():
        raise FileNotFoundError(
            "output/story.json nahi mili. Pehle generate_story.py chalao."
        )

    if shutil.which("ffmpeg") is None:
        raise RuntimeError("FFmpeg install nahi hai.")

    if shutil.which("ffprobe") is None:
        raise RuntimeError("FFprobe install nahi hai.")

    with open(story_path, "r", encoding="utf-8") as file:
        story = json.load(file)

    narration = story.get("narration", "")

    if not narration:
        narration = " ".join(
            get_scene_text(scene)
            for scene in story.get("scenes", [])
        )

    if not narration.strip():
        raise ValueError("Story mein narration nahi mila.")

    print("Generating Hindi AI voice...")

    asyncio.run(create_voice(narration))

    duration = get_duration(VOICE_FILE)

    print("Voice duration:", round(duration, 2), "seconds")

    print("Creating cartoon scenes...")

    create_frames(story, duration)

    print("Creating background music...")

    create_music(duration)

    print("Rendering final video...")

    render_video(duration)

    print("\nVIDEO READY!")
    print("Saved at:", VIDEO_FILE)


if __name__ == "__main__":
    main()
