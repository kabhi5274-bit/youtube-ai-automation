#!/usr/bin/env python3
# Rich 2D cartoon story-video generator for GitHub Actions.
# Inputs: output/story.json (narration + scenes)
# Outputs: output/youtube-short.mp4, output/voice.mp3, output/background_music.wav
#
# Required: ffmpeg, ffprobe, Pillow, edge-tts
# Optional: none. All sound effects and music are generated locally.

import os, re, sys, json, math, wave, struct, random, asyncio, shutil, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 720, 1280, 30
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
TMP = OUT / "video_temp"
STORY_FILE = OUT / "story.json"
VOICE_FILE = OUT / "voice.mp3"
MUSIC_FILE = OUT / "background_music.wav"
SFX_FILE = OUT / "sound_effects.wav"
FINAL_FILE = OUT / "youtube-short.mp4"
OUT.mkdir(exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)
random.seed(24)

def run(cmd):
    subprocess.run([str(x) for x in cmd], check=True)

def have(name):
    return shutil.which(name) is not None

def font(size, bold=False):
    candidates = ([
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    ] if bold else [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ])
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def text_lines(draw, text, fnt, max_width):
    words = str(text).split()
    lines, line = [], ""
    for word in words:
        test = (line + " " + word).strip()
        if draw.textbbox((0, 0), test, font=fnt)[2] <= max_width:
            line = test
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines or [""]

def gradient(draw, top, bottom):
    for y in range(H):
        t = y / max(1, H-1)
        c = tuple(round(top[i]*(1-t) + bottom[i]*t) for i in range(3))
        draw.line((0, y, W, y), fill=c)

def rounded(draw, box, fill, outline=None, width=1, radius=20):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)

def cloud(draw, x, y, scale=1, color="#fff0df"):
    draw.ellipse((x, y+18*scale, x+112*scale, y+62*scale), fill=color)
    draw.ellipse((x+25*scale, y, x+82*scale, y+55*scale), fill=color)
    draw.ellipse((x+63*scale, y+10*scale, x+140*scale, y+60*scale), fill=color)

def sun(draw, x=590, y=150, r=62):
    draw.ellipse((x-r, y-r, x+r, y+r), fill="#ffe9a8")
    draw.ellipse((x-r+12, y-r+12, x+r-12, y+r-12), fill="#fff1c5")

