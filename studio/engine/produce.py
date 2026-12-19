"""Offline animatic and Muse handoff for Sibling Story Studio.
Render is a blocking prototype, not final character art or lip-sync.
"""
import argparse, json, math, pathlib, re, shutil, subprocess, textwrap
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
    # Landyn approved Batch 30 at about 4 minutes as written Dec 18, 2026. Future scripts still target 5 to 8.
    if not 200<=total<=480: raise ValueError('episode duration outside approved range')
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

def boy(d,x,ground,age,t,scale=1,pose='idle',expression='happy'):
    """Reusable age-scaled stylized puppet; normalized shape geometry, original."""
    base={1:90,4:145,8:190,12:235,16:270,21:300}[age]*scale
    r=base*(.27 if age<=4 else .20 if age<=12 else .17)
    body=base-r*2
    bob=math.sin(t*(7 if pose in ('walk','laugh','clap') else 4))*(5 if pose in ('walk','laugh') else 3)*scale
    top=ground-base+bob; cx=x; cy=top+r
    sw=max(2,round(3*scale)); torso_w=r*1.4
    heel=ground
    if age>1:
        hip=cy+r+body*.36
        for side in (-1,1):
            stride=math.sin(t*7)*16*scale*side if pose=='walk' else 0
            xx=cx+side*torso_w*.24+stride
            d.rounded_rectangle((xx-10*scale,hip,xx+10*scale,heel-9*scale),radius=5*scale,fill='#33303a',outline=INK,width=sw)
            d.rounded_rectangle((xx-14*scale,heel-15*scale,xx+18*scale,heel),radius=6*scale,fill='#f8e8c7',outline=INK,width=sw)
        d.rounded_rectangle((cx-torso_w/2,cy+r*.9,cx+torso_w/2,hip),radius=10*scale,fill=ORANGE,outline=INK,width=sw)
        d.rectangle((cx+torso_w*.10,cy+r*1.15,cx+torso_w*.33,cy+r*1.25),fill='#f8e8c7')
        wave=math.sin(t*6)*10*scale
        hand_targets={
            'reach':[(-.75,-.15),(.95,-.35)], 'clap':[(.18,.55),(.42,.55)],
            'carry':[(.15,.72),(.62,.72)], 'point':[(-.72,.72),(1.05,.18)],
            'hide':[(.02,.08),(.58,.08)], 'present':[(-.72,.72),(.92,.48)],
            'write':[(-.55,.72),(.58,.68)], 'laugh':[(.02,.86),(.62,.86)],
            'toast':[(-.72,.72),(.88,-.18)], 'shrug':[(-.95,.28),(.95,.28)],
            'wave':[(-.72,.72),(.9,-.28)], 'decorate':[(-.65,.65),(.9,-.42)],
            'inspect':[(-.55,.68),(.68,.58)], 'sit':[(-.62,.82),(.72,.82)],
        }
        targets=hand_targets.get(pose)
        for idx,side in enumerate((-1,1)):
            shoulder=(cx+side*torso_w*.48,cy+r*1.12)
            if targets:
                tx,ty=targets[idx]
                hand=(cx+tx*r*1.25,cy+r*ty+body*.18+(wave if pose=='clap' and idx else -wave if pose=='wave' and idx else 0))
            elif pose=='walk':
                hand=(cx+side*torso_w*.78,cy+r*1.2+body*.22+side*math.sin(t*7)*18*scale)
            else:
                hand=(cx+side*torso_w*.78,cy+r*1.2+body*.22+side*math.sin(t*4)*8*scale)
            elbow=((shoulder[0]+hand[0])/2+side*8*scale,(shoulder[1]+hand[1])/2+12*scale)
            line(d,[shoulder,elbow,hand],INK,max(5,round(17*scale)))
            line(d,[shoulder,elbow,hand],ORANGE,max(3,round(11*scale)))
            d.ellipse((hand[0]-6*scale,hand[1]-6*scale,hand[0]+6*scale,hand[1]+6*scale),fill=SKIN,outline=INK,width=sw)
    else:
        for side in (-1,1):
            hand=(cx+side*r*(1.15 if pose in ('reach','clap') else .9),cy+r*(.15 if pose=='reach' else .45)+math.sin(t*7+side)*4*scale)
            line(d,[(cx+side*r*.55,cy+r*.95),hand],INK,max(5,round(15*scale)))
            line(d,[(cx+side*r*.55,cy+r*.95),hand],ORANGE,max(3,round(9*scale)))
            d.ellipse((hand[0]-6*scale,hand[1]-6*scale,hand[0]+6*scale,hand[1]+6*scale),fill=SKIN,outline=INK,width=sw)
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
        brow_y=cy-r*(.58 if expression in ('surprised','cry') else .47)
        line(d,[(ex-r*.23,brow_y),(ex+r*.20,brow_y-r*.03)],width=max(2,round(4*scale)))
        if expression=='cry':
            tear_y=cy+eyeheight+((t*45+dx*30)%28)*scale
            d.ellipse((ex-3*scale,tear_y,ex+3*scale,tear_y+9*scale),fill='#7fb8d8')
    if expression=='cry':
        d.arc((cx+r*.08,cy+r*.34,cx+r*.58,cy+r*.62),200,340,fill=INK,width=sw)
    elif expression=='surprised':
        d.ellipse((cx+r*.22,cy+r*.28,cx+r*.46,cy+r*.52),fill='#7a3b2e',outline=INK,width=sw)
    elif expression=='deadpan':
        line(d,[(cx+r*.12,cy+r*.38),(cx+r*.55,cy+r*.38)],width=sw)
    elif expression=='embarrassed':
        d.ellipse((cx-r*.72,cy+r*.18,cx-r*.35,cy+r*.42),fill='#e59a7d')
        d.arc((cx+r*.08,cy+r*.22,cx+r*.58,cy+r*.48),15,130,fill=INK,width=sw)
    else:
        d.arc((cx+r*.05,cy+r*.18,cx+r*.62,cy+r*.50),0,120,fill=INK,width=sw)

def guest_grinch(d,x,y,t,annoyed=True,pose='crossed'):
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
    # Acting arms: every narration beat gets a readable gesture.
    sway=math.sin(t*5)*7
    arm_targets={
        'crossed':[(38,-205),(-38,-205)], 'cry':[(-18,-330),(22,-330)],
        'write':[(-58,-205),(-18,-198)], 'take':[(-88,-238),(58,-205)],
        'give':[(-92,-222),(58,-205)], 'inspect':[(-62,-228),(62,-228)],
        'place':[(-70,-300),(58,-210)], 'point':[(-96,-258),(58,-205)],
        'furious':[(-78,-300),(78,-300)], 'remove':[(-82,-318),(62,-215)],
        'leave':[(-72,-190+sway),(72,-190-sway)], 'scarf':[(-58,-238),(58,-238)],
        'talk':[(-76,-238+sway),(76,-252-sway)], 'notice':[(-70,-250),(82,-300)],
        'build':[(-58,-190+sway),(58,-190-sway)], 'freeze':[(-84,-272),(84,-272)],
        'recount':[(-88,-300),(70,-220)], 'curtains':[(-96,-300),(58,-215)],
        'agree':[(-58,-205),(70,-248)], 'cocoa':[(-62,-225),(62,-225)],
        'laugh':[(-48,-185),(48,-185)], 'clipboard':[(-62,-225),(62,-225)],
        'vindicated':[(-96,-285),(58,-205)], 'sit':[(-62,-175),(62,-175)],
        'door':[(-88,-245),(58,-205)], 'pour':[(-78,-240),(62,-215)],
        'window':[(-92,-285),(58,-205)], 'soft':[(-62,-205),(62,-205)],
        'toast':[(-58,-205),(82,-300)], 'wave':[(-62,-205),(84,-318+sway)],
        'carry':[(-58,-220),(58,-220)], 'present':[(-88,-232),(58,-205)],
        'decorate':[(-82,-318),(62,-215)], 'walk':[(-72,-190+sway),(72,-190-sway)],
        'shrug':[(-88,-255),(88,-255)],
    }
    targets=arm_targets.get(pose,arm_targets['crossed'] if annoyed else arm_targets['soft'])
    for idx,(tx,ty) in enumerate(targets):
        side=-1 if idx==0 else 1
        shoulder=(x+side*42,y-278); hand=(x+tx,y+ty)
        elbow=((shoulder[0]+hand[0])/2+side*10,(shoulder[1]+hand[1])/2+16)
        line(d,[shoulder,elbow,hand],fill=sweater,width=24)
        line(d,[shoulder,elbow,hand],width=3)
        d.ellipse((hand[0]-10,hand[1]-10,hand[0]+10,hand[1]+10),fill=skin,outline=INK,width=3)
    if pose=='scarf':
        d.rounded_rectangle((x-62,y-348,x+62,y-238),radius=28,fill='#e8dcc0',outline=INK,width=4)
        for dx in (-38,-14,12,38): line(d,[(x+dx,y-340),(x+dx-5,y-248)],fill='#c9b98f',width=3)
    # long narrow face with pointed chin
    d.polygon([(x-40,y-392),(x+40,y-392),(x+34,y-322),(x,y-296),(x-34,y-322)],fill=skin,outline=INK,width=4)
    d.ellipse((x-50,y-360,x-34,y-330),fill=skin,outline=INK,width=3)
    d.ellipse((x+34,y-360,x+50,y-330),fill=skin,outline=INK,width=3)
    # spiky dark green hair
    d.polygon([(x-44,y-376),(x-58,y-404),(x-34,y-398),(x-38,y-430),(x-14,y-406),(x-2,y-440),(x+14,y-404),(x+38,y-428),(x+34,y-398),(x+54,y-410),(x+44,y-376),(x+18,y-392),(x-20,y-392)],fill=hair,outline=INK,width=3)
    # heavy angled brows, half lidded eyes, tired lines
    brow_drop=10 if pose in ('furious','recount','vindicated') else -5 if pose in ('laugh','soft','toast','cry') else 0
    line(d,[(x-32,y-368+brow_drop),(x-6,y-358+brow_drop)],width=7)
    line(d,[(x+32,y-368+brow_drop),(x+6,y-358+brow_drop)],width=7)
    for dx in (-18,18):
        d.ellipse((x+dx-13,y-356,x+dx+13,y-332),fill='#fff6da',outline=INK,width=3)
        d.rectangle((x+dx-13,y-358,x+dx+13,y-346),fill=skin)
        line(d,[(x+dx-13,y-346),(x+dx+13,y-346)],width=3)
        d.ellipse((x+dx-4,y-348,x+dx+5,y-336),fill=INK)
        d.arc((x+dx-11,y-338,x+dx+11,y-324),20,160,fill='#7d844e',width=2)
    # small nose, downturned mouth, no teeth
    line(d,[(x+2,y-340),(x-3,y-326),(x+4,y-324)],width=3)
    if pose=='laugh':
        d.pieslice((x-17,y-330,x+19,y-298),0,180,fill='#5c2e2e',outline=INK,width=3)
    elif pose in ('soft','toast','agree','door','pour'):
        d.arc((x-12,y-326,x+16,y-306),20,150,fill=INK,width=4)
    elif pose=='cry':
        d.arc((x-14,y-320,x+16,y-298),200,340,fill=INK,width=4)
        for dx in (-18,18):
            tear_y=y-330+((t*42+dx)%30)
            d.ellipse((x+dx-3,tear_y,x+dx+3,tear_y+9),fill='#7fb8d8')
    elif annoyed:
        d.arc((x-14,y-322,x+16,y-302),200,340,fill=INK,width=4)
    else:
        d.arc((x-12,y-326,x+16,y-306),20,150,fill=INK,width=4)

def guest_santa(d,x,y,t,annoyed=True,pose='soft'):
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

def guest_sisters(d,x,y,t,annoyed=True,pose='soft'):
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

def dog_max(d,x,y,t,pose='idle'):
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
    wag=math.sin(t*(10 if pose in ('chase','beg','steal') else 6))*10
    line(d,[(x-50,y-48),(x-76,y-72+wag)],fill=dark,width=10)
    if pose in ('bow','steal'):
        for side in (-1,1):
            d.polygon([(x+42,y-96),(x+42+side*34,y-118),(x+42+side*34,y-76)],fill='#b64d39',outline=INK,width=3)
        d.ellipse((x+34,y-104,x+52,y-86),fill='#dfba65',outline=INK,width=3)
    if pose in ('carry','steal'):
        line(d,[(x+84,y-52),(x+112,y-34+math.sin(t*6)*5)],fill='#b64d39',width=7)
        d.polygon([(x+112,y-42),(x+132,y-28),(x+112,y-18)],fill='#b64d39',outline=INK,width=3)
    if pose=='beg':
        line(d,[(x+34,y-34),(x+58,y-72+math.sin(t*8)*6)],fill=dark,width=10)
    if pose=='sleep':
        d.text((x+58,y-126),'Z',font=font(24),fill='#f3dfb7')
        d.text((x+78,y-146),'Z',font=font(17),fill='#f3dfb7')


