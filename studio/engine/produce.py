"""Offline animatic and Muse handoff for Sibling Story Studio.
Render is a blocking prototype, not final character art or lip-sync.
"""
import argparse, json, math, pathlib, shutil, subprocess, textwrap
from PIL import Image, ImageDraw, ImageFont

AGES=(1,4,8,12,16,21)
W,H=960,540
INK='#211c20'; SKIN='#eead6d'; ORANGE='#b84724'; HAIR='#30211d'
FONT_PATH=pathlib.Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
def font(size):
    try: return ImageFont.truetype(str(FONT_PATH),size)
    except OSError: return ImageFont.load_default()

def load(path):
    return json.loads(pathlib.Path(path).read_text())

def validate(ep):
    if not ep.get('id') or not ep.get('title') or not ep.get('chapters'): raise ValueError('episode requires id, title, chapters')
    total=0; words=0
    for i,c in enumerate(ep['chapters']):
        if c['age'] not in AGES: raise ValueError(f'chapter {i}: invalid age')
        if not isinstance(c['seconds'],(int,float)) or c['seconds']<=0: raise ValueError(f'chapter {i}: invalid duration')
        for key in ('location','camera','action','prop','mood','narration'):
            if not isinstance(c.get(key),str) or not c[key].strip(): raise ValueError(f'chapter {i}: missing {key}')
        total+=c['seconds']; words+=len(c['narration'].split())
    if abs(total-ep['target_seconds'])>.01: raise ValueError('duration mismatch')
    if not 300<=total<=480: raise ValueError('episode duration outside 5–8 minutes')
    return {'seconds':total,'words':words,'estimated_wpm':round(words/total*60,1),'chapters':len(ep['chapters'])}

def timeline(ep):
    elapsed=0
    for c in ep['chapters']:
        yield elapsed,elapsed+c['seconds'],c
        elapsed+=c['seconds']

def cues(ep):
    for start,end,c in timeline(ep):
        words=c['narration'].split()
        chunks=[words[i:i+9] for i in range(0,len(words),9)]
        offset=0
        for chunk in chunks:
            a=start+(end-start)*offset/len(words)
            offset+=len(chunk)
            b=start+(end-start)*offset/len(words)
            yield a,b,' '.join(chunk)