def draw_person(d, x, y, scale=1.0, shirt="#f7f3e9", pants="#28232b",
                hair="#211a20", skin="#fffaf4", pose="stand", mood="neutral",
                old=False, facing=1, talking=False, gesture=0):
    """Reference-inspired 2D character: oversized pale face, tiny torso, thin limbs."""
    s=scale; ink="#17151a"
    # thin legs and tiny oval shoes
    leg_y=y+188*s
    sway=(8*s if pose=="walk" else 0) + (gesture%2)*3*s
    d.line((x-10*s, y+122*s, x-19*s-sway, leg_y), fill=ink, width=max(3,int(5*s)))
    d.line((x+10*s, y+122*s, x+19*s+sway, leg_y), fill=ink, width=max(3,int(5*s)))
    d.ellipse((x-32*s-sway,leg_y-4*s,x-8*s-sway,leg_y+7*s),fill=ink)
    d.ellipse((x+8*s+sway,leg_y-4*s,x+32*s+sway,leg_y+7*s),fill=ink)
    # narrow shirt/body, simple collar and buttons
    d.rounded_rectangle((x-17*s,y+47*s,x+17*s,y+132*s),radius=max(5,int(7*s)),
                        fill=shirt,outline=ink,width=max(2,int(3*s)))
    d.line((x,y+48*s,x,y+127*s),fill="#d4c9b8",width=max(1,int(2*s)))
    d.ellipse((x-2*s,y+72*s,x+2*s,y+76*s),fill=ink)
    d.ellipse((x-2*s,y+95*s,x+2*s,y+99*s),fill=ink)
    # thin arms; pose/gesture alternates between cuts to suggest talking/action
    if pose=="point" or gesture==1:
        d.line((x-15*s,y+62*s,x-37*s,y+111*s),fill=ink,width=max(3,int(5*s)))
        d.line((x+15*s,y+62*s,x+54*s,y+35*s),fill=ink,width=max(3,int(5*s)))
        d.ellipse((x+49*s,y+29*s,x+59*s,y+39*s),fill=skin,outline=ink,width=max(1,int(2*s)))
    elif pose=="hold" or gesture==2:
        d.line((x-15*s,y+62*s,x-42*s,y+104*s),fill=ink,width=max(3,int(5*s)))
        d.line((x+15*s,y+62*s,x+39*s,y+104*s),fill=ink,width=max(3,int(5*s)))
    else:
        d.line((x-15*s,y+62*s,x-37*s,y+105*s),fill=ink,width=max(3,int(5*s)))
        d.line((x+15*s,y+62*s,x+37*s,y+105*s),fill=ink,width=max(3,int(5*s)))
    # large white round head with clean thick outline
    hx,hy=x,y+2*s
    d.ellipse((hx-48*s,hy-53*s,hx+48*s,hy+55*s),fill=skin,outline=ink,width=max(3,int(4*s)))
    # short dark hair cap, like the reference animation
    if not old:
        d.pieslice((hx-49*s,hy-59*s,hx+49*s,hy+32*s),180,360,fill=hair)
        d.polygon([(hx-45*s,hy-19*s),(hx-33*s,hy-51*s),(hx-5*s,hy-61*s),
                   (hx+30*s,hy-48*s),(hx+46*s,hy-18*s)],fill=hair)
    else:
        d.arc((hx-46*s,hy-56*s,hx+46*s,hy+25*s),180,360,fill="#c9c4bd",width=max(4,int(8*s)))
    # brows and expressive eyes
    if mood in ("angry","stern"):
        d.line((hx-28*s,hy-10*s,hx-11*s,hy-15*s),fill=ink,width=max(2,int(4*s)))
        d.line((hx+11*s,hy-15*s,hx+28*s,hy-10*s),fill=ink,width=max(2,int(4*s)))
    elif mood in ("sad","cry"):
        d.line((hx-28*s,hy-14*s,hx-11*s,hy-9*s),fill=ink,width=max(2,int(4*s)))
        d.line((hx+11*s,hy-9*s,hx+28*s,hy-14*s),fill=ink,width=max(2,int(4*s)))
    else:
        d.line((hx-28*s,hy-13*s,hx-11*s,hy-13*s),fill=ink,width=max(2,int(4*s)))
        d.line((hx+11*s,hy-13*s,hx+28*s,hy-13*s),fill=ink,width=max(2,int(4*s)))
    d.ellipse((hx-24*s,hy-5*s,hx-14*s,hy+7*s),fill=ink)
    d.ellipse((hx+14*s,hy-5*s,hx+24*s,hy+7*s),fill=ink)
    if talking:
        d.ellipse((hx-8*s,hy+23*s,hx+8*s,hy+40*s),fill="#6b2630",outline=ink,width=max(1,int(2*s)))
    elif mood in ("sad","cry"):
        d.arc((hx-15*s,hy+22*s,hx+15*s,hy+46*s),190,350,fill="#6b2630",width=max(2,int(3*s)))
        if mood=="cry": d.ellipse((hx+27*s,hy+8*s,hx+33*s,hy+31*s),fill="#68c9ed")
    elif mood in ("angry","stern"):
        d.line((hx-10*s,hy+35*s,hx+10*s,hy+35*s),fill="#6b2630",width=max(2,int(3*s)))
    else:
        d.arc((hx-16*s,hy+18*s,hx+16*s,hy+46*s),0,180,fill="#6b2630",width=max(2,int(3*s)))