def guest_generic(d,x,y,t,visual,pose='soft'):
    """Recognizable guest from episode visual spec: palette, hair, accessory.
    Same acting arm language as Grinch so every genre moves on the line."""
    skin=visual.get('skin','#f2c79b'); top=visual.get('top','#3f5a6b')
    bottom=visual.get('bottom','#26222a'); hair=visual.get('hair','#30211d')
    style=visual.get('hair_style','spiky'); accessory=((visual.get('accessory') or '')+' '+(visual.get('held') or '')).lower()
    build=visual.get('build','tall')
    torso_w={'tall':54,'stocky':70,'small':46}.get(build,54)
    leg_h={'tall':132,'stocky':112,'small':92}.get(build,132)
    head_r={'tall':52,'stocky':56,'small':54}.get(build,52)
    if 'skeletal' in accessory: torso_w,leg_h,head_r=34,168,46
    if 'tiny' in accessory: torso_w,leg_h,head_r=38,62,56
    if 'doll' in accessory: torso_w,leg_h,head_r=36,78,56
    if 'massive' in accessory: torso_w,leg_h,head_r=86,104,44
    if 'short round' in accessory: torso_w,leg_h,head_r=72,82,58
    if 'tall lean' in accessory: torso_w,leg_h,head_r=44,158,50
    if 'cookie body' in accessory: torso_w,leg_h,head_r=58,72,54
    bob=math.sin(t*5)*3; y+=bob
    # Cape behind body: side panels only, legs stay visible.
    if 'cape' in accessory or 'cloak' in accessory:
        cape_color='#f5f0e6' if 'white cape' in accessory else '#c1272d' if 'red cape' in accessory or 'cape behind' in accessory and 'trunks' in accessory else '#17171c' if 'black cowl' in accessory else bottom
        ct=y-leg_h-150
        for side in (-1,1):
            d.polygon([(x+side*18,ct+6),(x+side*(torso_w+26),ct+26),(x+side*(torso_w+34),y-18),(x+side*(torso_w-6),y-30)],fill=cape_color,outline=INK,width=4)
            if 'black cowl' in accessory:
                for i in range(3):
                    d.polygon([(x+side*(torso_w+30-i*18),y-20),(x+side*(torso_w+12-i*18),y-20),(x+side*(torso_w+21-i*18),y-44)],fill=cape_color,outline=INK,width=2)
    for side in (-1,1):
        stride=math.sin(t*7)*14*side if pose=='walk' else 0
        lx=x+side*26+stride
        if 'shorts' in accessory:
            short_c='#3a5a8c' if 'blue shorts' in accessory else '#2456a6' if 'denim' in accessory else bottom
            if 'split shorts' in accessory: short_c='#c1274d' if side<0 else '#2456a6'
            d.rounded_rectangle((lx-17,y-leg_h,lx+17,y-leg_h+58),radius=8,fill=short_c,outline=INK,width=4)
            d.rounded_rectangle((lx-12,y-leg_h+54,lx+12,y-16),radius=7,fill=skin,outline=INK,width=3)
        elif 'torn pants' in accessory:
            d.rounded_rectangle((lx-16,y-leg_h,lx+16,y-58),radius=7,fill=bottom,outline=INK,width=4)
            for dx in (-14,-4,6):
                d.polygon([(lx+dx,y-58),(lx+dx+9,y-58),(lx+dx+4,y-38)],fill=bottom,outline=INK,width=2)
            d.rounded_rectangle((lx-13,y-52,lx+13,y-14),radius=7,fill=skin,outline=INK,width=3)
        else:
            d.rounded_rectangle((lx-14,y-leg_h,lx+14,y-16),radius=7,fill=bottom,outline=INK,width=4)
            if 'pinstripe pants' in accessory:
                for dx in (-8,0,8): line(d,[(lx+dx,y-leg_h+6),(lx+dx,y-20)],fill='#f5f0e6',width=2)
            if 'leg wraps' in accessory:
                for yy in range(int(y-86),int(y-18),16): line(d,[(lx-14,yy),(lx+14,yy+8)],fill='#f2ead8',width=5)
        if 'boots' in accessory:
            boot_c='#c1272d' if 'red boots' in accessory else '#2456c8' if 'blue boots' in accessory else '#f5f0e6' if 'white boots' in accessory else '#dfba65' if 'gold boots' in accessory else '#6b4423' if 'brown boots' in accessory else INK
            d.rounded_rectangle((lx-16,y-58,lx+16,y-8),radius=8,fill=boot_c,outline=INK,width=3)
            d.rounded_rectangle((lx-22,y-20,lx+26,y),radius=8,fill=boot_c,outline=INK,width=4)
        elif 'hooves' in accessory:
            d.rounded_rectangle((lx-18,y-24,lx+20,y),radius=7,fill='#3a2a22',outline=INK,width=3)
            line(d,[(lx+1,y-24),(lx+1,y-2)],fill='#f2ead8',width=3)
        elif 'bare feet' in accessory:
            d.rounded_rectangle((lx-20,y-18,lx+26,y),radius=9,fill=skin,outline=INK,width=3)
            for dx in (8,16,24): d.ellipse((lx+dx-5,y-10,lx+dx+5,y),fill=skin,outline=INK,width=2)
        elif 'sandals' in accessory:
            d.rounded_rectangle((lx-20,y-14,lx+26,y),radius=6,fill='#8e5a32',outline=INK,width=3)
            line(d,[(lx-12,y-14),(lx+8,y-30)],fill='#5a3a22',width=5)
            line(d,[(lx+18,y-14),(lx+2,y-30)],fill='#5a3a22',width=5)
        else:
            shoe='#c1272d' if 'red shoes' in accessory or 'pink shoes' in accessory else '#6b4423' if 'brown shoes' in accessory else INK if 'black shoes' in accessory else '#fff6ea' if 'icing shoes' in accessory else '#f8e8c7'
            d.rounded_rectangle((lx-22,y-20,lx+26,y),radius=8,fill=shoe,outline=INK,width=4)
            if 'red shoes' in accessory: d.rectangle((lx-22,y-13,lx+26,y-7),fill='#fff')
            if 'curl shoes' in accessory:
                d.arc((lx+8,y-42,lx+38,y-12),300,120,fill=shoe,width=8)
    torso_top=y-leg_h-150
    if 'snowball' in accessory:
        d.ellipse((x-72,y-150,x+72,y+2),fill='#ffffff',outline=INK,width=4)
        d.ellipse((x-52,torso_top+18,x+52,torso_top+118),fill='#ffffff',outline=INK,width=4)
    elif 'cookie body' in accessory:
        d.rounded_rectangle((x-torso_w,torso_top,x+torso_w,y-leg_h+16),radius=34,fill=top,outline=INK,width=4)
    else:
        d.rounded_rectangle((x-torso_w,torso_top,x+torso_w,y-leg_h+12),radius=22,fill=top,outline=INK,width=4)
    if 'chest armor' in accessory:
        d.rounded_rectangle((x-torso_w+6,torso_top+8,x+torso_w-6,torso_top+82),radius=16,fill='#f2ead8',outline=INK,width=3)
        d.rectangle((x-torso_w+6,torso_top+58,x+torso_w-6,torso_top+82),fill='#dfba65',outline=INK,width=3)
    if 'overalls' in accessory:
        d.rounded_rectangle((x-torso_w+10,torso_top+44,x+torso_w-10,y-leg_h+12),radius=12,fill=bottom,outline=INK,width=3)
        for side in (-1,1):
            d.rectangle((x+side*24-9,torso_top+6,x+side*24+9,torso_top+52),fill=bottom,outline=INK,width=3)
            d.ellipse((x+side*24-6,torso_top+48,x+side*24+6,torso_top+60),fill='#ffd778',outline=INK,width=2)
    if 'tan belly' in accessory:
        d.ellipse((x-28,torso_top+38,x+28,torso_top+118),fill='#f2d8ae',outline=INK,width=3)
    if 'patchwork' in accessory:
        for i,(dx,dy,c) in enumerate([(-30,18,'#c98aa0'),(2,18,'#7fb8a0'),(-30,66,'#dfba65'),(2,66,'#8a6bb8')]):
            d.rectangle((x+dx,torso_top+dy,x+dx+30,torso_top+dy+42),fill=c,outline=INK,width=2)
    if 'pinstripe' in accessory:
        for dx in range(-36,40,12): line(d,[(x+dx,torso_top+8),(x+dx,y-leg_h+4)],fill='#f5f0e6',width=2)
    if 'red cloud' in accessory:
        for dx,dy in [(-24,42),(18,78),(-8,112)]:
            d.ellipse((x+dx-20,torso_top+dy-12,x+dx+20,torso_top+dy+12),fill='#b23a2e',outline=INK,width=2)
    if 'gumdrop' in accessory:
        for i,c in enumerate(['#e06a8a','#7fb8d8','#ffd778']):
            d.ellipse((x-10,torso_top+30+i*34,x+10,torso_top+50+i*34),fill=c,outline=INK,width=2)
        for dx in (-28,28): line(d,[(x+dx,torso_top+24),(x+dx,torso_top+118)],fill='#fff6ea',width=4)
    if 'web pattern' in accessory or 'radiating webs' in accessory:
        # Radiating web lines from chest center over the whole top
        for a in range(12):
            import math as _m
            line(d,[(x,torso_top+56),(x+_m.cos(a*0.52)*torso_w,torso_top+56+_m.sin(a*0.52)*96)],fill=INK,width=2)
        for r in (22,42,64,88):
            d.ellipse((x-r,torso_top+56-r*0.72,x+r,torso_top+56+r*0.72),outline=INK,width=2)
        # Webs down both legs and boots
        for side in (-1,1):
            lx=x+side*26
            for dy in range(14,150,22):
                d.arc((lx-15,y-leg_h+dy-12,lx+15,y-leg_h+dy+12),0,180,fill=INK,width=2)
            for dx in (-9,0,9): line(d,[(lx+dx,y-leg_h+4),(lx+dx,y-8)],fill=INK,width=2)
        d.ellipse((x-13,torso_top+42,x+13,torso_top+68),fill=INK)
        for a in range(8):
            import math as _m
            line(d,[(x,torso_top+55),(x+_m.cos(a)*30,torso_top+55+_m.sin(a)*24)],fill=INK,width=3)
    if 'glowing chest' in accessory:
        d.ellipse((x-16,torso_top+38,x+16,torso_top+70),fill='#bfe8ff',outline='#fff',width=4)
    if 'chest shield' in accessory:
        d.polygon([(x-24,torso_top+30),(x+24,torso_top+30),(x+16,torso_top+66),(x,torso_top+80),(x-16,torso_top+66)],fill='#ffd778',outline='#c1272d',width=4)
        d.text((x,torso_top+52),'S',font=font(26),fill='#c1272d',anchor='mm')
    elif 'bat emblem' in accessory:
        d.ellipse((x-24,torso_top+34,x+24,torso_top+68),fill='#ffd778',outline=INK,width=3)
        d.polygon([(x-18,torso_top+52),(x-8,torso_top+44),(x-4,torso_top+52),(x,torso_top+46),(x+4,torso_top+52),(x+8,torso_top+44),(x+18,torso_top+52),(x+8,torso_top+58),(x,torso_top+54),(x-8,torso_top+58)],fill=INK)
    elif 'emblem' in accessory or 'symbol' in accessory:
        d.ellipse((x-17,torso_top+34,x+17,torso_top+68),fill='#ffd778',outline=INK,width=3)
        d.text((x,torso_top+51),'★',font=font(20),fill='#8e2f26',anchor='mm')
    if 'white collar' in accessory:
        d.polygon([(x-30,torso_top+2),(x,torso_top+34),(x+30,torso_top+2),(x+18,torso_top-8),(x-18,torso_top-8)],fill='#fff6ea',outline=INK,width=3)
    if 'bat bow' in accessory:
        for side in (-1,1): d.polygon([(x,torso_top+16),(x+side*34,torso_top),(x+side*34,torso_top+34)],fill='#3b2a63',outline=INK,width=3)
        d.ellipse((x-8,torso_top+8,x+8,torso_top+24),fill=INK)
    if 'belt' in accessory:
        belt_color='#2456c8' if 'blue belt' in accessory else '#dfba65'
        d.rectangle((x-torso_w,y-leg_h-18,x+torso_w,y-leg_h+2),fill=belt_color,outline=INK,width=3)
    # Kid readable outfit patterns: trim, buttons, spots, panels, muscles.
    if 'white trim' in accessory:
        line(d,[(x,torso_top+8),(x,y-leg_h)],fill='#fff6ea',width=7)
        for dy in (34,66,98): d.ellipse((x-7,torso_top+dy,x+7,torso_top+dy+14),fill='#fff6ea',outline=INK,width=2)
    if 'sweater pattern' in accessory:
        for dy in (28,58,88):
            for dx in range(-38,42,19):
                d.polygon([(x+dx,torso_top+dy),(x+dx+9,torso_top+dy+12),(x+dx,torso_top+dy+24),(x+dx-9,torso_top+dy+12)],outline='#f2d8ae',width=2)
    if 'collar belt' in accessory:
        d.polygon([(x-34,torso_top+2),(x,torso_top+36),(x+34,torso_top+2),(x+20,torso_top-8),(x-20,torso_top-8)],fill='#fff6ea',outline=INK,width=3)
        d.rectangle((x-torso_w,y-leg_h-24,x+torso_w,y-leg_h),fill=INK)
        d.rectangle((x-16,y-leg_h-22,x+16,y-leg_h-2),fill=None,outline='#ffd778',width=5)
    if 'spots' in accessory:
        for dx,dy in [(-30,36),(24,58),(-12,92),(30,112)]:
            d.ellipse((x+dx-11,torso_top+dy-8,x+dx+11,torso_top+dy+8),fill='#8e5a32')
    if 'bell collar' in accessory:
        d.rectangle((x-38,torso_top-6,x+38,torso_top+16),fill='#c1272d',outline=INK,width=3)
        d.ellipse((x-13,torso_top+12,x+13,torso_top+38),fill='#ffd778',outline=INK,width=3)
    if 'coal buttons' in accessory:
        for dy in (36,72,108): d.ellipse((x-9,torso_top+dy,x+9,torso_top+dy+18),fill=INK)
    if 'fur trim' in accessory or 'bells' in accessory:
        for dx in range(-42,46,21): d.ellipse((x+dx-11,torso_top+118,x+dx+11,torso_top+140),fill='#5a4030',outline=INK,width=2)
        for dx in (-30,0,30): d.ellipse((x+dx-9,torso_top+52,x+dx+9,torso_top+70),fill='#ffd778',outline=INK,width=2)
    if 'icing outline' in accessory:
        d.rounded_rectangle((x-torso_w+8,torso_top+10,x+torso_w-8,y-leg_h-4),radius=18,outline='#fff6ea',width=5)
    if 'dress bow' in accessory:
        for side in (-1,1): d.polygon([(x,torso_top+42),(x+side*34,torso_top+24),(x+side*34,torso_top+60)],fill='#c1272d',outline=INK,width=3)
        d.polygon([(x-torso_w,torso_top+86),(x+torso_w,torso_top+86),(x+torso_w+18,y-leg_h+14),(x-torso_w-18,y-leg_h+14)],fill='#f2b8c8',outline=INK,width=3)
    if 'high collar' in accessory:
        d.rounded_rectangle((x-38,torso_top-34,x+38,torso_top+28),radius=14,fill=top,outline=INK,width=4)
    if 'jacket zipper' in accessory:
        line(d,[(x,torso_top+6),(x,y-leg_h)],fill='#2456c8',width=8)
        d.rectangle((x-torso_w,torso_top,x+torso_w,torso_top+24),fill='#f5f0e6',outline=INK,width=3)
    if 'kimono pattern' in accessory:
        line(d,[(x-34,torso_top+4),(x+18,y-leg_h-8)],fill='#7a3b4a',width=9)
        line(d,[(x+34,torso_top+4),(x-18,y-leg_h-8)],fill='#7a3b4a',width=9)
        for dx,dy in [(-28,52),(22,82),(-8,112)]:
            d.ellipse((x+dx-10,torso_top+dy-10,x+dx+10,torso_top+dy+10),outline='#fff6ea',width=3)
    if 'jacket straps' in accessory:
        for dx in (-28,28): line(d,[(x+dx,torso_top+8),(x+dx,y-leg_h)],fill='#3a2a22',width=9)
        d.rectangle((x-torso_w,torso_top+62,x+torso_w,torso_top+82),fill='#3a2a22',outline=INK,width=2)
    if 'diamonds' in accessory:
        for dx,dy,c in [(-26,42,'#2456a6'),(24,42,'#c1274d'),(-26,92,'#c1274d'),(24,92,'#2456a6')]:
            d.polygon([(x+dx,torso_top+dy-20),(x+dx+17,torso_top+dy),(x+dx,torso_top+dy+20),(x+dx-17,torso_top+dy)],fill=c,outline=INK,width=2)
    if 'armor panels' in accessory:
        for dy in (24,58,92): line(d,[(x-torso_w+8,torso_top+dy),(x+torso_w-8,torso_top+dy)],fill='#f2c14e',width=4)
        line(d,[(x,torso_top+70),(x,y-leg_h)],fill='#f2c14e',width=4)
    if 'muscles' in accessory:
        for side in (-1,1):
            d.ellipse((x+side*(torso_w+8)-34,torso_top+12,x+side*(torso_w+8)+34,torso_top+92),fill=skin,outline=INK,width=4)
            d.arc((x+side*(torso_w+8)-22,torso_top+30,x+side*(torso_w+8)+22,torso_top+78),300,90,fill='#3f7a42',width=4)
        # Pecs
        for side in (-1,1):
            d.rounded_rectangle((x+side*38-34,torso_top+22,x+side*38+34,torso_top+64),radius=16,fill=skin,outline='#3f7a42',width=4)
        # Six pack: three rows, two columns, shaded
        for row in range(3):
            for side in (-1,1):
                ax=x+side*20; ay=torso_top+76+row*30
                d.rounded_rectangle((ax-19,ay,ax+19,ay+26),radius=9,fill='#6fbf73',outline='#3f7a42',width=3)
                d.arc((ax-14,ay+4,ax+14,ay+22),20,160,fill='#3f7a42',width=2)
        line(d,[(x,torso_top+70),(x,torso_top+166)],fill='#3f7a42',width=4)
        # Veins and traps
        for side in (-1,1):
            line(d,[(x+side*58,torso_top+18),(x+side*34,torso_top+44)],fill='#3f7a42',width=3)
            line(d,[(x+side*(torso_w+2),torso_top+44),(x+side*(torso_w-14),torso_top+78)],fill='#3f7a42',width=3)
    if 'trunks' in accessory:
        d.rectangle((x-torso_w,y-leg_h-30,x+torso_w,y-leg_h+16),fill='#c1272d',outline=INK,width=3)
    if 'open vest' in accessory:
        d.polygon([(x-24,torso_top+8),(x+24,torso_top+8),(x+14,y-leg_h-6),(x-14,y-leg_h-6)],fill=skin,outline=INK,width=3)
        line(d,[(x-8,torso_top+52),(x+10,torso_top+70)],fill='#c98a6a',width=4)
        line(d,[(x+10,torso_top+52),(x-8,torso_top+70)],fill='#c98a6a',width=4)
    if 'blue undershirt' in accessory:
        d.polygon([(x-30,torso_top+4),(x+30,torso_top+4),(x,y-leg_h-34)],fill='#2456c8',outline=INK,width=3)
    if 'blue shoulders' in accessory:
        for side in (-1,1):
            d.rounded_rectangle((x+side*torso_w-(34 if side>0 else 0),torso_top,x+side*torso_w+(0 if side>0 else 34),torso_top+58),radius=12,fill='#2456c8',outline=INK,width=3)
    if 'white apron' in accessory:
        d.rounded_rectangle((x-30,torso_top+52,x+30,y-leg_h+8),radius=12,fill='#fff6ea',outline=INK,width=3)
        line(d,[(x-30,torso_top+52),(x+30,torso_top+52)],fill='#e8a7bf',width=6)
    if 'patchwork skirt' in accessory:
        for i,c in enumerate(['#c98aa0','#7fb8a0','#dfba65','#8a6bb8']):
            d.polygon([(x-torso_w+i*27,torso_top+104),(x-torso_w+(i+1)*27,torso_top+104),(x-torso_w+(i+1)*30,y-leg_h+22),(x-torso_w+i*30-8,y-leg_h+22)],fill=c,outline=INK,width=2)
    if 'uniform buttons' in accessory or 'dress buttons' in accessory:
        for dy in (34,64,94): d.ellipse((x-6,torso_top+dy,x+6,torso_top+dy+12),fill='#ffd778',outline=INK,width=2)
    if 'cream belly' in accessory:
        d.ellipse((x-30,torso_top+40,x+30,torso_top+124),fill='#f2d8ae',outline=INK,width=3)
    if 'chain' in accessory:
        for i in range(7):
            cx=x-42+i*14; cy2=torso_top+34+abs(i-3)*7
            d.ellipse((cx-7,cy2-7,cx+7,cy2+7),outline='#8a94a6',width=3)
    if 'cloak hem' in accessory or 'cloak dress' in accessory:
        d.polygon([(x-torso_w,torso_top+96),(x+torso_w,torso_top+96),(x+torso_w+16,y-leg_h+30),(x-torso_w-16,y-leg_h+30)],fill=bottom,outline=INK,width=3)
    if 'black belt' in accessory:
        d.rectangle((x-torso_w,y-leg_h-22,x+torso_w,y-leg_h+2),fill=INK,outline=INK,width=2)
        d.rectangle((x-14,y-leg_h-20,x+14,y-leg_h),fill=None,outline='#ffd778',width=4)
    # Reference precise outfit details.
    if 'jagged collar' in accessory:
        pts=[]
        for i in range(9):
            pts.append((x-40+i*10,torso_top+2)); pts.append((x-35+i*10,torso_top+30))
        d.polygon(pts+[(x+40,torso_top-8),(x-40,torso_top-8)],fill='#fff6ea',outline=INK,width=3)
    if 'collared shirt' in accessory:
        for side in (-1,1): d.polygon([(x,torso_top+30),(x+side*30,torso_top+2),(x+side*12,torso_top-6)],fill='#e8872e',outline=INK,width=3)
        for dy in (44,72,100): line(d,[(x-torso_w+8,torso_top+dy),(x+torso_w-8,torso_top+dy)],fill='#8e1f24',width=4)
    if 'fur collar' in accessory:
        d.rounded_rectangle((x-42,torso_top-16,x+42,torso_top+26),radius=18,fill='#fff6ea',outline=INK,width=3)
        for i in range(6):
            d.polygon([(x-torso_w+i*18,y-leg_h-6),(x-torso_w+i*18+18,y-leg_h-6),(x-torso_w+i*18+9,y-leg_h+22)],fill=top,outline=INK,width=2)
    if 'cream chest' in accessory:
        d.ellipse((x-26,torso_top+16,x+26,torso_top+116),fill='#f2d8ae',outline=INK,width=3)
    if 'tailcoat' in accessory:
        for side in (-1,1): d.polygon([(x+side*10,y-leg_h),(x+side*38,y-leg_h),(x+side*30,y-34)],fill=top,outline=INK,width=3)
        d.polygon([(x-18,torso_top+6),(x+18,torso_top+6),(x,y-leg_h-20)],fill='#fff6ea',outline=INK,width=2)
    if 'fur jagged' in accessory:
        for i in range(10):
            fx=x-torso_w+i*(torso_w*2//9)
            d.polygon([(fx,torso_top+118),(fx+12,torso_top+118),(fx+6,torso_top+146)],fill=top,outline=INK,width=2)
    if 'purple buttons' in accessory:
        for dy in (42,84): d.ellipse((x-11,torso_top+dy,x+11,torso_top+dy+22),fill='#8a4fb8',outline=INK,width=2)
        for i in range(7):
            d.arc((x-42+i*14,torso_top+112,x-28+i*14,torso_top+132),0,180,fill='#fff6ea',width=4)
    if 'nightgown' in accessory:
        d.polygon([(x-torso_w,torso_top+40),(x+torso_w,torso_top+40),(x+torso_w+20,y-leg_h+24),(x-torso_w-20,y-leg_h+24)],fill='#f2b8c8',outline=INK,width=3)
        for dx in range(-36,40,18): d.ellipse((x+dx-10,torso_top+2,x+dx+10,torso_top+22),fill='#fff6ea',outline=INK,width=2)
    if 'stitches' in accessory:
        for dy in (30,70,110): line(d,[(x-torso_w+8,torso_top+dy),(x+torso_w-8,torso_top+dy)],fill=INK,width=2)
    if 'shoulder guards' in accessory:
        for side in (-1,1): d.ellipse((x+side*(torso_w+6)-30,torso_top-8,x+side*(torso_w+6)+30,torso_top+44),fill='#f2ead8',outline='#dfba65',width=5)
        for dy in (66,84,102): line(d,[(x-torso_w+10,torso_top+dy),(x+torso_w-10,torso_top+dy)],fill='#b8862e',width=3)
    if 'cloud shapes' in accessory:
        for dx,dy in [(-26,44),(22,84),(-6,118)]:
            for ox in (-16,0,16): d.ellipse((x+dx+ox-15,torso_top+dy-13,x+dx+ox+15,torso_top+dy+13),fill='#b23a2e',outline='#fff6ea',width=3)
        d.rectangle((x-34,torso_top-24,x+34,torso_top+18),fill='#17171c',outline='#c1272d',width=5)
    if 'cape clasps' in accessory:
        for side in (-1,1): d.ellipse((x+side*34-12,torso_top+8,x+side*34+12,torso_top+32),fill=INK,outline='#fff',width=2)
        line(d,[(x,torso_top+14),(x,torso_top+52)],fill=INK,width=4)
    if 'yellow sash' in accessory:
        d.rectangle((x-torso_w,y-leg_h-26,x+torso_w,y-leg_h+2),fill='#f2c230',outline=INK,width=3)
        d.polygon([(x+torso_w-8,y-leg_h),(x+torso_w+16,y-leg_h),(x+torso_w+8,y-leg_h+52)],fill='#f2c230',outline=INK,width=3)
    if 'white cuffs' in accessory and 'blue shorts' in accessory:
        for side in (-1,1): d.rectangle((x+side*26-18,y-leg_h+44,x+side*26+18,y-leg_h+62),fill='#fff6ea',outline=INK,width=3)
    if 'kanji patch' in accessory:
        d.ellipse((x+16,torso_top+34,x+46,torso_top+64),fill='#fff6ea',outline=INK,width=2)
        d.text((x+31,torso_top+49),'悟',font=font(19),fill=INK,anchor='mm')
        d.rectangle((x-torso_w,y-leg_h-24,x+torso_w,y-leg_h+2),fill='#2456c8',outline=INK,width=3)
        for side in (-1,1): d.polygon([(x+side*6,y-leg_h),(x+side*20,y-leg_h),(x+side*14,y-leg_h+44)],fill='#2456c8',outline=INK,width=2)
    if 'shippuden jacket' in accessory:
        d.rectangle((x-torso_w,torso_top,x+torso_w,torso_top+62),fill='#23232e',outline=INK,width=3)
        d.rectangle((x-30,torso_top-22,x+30,torso_top+22),fill='#23232e',outline=INK,width=3)
        line(d,[(x,torso_top+8),(x,y-leg_h)],fill=INK,width=5)
        d.rounded_rectangle((x+18,y-leg_h+34,x+52,y-leg_h+72),radius=6,fill='#3a4658',outline=INK,width=3)
        d.rectangle((x+14,y-leg_h+22,x+54,y-leg_h+38),fill='#fff6ea',outline=INK,width=2)
    if 'haori' in accessory:
        for side in (-1,1): d.polygon([(x+side*18,torso_top),(x+side*(torso_w+12),torso_top+10),(x+side*(torso_w+8),y-leg_h+16),(x+side*24,y-leg_h+16)],fill='#4a3226',outline=INK,width=3)
        for i in range(4):
            for j in range(2):
                d.rectangle((x-38+i*19,torso_top+78+j*19,x-19+i*19,torso_top+97+j*19),fill='#c1272d' if (i+j)%2 else '#fff6ea',outline=INK,width=2)
    if 'cropped jacket' in accessory:
        d.rectangle((x-torso_w,torso_top,x+torso_w,torso_top+78),fill='#6b4a3a',outline=INK,width=3)
        d.polygon([(x-24,torso_top+4),(x+24,torso_top+4),(x+16,torso_top+92),(x-16,torso_top+92)],fill='#fff6ea',outline=INK,width=2)
        for side in (-1,1):
            d.rounded_rectangle((x+side*(torso_w+18)-20,y-leg_h-34,x+side*(torso_w+18)+20,y-leg_h+44),radius=6,fill='#3a4658',outline=INK,width=3)
            line(d,[(x+side*10,torso_top+30),(x-side*30,y-leg_h-10)],fill='#3a2a22',width=8)
    if 'striped top' in accessory:
        for dy in range(18,132,24): d.rectangle((x-torso_w+4,torso_top+dy,x+torso_w-4,torso_top+dy+12),fill='#fff6ea')
    if 'jeans' in accessory:
        for side in (-1,1):
            line(d,[(x+side*26-10,y-leg_h+10),(x+side*26-10,y-24)],fill='#7fb8d8',width=3)
            d.rectangle((x+side*26-14,y-leg_h+4,x+side*26+14,y-leg_h+28),outline='#dfba65',width=3)
    if 'trunks' in accessory and 'black cowl' in accessory:
        d.rectangle((x-torso_w,y-leg_h-28,x+torso_w,y-leg_h+18),fill=INK,outline=INK,width=3)
    if 'utility pouches' in accessory:
        d.rectangle((x-torso_w,y-leg_h-30,x+torso_w,y-leg_h-4),fill='#dfba65',outline=INK,width=3)
        for dx in range(-42,46,21): d.rectangle((x+dx-9,y-leg_h-28,x+dx+9,y-leg_h-6),fill='#c8a24a',outline=INK,width=2)
    if 'blue sides' in accessory:
        for side in (-1,1): d.polygon([(x+side*torso_w,torso_top),(x+side*22,torso_top+20),(x+side*22,y-leg_h),(x+side*torso_w,y-leg_h)],fill='#2456a6',outline=INK,width=2)
    if 'yellow belt' in accessory:
        d.rectangle((x-torso_w,y-leg_h-34,x+torso_w,y-leg_h-12),fill='#f2c230',outline=INK,width=3)
        d.ellipse((x-11,y-leg_h-32,x+11,y-leg_h-14),fill='#dfba65',outline=INK,width=2)
    if 'big shield' in accessory:
        d.polygon([(x-38,torso_top+22),(x+38,torso_top+22),(x+26,torso_top+78),(x,torso_top+96),(x-26,torso_top+78)],fill='#ffd778',outline='#c1272d',width=6)
        d.text((x,torso_top+54),'S',font=font(42),fill='#c1272d',anchor='mm')
    if 'gold arms' in accessory:
        d.rectangle((x-torso_w+8,torso_top+76,x+torso_w-8,torso_top+104),fill='#dfba65',outline=INK,width=2)
    if 'split jacket' in accessory:
        d.polygon([(x-torso_w,torso_top),(x,torso_top),(x,y-leg_h),(x-torso_w,y-leg_h)],fill='#e06a8a',outline=INK,width=3)
        d.polygon([(x,torso_top),(x+torso_w,torso_top),(x+torso_w,y-leg_h),(x,y-leg_h)],fill='#5b8ad0',outline=INK,width=3)
        d.polygon([(x-22,torso_top+6),(x+22,torso_top+6),(x+14,y-leg_h-8),(x-14,y-leg_h-8)],fill='#fff6ea',outline=INK,width=2)
        d.rectangle((x-26,torso_top-12,x+26,torso_top+8),fill=INK,outline=INK,width=2)
    if 'leotard' in accessory:
        d.polygon([(x-30,torso_top+8),(x+30,torso_top+8),(x+24,y-leg_h+20),(x-24,y-leg_h+20)],fill='#17171c',outline=INK,width=3)
        d.ellipse((x-12,torso_top+2,x+12,torso_top+26),fill='#dfba65',outline=INK,width=2)
        d.ellipse((x-6,torso_top+8,x+6,torso_top+20),fill='#c1272d')
    # Texture layer: side shading and fabric folds on every outfit.
    for dx in (-30,-12,14,30):
        d.arc((x+dx-12,torso_top+96,x+dx+12,torso_top+150),20,160,fill='#8a94a6',width=3)
    if 'red sweater' in accessory:
        for dy in range(20,140,14):
            for dx in range(-42,46,14): line(d,[(x+dx,torso_top+dy),(x+dx+7,torso_top+dy+8)],fill='#8e1f24',width=2)
    if 'fur collar' in accessory:
        for dx in range(-36,40,18): d.text((x+dx,torso_top+58),'✿',font=font(17),fill='#f2d8ae',anchor='mm')
    if 'snowball' in accessory:
        for dx,dy in [(-38,60),(28,84),(-18,118),(40,132)]:
            d.text((x+dx,torso_top+dy),'✦',font=font(18),fill='#bfe0f2',anchor='mm')
    if 'fur jagged' in accessory:
        for dx in range(-46,50,13):
            line(d,[(x+dx,torso_top+24),(x+dx-6,torso_top+74)],fill='#17110d',width=3)
            line(d,[(x+dx,torso_top+70),(x+dx+6,torso_top+116)],fill='#17110d',width=3)
    if 'kimono pattern' in accessory:
        for dx in range(-36,42,24):
            for dy in (34,58):
                d.text((x+dx,torso_top+dy),'✿',font=font(16),fill='#ffffff',anchor='mm')
    if 'armor panels' in accessory or 'shoulder guards' in accessory:
        for dy in (18,48,78,108): line(d,[(x-torso_w+10,torso_top+dy),(x+torso_w-10,torso_top+dy)],fill='#8a94a6',width=3)
    if 'overalls' in accessory:
        d.rounded_rectangle((x-26,torso_top+78,x+26,torso_top+118),radius=8,outline='#dfba65',width=3)
        for dx in (-40,40): line(d,[(x+dx,torso_top+50),(x+dx,y-leg_h)],fill='#dfba65',width=2)
    if 'dress' in accessory or 'nightgown' in accessory:
        for dx in range(-36,42,18):
            for dy in (86,112): d.ellipse((x+dx-4,torso_top+dy,x+dx+4,torso_top+dy+8),fill='#ffffff')
    if 'gem belt' in accessory:
        d.rectangle((x-torso_w,y-leg_h-20,x+torso_w,y-leg_h+2),fill='#dfba65',outline=INK,width=3)
        for dx in (-30,0,30): d.ellipse((x+dx-8,y-leg_h-17,x+dx+8,y-leg_h-1),fill='#c1272d',outline=INK,width=2)
    sway=math.sin(t*5)*7
    arm_targets={
        'crossed':[(38,-205),(-38,-205)],'cry':[(-18,-330),(22,-330)],
        'write':[(-58,-205),(-18,-198)],'take':[(-88,-238),(58,-205)],
        'give':[(-92,-222),(58,-205)],'inspect':[(-62,-228),(62,-228)],
        'place':[(-70,-300),(58,-210)],'point':[(-96,-258),(58,-205)],
        'furious':[(-78,-300),(78,-300)],'remove':[(-82,-318),(62,-215)],
        'leave':[(-72,-190+sway),(72,-190-sway)],'scarf':[(-58,-238),(58,-238)],
        'talk':[(-76,-238+sway),(76,-252-sway)],'notice':[(-70,-250),(82,-300)],
        'build':[(-58,-190+sway),(58,-190-sway)],'freeze':[(-84,-272),(84,-272)],
        'recount':[(-88,-300),(70,-220)],'curtains':[(-96,-300),(58,-215)],
        'agree':[(-58,-205),(70,-248)],'cocoa':[(-62,-225),(62,-225)],
        'laugh':[(-48,-185),(48,-185)],'clipboard':[(-62,-225),(62,-225)],
        'vindicated':[(-96,-285),(58,-205)],'sit':[(-62,-175),(62,-175)],
        'door':[(-88,-245),(58,-205)],'pour':[(-78,-240),(62,-215)],
        'window':[(-92,-285),(58,-205)],'soft':[(-62,-205),(62,-205)],
        'toast':[(-58,-205),(82,-300)],'wave':[(-62,-205),(84,-318+sway)],
        'carry':[(-58,-220),(58,-220)],'present':[(-88,-232),(58,-205)],
        'decorate':[(-82,-318),(62,-215)],'walk':[(-72,-190+sway),(72,-190-sway)],
        'shrug':[(-88,-255),(88,-255)],
    }
    targets=arm_targets.get(pose,arm_targets['soft'])
    shoulder_y=torso_top+22
    hands=[]
    for idx,(tx,ty) in enumerate(targets):
        side=-1 if idx==0 else 1
        shoulder=(x+side*(torso_w-4),shoulder_y); hand=(x+tx,y+ty+ (150-leg_h))
        elbow=((shoulder[0]+hand[0])/2+side*10,(shoulder[1]+hand[1])/2+16)
        line(d,[shoulder,elbow,hand],fill=top,width=30)
        line(d,[shoulder,elbow,hand],width=3)
        glove='#c1272d' if 'red gloves' in accessory or 'gauntlets' in accessory else '#fff6ea' if 'white gloves' in accessory else INK if 'black gloves' in accessory else skin
        d.ellipse((hand[0]-13,hand[1]-13,hand[0]+13,hand[1]+13),fill=glove,outline=INK,width=3)
        hands.append(hand)
        if 'wristbands' in accessory:
            d.ellipse((hand[0]-16,hand[1]-16,hand[0]+16,hand[1]+16),outline='#2456c8',width=7)
        if 'shoulder tattoo' in accessory and side<0:
            d.text((shoulder[0],shoulder[1]+18),'✿',font=font(26),fill='#2456a6',anchor='mm')
        if 'gauntlets' in accessory:
            line(d,[elbow,hand],fill='#c1272d',width=34)
        if 'gauntlet fins' in accessory:
            for i in range(3):
                fx=elbow[0]+(hand[0]-elbow[0])*i//3; fy=elbow[1]+(hand[1]-elbow[1])*i//3
                d.polygon([(fx,fy),(fx+side*26,fy-10),(fx,fy+14)],fill=INK,outline=INK,width=2)
        if 'tan arms' in accessory:
            line(d,[shoulder,elbow,hand],fill='#f2d8ae',width=20)
        if 'stick arms' in accessory:
            line(d,[shoulder,elbow,hand],fill='#6b4423',width=7)
            for a in (-18,0,18): line(d,[hand,(hand[0]+a,hand[1]-22)],fill='#6b4423',width=4)
    if pose=='scarf' or 'scarf' in accessory:
        d.rounded_rectangle((x-58,torso_top-22,x+58,torso_top+34),radius=24,fill='#e8dcc0',outline=INK,width=4)
    cy=torso_top-head_r+8
    if 'antlers' in accessory:
        for side in (-1,1):
            line(d,[(x+side*24,cy-head_r+6),(x+side*48,cy-head_r-52)],fill='#8e6b4a',width=7)
            line(d,[(x+side*36,cy-head_r-24),(x+side*62,cy-head_r-38)],fill='#8e6b4a',width=5)
            line(d,[(x+side*44,cy-head_r-42),(x+side*40,cy-head_r-68)],fill='#8e6b4a',width=5)
    if 'horns' in accessory:
        for side in (-1,1):
            d.polygon([(x+side*26,cy-head_r+10),(x+side*66,cy-head_r-34),(x+side*58,cy-head_r-62),(x+side*34,cy-head_r-18)],fill='#d8c8a8',outline=INK,width=3)
    if 'cowl ears' in accessory:
        for side in (-1,1):
            d.polygon([(x+side*30,cy-head_r+14),(x+side*38,cy-head_r-48),(x+side*12,cy-head_r+2)],fill=top,outline=INK,width=3)
    if 'quills' in accessory:
        for i,dx in enumerate((-30,-12,8,28)):
            d.polygon([(x+dx,cy-head_r+18),(x+dx-34,cy-head_r-34-i*8),(x+dx+18,cy-head_r+2)],fill=hair,outline=INK,width=3)
    if style=='ears':
        for side in (-1,1):
            d.polygon([(x+side*28,cy-head_r+8),(x+side*62,cy-head_r-52),(x+side*58,cy-8)],fill=hair,outline=INK,width=3)
    d.ellipse((x-head_r,cy-head_r,x+head_r,cy+head_r),fill=skin,outline=INK,width=4)
    if style=='spiky':
        pts=[]
        for i in range(7):
            pts.append((x-head_r+i*(2*head_r/6),cy-head_r+16))
            pts.append((x-head_r+(i+.5)*(2*head_r/6),cy-head_r-34-((i%3)*10)))
        d.polygon(pts+[(x+head_r,cy-head_r+22),(x-head_r,cy-head_r+22)],fill=hair,outline=INK,width=3)
    elif style in ('long','braids'):
        d.pieslice((x-head_r-4,cy-head_r-8,x+head_r+4,cy+head_r),180,360,fill=hair,outline=INK,width=3)
        for side in (-1,1):
            d.rounded_rectangle((x+side*(head_r-6)-13,cy-18,x+side*(head_r-6)+13,cy+118),radius=12,fill=hair,outline=INK,width=3)
            if style=='braids':
                for yy in range(int(cy+8),int(cy+112),22):
                    line(d,[(x+side*(head_r-6)-11,yy),(x+side*(head_r-6)+11,yy+12)],fill=INK,width=2)
    elif style=='buns':
        d.pieslice((x-head_r-4,cy-head_r-8,x+head_r+4,cy+head_r),180,360,fill=hair,outline=INK,width=3)
        for side in (-1,1): d.ellipse((x+side*head_r-20,cy-head_r-30,x+side*head_r+20,cy-head_r+10),fill=hair,outline=INK,width=3)
    elif style=='bob':
        d.rounded_rectangle((x-head_r-8,cy-head_r-8,x+head_r+8,cy+head_r-6),radius=30,fill=hair,outline=INK,width=3)
        d.ellipse((x-head_r+10,cy-head_r+18,x+head_r-10,cy+head_r-2),fill=skin)
        d.pieslice((x-head_r-6,cy-head_r-10,x+head_r+6,cy+head_r-18),180,360,fill=hair,outline=INK,width=3)
    elif style=='swoop':
        d.pieslice((x-head_r-4,cy-head_r-10,x+head_r+4,cy+head_r),180,360,fill=hair,outline=INK,width=3)
        d.polygon([(x-head_r,cy-head_r+18),(x+head_r,cy-head_r+8),(x+head_r-8,cy-head_r+26),(x-head_r+16,cy-head_r+28)],fill=hair,outline=INK,width=3)
    elif style=='curly':
        for dx in range(-34,38,17):
            d.ellipse((x+dx-15,cy-head_r-18,x+dx+15,cy-head_r+18),fill=hair,outline=INK,width=3)
    elif style=='pigtails':
        d.pieslice((x-head_r-4,cy-head_r-8,x+head_r+4,cy+head_r),180,360,fill=hair,outline=INK,width=3)
        for side,c in ((-1,'#e06a8a'),(1,'#5b8ad0')):
            d.ellipse((x+side*(head_r+8)-20,cy-head_r-26,x+side*(head_r+8)+20,cy-head_r+16),fill=c,outline=INK,width=3)
            d.rounded_rectangle((x+side*(head_r+10)-13,cy-head_r+8,x+side*(head_r+10)+13,cy+72),radius=12,fill=c,outline=INK,width=3)
    elif style=='hat':
        if 'pointed' in accessory or 'elf hat' in accessory:
            d.polygon([(x-head_r-6,cy-head_r+22),(x+10,cy-head_r-78),(x+head_r+8,cy-head_r+22)],fill=top,outline=INK,width=4)
            d.ellipse((x+2,cy-head_r-88,x+20,cy-head_r-70),fill='#fff6ea',outline=INK,width=3) if 'no pom' not in accessory else None
            d.rounded_rectangle((x-head_r-10,cy-head_r+14,x+head_r+10,cy-head_r+30),radius=8,fill='#fff6ea',outline=INK,width=3)
        elif 'straw hat' in accessory:
            d.ellipse((x-head_r-34,cy-head_r+2,x+head_r+34,cy-head_r+30),fill='#e8c96a',outline=INK,width=4)
            d.pieslice((x-head_r+2,cy-head_r-34,x+head_r-2,cy-head_r+22),180,360,fill='#e8c96a',outline=INK,width=3)
            d.rectangle((x-head_r+4,cy-head_r+2,x+head_r-4,cy-head_r+14),fill='#c1272d')
        else:
            d.pieslice((x-head_r-8,cy-head_r-30,x+head_r+8,cy-head_r+34),180,360,fill=top,outline=INK,width=4)
            d.rounded_rectangle((x-head_r-18,cy-head_r+8,x+head_r+18,cy-head_r+26),radius=8,fill=top,outline=INK,width=3)
            if 'red cap' in accessory: d.text((x,cy-head_r-8),'M',font=font(24),fill='#fff',anchor='mm')
    if 'elf hat' in accessory and style!='hat':
        d.polygon([(x-head_r-4,cy-head_r+18),(x+16,cy-head_r-62),(x+head_r+6,cy-head_r+18)],fill=top,outline=INK,width=4)
        d.ellipse((x+8,cy-head_r-72,x+26,cy-head_r-54),fill='#ffd778',outline=INK,width=3)
        d.rounded_rectangle((x-head_r-8,cy-head_r+12,x+head_r+8,cy-head_r+26),radius=7,fill='#c1272d',outline=INK,width=3)
    if 'top hat' in accessory:
        hat_c='#8a94a6' if 'grey' in accessory else INK
        d.rectangle((x-30,cy-head_r-66,x+30,cy-head_r+12),fill=hat_c,outline=INK,width=3)
        d.ellipse((x-head_r-22,cy-head_r+2,x+head_r+22,cy-head_r+24),fill=hat_c,outline=INK,width=3)
        if 'pink flower' in accessory:
            for a in range(6):
                import math as _m
                d.ellipse((x+34+_m.cos(a)*13-9,cy-head_r-34+_m.sin(a)*13-9,x+34+_m.cos(a)*13+9,cy-head_r-34+_m.sin(a)*13+9),fill='#e8a7bf',outline=INK,width=2)
            d.ellipse((x+26,cy-head_r-42,x+42,cy-head_r-26),fill='#ffd778')
        else:
            d.rectangle((x-30,cy-head_r-12,x+30,cy-head_r+4),fill='#c1272d')
    if 'headband' in accessory or 'forehead protector' in accessory:
        d.rectangle((x-head_r,cy-head_r+16,x+head_r,cy-head_r+38),fill='#2456c8' if 'headband' in accessory else '#3a4658',outline=INK,width=3)
        d.rounded_rectangle((x-18,cy-head_r+19,x+18,cy-head_r+35),radius=4,fill='#c8d4dc',outline=INK,width=2)
    if 'red bow' in accessory or 'pink ribbon' in accessory:
        bow_c='#c1272d' if 'red bow' in accessory else '#e06a8a'
        for side in (-1,1): d.polygon([(x+26,cy-head_r-6),(x+26+side*28,cy-head_r-24),(x+26+side*28,cy-head_r+12)],fill=bow_c,outline=INK,width=3)
        d.ellipse((x+19,cy-head_r-13,x+33,cy-head_r+1),fill='#ffd778',outline=INK,width=2)
    elif style=='mask':
        d.pieslice((x-head_r-4,cy-head_r-8,x+head_r+4,cy+head_r),180,360,fill=top,outline=INK,width=3)
        d.rectangle((x-head_r,cy-24,x+head_r,cy+18),fill=top,outline=INK,width=3)
    elif style=='hood':
        d.pieslice((x-head_r-12,cy-head_r-16,x+head_r+12,cy+head_r+16),180,360,fill=top,outline=INK,width=4)
    elif style=='mohawk':
        d.polygon([(x-16,cy-head_r+18),(x,cy-head_r-58),(x+16,cy-head_r+18)],fill=hair,outline=INK,width=3)
    if 'blindfold' in accessory:
        d.rectangle((x-head_r,cy-18,x+head_r,cy+4),fill=INK)
    elif 'glasses' in accessory:
        for dx in (-18,18): d.ellipse((x+dx-15,cy-16,x+dx+15,cy+14),outline=INK,width=4)
    else:
        for dx in (-18,18):
            d.ellipse((x+dx-12,cy-15,x+dx+12,cy+9),fill='#fff6da',outline=INK,width=3)
            d.ellipse((x+dx-4,cy-8,x+dx+5,cy+4),fill=INK)
    brow_drop=8 if pose in ('furious','recount') else -4 if pose in ('laugh','soft','toast') else 0
    line(d,[(x-30,cy-28+brow_drop),(x-6,cy-22+brow_drop)],width=6)
    line(d,[(x+30,cy-28+brow_drop),(x+6,cy-22+brow_drop)],width=6)
    if 'gold faceplate' in accessory:
        d.rounded_rectangle((x-head_r+6,cy-head_r+16,x+head_r-6,cy+head_r-4),radius=18,fill='#f2c14e',outline=INK,width=3)
        for dx in (-18,18):
            d.polygon([(x+dx-14,cy-8),(x+dx+14,cy-12),(x+dx+10,cy+4),(x+dx-10,cy+4)],fill='#bfe8ff',outline=INK,width=2)
        line(d,[(x-14,cy+26),(x+14,cy+26)],width=4)
    if 'white eye lenses' in accessory:
        for dx in (-18,18):
            d.polygon([(x+dx-15,cy-14),(x+dx+15,cy-18),(x+dx+11,cy+10),(x+dx-11,cy+10)],fill='#fff',outline=INK,width=3)
    if 'red nose' in accessory:
        d.ellipse((x-13,cy+2,x+13,cy+28),fill='#e02a2a',outline=INK,width=3)
        d.ellipse((x-6,cy+6,x+2,cy+14),fill='#ffb3b3')
    if 'carrot nose' in accessory:
        d.polygon([(x,cy+8),(x+52,cy+18),(x,cy+26)],fill='#e07a2e',outline=INK,width=3)
        for dx in (-20,20): d.ellipse((x+dx-5,cy-12,x+dx+5,cy-2),fill=INK)
    if 'mustache' in accessory:
        d.pieslice((x-30,cy+10,x+2,cy+38),0,180,fill=hair,outline=INK,width=3)
        d.pieslice((x-2,cy+10,x+30,cy+38),0,180,fill=hair,outline=INK,width=3)
    if 'bamboo muzzle' in accessory:
        d.rounded_rectangle((x-30,cy+14,x+30,cy+38),radius=12,fill='#a8c686',outline=INK,width=3)
        for dx in (-16,0,16): line(d,[(x+dx,cy+15),(x+dx,cy+37)],fill='#5a7a3a',width=3)
    if 'whisker marks' in accessory:
        for side in (-1,1):
            for dy in (8,16,24): line(d,[(x+side*24,cy+dy),(x+side*38,cy+dy-3)],width=2)
    if 'heart cheek' in accessory:
        d.text((x+24,cy+12),'♥',font=font(20),fill='#c1274d',anchor='mm')
    if 'forehead gem' in accessory:
        d.polygon([(x,cy-head_r+18),(x+9,cy-head_r+32),(x,cy-head_r+46),(x-9,cy-head_r+32)],fill='#c1272d',outline=INK,width=2)
    if 'hair curl' in accessory:
        d.arc((x-4,cy-head_r+8,x+22,cy-head_r+34),300,120,fill=hair,width=6)
    if 'widow peak' in accessory:
        d.polygon([(x-16,cy-head_r+18),(x,cy-head_r+42),(x+16,cy-head_r+18)],fill=hair,outline=INK,width=2)
    if 'cheek scar' in accessory:
        line(d,[(x-28,cy+2),(x-16,cy+18)],fill='#c98a6a',width=3)
        line(d,[(x-28,cy+18),(x-16,cy+2)],fill='#c98a6a',width=3)
    if 'stitched smile' in accessory:
        d.arc((x-18,cy+8,x+20,cy+38),15,165,fill=INK,width=3)
        for dx in (-12,-2,8): line(d,[(x+dx,cy+24),(x+dx,cy+34)],width=2)
    if 'red scarf' in accessory:
        d.rounded_rectangle((x-42,torso_top-18,x+42,torso_top+20),radius=16,fill='#c1272d',outline=INK,width=3)
        d.rectangle((x+18,torso_top+14,x+40,torso_top+74),fill='#c1272d',outline=INK,width=3)
    # Reference face specials.
    if 'blue eyes' in accessory or 'pink eyes' in accessory or 'red eyes' in accessory:
        ec='#2e6fd0' if 'blue eyes' in accessory else '#e06a9a' if 'pink eyes' in accessory else '#c1272d'
        for dx in (-18,18): d.ellipse((x+dx-7,cy-14,x+dx+7,cy+4),fill=ec,outline=INK,width=2)
    if 'lashes' in accessory:
        for dx in (-18,18):
            for a in (-12,0,12): line(d,[(x+dx+a//2,cy-18),(x+dx+a,cy-28)],width=3)
    if 'rosy cheeks' in accessory:
        for dx in (-30,30): d.ellipse((x+dx-11,cy+10,x+dx+11,cy+26),fill='#f2a7a7')
    if 'hollow sockets' in accessory:
        for dx in (-19,19): d.ellipse((x+dx-17,cy-24,x+dx+17,cy+16),fill=INK)
        for dx in (-7,7): d.ellipse((x+dx-3,cy+12,x+dx+3,cy+22),fill=INK)
        d.arc((x-30,cy+10,x+32,cy+48),15,165,fill=INK,width=4)
        for dx in range(-24,28,12): line(d,[(x+dx,cy+30),(x+dx,cy+42)],width=3)
    if 'white slits' in accessory:
        d.rounded_rectangle((x-head_r,cy-head_r,x+head_r,cy+16),radius=20,fill='#17171c',outline=INK,width=3)
        for side in (-1,1):
            d.polygon([(x+side*34,cy-16),(x+side*6,cy-6),(x+side*10,cy+6),(x+side*32,cy-2)],fill='#fff')
            d.polygon([(x+side*30,cy-head_r+12),(x+side*38,cy-head_r-52),(x+side*12,cy-head_r+2)],fill='#17171c',outline=INK,width=3)
    if 'radiating webs' in accessory:
        for a in range(10):
            import math as _m
            line(d,[(x,cy+8),(x+_m.cos(a*0.63)*head_r,cy+8+_m.sin(a*0.63)*head_r)],fill=INK,width=2)
        for r in (16,30,44):
            d.ellipse((x-r,cy+8-r,x+r,cy+8+r),outline=INK,width=2)
    if 'teardrop lenses' in accessory:
        for side in (-1,1):
            d.polygon([(x+side*38,cy-22),(x+side*6,cy-14),(x+side*12,cy+18),(x+side*34,cy+10)],fill='#fff',outline=INK,width=4)
    if 'deadpan' in accessory or 'blank face' in accessory:
        d.rectangle((x-34,cy+14,x+34,cy+42),fill=skin)
        line(d,[(x-13,cy+28),(x+13,cy+28)],width=4)
        if 'blank face' in accessory:
            for dx in (-18,18):
                d.ellipse((x+dx-13,cy-20,x+dx+13,cy+8),fill='#fff',outline=INK,width=3)
                d.ellipse((x+dx-3,cy-10,x+dx+3,cy-2),fill=INK)
    if 'scowl' in accessory or 'brow ridge' in accessory:
        for side in (-1,1): line(d,[(x+side*36,cy-28),(x+side*6,cy-14)],width=8)
        d.rectangle((x-30,cy+16,x+30,cy+44),fill=skin)
        if 'grimace' in accessory:
            d.rounded_rectangle((x-24,cy+18,x+24,cy+42),radius=6,fill='#fff',outline=INK,width=3)
            for dx in range(-16,20,11): line(d,[(x+dx,cy+19),(x+dx,cy+41)],width=2)
        else:
            line(d,[(x-14,cy+34),(x+16,cy+28)],width=4)
    if 'toothy grin' in accessory:
        d.rounded_rectangle((x-26,cy+14,x+28,cy+42),radius=10,fill='#fff',outline=INK,width=3)
        for dx in range(-14,24,12): line(d,[(x+dx,cy+16),(x+dx,cy+40)],width=2)
    if 'tear troughs' in accessory:
        for side in (-1,1): line(d,[(x+side*10,cy+2),(x+side*16,cy+34)],fill='#8a6b5a',width=3)
    if 'muzzle' in accessory and 'bamboo' not in accessory:
        d.ellipse((x-34,cy+2,x+34,cy+48),fill='#f2d8ae',outline=INK,width=3)
        if 'glowing nose' in accessory:
            d.ellipse((x-15,cy+8,x+15,cy+38),fill='#e02a2a',outline=INK,width=3)
            for a in range(8):
                import math as _m
                line(d,[(x+_m.cos(a)*20,cy+23+_m.sin(a)*20),(x+_m.cos(a)*30,cy+23+_m.sin(a)*30)],fill='#ffb3b3',width=3)
        if 'joined eyes' in accessory:
            d.ellipse((x-30,cy-34,x+30,cy+10),fill='#fff',outline=INK,width=3)
            for dx in (-11,11): d.ellipse((x+dx-6,cy-22,x+dx+6,cy-2),fill='#2e8a4f',outline=INK,width=2)
            d.ellipse((x-8,cy+8,x+8,cy+20),fill=INK)
    if 'tongue' in accessory:
        d.rounded_rectangle((x-11,cy+24,x+13,cy+72),radius=11,fill='#c1274d',outline=INK,width=3)
        for dx in (-18,18): d.polygon([(x+dx-7,cy+18),(x+dx+7,cy+18),(x+dx,cy+36)],fill='#fff',outline=INK,width=2)
    if 'button nose' in accessory:
        d.ellipse((x-12,cy+4,x+12,cy+28),fill='#c1272d',outline=INK,width=3)
        d.arc((x-22,cy+16,x+24,cy+44),15,165,fill='#2456c8',width=5)
    if 'blue brows' in accessory:
        for side in (-1,1): d.arc((x+side*26-16,cy-34,x+side*26+16,cy-12),180,360,fill='#7fb8d8',width=6)
        d.arc((x-20,cy+8,x+22,cy+40),15,165,fill='#c1272d',width=6)
    if 'big nose' in accessory:
        d.ellipse((x-20,cy-2,x+22,cy+34),fill='#f2b98a',outline=INK,width=3)
        for side in (-1,1): d.rounded_rectangle((x+side*(head_r-2)-8,cy-16,x+side*(head_r-2)+8,cy+22),radius=6,fill=hair,outline=INK,width=2)
    if 'cap circle' in accessory:
        d.ellipse((x-17,cy-head_r-26,x+17,cy-head_r+8),fill='#fff',outline=INK,width=2)
        d.text((x,cy-head_r-9),'M',font=font(24),fill='#c1272d',anchor='mm')
    if 'faceplate shape' in accessory:
        d.polygon([(x-36,cy-head_r+18),(x+36,cy-head_r+18),(x+28,cy+22),(x+14,cy+head_r-6),(x-14,cy+head_r-6),(x-28,cy+22)],fill='#f2c14e',outline=INK,width=3)
        for side in (-1,1): d.polygon([(x+side*30,cy-12),(x+side*6,cy-16),(x+side*10,cy+2),(x+side*28,cy+2)],fill='#bfe8ff',outline=INK,width=2)
        line(d,[(x-13,cy+28),(x+13,cy+28)],width=4)
    if 'bangs' in accessory:
        d.rectangle((x-head_r+4,cy-head_r+6,x+head_r-4,cy-head_r+34),fill=hair,outline=INK,width=2)
    if 'braids visible' in accessory:
        for side in (-1,1):
            for i in range(6):
                d.ellipse((x+side*(head_r-4)-13,cy+6+i*24,x+side*(head_r-4)+13,cy+32+i*24),fill='#17171c',outline='#5a5a66',width=3)
    if 'antenna curls' in accessory:
        for side in (-1,1):
            d.arc((x+side*22-18,cy-head_r-52,x+side*22+18,cy-head_r-8),270,90,fill=hair,width=6)
    if 'feather hat' in accessory:
        d.polygon([(x+30,cy-head_r-34),(x+66,cy-head_r-78),(x+52,cy-head_r-22)],fill='#c1272d',outline=INK,width=2)
        d.polygon([(x,cy-head_r-66),(x+head_r,cy-head_r+16),(x,cy-head_r+16)],fill='#f2c230',outline=INK,width=2)
    if 'flame hair' in accessory or 'goku hair' in accessory or 'naruto hair' in accessory:
        spikes=[(-42,-18),(-34,-74),(-16,-34),(-8,-92),(6,-40),(18,-84),(30,-36),(44,-62),(42,-14)]
        pts=[(x-head_r,cy-head_r+24)]+[(x+dx,cy-head_r+dy) for dx,dy in spikes]+[(x+head_r,cy-head_r+24)]
        d.polygon(pts,fill=hair,outline=INK,width=3)
    if 'wavy hair' in accessory:
        for side in (-1,1):
            for i in range(5):
                d.ellipse((x+side*(head_r+2)-24,cy-head_r+18+i*34,x+side*(head_r+2)+24,cy-head_r+62+i*34),fill=hair,outline=INK,width=3)
    if 'hair ends' in accessory:
        for side in (-1,1): d.rectangle((x+side*(head_r-2)-15,cy+92,x+side*(head_r-2)+15,cy+132),fill='#e07a2e',outline=INK,width=2)
    if 'blonde roots' in accessory:
        d.pieslice((x-head_r-4,cy-head_r-10,x+head_r+4,cy+head_r-20),180,360,fill='#f2d8ae',outline=INK,width=3)
    if 'quills back' in accessory:
        for i,dy in enumerate((-30,-6,20,44)):
            d.polygon([(x-18,cy-head_r+dy+30),(x-96,cy-head_r+dy+58),(x-10,cy-head_r+dy+62)],fill=hair,outline=INK,width=3)
        for side in (-1,1):
            d.polygon([(x+side*24,cy-head_r+12),(x+side*40,cy-head_r-34),(x+side*8,cy-head_r-2)],fill=hair,outline=INK,width=3)
            d.polygon([(x+side*24,cy-head_r+2),(x+side*33,cy-head_r-22),(x+side*15,cy-head_r-2)],fill='#f2d8ae')
    if 'flat hair' in accessory:
        d.rounded_rectangle((x-head_r+4,cy-head_r-4,x+head_r-4,cy-head_r+26),radius=10,fill=hair,outline=INK,width=3)
    if pose=='laugh':
        d.pieslice((x-16,cy+12,x+18,cy+42),0,180,fill='#5c2e2e',outline=INK,width=3)
    elif pose in ('soft','toast','agree','wave','present'):
        d.arc((x-13,cy+10,x+15,cy+34),20,150,fill=INK,width=4)
    elif pose=='cry':
        d.arc((x-14,cy+22,x+16,cy+44),200,340,fill=INK,width=4)
    else:
        line(d,[(x-11,cy+26),(x+13,cy+26)],width=4)

    # Signature held prop in the free hand: instant kid readable identity.
    hx,hy=hands[0] if hands else (x-80,y-220)
    hx-=18; hy+=6+math.sin(t*5)*3
    held=(visual.get('held') or '').lower()
    if 'report scroll' in held:
        d.rounded_rectangle((hx-16,hy-42,hx+22,hy+30),radius=8,fill='#fff6ea',outline=INK,width=3)
        d.text((hx+3,hy-18),'✓',font=font(24),fill='#2e7d4f',anchor='mm')
        for yy in (-2,12): line(d,[(hx-8,hy+yy),(hx+14,hy+yy)],fill='#986e50',width=2)
    elif 'paint can' in held:
        d.rounded_rectangle((hx-24,hy-28,hx+24,hy+30),radius=5,fill='#c8d4dc',outline=INK,width=3)
        d.rectangle((hx-24,hy-28,hx+24,hy-8),fill='#7fb8d8',outline=INK,width=2)
        d.arc((hx-22,hy-52,hx+22,hy-16),180,360,fill=INK,width=3)
    elif 'syrup' in held:
        d.rounded_rectangle((hx-18,hy-36,hx+18,hy+34),radius=9,fill='#8e4a22',outline=INK,width=3)
        d.rectangle((hx-9,hy-50,hx+9,hy-34),fill='#c1272d',outline=INK,width=2)
        d.ellipse((hx-12,hy-14,hx+12,hy+16),fill='#f2d8ae',outline=INK,width=2)
    elif held.startswith('bell '):
        d.ellipse((hx-20,hy-20,hx+20,hy+20),fill='#ffd778',outline=INK,width=3)
        line(d,[(hx-20,hy+8),(hx+20,hy+8)],fill='#b8862e',width=4)
    elif 'pumpkin' in held:
        d.ellipse((hx-30,hy-26,hx+30,hy+28),fill='#e07a2e',outline=INK,width=3)
        d.rectangle((hx-5,hy-40,hx+7,hy-24),fill='#3f6b3a',outline=INK,width=2)
        for dx in (-16,16):
            d.polygon([(hx+dx-9,hy-8),(hx+dx+9,hy-8),(hx+dx,hy+6)],fill=INK)
        d.arc((hx-18,hy+2,hx+18,hy+24),15,165,fill=INK,width=4)
    elif 'broom' in held:
        line(d,[(hx+18,hy-58),(hx-8,hy+34)],fill='#8e5a32',width=7)
        d.polygon([(hx-8,hy+30),(hx-34,hy+76),(hx+18,hy+76)],fill='#dfba65',outline=INK,width=3)
    elif 'bells' in held:
        for dx,dy in [(-16,-12),(14,2),(-4,24)]:
            d.ellipse((hx+dx-14,hy+dy-14,hx+dx+14,hy+dy+14),fill='#ffd778',outline=INK,width=3)
    elif 'icing bag' in held:
        d.polygon([(hx-22,hy-42),(hx+22,hy-42),(hx+4,hy+34),(hx-6,hy+34)],fill='#fff6ea',outline=INK,width=3)
        d.ellipse((hx-8,hy+30,hx+8,hy+46),fill='#e06a8a',outline=INK,width=2)
    elif 'invitation' in held:
        d.rounded_rectangle((hx-30,hy-24,hx+30,hy+28),radius=5,fill='#fff6ea',outline=INK,width=3)
        d.polygon([(hx-30,hy-24),(hx,hy+6),(hx+30,hy-24)],outline='#c1272d',width=4)
        d.ellipse((hx-8,hy+2,hx+8,hy+18),fill='#c1272d')
    elif 'needle' in held:
        line(d,[(hx-28,hy+34),(hx+30,hy-42)],fill='#c8d4dc',width=5)
        d.ellipse((hx+20,hy-50,hx+38,hy-32),outline=INK,width=3)
        d.arc((hx-42,hy-10,hx+20,hy+52),20,300,fill='#c1272d',width=4)
    elif 'energy ball' in held:
        for r,c in [(34,'#7fb8ff'),(25,'#bfe8ff'),(15,'#fff')]:
            d.ellipse((hx-r,hy-r,hx+r,hy+r),fill=c,outline='#2456c8',width=2)
    elif 'candy bag' in held:
        d.polygon([(hx-24,hy-18),(hx+24,hy-18),(hx+18,hy+38),(hx-18,hy+38)],fill='#e06a8a',outline=INK,width=3)
        for dx,c in [(-14,'#ffd778'),(2,'#7fb8d8'),(16,'#a8d8a0')]:
            d.ellipse((hx+dx-10,hy-38,hx+dx+10,hy-18),fill=c,outline=INK,width=2)
    elif 'crow' in held:
        d.ellipse((hx-30,hy-16,hx+24,hy+24),fill='#17171c',outline=INK,width=3)
        d.ellipse((hx+12,hy-34,hx+42,hy-4),fill='#17171c',outline=INK,width=3)
        d.polygon([(hx+38,hy-22),(hx+62,hy-14),(hx+38,hy-8)],fill='#dfba65',outline=INK,width=2)
        d.ellipse((hx+24,hy-24,hx+32,hy-16),fill='#c1272d')
        d.polygon([(hx-24,hy+8),(hx-58,hy+34),(hx-12,hy+24)],fill='#17171c',outline=INK,width=2)
    elif 'discount tag' in held:
        d.polygon([(hx-28,hy-34),(hx+24,hy-34),(hx+36,hy),(hx+10,hy+42),(hx-28,hy+20)],fill='#ffd778',outline=INK,width=3)
        d.text((hx,hy+2),'%',font=font(34),fill='#c1272d',anchor='mm')
    elif 'meat' in held:
        d.ellipse((hx-34,hy-30,hx+26,hy+30),fill='#b85a4a',outline=INK,width=3)
        line(d,[(hx+18,hy+18),(hx+42,hy+42)],fill='#fff6ea',width=13)
        d.ellipse((hx+34,hy+34,hx+56,hy+56),fill='#fff6ea',outline=INK,width=3)
    elif 'dragon ball' in held:
        d.ellipse((hx-28,hy-28,hx+28,hy+28),fill='#e8872e',outline=INK,width=3)
        for dx,dy in [(-12,-10),(12,-10),(0,8),(-14,16)]:
            d.text((hx+dx,hy+dy),'★',font=font(17),fill='#c1272d',anchor='mm')
    elif 'ramen' in held:
        d.pieslice((hx-36,hy-22,hx+36,hy+42),0,180,fill='#2456c8',outline=INK,width=3)
        d.ellipse((hx-36,hy-28,hx+36,hy-2),fill='#f2d8ae',outline=INK,width=3)
        for dx in (-18,0,18): d.arc((hx+dx-12,hy-34,x+dx+12,hy-8),180,360,fill='#dfba65',width=4)
        line(d,[(hx+12,hy-24),(hx+44,hy-58)],fill='#8e5a32',width=5)
        line(d,[(hx+24,hy-20),(hx+54,hy-48)],fill='#8e5a32',width=5)
    elif 'wooden box' in held:
        d.rounded_rectangle((hx-34,hy-40,hx+30,hy+42),radius=7,fill='#8e5a32',outline=INK,width=4)
        for yy in (-14,12): line(d,[(hx-34,hy+yy),(hx+30,hy+yy)],fill='#5a3a22',width=4)
        d.rectangle((hx-8,hy-48,hx+8,hy-38),fill='#3a2a22')
    elif 'toy blades' in held:
        for a in (-34,28):
            line(d,[(hx,hy+30),(hx+a,hy-52)],fill='#c8d4dc',width=8)
            line(d,[(hx,hy+30),(hx-a//3,hy+48)],fill='#3a2a22',width=7)
    elif 'tangerine' in held:
        line(d,[(hx+30,hy-86),(hx+30,hy+72)],fill='#3a7a8c',width=9)
        d.ellipse((hx+16,hy-104,hx+44,hy-76),fill='#7fb8d8',outline=INK,width=3)
        d.ellipse((hx-26,hy-20,hx+26,hy+32),fill='#e8872e',outline=INK,width=3)
        d.ellipse((hx-4,hy-38,hx+24,hy-18),fill='#3f8a4f',outline=INK,width=2)
    elif 'batarang' in held:
        d.polygon([(hx-42,hy),(hx-14,hy-18),(hx-6,hy-4),(hx,hy-22),(hx+6,hy-4),(hx+14,hy-18),(hx+42,hy),(hx+16,hy+14),(hx,hy+6),(hx-16,hy+14)],fill='#17171c',outline='#ffd778',width=2)
    elif 'web ball' in held:
        d.ellipse((hx-26,hy-26,hx+26,hy+26),fill='#fff6ea',outline=INK,width=3)
        for a in range(6):
            import math as _m
            line(d,[(hx,hy),(hx+_m.cos(a)*25,hy+_m.sin(a)*25)],fill='#8a94a6',width=2)
    elif 'dumbbell' in held:
        line(d,[(hx-42,hy),(hx+42,hy)],fill=INK,width=10)
        for dx in (-42,-28,28,42): d.rounded_rectangle((hx+dx-9,hy-30,hx+dx+9,hy+30),radius=5,fill='#3a4658',outline=INK,width=3)
    elif 'repulsor' in held:
        d.ellipse((hx-28,hy-28,hx+28,hy+28),fill='#bfe8ff',outline='#fff',width=5)
        d.ellipse((hx-13,hy-13,hx+13,hy+13),fill='#fff')
    elif 'thing hand' in held:
        d.rounded_rectangle((hx-20,hy-6,hx+22,hy+38),radius=14,fill='#f2d8c8',outline=INK,width=3)
        for dx in (-16,-5,6,17):
            d.rounded_rectangle((hx+dx-5,hy-42,hx+dx+5,hy+2),radius=5,fill='#f2d8c8',outline=INK,width=2)
        line(d,[(hx-18,hy+28),(hx+20,hy+28)],fill='#8a6b5a',width=3)
    elif 'mallet' in held:
        line(d,[(hx-8,hy+52),(hx+22,hy-28)],fill='#8e5a32',width=9)
        d.rounded_rectangle((hx-22,hy-66,hx+58,hy-22),radius=12,fill='#c1274d',outline=INK,width=4)
        d.rectangle((hx+2,hy-66,hx+26,hy-22),fill='#2456a6',outline=INK,width=2)
    elif 'spell book' in held:
        d.rounded_rectangle((hx-30,hy-40,hx+30,hy+40),radius=6,fill='#3b2a63',outline='#dfba65',width=4)
        d.polygon([(hx,hy-22),(hx+7,hy-6),(hx+24,hy-6),(hx+10,hy+5),(hx+15,hy+22),(hx,hy+12),(hx-15,hy+22),(hx-10,hy+5),(hx-24,hy-6),(hx-7,hy-6)],fill='#ffd778')
    elif 'mushroom' in held:
        d.pieslice((hx-36,hy-42,hx+36,hy+22),180,360,fill='#c1272d',outline=INK,width=3)
        for dx,dy in [(-18,-24),(14,-30),(0,-10)]:
            d.ellipse((hx+dx-8,hy+dy-8,hx+dx+8,hy+dy+8),fill='#fff6ea')
        d.rounded_rectangle((hx-18,hy-8,hx+18,hy+36),radius=10,fill='#f2d8ae',outline=INK,width=3)
        for dx in (-9,9): d.ellipse((hx+dx-3,hy+8,hx+dx+3,hy+18),fill=INK)
    elif 'wreath' in held:
        d.ellipse((hx-38,hy-38,hx+38,hy+38),outline='#2e7d4f',width=18)
        for a in range(10):
            import math as _m
            d.ellipse((hx+_m.cos(a)*34-6,hy+_m.sin(a)*34-6,hx+_m.cos(a)*34+6,hy+_m.sin(a)*34+6),fill='#c1272d')
        d.polygon([(hx,hy+34),(hx-24,hy+52),(hx-22,hy+24)],fill='#c1272d',outline=INK,width=2)
        d.polygon([(hx,hy+34),(hx+24,hy+52),(hx+22,hy+24)],fill='#c1272d',outline=INK,width=2)
    elif 'birch switches' in held:
        for a in (-26,-8,10,28): line(d,[(hx,hy+42),(hx+a,hy-58)],fill='#8e6b4a',width=6)
        d.rectangle((hx-14,hy+28,hx+14,hy+46),fill='#5a3a22',outline=INK,width=2)
    elif 'dead flower' in held:
        d.arc((hx-8,hy-58,hx+34,hy+34),90,270,fill='#5a7a4a',width=5)
        for a in range(6):
            import math as _m
            d.ellipse((hx-8+_m.cos(a)*18-11,hy-58+_m.sin(a)*18-11,hx-8+_m.cos(a)*18+11,hy-58+_m.sin(a)*18+11),fill='#8a6b7a',outline=INK,width=2)
        d.ellipse((hx-18,hy-68,hx+2,hy-48),fill='#5a4a3a')
    elif 'gold ring' in held:
        d.ellipse((hx-30,hy-30,hx+30,hy+30),outline='#ffd778',width=13)
        d.ellipse((hx-30,hy-30,hx+30,hy+30),outline='#b8862e',width=2)


GUESTS={'grinch':guest_grinch,'santa':guest_santa,'elsa-anna':guest_sisters}
def guest(d,x,y,t,annoyed=True,episode_id='grinch',pose='crossed',visual=None):
    if visual:
        guest_generic(d,x,y,t,visual,pose=pose)
    else:
        GUESTS.get(episode_id,guest_grinch)(d,x,y,t,annoyed,pose=pose)

def tree(d,x,y,lit):
    d.rectangle((x-11,y-38,x+11,y),fill='#604438')
    for a,b in [(120,180),(96,225),(68,270)]:
        d.polygon([(x,y-b),(x-a,y-b+130),(x+a,y-b+130)],fill='#386a59',outline=INK,width=3)
    for i,(dx,dy) in enumerate([(-36,164),(28,146),(-67,103),(48,85),(0,205),(81,37),(-80,47)]):
        d.ellipse((x+dx-6,y-dy-6,x+dx+6,y-dy+6),fill=('#ffd778' if i%2==0 else '#f28b76') if lit else '#456259')

def prop(d,name,x,y,t=0):
    """Readable story props. The prop changes with the spoken beat."""
    bob=math.sin(t*5)*3
    y+=bob
    if name in ('present','box','ribbon','rock','note'):
        if name=='rock':
            d.ellipse((x-28,y-22,x+28,y+10),fill='#98958e',outline=INK,width=3)
            d.arc((x-14,y-16,x+16,y+4),190,320,fill='#6f6c66',width=3)
        elif name=='note':
            d.rounded_rectangle((x-42,y-34,x+42,y+18),radius=4,fill='#fff1cd',outline=INK,width=3)
            d.text((x,y-8),'MORALE',font=font(13),fill=INK,anchor='mm')
        else:
            d.rectangle((x-38,y-46,x+38,y),fill='#a9744f' if name=='box' else '#b64d39',outline=INK,width=3)
            if name!='box': d.rectangle((x-6,y-46,x+6,y),fill='#dfba65')
            if name=='ribbon':
                for side in (-1,1): d.polygon([(x,y-46),(x+side*34,y-70),(x+side*34,y-34)],fill='#b64d39',outline=INK,width=3)
    elif name in ('card','clipboard','calendar','complaint','invite','homework','sign'):
        d.rounded_rectangle((x-34,y-58,x+34,y+6),radius=4,fill='#fff1cd',outline=INK,width=3)
        label={'clipboard':'RISK','calendar':'DEC 25','complaint':'NO!','invite':'CONCERT','sign':'NO SINGING'}.get(name,'')
        if label: d.text((x,y-42),label,font=font(11 if len(label)>6 else 14),fill='#8e2f26',anchor='mm')
        for yy in range(int(y-28),int(y),11): line(d,[(x-20,yy),(x+18,yy)],fill='#986e50',width=2)
        if name=='calendar': line(d,[(x-24,y-52),(x+24,y-8)],fill='#b64d39',width=4)
    elif name in ('tree_toy','lights'):
        if name=='tree_toy':
            d.rectangle((x-7,y-18,x+7,y+4),fill='#604438')
            for a,b in [(42,58),(34,82),(24,104)]:
                d.polygon([(x,y-b),(x-a,y-b+48),(x+a,y-b+48)],fill='#386a59',outline=INK,width=3)
            for dx,dy in [(-18,72),(14,58),(0,92)]:
                d.ellipse((x+dx-5,y-dy-5,x+dx+5,y-dy+5),fill='#ffd778')
        else:
            tree(d,x,y+8,True)
        if name=='lights':
            for i in range(5):
                xx=x-70+i*35; yy=y-92+math.sin(t*6+i)*5
                d.ellipse((xx-7,yy-7,xx+7,yy+7),fill='#ffd778' if int(t*3+i)%2 else '#f28b76',outline=INK,width=2)
    elif name in ('cookie','biscuit','bread','gingerbread'):
        if name=='bread':
            d.rounded_rectangle((x-42,y-34,x+42,y+4),radius=18,fill='#c98d54',outline=INK,width=3)
            for dx in (-22,0,22): line(d,[(x+dx-8,y-28),(x+dx+8,y-12)],fill='#8e5a32',width=3)
        else:
            d.ellipse((x-30,y-58,x+30,y+2),fill='#b97843',outline=INK,width=3)
            for dx,dy in [(-12,-38),(12,-38),(0,-18)]:
                d.ellipse((x+dx-4,y+dy-4,x+dx+4,y+dy+4),fill='#fff6ea')
            if name=='gingerbread':
                d.arc((x-12,y-30,x+12,y-8),15,165,fill='#fff6ea',width=3)
    elif name in ('mug','cocoa','mugs'):
        for dx in ([-28,28] if name=='mugs' else [0]):
            d.rounded_rectangle((x+dx-22,y-42,x+dx+22,y),radius=6,fill='#7fb8d8',outline=INK,width=3)
            d.arc((x+dx+16,y-34,x+dx+42,y-8),270,90,fill=INK,width=4)
            for sx in (-8,6):
                line(d,[(x+dx+sx,y-52),(x+dx+sx+math.sin(t*4+sx)*5,y-72)],fill='#f3dfb7',width=3)
    elif name in ('bell','doorbell','contraption','sled','volcano'):
        if name=='volcano':
            d.polygon([(x-52,y),(x-18,y-72),(x+18,y-72),(x+52,y)],fill='#795742',outline=INK,width=3)
            d.ellipse((x-20,y-82,x+20,y-62),fill='#e06a3b',outline=INK,width=3)
            for i in range(5): d.ellipse((x-18+i*9,y-96-((t*35+i*13)%34),x-12+i*9,y-90-((t*35+i*13)%34)),fill='#ffd778')
        elif name=='sled':
            line(d,[(x-58,y),(x+58,y)],fill='#8e5a32',width=7); line(d,[(x-42,y-18),(x+42,y-18)],fill='#b64d39',width=12)
            line(d,[(x-42,y-18),(x-52,y)],width=5); line(d,[(x+42,y-18),(x+52,y)],width=5)
        else:
            d.rounded_rectangle((x-46,y-62,x+46,y),radius=8,fill='#8a94a6',outline=INK,width=3)
            d.ellipse((x-16,y-48,x+16,y-16),fill='#ffd778',outline=INK,width=3)
            if name=='bell':
                for r in (24,36): d.arc((x-r,y-64-r//3,x+r,y-8+r//3),300,60,fill='#ffd778',width=3)
    elif name in ('money','budget'):
        d.rounded_rectangle((x-42,y-30,x+42,y+8),radius=5,fill='#7fae7a',outline=INK,width=3)
        d.text((x,y-11),'$20',font=font(20),fill='#17351f',anchor='mm')
    elif name in ('pajamas','movie','breakfast'):
        if name=='movie':
            d.rounded_rectangle((x-58,y-66,x+58,y),radius=6,fill='#203648',outline=INK,width=4)
            d.polygon([(x-12,y-48),(x+24,y-32),(x-12,y-16)],fill='#f3dfb7')
        elif name=='pajamas':
            d.rounded_rectangle((x-34,y-66,x+34,y),radius=12,fill='#7fb8d8',outline=INK,width=3)
            for yy in range(int(y-52),int(y-4),14): line(d,[(x-32,yy),(x+32,yy)],fill='#fff6ea',width=4)
        else:
            d.ellipse((x-48,y-24,x+48,y+8),fill='#fff6ea',outline=INK,width=3)
            d.ellipse((x-24,y-18,x+4,y+2),fill='#ffd778',outline=INK,width=2)
            d.rectangle((x+16,y-16,x+40,y+2),fill='#b97843',outline=INK,width=2)
    elif name in ('glitter','security','weather','curtains'):
        if name=='glitter':
            d.polygon([(x-18,y),(x,y-70),(x+18,y)],fill='#5b4a8a',outline=INK,width=3)
            for i in range(18):
                xx=x+math.sin(i*2.7+t*3)*(22+i*3); yy=y-70-((t*55+i*17)%95)
                d.ellipse((xx-3,yy-3,xx+3,yy+3),fill=['#ffd778','#f28b76','#7fb8d8'][i%3])
        elif name=='weather':
            d.ellipse((x-48,y-58,x+8,y-18),fill='#d4e3e1',outline=INK,width=3)
            d.ellipse((x-12,y-70,x+48,y-18),fill='#eef5f4',outline=INK,width=3)
            for i in range(8): d.text((x-38+i*11,y-8+((t*45+i*9)%28)),'*',font=font(18),fill='#fff')
        elif name=='security':
            d.rounded_rectangle((x-34,y-64,x+34,y),radius=10,fill='#3a4658',outline=INK,width=3)
            d.ellipse((x-13,y-50,x+13,y-24),fill='#e06a3b',outline=INK,width=3)
            d.text((x,y-12),'ALARM',font=font(11),fill='#fff',anchor='mm')
        else:
            for side in (-1,1): d.rectangle((x+side*52-24,y-110,x+side*52+24,y+20),fill='#6b4a5a',outline=INK,width=3)
    else:
        d.ellipse((x-22,y-25,x+22,y+5),fill='#dfba65',outline=INK,width=3)

def extra_figure(d,x,y,kind,t):
    """Small supporting figures so lines about other people are acted out."""
    bob=math.sin(t*5+x)*3
    y+=bob
    palettes={'parent1':('#7a4a5a','#3a2a32'),'parent2':('#3f5a6b','#26222a'),'teacher':('#5a6b4a','#3a2a32'),
              'kid':('#dfba65','#5a3a2a'),'cindy':('#e8a7bf','#f2e3b3'),'shopkeeper':('#8a6b4a','#4a3325'),
              'date':('#7fb8d8','#30211d'),'who':('#a8c8a0','#e8dcc0')}
    top,hair=palettes.get(kind,('#8a94a6','#30211d'))
    d.rounded_rectangle((x-24,y-92,x+24,y-28),radius=12,fill=top,outline=INK,width=3)
    d.ellipse((x-25,y-142,x+25,y-92),fill='#f2c79b',outline=INK,width=3)
    d.pieslice((x-27,y-150,x+27,y-100),180,360,fill=hair,outline=INK,width=3)
    for dx in (-9,9): d.ellipse((x+dx-3,y-122,x+dx+3,y-114),fill=INK)
    d.arc((x-9,y-114,x+11,y-96),15,165,fill=INK,width=3)
    wave=math.sin(t*7+x)*10
    line(d,[(x-20,y-82),(x-42,y-112+wave)],fill=top,width=13)
    line(d,[(x+20,y-82),(x+42,y-112-wave)],fill=top,width=13)

def draw_extra(d,name,t):
    if name=='parents':
        extra_figure(d,150,438,'parent1',t); extra_figure(d,245,438,'parent2',t)
    elif name=='teacher':
        extra_figure(d,175,438,'teacher',t)
    elif name=='classmates':
        for i,x in enumerate((120,205,820)): extra_figure(d,x,438,'kid',t+i)
    elif name=='cindy':
        extra_figure(d,170,438,'cindy',t)
    elif name=='shopkeeper':
        extra_figure(d,150,438,'shopkeeper',t)
        d.rectangle((82,330,238,352),fill='#8e5a32',outline=INK,width=3)
    elif name=='date':
        extra_figure(d,170,438,'date',t)
    elif name=='whos':
        for i,x in enumerate((105,180,255)): extra_figure(d,x,438,'who',t+i)
    elif name=='door':
        d.rounded_rectangle((92,120,252,438),radius=8,fill='#6b4a32',outline=INK,width=5)
        d.ellipse((218,278,238,298),fill='#dfba65',outline=INK,width=3)
    elif name=='table':
        d.rectangle((330,372,700,392),fill='#8e5a32',outline=INK,width=3)
        for x in (360,660): d.rectangle((x,392,x+18,448),fill='#6b4a32',outline=INK,width=3)
    elif name=='dance':
        for i in range(24):
            x=60+(i*83)%850; y=70+(i*47)%190+math.sin(t*4+i)*8
            d.ellipse((x-5,y-5,x+5,y+5),fill=['#ffd778','#f28b76','#7fb8d8','#c9a7eb'][i%4])
    elif name=='shelf':
        d.rectangle((650,150,890,164),fill='#956d4b',outline=INK,width=3)

# Sentence level acting beats. Format:
# boy pose/expression | guest pose | dog pose | prop | extra | camera | label
GRINCH_BEATS=[
["reach/surprised|cry|idle|lights|parents|wide|born Christmas morning","clap/happy|soft|idle|lights|parents|two|parents happy tears","reach/cry|cry|idle|lights|parents|guest|brother miserable tears","idle/deadpan|write|idle|complaint|none|guest|files birthday complaint","clap/happy|furious|idle|complaint|none|two|congratulations reaction","point/surprised|crossed|idle|lights|none|guest|brother reveal","reach/happy|inspect|idle|tree_toy|none|boy|stuffed tree toy","reach/cry|take|idle|tree_toy|none|two|brother takes toy","hide/cry|crossed|idle|tree_toy|none|boy|baby cries","reach/happy|give|idle|tree_toy|none|two|toy returned upside down","clap/happy|soft|idle|tree_toy|none|boy|baby stops crying","shrug/deadpan|crossed|bow|ribbon|parents|wide|family compromise"],
["shrug/deadpan|crossed|idle|sign|none|wide|home is not normal","walk/happy|point|idle|weather|none|wide|walk to Whoville","point/deadpan|point|idle|complaint|none|guest|noise complaint town","shrug/surprised|crossed|idle|cookie|whos|boy|what did Whos do","wave/happy|soft|idle|cookie|whos|wide|Whos bake and wave","present/happy|soft|beg|ribbon|none|two|Max introduction","decorate/happy|remove|idle|ribbon|none|two|decorate and remove","decorate/happy|leave|carry|ribbon|none|two|Max helps redecorate","point/happy|leave|carry|ribbon|none|boy|holiday resistance","present/happy|crossed|carry|ribbon|none|wide|resistance ribbon"],
["present/happy|point|idle|sign|none|two|new family rule","shrug/deadpan|furious|idle|present|none|guest|no wrapping rule","inspect/surprised|inspect|idle|present|none|prop|shiny paper problem","carry/happy|inspect|idle|box|none|two|rock in cardboard box","present/happy|soft|idle|rock|none|guest|gift accepted","idle/happy|place|idle|rock|shelf|guest|rock placed on shelf","point/happy|inspect|bow|ribbon|none|two|Max gets bow","shrug/deadpan|point|bow|sign|none|guest|tactical collar claim","clap/happy|soft|bow|ribbon|none|boy|Max looks fantastic","hide/embarrassed|furious|bow|ribbon|none|guest|brother furious","point/happy|crossed|bow|sign|none|boy|decoration becomes equipment"],
["present/deadpan|crossed|idle|card|teacher|wide|teacher asks tradition","point/happy|soft|idle|gingerbread|classmates|boy|kid makes gingerbread","present/happy|soft|idle|present|classmates|boy|presents with grandparents","present/deadpan|crossed|idle|clipboard|teacher|boy|noise inspections answer","shrug/surprised|soft|idle|card|teacher|two|cultural custom assumption","deadpan/deadpan|crossed|idle|card|none|boy|it is not","carry/happy|inspect|idle|invite|teacher|two|concert invitation","hide/embarrassed|crossed|idle|homework|none|boy|hide invite in homework","idle/surprised|inspect|idle|weather|none|guest|brother checks blizzard","wave/happy|soft|idle|card|cindy|wide|Cindy welcomes everyone","point/happy|crossed|idle|card|cindy|guest|even brother","point/happy|furious|idle|card|cindy|guest|especially brother","shrug/surprised|crossed|idle|security|cindy|wide|optimism beats security"],
["present/happy|agree|idle|bread|none|two|persuade brother to town","point/happy|scarf|idle|bread|none|guest|giant scarf disguise","walk/deadpan|walk|idle|bread|none|wide|buy bread and leave","shrug/deadpan|freeze|idle|bread|none|two|plan lasts eleven seconds","present/happy|notice|beg|biscuit|shopkeeper|wide|shopkeeper offers biscuit","idle/deadpan|talk|beg|biscuit|shopkeeper|guest|dog nutrition discussion","carry/happy|talk|idle|cookie|shopkeeper|boy|buy gingerbread cookie","present/deadpan|notice|idle|cookie|none|two|emergency rations excuse","inspect/surprised|inspect|idle|gingerbread|none|prop|icing eyes question","present/happy|soft|idle|cookie|none|boy|morale is important","carry/happy|agree|idle|cookie|none|two|promise careful eating"],
["point/surprised|build|idle|contraption|none|guest|brother good at making","present/happy|build|idle|sled|none|wide|sled and contraptions","present/happy|soft|idle|card|none|two|ask science fair help","present/deadpan|inspect|idle|doorbell|none|prop|silent doorbell project","clap/surprised|notice|idle|doorbell|none|guest|eyes light up","point/happy|agree|idle|doorbell|none|guest|subject he believes in","present/happy|soft|idle|doorbell|classmates|boy|present invention","clap/happy|agree|idle|doorbell|classmates|two|first test works","reach/surprised|freeze|chase|bell|classmates|wide|bell rolls away","point/surprised|point|chase|bell|none|wide|Max chases bell","hide/embarrassed|furious|chase|bell|none|guest|test declared betrayal","clap/happy|soft|idle|card|classmates|boy|second place win","shrug/deadpan|recount|idle|volcano|none|guest|recount volcano louder"],
["present/happy|crossed|idle|lights|none|boy|actually likes Christmas","wave/happy|soft|idle|mugs|whos|wide|everyone gets together","idle/deadpan|curtains|idle|curtains|none|guest|brother closes curtains","write/happy|crossed|idle|calendar|none|boy|secret calendar starts","write/deadpan|inspect|idle|calendar|none|prop|Family Maintenance Day","present/happy|inspect|idle|breakfast|none|two|food inventory rename","point/deadpan|crossed|idle|clipboard|whos|wide|caroling acoustic test","present/deadpan|inspect|idle|calendar|none|boy|lawyer contract pitch","clap/happy|agree|idle|breakfast|none|two|agrees under protest","carry/happy|soft|idle|cocoa|none|boy|make cocoa","present/deadpan|cocoa|idle|mug|none|guest|heated nutritional beverage","reach/surprised|freeze|beg|mug|none|wide|Max knocks cup","laugh/happy|laugh|beg|mug|none|two|brother laughs","deadpan/deadpan|crossed|idle|calendar|none|guest|remembers month stops"],
["present/happy|soft|idle|invite|dance|wide|winter dance invite","present/deadpan|agree|idle|invite|dance|two|behave normal sibling","hide/embarrassed|clipboard|idle|clipboard|dance|guest|brother arrives clipboard","inspect/deadpan|clipboard|idle|clipboard|dance|prop|risk assessment sections","shrug/deadpan|crossed|idle|clipboard|dance|boy|nobody needs assessment","point/surprised|vindicated|idle|glitter|dance|wide|glitter cannon vindication","hide/embarrassed|crossed|idle|invite|date|two|date asks why green","shrug/embarrassed|crossed|idle|invite|date|boy|long family conversation","walk/happy|sit|idle|glitter|dance|wide|music starts brother outside","present/happy|soft|idle|invite|dance|two|ride cancels brother stays","idle/deadpan|point|idle|clipboard|dance|guest|monitoring acoustics claim","point/happy|soft|idle|mug|dance|two|you know better"],
["inspect/surprised|soft|idle|rock|shelf|boy|find childhood rock","point/happy|soft|idle|rock|shelf|prop|rock same spot","shrug/deadpan|crossed|idle|rock|none|boy|thought he hated people","present/happy|soft|idle|rock|none|two|hates forced celebration","present/happy|inspect|idle|calendar|none|two|new tradition proposal","shrug/deadpan|crossed|idle|sign|none|boy|no parade","shrug/deadpan|crossed|idle|invite|none|boy|no concert","shrug/deadpan|crossed|idle|pajamas|none|boy|no matching pajamas","present/happy|soft|sleep|breakfast|table|wide|breakfast movie Max seats","idle/happy|inspect|sleep|movie|table|guest|brother considers proposal","idle/deadpan|point|sleep|clipboard|table|guest|committee question","shrug/deadpan|soft|sleep|sign|table|boy|say no committee","idle/deadpan|inspect|sleep|money|table|guest|budget question","present/happy|soft|sleep|money|table|boy|twenty dollars answer","clap/happy|agree|sleep|mugs|table|two|brother accepts"],
["walk/happy|leave|idle|box|door|wide|moved away","walk/happy|door|idle|breakfast|door|wide|come home breakfast","present/surprised|door|idle|mugs|door|two|brother opens door early","point/happy|present|idle|mugs|table|two|two mugs set out","clap/happy|soft|bow|ribbon|table|wide|Max giant bow","inspect/surprised|present|bow|box|table|prop|cardboard box table","shrug/deadpan|crossed|bow|box|table|two|no wrapping paper","carry/surprised|soft|bow|rock|table|prop|rock and note inside","inspect/happy|soft|bow|note|table|prop|emergency morale equipment","laugh/happy|soft|bow|mug|table|boy|laugh spill cocoa","idle/embarrassed|pour|bow|mug|table|two|complain then pour more","wave/happy|crossed|bow|mugs|whos|wide|Whos singing outside","present/happy|window|bow|curtains|whos|guest|window halfway closed","toast/happy|soft|bow|mugs|table|two|progress toast"],
["present/happy|crossed|idle|mugs|table|two|did not teach hate Christmas","toast/happy|soft|idle|mugs|table|two|complaining while saving seat","point/happy|soft|bow|ribbon|table|boy|and Max","clap/happy|soft|bow|ribbon|table|wide|favorite sibling","shrug/happy|crossed|steal|ribbon|table|two|obviously reaction","present/happy|wave|steal|ribbon|table|wide|next sibling question"],
]

def split_sentences(text):
    return [x.strip() for x in re.split(r'(?<=[.!?])\s+',text.strip()) if x.strip()]

def parse_beat(spec):
    boy_part,guest_pose,dog_pose,prop_name,extra,camera,label=spec.split('|')
    boy_pose,expression=(boy_part.split('/')+['happy'])[:2]
    return {'boy_pose':boy_pose,'expression':expression,'guest_pose':guest_pose,'dog_pose':dog_pose,
            'prop':prop_name,'extra':extra,'camera':camera,'label':label}

def generic_beat(sentence,chapter):
    text=sentence.lower()
    boy_pose='present'; expression='happy'; guest_pose='soft'; dog_pose='idle'; prop_name=chapter.get('prop','present'); extra='none'; camera='two'
    rules=[
        (('walk','goes','comes','arrive','leave','home'),'walk','walk'),
        (('cry','sad','lost'),'hide','cry'), (('laugh','funny'),'laugh','laugh'),
        (('give','gift','present','offers'),'carry','present'), (('take','steal','removes'),'reach','take'),
        (('point','asks','why','question'),'point','point'), (('build','make','fix','create'),'build','build'),
        (('eat','cookie','food','breakfast','dinner'),'carry','cocoa'), (('dance','music','sing'),'wave','wave'),
        (('hide','secret'),'hide','inspect'), (('wave','welcome','hello'),'wave','wave'),
    ]
    for words,bp,gp in rules:
        if any(w in text for w in words): boy_pose,guest_pose=bp,gp; break
    if 'dog' in text or 'max' in text: dog_pose='beg'
    if '?' in sentence: camera='boy'
    return {'boy_pose':boy_pose,'expression':expression,'guest_pose':guest_pose,'dog_pose':dog_pose,
            'prop':prop_name,'extra':extra,'camera':camera,'label':sentence[:72]}

def beat_for(ep,chapter_index,chapter,local_t):
    sentences=split_sentences(chapter['narration']) or [chapter['narration']]
    weights=[max(1,len(s.split())) for s in sentences]
    progress=min(.999,max(0,local_t/max(.001,chapter['seconds'])))
    target=progress*sum(weights); cursor=0; idx=0; beat_progress=0
    for i,w in enumerate(weights):
        if target<cursor+w or i==len(weights)-1:
            idx=i; beat_progress=(target-cursor)/w; break
        cursor+=w
    if ep.get('id')=='grinch' and chapter_index<len(GRINCH_BEATS) and idx<len(GRINCH_BEATS[chapter_index]):
        beat=parse_beat(GRINCH_BEATS[chapter_index][idx])
    else:
        beat=generic_beat(sentences[idx],chapter)
    beat.update({'sentence_index':idx,'sentence':sentences[idx],'beat_progress':round(beat_progress,3)})
    return beat

def make_frame(ep,t,cc,cap,chapter_index=0,local_t=None):
    loc=cc['location']; a=cc['age']; dtime=t
    if local_t is None:
        elapsed=sum(c['seconds'] for c in ep['chapters'][:chapter_index]); local_t=max(0,t-elapsed)
    beat=beat_for(ep,chapter_index,cc,local_t)
    bp=beat['beat_progress']; ease=bp*bp*(3-2*bp)
    img=Image.new('RGB',(W,H),'#203c53' if loc=='town' else '#302e3b'); d=ImageDraw.Draw(img)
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
        for i in range(45):
            xx=(i*97+t*18)%W; yy=(i*61+t*42)%350
            d.ellipse((xx,yy,xx+3,yy+3),fill='#fff')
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
    draw_extra(d,beat['extra'],t)
    # Positions follow the action. Walking, leaving, chasing, and entering
    # cross the frame inside the spoken sentence instead of teleporting.
    bx=405+math.sin(t*1.7)*10; gx=690+math.sin(t*1.3+2)*8; dogx=150
    if beat['boy_pose']=='walk': bx=300+ease*190
    if beat['guest_pose']=='walk': gx=790-ease*150
    if beat['guest_pose']=='leave': gx=660+ease*190
    if beat['guest_pose']=='door': gx=610+ease*70
    if beat['dog_pose']=='chase': dogx=110+ease*520
    elif beat['dog_pose'] in ('carry','steal'): dogx=150+math.sin(t*3)*28
    elif beat['dog_pose']=='beg': dogx=250
    if beat['extra']!='none' and beat['dog_pose'] not in ('chase','beg'): dogx=300
    prop_x=(bx+gx)/2; prop_y=405
    if beat['extra']=='table': prop_y=368
    if beat['prop'] in ('clipboard','complaint','calendar','sign'): prop_x=gx-72; prop_y=245
    if beat['prop'] in ('invite','homework','card'): prop_x=bx+86; prop_y=320
    if beat['prop'] in ('cookie','gingerbread','box','rock','note','money'): prop_x=bx+88; prop_y=330
    if beat['prop']=='tree_toy': prop_x=bx+92; prop_y=390
    guest(d,gx,438,t,annoyed=beat['guest_pose'] in ('crossed','furious','recount'),episode_id=ep.get('id','grinch'),pose=beat['guest_pose'],visual=ep.get('visual'))
    if ep.get('id')=='grinch': dog_max(d,dogx,452,t,pose=beat['dog_pose'])
    boy(d,bx,435,a,t,scale=1.1,pose=beat['boy_pose'],expression=beat['expression'])
    prop(d,beat['prop'],prop_x,prop_y,t)
    # Camera follows the subject of the line, with a gentle push in.
    zoom=1+.05*ease
    if beat['camera']=='boy': box=(max(0,bx-370/zoom),25,min(W,bx+370/zoom),H)
    elif beat['camera']=='guest': box=(max(0,gx-370/zoom),15,min(W,gx+370/zoom),H)
    elif beat['camera']=='prop': box=(max(0,prop_x-380/zoom),35,min(W,prop_x+380/zoom),H)
    elif beat['camera']=='two': box=(35,20,935,H)
    else: box=(0,0,W,H)
    if box!=(0,0,W,H):
        img=img.crop(tuple(int(v) for v in box)).resize((W,H),Image.Resampling.LANCZOS); d=ImageDraw.Draw(img)
    d.rounded_rectangle((22,24,142,60),radius=12,fill='#fff3db')
    d.text((34,31),f'AGE {a}',font=font(20),fill=INK)
    d.rounded_rectangle((58,463,902,526),radius=16,fill='#171c25')
    wrapped=textwrap.wrap(cap,width=53)
    for i,ln in enumerate(wrapped[:2]):
        d.text((W/2,478+25*i),ln,font=font(22),fill='#fff8ea',anchor='mm')
    return img

def audio_duration(path):
    return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(path)],text=True).strip())

def render(ep,out,preview=None,audio=None,fps=24,out_width=1920):
    if not shutil.which('ffmpeg'): raise RuntimeError('ffmpeg missing')
    total=ep['target_seconds'] if preview is None else min(preview,ep['target_seconds'])
    if total<=0: raise ValueError('preview must be positive')
    if audio and abs(audio_duration(audio)-total)>0.8: raise ValueError('narration length mismatch; align timeline to actual voice first')
    out.mkdir(parents=True,exist_ok=True)
    dest=out/('preview.mp4' if preview else 'animatic.mp4')
    args=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(fps),'-i','-']
    if audio: args+=['-i',str(audio),'-map','0:v','-map','1:a','-c:a','aac','-b:a','160k']
    else: args+=['-an']
    args+=['-vf',f'scale={out_width}:{out_width*9//16}:flags=lanczos','-c:v','libx264','-preset','veryfast','-crf','21','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)]
    proc=subprocess.Popen(args,stdin=subprocess.PIPE)
    ch=list(timeline(ep)); subs=list(cues(ep)); ci=si=0
    try:
        for f in range(round(total*fps)):
            t=f/fps
            while ci+1<len(ch) and t>=ch[ci][1]: ci+=1
            while si+1<len(subs) and t>=subs[si][1]: si+=1
            im=make_frame(ep,t,ch[ci][2],subs[si][2],chapter_index=ci,local_t=t-ch[ci][0])
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait(): raise RuntimeError('ffmpeg render failed')
    finally:
        if proc.poll() is None: proc.kill()
    return dest

def main():
    p=argparse.ArgumentParser(); p.add_argument('command',choices=('validate','prepare','render')); p.add_argument('episode'); p.add_argument('--out',default='studio/build'); p.add_argument('--preview',type=float); p.add_argument('--audio'); p.add_argument('--fps',type=int,default=24); p.add_argument('--out-width',type=int,default=1920)
    a=p.parse_args(); ep=load(a.episode); print(json.dumps(validate(ep),indent=2)); out=pathlib.Path(a.out)
    if a.command in ('prepare','render'): prepare(ep,out)
    if a.command=='render': print(render(ep,out,a.preview,a.audio,a.fps,a.out_width))
if __name__=='__main__': main()