def stamp(sec):
    ms=round(sec*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'

def prepare(ep,out):
    out.mkdir(parents=True,exist_ok=True)
    (out/'narration.txt').write_text('\n\n'.join(c['narration'] for c in ep['chapters'])+'\n')
    (out/'estimated.srt').write_text('\n\n'.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n{t}' for i,(a,b,t) in enumerate(cues(ep),1))+'\n')
    (out/'shot-plan.json').write_text(json.dumps([dict(c,start=a,end=b) for a,b,c in timeline(ep)],indent=2))
    (out/'voice-handoff.txt').write_text('Narrator is Adam: Kokoro am_adam at speed 0.88 via studio/engine/narrator.py against the local Kokoro server. It writes adam-narration.wav, timing.json, adam.srt and episode-retimed.json. Render the retimed episode with --audio adam-narration.wav. This estimated SRT is approximate until Adam timing replaces it.\n')
    (out/'report.json').write_text(json.dumps(validate(ep),indent=2))

def line(d,pts,fill=INK,width=4):
    d.line(pts,fill=fill,width=width,joint='curve')

def boy(d,x,ground,age,t,scale=1,pose=0):
    """Reusable age-scaled stylized puppet; normalized shape geometry, original."""
    base={1:90,4:145,8:190,12:235,16:270,21:300}[age]*scale
    r=base*(.27 if age<=4 else .20 if age<=12 else .17)
    body=base-r*2
    bob=math.sin(t*4)*3*scale
    top=ground-base+bob; cx=x; cy=top+r
    sw=max(2,round(3*scale)); torso_w=r*1.4
    heel=ground
    if age>1:
        hip=cy+r+body*.36
        for side in (-1,1):
            xx=cx+side*torso_w*.24
            d.rounded_rectangle((xx-10*scale,hip,xx+10*scale,heel-9*scale),radius=5*scale,fill='#33303a',outline=INK,width=sw)
            d.rounded_rectangle((xx-14*scale,heel-15*scale,xx+18*scale,heel),radius=6*scale,fill='#f8e8c7',outline=INK,width=sw)
        d.rounded_rectangle((cx-torso_w/2,cy+r*.9,cx+torso_w/2,hip),radius=10*scale,fill=ORANGE,outline=INK,width=sw)
        d.rectangle((cx+torso_w*.10,cy+r*1.15,cx+torso_w*.33,cy+r*1.25),fill='#f8e8c7')
        for side in (-1,1):
            shoulder=(cx+side*torso_w*.48,cy+r*1.12)
            hand=(cx+side*(torso_w*.78+pose*20*scale),cy+r*1.2+body*.22+side*math.sin(t*4)*8*scale-pose*20*scale)
            line(d,[shoulder,hand],INK,max(5,round(17*scale)))
            line(d,[shoulder,hand],ORANGE,max(3,round(11*scale)))
            d.ellipse((hand[0]-6*scale,hand[1]-6*scale,hand[0]+6*scale,hand[1]+6*scale),fill=SKIN,outline=INK,width=sw)
    else:
        d.ellipse((cx-r*.8,cy+r*.7,cx+r*.8,heel),fill=ORANGE,outline=INK,width=sw)
        for side in (-1,1):
            d.ellipse((cx+side*r*.7-12*scale,heel-17*scale,cx+side*r*.7+12*scale,heel),fill='#f8e8c7',outline=INK,width=sw)
    d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=SKIN,outline=INK,width=sw)
    d.ellipse((cx-r*1.12,cy+.01*r,cx-r*.65,cy+r*.64),fill=SKIN,outline=INK,width=sw)
    # Signature asymmetrical dark swoop
    d.polygon([(cx-r,cy-r*.25),(cx-r*.9,cy-r*.8),(cx-r*.48,cy-r*1.1),(cx-r*.62,cy-r*1.30),(cx-r*.12,cy-r*1.09),(cx+r*.24,cy-r*1.20),(cx+r*.72,cy-r*1.45),(cx+r*.97,cy-r*1.02),(cx+r*.83,cy-r*.60),(cx+r*.35,cy-r*.65),(cx-r*.50,cy-r*.48),(cx-r*.57,cy+r*.12)],fill=HAIR)
    for dx in (-.25,.48):
        ex=cx+dx*r
        eyeheight=r*(.055 if int(t*2)%13==0 else .33)
        d.ellipse((ex-r*.23,cy-eyeheight,ex+r*.23,cy+eyeheight),fill='#fff0d8',outline=INK,width=sw)
        d.ellipse((ex+r*.02,cy-eyeheight*.76,ex+r*.14,cy+eyeheight*.76),fill=INK)
        line(d,[(ex-r*.23,cy-r*.47),(ex+r*.20,cy-r*.5)],width=max(2,round(4*scale)))
    d.arc((cx+r*.05,cy+r*.18,cx+r*.62,cy+r*.50),0,120,fill=INK,width=sw)

def guest_grinch(d,x,y,t,annoyed=True):
    """Grinch as older brother, matched to the approved ChatGPT reference:
    humanized lanky teen, pale olive skin, long narrow face, pointed chin,
    spiky dark green hair, heavy angled brows, half lidded eyes, small
    downturned mouth, dark teal cable knit sweater, black pants, cream
    sneakers. No fur, no snout, no Santa suit."""
    skin='#b7bd7a'; sweater='#22484a'; hair='#2c3a22'
    # legs and sneakers
    for side in (-1,1):
        d.rounded_rectangle((x+side*26-13,y-150,x+side*26+13,y-16),radius=7,fill='#26222a',outline=INK,width=4)
        d.rounded_rectangle((x+side*26-22,y-20,x+side*26+24,y),radius=8,fill='#f8e8c7',outline=INK,width=4)
    # tall thin torso, teal sweater with cable lines
    d.rounded_rectangle((x-46,y-300,x+46,y-140),radius=22,fill=sweater,outline=INK,width=4)
    for dx in (-26,-9,9,26):
        line(d,[(x+dx,y-292),(x+dx-4,y-220),(x+dx,y-150)],fill='#173336',width=3)
    # long arms, crossed when annoyed, one reaching otherwise
    if annoyed:
        line(d,[(x-42,y-278),(x+38,y-205)],fill=sweater,width=24)
        line(d,[(x+42,y-278),(x-38,y-205)],fill=sweater,width=24)
        line(d,[(x-42,y-278),(x+38,y-205)],width=3)
        line(d,[(x+42,y-278),(x-38,y-205)],width=3)
    else:
        reach=math.sin(t*3)*10
        line(d,[(x-42,y-278),(x-72,y-190+reach)],fill=sweater,width=24)
        line(d,[(x+42,y-278),(x+78,y-250)],fill=sweater,width=24)
        d.ellipse((x+70,y-262,x+90,y-242),fill=skin,outline=INK,width=3)
        d.ellipse((x-82,y-202+reach,x-62,y-182+reach),fill=skin,outline=INK,width=3)
    # long narrow face with pointed chin
    d.polygon([(x-40,y-392),(x+40,y-392),(x+34,y-322),(x,y-296),(x-34,y-322)],fill=skin,outline=INK,width=4)
    d.ellipse((x-50,y-360,x-34,y-330),fill=skin,outline=INK,width=3)
    d.ellipse((x+34,y-360,x+50,y-330),fill=skin,outline=INK,width=3)
    # spiky dark green hair
    d.polygon([(x-44,y-376),(x-58,y-404),(x-34,y-398),(x-38,y-430),(x-14,y-406),(x-2,y-440),(x+14,y-404),(x+38,y-428),(x+34,y-398),(x+54,y-410),(x+44,y-376),(x+18,y-392),(x-20,y-392)],fill=hair,outline=INK,width=3)
    # heavy angled brows, half lidded eyes, tired lines
    line(d,[(x-32,y-368),(x-6,y-358)],width=7)
    line(d,[(x+32,y-368),(x+6,y-358)],width=7)
    for dx in (-18,18):
        d.ellipse((x+dx-13,y-356,x+dx+13,y-332),fill='#fff6da',outline=INK,width=3)
        d.rectangle((x+dx-13,y-358,x+dx+13,y-346),fill=skin)
        line(d,[(x+dx-13,y-346),(x+dx+13,y-346)],width=3)
        d.ellipse((x+dx-4,y-348,x+dx+5,y-336),fill=INK)
        d.arc((x+dx-11,y-338,x+dx+11,y-324),20,160,fill='#7d844e',width=2)
    # small nose, downturned mouth, no teeth
    line(d,[(x+2,y-340),(x-3,y-326),(x+4,y-324)],width=3)
    if annoyed:
        d.arc((x-14,y-322,x+16,y-302),200,340,fill=INK,width=4)
    else:
        d.arc((x-12,y-326,x+16,y-306),20,150,fill=INK,width=4)

def guest_santa(d,x,y,t,annoyed=True):
    """Santa as older brother: red suit, white beard, hat, black belt."""
    skin='#f2c79b'
    for side in (-1,1):
        d.rounded_rectangle((x+side*30-16,y-130,x+side*30+16,y-14),radius=7,fill='#8e2f26',outline=INK,width=4)
        d.rounded_rectangle((x+side*30-24,y-18,x+side*30+26,y),radius=8,fill='#26222a',outline=INK,width=4)
    d.rounded_rectangle((x-58,y-290,x+58,y-120),radius=26,fill='#b23a2e',outline=INK,width=4)
    d.rectangle((x-58,y-190,x+58,y-162),fill='#26222a')
    d.rectangle((x-16,y-188,x+16,y-164),outline='#dfba65',width=5)
    d.rectangle((x-7,y-290,x+7,y-190),fill='#fff6ea')
    for side in (-1,1):
        line(d,[(x+side*52,y-268),(x+side*84,y-190)],fill='#b23a2e',width=26)
        d.ellipse((x+side*84-11,y-202,x+side*84+11,y-180),fill=skin,outline=INK,width=3)
    d.ellipse((x-42,y-392,x+42,y-306),fill=skin,outline=INK,width=4)
    d.polygon([(x-44,y-348),(x+44,y-348),(x+30,y-252),(x,y-232),(x-30,y-252)],fill='#fff6ea',outline=INK,width=3)
    d.polygon([(x-46,y-378),(x+30,y-430),(x+58,y-372),(x+34,y-360),(x-40,y-362)],fill='#b23a2e',outline=INK,width=4)
    d.rounded_rectangle((x-48,y-382,x+48,y-360),radius=10,fill='#fff6ea',outline=INK,width=3)
    d.ellipse((x+46,y-382,x+72,y-356),fill='#fff6ea',outline=INK,width=3)
    for dx in (-18,18):
        d.ellipse((x+dx-11,y-352,x+dx+11,y-332),fill='#fff',outline=INK,width=3)
        d.ellipse((x+dx-4,y-346,x+dx+4,y-336),fill=INK)
    d.ellipse((x-8,y-338,x+10,y-322),fill='#e59a7d',outline=INK,width=3)
    d.ellipse((x-34,y-334,x-16,y-320),fill='#e59a7d')
    d.ellipse((x+18,y-334,x+36,y-320),fill='#e59a7d')

def guest_sisters(d,x,y,t,annoyed=True):
    """Elsa and Anna as sisters: Elsa platinum braid ice blue gown,
    Anna auburn braids green dress with black bodice."""
    # Anna, right and slightly shorter
    ax=x+58
    d.polygon([(ax-40,y-190),(ax+40,y-190),(ax+52,y),(ax-52,y)],fill='#3f6b4f',outline=INK,width=4)
    d.rounded_rectangle((ax-34,y-282,ax+34,y-182),radius=16,fill='#26222a',outline=INK,width=4)
    d.ellipse((ax-36,y-378,ax+36,y-300),fill='#f6cfa8',outline=INK,width=4)
    d.pieslice((ax-40,y-392,ax+40,y-312),180,360,fill='#a8542e',outline=INK,width=3)
    for side in (-1,1):
        for i in range(4):
            d.ellipse((ax+side*38-11,y-330+i*26,ax+side*38+11,y-306+i*26),fill='#a8542e',outline=INK,width=3)
    for dx in (-15,15):
        d.ellipse((ax+dx-10,y-344,ax+dx+10,y-324),fill='#fff',outline=INK,width=3)
        d.ellipse((ax+dx-4,y-338,ax+dx+4,y-328),fill='#2e6b6b')
    d.arc((ax-12,y-326,ax+14,y-306),20,150,fill=INK,width=3)
    # Elsa, left and taller
    ex=x-58
    d.polygon([(ex-42,y-210),(ex+42,y-210),(ex+58,y),(ex-58,y)],fill='#a8d4e8',outline=INK,width=4)
    d.rounded_rectangle((ex-36,y-306,ex+36,y-200),radius=16,fill='#7fb8d8',outline=INK,width=4)
    d.ellipse((ex-38,y-404,ex+38,y-322),fill='#f8dcc0',outline=INK,width=4)
    d.pieslice((ex-42,y-420,ex+42,y-336),180,360,fill='#f2e3b3',outline=INK,width=3)
    for i in range(5):
        d.ellipse((ex+34-12,y-350+i*28,ex+34+12,y-324+i*28),fill='#f2e3b3',outline=INK,width=3)
    for dx in (-16,16):
        d.ellipse((ex+dx-11,y-368,ex+dx+11,y-346),fill='#fff',outline=INK,width=3)
        d.ellipse((ex+dx-4,y-362,ex+dx+4,y-352),fill='#3a7ca8')
    line(d,[(ex-26,y-376),(ex-6,y-380)],width=4)
    line(d,[(ex+26,y-376),(ex+6,y-380)],width=4)
    d.arc((ex-11,y-348,ex+13,y-330),20,150,fill='#b45a6b',width=3)

def dog_max(d,x,y,t):
    """Small shaggy brown dog with floppy ears, from the reference collage."""
    body='#9a6b42'; dark='#6e4a2c'
    d.ellipse((x-52,y-58,x+44,y-8),fill=body,outline=INK,width=4)
    d.ellipse((x+22,y-96,x+86,y-34),fill=body,outline=INK,width=4)
    d.ellipse((x+24,y-104,x+52,y-52),fill=dark,outline=INK,width=3)
    d.ellipse((x+58,y-78,x+76,y-58),fill='#fff6da',outline=INK,width=3)
    d.ellipse((x+64,y-72,x+73,y-62),fill=INK)
    d.ellipse((x+78,y-62,x+92,y-48),fill=INK)
    d.arc((x+58,y-58,x+88,y-36),20,140,fill=INK,width=3)
    for dx in (-36,26):
        d.rounded_rectangle((x+dx-9,y-34,x+dx+9,y),radius=6,fill=dark,outline=INK,width=3)
    wag=math.sin(t*6)*10
    line(d,[(x-50,y-48),(x-76,y-72+wag)],fill=dark,width=10)

GUESTS={'grinch':guest_grinch,'santa':guest_santa,'elsa-anna':guest_sisters}
def guest(d,x,y,t,annoyed=True,episode_id='grinch'):
    GUESTS.get(episode_id,guest_grinch)(d,x,y,t,annoyed)

def tree(d,x,y,lit):
    d.rectangle((x-11,y-38,x+11,y),fill='#604438')
    for a,b in [(120,180),(96,225),(68,270)]:
        d.polygon([(x,y-b),(x-a,y-b+130),(x+a,y-b+130)],fill='#386a59',outline=INK,width=3)
    for i,(dx,dy) in enumerate([(-36,164),(28,146),(-67,103),(48,85),(0,205),(81,37),(-80,47)]):
        d.ellipse((x+dx-6,y-dy-6,x+dx+6,y-dy+6),fill=('#ffd778' if i%2==0 else '#f28b76') if lit else '#456259')

def prop(d,name,x,y):
    if name in ('present','ribbon','rock'):
        if name=='rock':
            d.ellipse((x-26,y-20,x+26,y+10),fill='#98958e',outline=INK,width=3)
        else:
            d.rectangle((x-35,y-45,x+35,y),fill='#b64d39',outline=INK,width=3)
            d.rectangle((x-6,y-45,x+6,y),fill='#dfba65')
    elif name in ('card','clipboard','calendar'):
        d.rounded_rectangle((x-32,y-54,x+32,y+5),radius=4,fill='#fff1cd',outline=INK,width=3)
        for yy in range(y-40,y-1,11): line(d,[(x-20,yy),(x+18,yy)],fill='#986e50',width=2)
    else:
        d.ellipse((x-22,y-25,x+22,y+5),fill='#dfba65',outline=INK,width=3)

def make_frame(ep,t,cc,cap):
    loc=cc['location']; a=cc['age']; dtime=t
    img=Image.new('RGB',(W,H),'#203c53' if loc=='town' else '#302e3b'); d=ImageDraw.Draw(img)
    # Original high-contrast set layout and simple camera cuts.
    d.rectangle((0,350,W,H),fill='#635044' if loc=='cave' else '#806b5a')
    d.rectangle((0,0,W,12),fill='#1b202b')
    if loc=='nursery':
        d.rounded_rectangle((45,48,915,360),radius=23,fill='#d3a082',outline='#3e3138',width=5)
        d.rounded_rectangle((88,110,315,298),radius=6,fill='#29465f',outline=INK,width=5)
        line(d,[(202,112),(202,298)],fill='#f5d6a8',width=7)
        line(d,[(90,204),(315,204)],fill='#f5d6a8',width=7)
        for j in range(15):
            xx=92+(j*53)%215; yy=120+(j*37)%168
            d.ellipse((xx,yy,xx+3,yy+3),fill='#f6f1db')
        d.rounded_rectangle((360,312,655,414),radius=15,fill='#f3dfb7',outline=INK,width=5)
        for j in range(7): line(d,[(380+j*38,338),(380+j*38,405)],fill='#a57555',width=6)
        tree(d,795,365,int(t*1.4)%3!=0)
    elif loc=='town':
        for j in range(5):
            x=j*208-20; y=100+j%3*23
            d.rectangle((x,y+90,x+192,350),fill=['#986f63','#9e7e61','#65838b'][j%3],outline=INK,width=4)
            d.polygon([(x-13,y+94),(x+94,y),(x+205,y+94)],fill='#d4e3e1',outline=INK,width=3)
            d.rectangle((x+65,y+124,x+126,y+184),fill='#ffdca0',outline=INK,width=4)
        d.rectangle((0,350,W,H),fill='#c2d4dc')
    elif loc=='school':
        d.rectangle((55,55,900,309),fill='#c8a987',outline=INK,width=4)
        d.rounded_rectangle((250,75,700,230),radius=8,fill='#36534c',outline=INK,width=6)
        d.rectangle((120,295,350,358),fill='#9c714e',outline=INK,width=4)
    else:
        d.ellipse((-160,-220,1120,560),fill='#48434d',outline='#1e2028',width=8)
        d.rounded_rectangle((70,114,242,325),radius=80,fill='#203648',outline=INK,width=6)
        d.rectangle((680,134,885,146),fill='#956d4b',outline=INK,width=3)
        d.ellipse((735,110,777,139),fill='#a3a19d',outline=INK,width=3)
        d.rounded_rectangle((55,352,260,450),radius=20,fill='#795742',outline=INK,width=5)
    # Character staging changes every few seconds rather than one static slide.
    shot=int(dtime//4)%4
    bx=[430,360,475,385][shot]; gx=[680,670,735,650][shot]
    guest(d,gx,438,dtime,episode_id=ep.get('id','grinch'))
    if ep.get('id')=='grinch': dog_max(d,150,452,dtime)
    boy(d,bx,435,a,dtime,scale=1.1,pose=shot%2)
    prop(d,cc['prop'],[560,520,610,535][shot],410)
    # Subtitle and subtle age marker; no claim of exact voice sync.
    d.rounded_rectangle((22,24,142,60),radius=12,fill='#fff3db')
    d.text((34,31),f'AGE {a}',font=font(20),fill=INK)
    if shot==2: img=img.crop((46,26,W-46,H-26)).resize((W,H),Image.Resampling.LANCZOS); d=ImageDraw.Draw(img)
    d.rounded_rectangle((58,463,902,526),radius=16,fill='#171c25')
    wrapped=textwrap.wrap(cap,width=53)
    for i,ln in enumerate(wrapped[:2]):
        d.text((W/2,478+25*i),ln,font=font(22),fill='#fff8ea',anchor='mm')
    return img

def audio_duration(path):
    return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(path)],text=True).strip())

