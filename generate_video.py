#!/usr/bin/env python3
# Cinematic 2D YouTube Shorts generator
# Requires: ffmpeg, ffprobe, Pillow, edge-tts
import os, sys, json, math, random, asyncio, subprocess, textwrap, re, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 720, 1280, 24
BASE = Path(__file__).resolve().parent
OUT = BASE / "output"
TMP = OUT / "video_temp"
STORY_FILE = OUT / "story.json"
VOICE_FILE = OUT / "voice.mp3"
MUSIC_FILE = OUT / "background_music.wav"
FINAL_FILE = OUT / "youtube-short.mp4"
TMP.mkdir(parents=True, exist_ok=True)
random.seed(12)

def run(cmd):
    subprocess.run([str(x) for x in cmd], check=True)

def have(name):
    return shutil.which(name) is not None

def font(size, bold=False):
    paths = ([
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    ] if bold else [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ])
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def wrap_text(draw, text, fnt, max_width):
    words = str(text).split()
    lines, line = [], ""
    for word in words:
        trial = (line + " " + word).strip()
        if draw.textbbox((0,0), trial, font=fnt)[2] <= max_width:
            line = trial
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines

def gradient(draw, top, bottom):
    for y in range(H):
        t = y / H
        c = tuple(int(top[i]*(1-t)+bottom[i]*t) for i in range(3))
        draw.line((0,y,W,y), fill=c)

def cloud(draw,x,y,s=1):
    col="#fff5e9"
    draw.ellipse((x,y,x+100*s,y+48*s),fill=col)
    draw.ellipse((x+30*s,y-24*s,x+95*s,y+42*s),fill=col)
    draw.ellipse((x+65*s,y-10*s,x+135*s,y+45*s),fill=col)