def draw_dog(d, x, y, s=1, lying=False):
    # friendly street dog with floppy ears and expressive eyes
    body="#b97845"; outline="#38271f"
    d.ellipse((x-70*s,y+25*s,x+75*s,y+100*s),fill=body,outline=outline,width=max(2,int(4*s)))
    d.ellipse((x-54*s,y-45*s,x+52*s,y+48*s),fill="#d08a52",outline=outline,width=max(2,int(4*s)))
    d.ellipse((x-62*s,y-40*s,x-28*s,y+18*s),fill="#70432d")
    d.ellipse((x+25*s,y-40*s,x+62*s,y+18*s),fill="#70432d")
    d.ellipse((x-26*s,y-7*s,x-14*s,y+7*s),fill="#1c1a1b")
    d.ellipse((x+14*s,y-7*s,x+26*s,y+7*s),fill="#1c1a1b")
    d.ellipse((x-8*s,y+13*s,x+8*s,y+27*s),fill="#211b1a")
    if lying:
        d.line((x-35*s,y+80*s,x-65*s,y+112*s),fill=body,width=max(7,int(14*s)))
    else:
        for dx in (-40,40):
            d.line((x+dx*s,y+70*s,x+(dx-8)*s,y+130*s),fill=body,width=max(7,int(14*s)))

def draw_car(d, x, y, s=1):
    rounded(d,(x,y+55*s,x+300*s,y+155*s),"#c52c37","#5b1720",4,24)
    d.polygon([(x+45*s,y+58*s),(x+95*s,y+3*s),(x+230*s,y+3*s),(x+275*s,y+58*s)],
              fill="#e24a4f",outline="#5b1720")
    d.polygon([(x+110*s,y+12*s),(x+210*s,y+12*s),(x+247*s,y+52*s),(x+80*s,y+52*s)],
              fill="#9fd5e4",outline="#5b1720")
    for xx in (x+55*s,x+225*s):
        d.ellipse((xx,y+125*s,xx+58*s,y+183*s),fill="#20232b",outline="#b7c2c8",width=5)
        d.ellipse((xx+17*s,y+142*s,xx+41*s,y+166*s),fill="#b7c2c8")

def draw_pot(d,x,y,s=1):
    d.polygon([(x-34*s,y),(x+34*s,y),(x+26*s,y+58*s),(x-26*s,y+58*s)],
              fill="#c8794e",outline="#603c2d")
    d.ellipse((x-38*s,y-8*s,x+38*s,y+12*s),fill="#e6a078",outline="#603c2d",width=3)
    d.ellipse((x-27*s,y-4*s,x+27*s,y+5*s),fill="#684532")

def scene_background(d, kind, idx):
    if kind in ("room","office"):
        gradient(d,(67,91,139),(226,173,125))
        d.rectangle((0,760,W,H),fill="#b97d54")
        d.polygon([(0,760),(W,760),(W,800),(0,800)],fill="#e4c89b")
        for x in (50,250,475,650):
            d.rectangle((x,210,x+95,520),fill="#a8d3e0",outline="#5b657c",width=8)
            d.line((x+47,210,x+47,520),fill="#5b657c",width=5)
            d.line((x,360,x+95,360),fill="#5b657c",width=5)
        d.rectangle((0,650,W,680),fill="#6d4737")
    elif kind in ("market","street","road"):
        gradient(d,(255,174,103),(246,215,165))
        sun(d,590,145,65)
        # warm distant buildings
        for x,ww,hh,col in [(0,160,410,"#b66d4c"),(155,155,330,"#d18a59"),
                            (510,210,390,"#a75d4c")]:
            d.rectangle((x,650-hh,x+ww,650),fill=col,outline="#794637",width=4)
            for wx in range(x+18,x+ww-10,38):
                for wy in range(300,620,55):
                    d.rectangle((wx,wy,wx+17,wy+23),fill="#f7d58b")
        d.rectangle((0,790,W,H),fill="#b98d66")
        d.polygon([(0,790),(W,790),(W,930),(0,930)],fill="#d7b58a")
        for x in range(-20,W,160):
            d.rounded_rectangle((x,1040,x+75,1050),radius=5,fill="#fff1d4")
    elif kind in ("park","village","garden"):
        gradient(d,(117,177,211),(248,208,151))
        sun(d,570,145,58)
        d.rectangle((0,810,W,H),fill="#71915b")
        for x,y,s in [(30,560,1.1),(550,560,1.25),(410,650,.8),(200,630,.8)]:
            d.rectangle((x+35*s,y+75*s,x+52*s,y+260*s),fill="#765039")
            d.ellipse((x-15*s,y-20*s,x+120*s,y+110*s),fill="#34734b")
            d.ellipse((x+20*s,y-65*s,x+150*s,y+65*s),fill="#4d8b58")
        d.rectangle((0,1010,W,1040),fill="#c7a77a")
    else:
        gradient(d,(72,118,160),(239,190,139))
        sun(d,580,150,58)
        d.rectangle((0,800,W,H),fill="#788c70")
        cloud(d,70,190,.8); cloud(d,430,270,.6)