def render(ep,out,preview=None,audio=None,fps=24):
    if not shutil.which('ffmpeg'): raise RuntimeError('ffmpeg missing')
    total=ep['target_seconds'] if preview is None else min(preview,ep['target_seconds'])
    if total<=0: raise ValueError('preview must be positive')
    if audio and abs(audio_duration(audio)-total)>0.8: raise ValueError('narration length mismatch; align timeline to actual voice first')
    out.mkdir(parents=True,exist_ok=True)
    dest=out/('preview.mp4' if preview else 'animatic.mp4')
    args=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(fps),'-i','-']
    if audio: args+=['-i',str(audio),'-map','0:v','-map','1:a','-c:a','aac','-b:a','160k']
    else: args+=['-an']
    args+=['-vf','scale=1920:1080:flags=lanczos','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)]
    proc=subprocess.Popen(args,stdin=subprocess.PIPE)
    ch=list(timeline(ep)); subs=list(cues(ep)); ci=si=0
    try:
        for f in range(round(total*fps)):
            t=f/fps
            while ci+1<len(ch) and t>=ch[ci][1]: ci+=1
            while si+1<len(subs) and t>=subs[si][1]: si+=1
            im=make_frame(ep,t,ch[ci][2],subs[si][2])
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait(): raise RuntimeError('ffmpeg render failed')
    finally:
        if proc.poll() is None: proc.kill()
    return dest

def main():
    p=argparse.ArgumentParser(); p.add_argument('command',choices=('validate','prepare','render')); p.add_argument('episode'); p.add_argument('--out',default='studio/build'); p.add_argument('--preview',type=float); p.add_argument('--audio'); p.add_argument('--fps',type=int,default=24)
    a=p.parse_args(); ep=load(a.episode); print(json.dumps(validate(ep),indent=2)); out=pathlib.Path(a.out)
    if a.command in ('prepare','render'): prepare(ep,out)
    if a.command=='render': print(render(ep,out,a.preview,a.audio,a.fps))
if __name__=='__main__': main()