def person(draw, x, y, scale=1, shirt="#2476bd", pants="#26344a",
           skin="#b97850", hair="#29201c", pose="stand", old=False, face="neutral"):
    # x,y = head centre; proportions are deliberately consistent between scenes
    s=scale
    # legs
    if pose == "walk":
        draw.line((x-18*s,y+150*s,x-39*s,y+238*s),fill=pants,width=max(8,int(22*s)))
        draw.line((x+18*s,y+150*s,x+49*s,y+225*s),fill=pants,width=max(8,int(22*s)))
        draw.ellipse((x-60*s,y+226*s,x-20*s,y+245*s),fill="#1c202b")
        draw.ellipse((x+30*s,y+216*s,x+72*s,y+235*s),fill="#1c202b")
    else:
        draw.line((x-18*s,y+150*s,x-25*s,y+240*s),fill=pants,width=max(8,int(22*s)))
        draw.line((x+18*s,y+150*s,x+25*s,y+240*s),fill=pants,width=max(8,int(22*s)))
        draw.ellipse((x-48*s,y+229*s,x-7*s,y+248*s),fill="#1c202b")
        draw.ellipse((x+7*s,y+229*s,x+48*s,y+248*s),fill="#1c202b")
    # torso
    draw.rounded_rectangle((x-48*s,y+52*s,x+48*s,y+170*s),radius=int(18*s),fill=shirt,outline="#172536",width=max(1,int(3*s)))
    # neck and head
    draw.rectangle((x-12*s,y+38*s,x+12*s,y+65*s),fill=skin)
    draw.ellipse((x-43*s,y-38*s,x+43*s,y+55*s),fill=skin,outline="#5b382b",width=max(1,int(3*s)))
    # ears
    draw.ellipse((x-50*s,y-2*s,x-35*s,y+20*s),fill=skin)
    draw.ellipse((x+35*s,y-2*s,x+50*s,y+20*s),fill=skin)
    # hair
    if old:
        draw.pieslice((x-45*s,y-48*s,x+45*s,y+25*s),180,360,fill="#d7d2c8")
        draw.arc((x-45*s,y-42*s,x+45*s,y+28*s),180,360,fill="#77736d",width=max(2,int(6*s)))
        # moustache
        draw.arc((x-19*s,y+13*s,x+19*s,y+32*s),0,180,fill="#77736d",width=max(2,int(4*s)))
    else:
        draw.pieslice((x-45*s,y-48*s,x+45*s,y+23*s),180,360,fill=hair)
        draw.polygon([(x-42*s,y-12*s),(x-26*s,y-45*s),(x-2*s,y-53*s),(x+18*s,y-42*s),(x+42*s,y-20*s),(x+35*s,y-2*s),(x-40*s,y+1*s)],fill=hair)
    # eyes, eyebrows and expression
    ey=y+1*s
    if face=="angry":
        draw.line((x-27*s,ey-12*s,x-10*s,ey-6*s),fill="#34211b",width=max(2,int(4*s)))
        draw.line((x+10*s,ey-6*s,x+27*s,ey-12*s),fill="#34211b",width=max(2,int(4*s)))
    else:
        draw.line((x-27*s,ey-10*s,x-10*s,ey-10*s),fill="#34211b",width=max(2,int(3*s)))
        draw.line((x+10*s,ey-10*s,x+27*s,ey-10*s),fill="#34211b",width=max(2,int(3*s)))
    draw.ellipse((x-25*s,ey-4*s,x-14*s,ey+8*s),fill="#fff")
    draw.ellipse((x+14*s,ey-4*s,x+25*s,ey+8*s),fill="#fff")
    draw.ellipse((x-21*s,ey-1*s,x-16*s,ey+6*s),fill="#191919")
    draw.ellipse((x+16*s,ey-1*s,x+21*s,ey+6*s),fill="#191919")
    if face in ("sad","cry"):
        draw.arc((x-15*s,y+22*s,x+15*s,y+45*s),190,350,fill="#6b2828",width=max(2,int(3*s)))
        if face=="cry":
            draw.ellipse((x+22*s,y+12*s,x+28*s,y+32*s),fill="#6bc8ff")
    elif face=="angry":
        draw.line((x-12*s,y+32*s,x+12*s,y+32*s),fill="#6b2828",width=max(2,int(4*s)))
    else:
        draw.arc((x-15*s,y+18*s,x+15*s,y+43*s),0,180,fill="#6b2828",width=max(2,int(3*s)))
    # arms
    if pose=="point":
        draw.line((x-40*s,y+75*s,x-85*s,y+135*s),fill=skin,width=max(8,int(17*s)))
        draw.line((x+40*s,y+75*s,x+105*s,y+48*s),fill=skin,width=max(8,int(17*s)))
        draw.ellipse((x+95*s,y+38*s,x+116*s,y+58*s),fill=skin)
    elif pose=="hold":
        draw.line((x-40*s,y+75*s,x-75*s,y+132*s),fill=skin,width=max(8,int(17*s)))
        draw.line((x+40*s,y+75*s,x+72*s,y+130*s),fill=skin,width=max(8,int(17*s)))
    else:
        draw.line((x-40*s,y+75*s,x-76*s,y+143*s),fill=skin,width=max(8,int(17*s)))
        draw.line((x+40*s,y+75*s,x+76*s,y+143*s),fill=skin,width=max(8,int(17*s)))

def draw_car(draw,x,y,s=1):
    draw.rounded_rectangle((x,y+45*s,x+300*s,y+135*s),radius=int(25*s),fill="#b51f2e",outline="#52141b",width=max(2,int(4*s)))
    draw.polygon([(x+55*s,y+45*s),(x+105*s,y),(x+225*s,y),(x+270*s,y+45*s)],fill="#d83a43",outline="#52141b")
    draw.polygon([(x+115*s,y+8*s),(x+205*s,y+8*s),(x+245*s,y+42*s),(x+85*s,y+42*s)],fill="#a9d7e8")
    for xx in (x+60*s,x+235*s):
        draw.ellipse((xx,y+105*s,xx+55*s,y+160*s),fill="#20232b",outline="#aab2bd",width=max(2,int(5*s)))
        draw.ellipse((xx+15*s,y+120*s,xx+40*s,y+145*s),fill="#aab2bd")