def choose_kind(desc):
    t = desc.lower()
    if any(k in t for k in ("office","दफ्तर","ऑफिस","कमरा","घर","दरवाजा","स्कूल")): return "room"
    if any(k in t for k in ("बाजार","दुकान","सड़क","धूप","कार","गाड़ी","road","street")): return "market"
    if any(k in t for k in ("पेड़","बगीचा","गांव","गाँव","जंगल","park","village")): return "park"
    return "outdoor"

def make_scene(scene, idx, total, caption, shot=0):
    desc = str(scene.get("description",""))
    kind = choose_kind(desc)
    img = Image.new("RGB",(W,H),(35,40,55))
    d = ImageDraw.Draw(img)
    scene_background(d,kind,idx)
    # Scene props and character staging follow the scene description.
    has_dog = any(k in desc for k in ("कुत्ता","dog","जानवर","बेजुबान"))
    has_car = any(k in desc for k in ("कार","गाड़ी","सेठ","अमीर"))
    has_water = any(k in desc for k in ("पानी","प्यास","प्यासा"))
    has_pot = any(k in desc for k in ("बर्तन","मिट्टी","कटोरा","कुल्हड़"))
    is_old = any(k in desc for k in ("बुजुर्ग","बूढ़े","काका","दादा","दादी","माता"))
    is_conflict = any(k in desc for k in ("लात","गुस्सा","रोक","ताना","झगड़ा"))
    # Camera shot variation: wide, medium, close-up.
    if shot % 3 == 0:
        scale, old_x, young_x = 1.05, 205, 505
    elif shot % 3 == 1:
        scale, old_x, young_x = 1.22, 170, 520
    else:
        scale, old_x, young_x = 1.42, 145, 545
    if kind == "market":
        if has_car: draw_car(d,330,710,.95 if shot%2==0 else .78)
        if has_pot:
            for px,py in [(75,900),(150,930),(235,895),(285,945)]:
                draw_pot(d,px,py,.9)
    if has_dog:
        draw_dog(d, 445 if shot%2==0 else 500, 875 if shot%2==0 else 930,
                 .95 if shot%2==0 else 1.15, lying=("गिर" in desc or "निढाल" in desc))
    # Main character(s)
    mood = "angry" if is_conflict and idx in (1,2,3) else ("sad" if "पश्चाताप" in desc else "neutral")
    if is_old:
        draw_person(d,old_x,550,scale,shirt="#f4eee2",pants="#24212a",old=True,
                    pose="hold" if has_water else "stand",mood="smile" if has_water and idx>=3 else mood,
                    talking=(shot%2==1),gesture=shot%3)
    else:
        draw_person(d,old_x,550,scale,shirt="#e9e3d8",pants="#24212a",pose="walk",mood=mood,
                    talking=(shot%2==1),gesture=shot%3)
    if has_car or "व्यक्ति" in desc or "सेठ" in desc or "अमीर" in desc:
        draw_person(d,young_x,545,scale*.92,shirt="#303b55",pants="#1e2634",
                    hair="#211a20",pose="point" if is_conflict else "stand",
                    mood="angry" if is_conflict else ("sad" if idx>=5 else "neutral"),
                    talking=(shot%2==0),gesture=shot%3)
    # Special visual cue for water / kindness / emotion.
    if has_water:
        d.ellipse((old_x-22,900,old_x+22,916),fill="#8bd7ef")
        d.arc((old_x-28,884,old_x+28,922),0,180,fill="#fff1d4",width=3)
    if idx == total-1:
        d.ellipse((530,260,640,370),fill="#ffe7a4",outline="#b77b42",width=4)
        d.text((552,278),"♥",font=font(54,True),fill="#d44b4b")
    # vignette
    shade = Image.new("RGB",(W,H),(13,17,29))
    mask = Image.new("L",(W,H),0); md=ImageDraw.Draw(mask)
    for n in range(0,160,5):
        md.rectangle((n,n,W-n,H-n),outline=min(75,int((160-n)*.4)),width=5)
    img = Image.composite(shade,img,mask.filter(ImageFilter.GaussianBlur(25)))
    d = ImageDraw.Draw(img)
    # Small scene marker and bold lower subtitles, similar to the supplied reference.
    rounded(d,(24,38,245,91),"#17202b",None,1,13)
    d.text((40,49),f"दृश्य {idx+1}/{total}",font=font(22,True),fill="#f8d77a")
    lines=text_lines(d,caption,font(27,True),650)[:2]
    y=1112 if len(lines)==1 else 1082
    for line in lines:
        box=d.textbbox((0,0),line,font=font(27,True))
        d.text(((W-(box[2]-box[0]))//2,y),line,font=font(27,True),
               fill="#ffffff",stroke_width=3,stroke_fill="#17151a")
        y+=42
    return img

def split_sentences(text):
    parts=[x.strip() for x in re.split(r'(?<=[।!?])\s+',text.strip()) if x.strip()]
    return parts or [text.strip()]

def group_sentences(text,n):
    parts=split_sentences(text)
    if len(parts)>=n:
        groups=[]
        for i in range(n):
            a=round(i*len(parts)/n); b=round((i+1)*len(parts)/n)
            groups.append(" ".join(parts[a:b]))
        return groups
    words=text.split()
    return [" ".join(words[round(i*len(words)/n):round((i+1)*len(words)/n)]) for i in range(n)]

async def make_voice(text, voice=None):
    import edge_tts
    voice = voice or os.getenv("TTS_VOICE","hi-IN-SwaraNeural")
    rate = os.getenv("TTS_RATE","-4%")
    pitch = os.getenv("TTS_PITCH","+0Hz")
    await edge_tts.Communicate(text=text,voice=voice,rate=rate,pitch=pitch).save(str(VOICE_FILE))

def media_duration(path):
    out=subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
        "-of","default=noprint_wrappers=1:nokey=1",str(path)])
    return float(out.decode().strip())

def make_music(seconds):
    # Original soft cinematic bed: layered low sine tones with a gentle pulse.
    sr=44100
    notes=[196.00,246.94,293.66,174.61,220.00,261.63,164.81,196.00]
    inputs=[]
    for f in notes:
        inputs += ["-f","lavfi","-i",f"sine=frequency={f}:sample_rate={sr}:duration={seconds+1}"]
    filters=[]
    labels=[]
    for i in range(len(notes)):
        lab=f"m{i}"
        filters.append(f"[{i}:a]volume=0.018,afade=t=in:st=0:d=2,afade=t=out:st={max(0,seconds-2)}:d=2[{lab}]")
        labels.append(f"[{lab}]")
    filters.append("".join(labels)+f"amix=inputs={len(notes)}:normalize=0,lowpass=f=1100,volume=1.5[out]")
    run(["ffmpeg","-y",*inputs,"-filter_complex",";".join(filters),"-map","[out]","-t",seconds,
         "-ac","2",str(MUSIC_FILE)])

def make_sfx(seconds, events):
    """Create one stereo WAV with short synthetic effects placed on the narration timeline."""
    sr=44100
    count=int(seconds*sr)
    buf=[0.0]*count
    rng=random.Random(88)
    for when, kind in events:
        start=max(0,int(when*sr))
        dur={"whoosh":.55,"step":.22,"impact":.35,"water":1.0,"dog":.65,"car":.8,"chime":.7}.get(kind,.4)
        length=min(int(dur*sr),count-start)
        if length<=0: continue
        phase=rng.random()*6.28
        for j in range(length):
            t=j/sr
            fade=min(1,j/(sr*.04),max(0,(length-j)/(sr*.12)))
            if kind=="whoosh":
                noise=rng.uniform(-1,1)
                val=noise*(.22+.2*math.sin(math.pi*j/length))
            elif kind=="step":
                val=(math.sin(2*math.pi*78*t)+.4*math.sin(2*math.pi*130*t))*math.exp(-8*t)*.25
            elif kind=="impact":
                val=(math.sin(2*math.pi*55*t)+.3*math.sin(2*math.pi*95*t))*math.exp(-6*t)*.45
            elif kind=="water":
                val=(rng.uniform(-1,1)*.16+math.sin(2*math.pi*850*t)*.04)
            elif kind=="dog":
                val=(math.sin(2*math.pi*(330-130*t)*t)+.25*math.sin(2*math.pi*510*t))*math.exp(-2*t)*.22
            elif kind=="car":
                val=math.sin(2*math.pi*(100+220*t)*t)*(.15+.1*math.sin(math.pi*j/length))
            else:
                val=(math.sin(2*math.pi*660*t)+.5*math.sin(2*math.pi*990*t))*math.exp(-2*t)*.18
            buf[start+j]+=val*fade
    with wave.open(str(SFX_FILE),"wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        raw=bytearray()
        for v in buf:
            raw.extend(struct.pack("<h",int(max(-1,min(1,v))*32767*.7)))
        wf.writeframes(raw)

def detect_events(text, scene_times):
    events=[]
    for i,(start,desc) in enumerate(scene_times):
        t=desc.lower()
        events.append((max(0,start-.15),"whoosh"))
        if any(k in t for k in ("चल","आया","दौड़","walk","आगे बढ़")): events.append((start+.35,"step"))
        if any(k in t for k in ("कार","गाड़ी","रुकी","सेठ","vehicle")): events.append((start+.25,"car"))
        if any(k in t for k in ("कुत्ता","dog","भौं","जानवर")): events.append((start+.7,"dog"))
        if any(k in t for k in ("पानी","प्यास","पीता","कटोरा")): events.append((start+1.0,"water"))
        if any(k in t for k in ("लात","रोक","ताना","गुस्सा","झुक")): events.append((start+.5,"impact"))
        if i==len(scene_times)-1: events.append((start+1.0,"chime"))
    return events

def make_clips(story, total_audio):
    scenes=story.get("scenes") or []
    narration=story.get("narration","").strip()
    captions=group_sentences(narration,len(scenes))
    weights=[max(1,len(x.split())) for x in captions]
    total=sum(weights)
    secs=[total_audio*w/total for w in weights]
    clips=[]; timeline=[]; elapsed=0; clip_no=0
    for i,(scene,caption,sec) in enumerate(zip(scenes,captions,secs)):
        # Three editorial framings per scene: wide, medium and close-up.
        # Gesture and mouth state vary between cuts so dialogue feels less static.
        shot_parts=[sec*.38,sec*.34,sec*.28]
        for variant,part in enumerate(shot_parts):
            img=make_scene(scene,i,len(scenes),caption,shot=i*3+variant)
            img_path=TMP/f"scene_{i:03d}_{variant}.png"; img.save(img_path)
            clip_path=TMP/f"clip_{clip_no:03d}.mp4"
            frames=max(1,math.ceil(part*FPS))
            if variant==0:
                zoom="min(zoom+0.0010,1.16)"
                x="iw/2-(iw/zoom/2)+12*sin(on/15)"
            elif variant==1:
                zoom="if(eq(on,0),1.12,min(zoom+0.00035,1.20))"
                x="iw/2-(iw/zoom/2)-10*sin(on/17)"
            else:
                zoom="if(eq(on,0),1.20,max(zoom-0.00045,1.08))"
                x="iw/2-(iw/zoom/2)+8*sin(on/19)"
            vf=(f"zoompan=z='{zoom}':x='{x}':y='ih/2-(ih/zoom/2)+8*sin(on/21)':"
                f"d={frames}:s={W}x{H}:fps={FPS},"
                f"eq=contrast=1.08:saturation=1.18:brightness=0.015,"
                f"fade=t=in:st=0:d=0.12,fade=t=out:st={max(0,part-.12)}:d=0.12,format=yuv420p")
            run(["ffmpeg","-y","-loop","1","-i",img_path,"-t",part,"-vf",vf,"-an",
                 "-c:v","libx264","-preset","veryfast","-crf","18","-pix_fm