def draw_clock(draw,x,y,s=1):
    draw.ellipse((x-52*s,y-52*s,x+52*s,y+52*s),fill="#d4a83d",outline="#704d12",width=max(3,int(6*s)))
    draw.ellipse((x-40*s,y-40*s,x+40*s,y+40*s),fill="#f8e6b1",outline="#9b7529",width=max(2,int(3*s)))
    draw.line((x,y,x,y-27*s),fill="#322b22",width=max(2,int(4*s)))
    draw.line((x,y,x+24*s,y+12*s),fill="#322b22",width=max(2,int(4*s)))
    draw.ellipse((x-5*s,y-5*s,x+5*s,y+5*s),fill="#322b22")
    # tiny framed mother portrait on back shown as a small inset
    draw.rounded_rectangle((x-24*s,y+62*s,x+24*s,y+112*s),radius=5,fill="#e8d2a3",outline="#805b28",width=3)
    draw.ellipse((x-10*s,y+68*s,x+10*s,y+88*s),fill="#b97850")
    draw.arc((x-16*s,y+80*s,x+16*s,y+110*s),180,360,fill="#8a3b35",width=5)

def make_scene(scene, idx, total, caption):
    img=Image.new("RGB",(W,H),(30,40,60))
    d=ImageDraw.Draw(img)
    # Cinematic sunset palette, with varied locations per scene
    if idx in (0,1,2):
        gradient(d,(95,155,205),(246,188,128))
        d.ellipse((530,110,650,230),fill="#ffe6a1")
        cloud(d,70,160,.8); cloud(d,430,260,.6)
        # distant city skyline
        for x,bh in [(0,350),(90,430),(190,310),(520,380),(620,300)]:
            d.rectangle((x,650-bh//3,x+105,820),fill="#657b8c",outline="#465766",width=3)
            for wx in range(x+15,x+90,32):
                for wy in range(680-bh//3,790,40):
                    d.rectangle((wx,wy,wx+13,wy+18),fill="#f6d78b")
        d.rectangle((0,820,W,H),fill="#6b7376")
        d.polygon([(0,820),(W,820),(W,900),(0,900)],fill="#d5c4a4")
        # road markings
        for x in range(-20,W,170): d.rounded_rectangle((x,1035,x+90,1048),radius=5,fill="#f5e9c7")
        draw_car(d,65,700,1.45)
    else:
        gradient(d,(69,111,151),(238,178,125))
        d.ellipse((510,100,625,215),fill="#ffdda0")
        cloud(d,100,180,.7)
        d.rectangle((0,800,W,H),fill="#7a8c68")
        # park trees
        for x,y,s in [(50,590,1.2),(620,570,1.1),(520,670,.8),(180,680,.7)]:
            d.rectangle((x+35*s,y+90*s,x+55*s,y+250*s),fill="#684a36")
            d.ellipse((x,y,x+125*s,y+135*s),fill="#315f49")
            d.ellipse((x+30*s,y-35*s,x+145*s,y+95*s),fill="#3e7652")
        d.rectangle((0,980,W,1000),fill="#d6c49a")
    # scene-specific staging
    if idx==0:
        person(d,500,570,1.25,shirt="#172c4c",pants="#202b40",pose="walk",face="neutral")
        d.text((58,890),"AMIT",font=font(24,True),fill="#fff1d2",stroke_width=2,stroke_fill="#343b43")
    elif idx==1:
        person(d,500,570,1.2,shirt="#172c4c",pants="#202b40",pose="walk")
        person(d,160,610,1.0,shirt="#8a6a43",pants="#4c5147",old=True,pose="hold")
        draw_clock(d,350,910,1.0)
        d.ellipse((300,1030,400,1055),fill="#554b3d")
    elif idx==2:
        person(d,500,570,1.2,shirt="#172c4c",pants="#202b40",pose="point",face="angry")
        person(d,160,610,1.0,shirt="#8a6a43",pants="#4c5147",old=True,pose="hold",face="sad")
        d.text((360,880),"!",font=font(130,True),fill="#ffcf56",stroke_width=4,stroke_fill="#8c2e24")
    elif idx==3:
        person(d,180,570,1.05,shirt="#8a6a43",pants="#4c5147",old=True,pose="hold",face="sad")
        draw_clock(d,440,880,1.45)
        d.text((285,1070),"यादों की कीमत",font=font(34,True),fill="#fff1d2",stroke_width=2,stroke_fill="#443322")
    elif idx==4:
        person(d,190,560,1.05,shirt="#8a6a43",pants="#4c5147",old=True,pose="hold",face="sad")
        person(d,510,560,1.15,shirt="#172c4c",pants="#202b40",pose="hold",face="sad")
        draw_clock(d,355,900,.9)
    else:
        person(d,190,560,1.0,shirt="#8a6a43",pants="#4c5147",old=True,pose="hold",face="sad")
        person(d,500,555,1.2,shirt="#172c4c",pants="#202b40",pose="hold",face="cry")
        draw_clock(d,350,890,.8)
        d.ellipse((430,630,560,690),outline="#e8d2a3",width=4)
    # cinematic vignette and title strip
    overlay=Image.new("L",(W,H),0); od=ImageDraw.Draw(overlay)
    for i in range(0,170,5):
        od.rectangle((i,i,W-i,H-i),outline=min(105,int((170-i)*.48)),width=5)
    shade=Image.new("RGB",(W,H),(10,13,25))
    img=Image.composite(shade,img,overlay.filter(ImageFilter.GaussianBlur(22)))
    d=ImageDraw.Draw(img)
    # top scene tag
    d.rounded_rectangle((34,48,280,105),radius=22,fill="#172536")
    d.text((55,60),f"कहानी • दृश्य {idx+1}/{total}",font=font(25,True),fill="#ffe4a8")
    # bottom caption plate
    d.rounded_rectangle((32,1060,688,1225),radius=28,fill="#101923",outline="#e6bd6b",width=3)
    lines=wrap_text(d,caption,font(28,True),590)[:3]
    yy=1080
    for line in lines:
        box=d.textbbox((0,0),line,font=font(28,True))
        d.text(((W-(box[2]-box[0]))//2,yy),line,font=font(28,True),fill="#fff7e9",stroke_width=1,stroke_fill="#172536")
        yy+=42
    return img

def split_narration(text, n):
    # Split at sentence boundaries, then balance if there are fewer sentences than scenes.
    parts=[p.strip() for p in re.split(r'(?<=[।!?])\s+',text.strip()) if p.strip()]
    if len(parts)>=n:
        groups=[]
        for i in range(n):
            a=round(i*len(parts)/n); b=round((i+1)*len(parts)/n)
            groups.append(" ".join(parts[a:b]))
        return groups
    words=text.split()
    return [" ".join(words[round(i*len(words)/n):round((i+1)*len(words)/n)]) for i in range(n)]

async def make_voice(text):
    import edge_tts
    communicate=edge_tts.Communicate(text=text,voice="hi-IN-SwaraNeural",rate="-3%",pitch="-1Hz")
    await communicate.save(str(VOICE_FILE))

def duration(path):
    out=subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)])
    return float(out.decode().strip())

def make_music(seconds):
    # Soft, original ambient instrumental bed synthesized locally (no copyrighted song).
    # Gentle chord tones, low volume under narration.
    sample_rate=44100
    notes=[220.00,261.63,329.63,196.00,246.94,293.66,174.61,220.00,261.63]
    inputs=[]
    for i,freq in enumerate(notes):
        inputs += ["-f","lavfi","-i",f"sine=frequency={freq}:sample_rate={sample_rate}:duration={seconds+1}"]
    filters=[]
    labels=[]
    for i in range(len(notes)):
        label=f"a{i}"
        filters.append(f"[{i}:a]volume=0.025,afade=t=in:st=0:d=2,afade=t=out:st={max(0,seconds-2)}:d=2[{label}]")
        labels.append(f"[{label}]")
    filters.append("".join(labels)+f"amix=inputs={len(notes)}:normalize=0,lowpass=f=900,volume=0.55[out]")
    run(["ffmpeg","-y",*inputs,"-filter_complex",";".join(filters),"-map","[out]","-t",seconds,"-ac","2",str(MUSIC_FILE)])

def create_video(story):
    scenes=story.get("scenes") or []
    narration=(story.get("narration") or "").strip()
    if not scenes or not narration: raise ValueError("story.json must contain scenes and narration")
    if not have("ffmpeg") or not have("ffprobe"): raise RuntimeError("FFmpeg/FFprobe are required")
    try:
        import edge_tts  # noqa
    except ImportError:
        run([sys.executable,"-m","pip","install","--quiet","edge-tts","pillow"])
    asyncio.run(make_voice(narration))
    total_audio=duration(VOICE_FILE)
    chunks=split_narration(narration,len(scenes))
    # Slightly longer scene durations around the total narration; all scenes fill the voice track.
    weights=[max(1,len(x.split())) for x in chunks]
    total_weight=sum(weights)
    durations=[total_audio*w/total_weight for w in weights]
    clips=[]
    for i,(scene,caption,sec) in enumerate(zip(scenes,chunks,durations)):
        image=make_scene(scene,i,len(scenes),scene.get("description") or caption)
        img_path=TMP/f"scene_{i:03d}.png"; image.save(img_path)
        clip_path=TMP/f"clip_{i:03d}.mp4"
        frames=max(1,math.ceil(sec*FPS))
        # Alternate slow push-in / pull-out and horizontal drift for more cinematic motion.
        if i%2==0:
            zoom="min(zoom+0.00065,1.075)"
            x="iw/2-(iw/zoom/2)+12*sin(on/22)"
        else:
            zoom="if(eq(on,0),1.07,max(zoom-0.00048,1.0))"
            x="iw/2-(iw/zoom/2)-10*sin(on/25)"
        vf=f"zoompan=z='{zoom}':x='{x}':y='ih/2-(ih/zoom/2)+7*sin(on/28)':d={frames}:s={W}x{H}:fps={FPS},fade=t=in:st=0:d=0.45,fade=t=out:st={max(0,sec-0.45)}:d=0.45,format=yuv420p"
        run(["ffmpeg","-y","-loop","1","-i",img_path,"-t",sec,"-vf",vf,"-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",clip_path])
        clips.append(clip_path)
    # Concatenate with consistent encoding
    listfile=TMP/"clips.txt"
    listfile.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips),encoding="utf-8")
    silent=TMP/"silent.mp4"
    run(["ffmpeg","-y","-f","concat","-safe","0","-i",listfile,"-c","copy",silent])
    make_music(total_audio)
    # Mix narration with quiet original ambient music; narration remains dominant.
    run(["ffmpeg","-y","-i",silent,"-i",VOICE_FILE,"-i",MUSIC_FILE,
         "-filter_complex","[1:a]volume=1.0[voice];[2:a]volume=0.22[music];[voice][music]amix=inputs=2:duration=first:dropout_transition=2[a]",
         "-map","0:v:0","-map","[a]","-c:v","copy","-c:a","aac","-b:a","192k",
         "-shortest","-movflags","+faststart",FINAL_FILE])
    print("SUCCESS: Cinematic 2D short generated:",FINAL_FILE)
    print("Duration:",round(duration(FINAL_FILE),1),"seconds")

if __name__=="__main__":
    print("Starting Cinematic 2D Story Generator...")
    if not STORY_FILE.exists(): raise FileNotFoundError("output/story.json not found")
    create_video(json.loads(STORY_FILE.read_text(encoding="utf-8")))
