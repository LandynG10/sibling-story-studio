"""Batch 30 sibling episodes: scripts to Adam voice to acting renders.

Resumable. Reads chunk data, writes episode JSON, acting briefs, character
sheet, and batch30-manifest.json for FounderOS. Then voices and renders
each episode in order, skipping verified finished files. Nothing posts.
"""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = ROOT.parent
WORKSPACE = REPO.parents[1]
CHUNKS = WORKSPACE / 'sibling_story' / 'batch30'
BUILD = ROOT / 'build'
PREVIEWS = WORKSPACE / 'your_files' / 'raised_by_series' / 'previews' / 'batch30'
KOKORO_PY = WORKSPACE / 'tools' / 'kokoro_venv' / 'bin' / 'python'
MODEL = WORKSPACE / 'elge_trial_reel_factory_repo' / 'vendor_local' / 'kokoro' / 'kokoro-v1.0.int8.onnx'
VOICES = WORKSPACE / 'elge_trial_reel_factory_repo' / 'vendor_local' / 'kokoro' / 'voices-v1.0.bin'
sys.path.insert(0, str(ROOT / 'engine'))
from produce import validate, split_sentences, make_frame, boy, guest  # noqa: E402
from acting_briefs import episode_brief  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402


VISUAL_OVERRIDES = {
    'kevin': {'hair_style': 'swoop'}, 'buddy': {'hair_style': 'curly'},
    'harley': {'hair_style': 'pigtails'},
    'mario': {'accessory': 'red cap big mustache blue overalls'},
    'sonic': {'accessory': 'blue quills tan belly red shoes and gold rings'},
    'superman': {'accessory': 'red cape chest shield and hair curl'},
    'batman': {'accessory': 'pointed cowl ears cape chest emblem and yellow belt'},
    'goku': {'accessory': 'blue belt wristbands and chest symbol'},
    'vegeta': {'accessory': 'white gloves gold chest armor and widow peak'},
    'luffy': {'accessory': 'straw hat with red band and scar'},
    'cindy': {'accessory': 'red bow tall Who hair and pink dress'},
    'raven': {'accessory': 'purple hood cloak and red forehead gem'},
    'superman': {'hair_style': 'swoop'},
    'batman': {'accessory': 'pointed cowl ears cape bat emblem and yellow belt'},
}

HELD_PROPS = {'elf-shelf': 'report scroll white trim', 'kevin': 'paint can sweater pattern', 'buddy': 'syrup bottle collar belt', 'rudolph': 'bell collar spots', 'jack': 'pumpkin', 'frosty': 'broom coal buttons stick arms', 'krampus': 'bells fur trim', 'gingy': 'icing bag icing outline', 'cindy': 'invitation dress bow', 'sally': 'needle thread', 'vegeta': 'energy ball', 'gojo': 'candy bag high collar', 'itachi': 'crow', 'saitama': 'discount tag red gloves', 'luffy': 'meat', 'goku': 'dragon ball', 'naruto': 'ramen bowl jacket zipper', 'nezuko': 'wooden box kimono pattern', 'mikasa': 'toy blades jacket straps', 'nami': 'tangerine map', 'batman': 'batarang utility belt', 'spider-man': 'web ball', 'superman': 'trunks red boots', 'hulk': 'dumbbell muscles torn pants', 'iron-man': 'repulsor armor panels', 'wednesday': 'thing hand white collar', 'harley': 'mallet diamonds', 'raven': 'spell book gem belt', 'mario': 'mushroom white gloves', 'sonic': 'gold ring white gloves'}

OUTFIT_OVERRIDES = {'elf-shelf': {'held': 'report scroll white trim white gloves curl shoes'}, 'kevin': {'held': 'paint can sweater pattern brown shoes'}, 'buddy': {'held': 'syrup bottle collar belt curl shoes'}, 'rudolph': {'held': 'bell collar spots cream belly hooves'}, 'jack': {'held': 'pumpkin pinstripe pants black shoes'}, 'frosty': {'held': 'broom coal buttons stick arms snow boots'}, 'krampus': {'held': 'bells fur trim chain hooves'}, 'gingy': {'held': 'icing bag icing outline icing shoes'}, 'cindy': {'held': 'invitation dress bow white apron pink shoes'}, 'sally': {'held': 'needle thread patchwork skirt black shoes'}, 'vegeta': {'held': 'energy ball white gloves white boots bodysuit'}, 'gojo': {'held': 'candy bag high collar uniform buttons black shoes'}, 'itachi': {'held': 'crow sandals cloak hem'}, 'saitama': {'held': 'discount tag red gloves red boots black belt'}, 'luffy': {'held': 'meat open vest blue shorts sandals'}, 'goku': {'held': 'dragon ball blue undershirt blue boots wristbands'}, 'naruto': {'held': 'ramen bowl jacket zipper blue shoulders sandals'}, 'nezuko': {'held': 'wooden box kimono pattern leg wraps sandals'}, 'mikasa': {'held': 'toy blades jacket straps brown boots'}, 'nami': {'held': 'tangerine staff shoulder tattoo denim shorts sandals'}, 'batman': {'held': 'batarang utility belt grey suit black boots black gloves', 'top': '#6b7280', 'bottom': '#6b7280'}, 'spider-man': {'held': 'web ball red boots'}, 'superman': {'held': 'trunks red boots', 'bottom': '#2456c8'}, 'hulk': {'held': 'dumbbell muscles torn pants bare feet'}, 'iron-man': {'held': 'repulsor armor panels gold boots'}, 'wednesday': {'held': 'thing hand white collar dress buttons black shoes'}, 'harley': {'held': 'mallet diamonds split shorts boots'}, 'raven': {'held': 'spell book gem belt cloak dress'}, 'mario': {'held': 'mushroom white gloves brown shoes'}, 'sonic': {'held': 'gold ring white gloves red shoes'}}

REFERENCE_OVERRIDES = {'elf-shelf': {'held': 'jagged collar pointed ears blue eyes lashes rosy cheeks white gloves pointed feet doll', 'accessory': 'red pointed hat no pom'}, 'kevin': {'held': 'paint can red sweater collared shirt cargo camo cuffs brown boots blue eyes side part', 'top': '#c1272d', 'bottom': '#6b7a4a'}, 'buddy': {'held': 'syrup bottle fur collar zigzag hem feather hat panels curl shoes toothy grin'}, 'rudolph': {'held': 'muzzle small antlers sideways ears cream chest tail hooves glowing nose'}, 'jack': {'held': 'pumpkin skeletal hollow sockets stitched grin tailcoat bat bow pinstripe pants black shoes'}, 'frosty': {'held': 'broom snowball grey hat pink flower button nose blue smile red scarf stick arms', 'accessory': 'grey top hat pink flower'}, 'krampus': {'held': 'birch switches fur jagged tongue chain bells hooves tail claws'}, 'gingy': {'held': 'cookie body purple buttons icing belt blue brows red smile icing limbs', 'accessory': 'cookie'}, 'cindy': {'held': 'wreath tiny antenna curls bob hair blue eyes lashes rosy cheeks nightgown ruffled collar pink shoes', 'hair_style': 'bob', 'accessory': 'pink bow'}, 'sally': {'held': 'dead flower patchwork skirt stitches muted patchwork black shoes ankle wraps red nails', 'hair': '#7a2e22'}, 'vegeta': {'held': 'armor shoulder guards segmented abdomen widow peak scowl flame hair white gloves white boots gold toes', 'bottom': '#20306e'}, 'gojo': {'held': 'blindfold high collar smirk tall lean black shoes'}, 'itachi': {'held': 'crow cloud shapes red lining tear troughs red eyes leg warmers sandals necklace'}, 'saitama': {'held': 'discount tag cape clasps gauntlets red boots black belt blank face zipper'}, 'luffy': {'held': 'meat open vest yellow sash blue shorts white cuffs sandals toothy grin cheek scar'}, 'goku': {'held': 'dragon ball blue undershirt kanji patch sash knot blue boots wristbands baggy pants goku hair'}, 'naruto': {'held': 'ramen bowl shippuden jacket black headband tails whisker marks blue eyes thigh pouch sandals naruto hair'}, 'nezuko': {'held': 'wooden box kimono pattern haori checkered obi leg wraps sandals pink eyes hair ends'}, 'mikasa': {'held': 'toy blades bob hair red scarf white shirt cropped jacket harness hip boxes brown boots', 'hair_style': 'bob'}, 'nami': {'held': 'tangerine staff wavy hair striped top jeans shoulder tattoo sandals earrings', 'top': '#3f8a4f', 'bottom': '#2456a6'}, 'batman': {'held': 'batarang black cowl white slits trunks gauntlet fins utility pouches black boots black gloves cape behind'}, 'spider-man': {'held': 'web ball blue sides teardrop lenses radiating webs red boots'}, 'superman': {'held': 'trunks yellow belt red boots cape behind big shield hair curl blue eyes'}, 'hulk': {'held': 'massive brow ridge grimace torn pants bare feet flat hair muscles'}, 'iron-man': {'held': 'repulsor faceplate shape red boots gold arms shoulder pads reactor big'}, 'wednesday': {'held': 'thing hand deadpan bangs braids visible white collar black shoes skirt'}, 'harley': {'held': 'mallet blonde roots split jacket split shorts boots choker heart cheek toothy grin', 'top': '#f5f0e6'}, 'raven': {'held': 'spell book leotard grey legs brooch gem belt hood hair deadpan'}, 'mario': {'held': 'mushroom white gloves brown shoes cap circle big nose thick mustache sideburns blue eyes short round'}, 'sonic': {'held': 'gold ring white gloves red shoes quills back muzzle tan arms joined eyes sock cuffs'}}

def load_episodes():
    episodes = []
    for i in (1, 2, 3):
        path = CHUNKS / f'chunk{i}.json'
        if not path.exists():
            raise SystemExit(f'missing {path}')
        episodes.extend(json.loads(path.read_text()))
    if len(episodes) != 30:
        raise SystemExit(f'expected 30 episodes, got {len(episodes)}')
    ids = [e['id'] for e in episodes]
    if len(set(ids)) != 30:
        raise SystemExit('duplicate episode ids')
    for ep in episodes:
        ep.get('visual', {}).update(VISUAL_OVERRIDES.get(ep['id'], {}))
        ep.get('visual', {})['held'] = HELD_PROPS.get(ep['id'], '')
        ep.get('visual', {}).update(OUTFIT_OVERRIDES.get(ep['id'], {}))
        ep.get('visual', {}).update(REFERENCE_OVERRIDES.get(ep['id'], {}))
        ep.setdefault('guest', ep['name'])
        ep.setdefault('continuity', 'Original alternate universe fan story. Original art, original script.')
        ep.setdefault('status', 'batch30_scripted')
        ep.setdefault('rights_status', 'pending_review')
        ep.setdefault('voice', 'adam (kokoro am_adam, speed 0.88)')
        ep['target_seconds'] = sum(c['seconds'] for c in ep['chapters'])
        for chapter in ep['chapters']:
            chapter.setdefault('mood', 'comedy to emotional payoff')
            chapter.setdefault('camera', 'acting beats follow narration')
        text = ' '.join(c['narration'] for c in ep['chapters']).lower()
        for banned in ('your brother', 'your sister', 'your sibling'):
            if banned in text:
                raise SystemExit(f"{ep['id']} narration contains banned phrase: {banned}")
        validate(ep)
    return episodes


def write_manifest(episodes, statuses):
    rows = []
    for ep in episodes:
        row = statuses.get(ep['id'], {'status': 'scripted'})
        rows.append({
            'id': ep['id'], 'title': ep['title'], 'character': ep['name'],
            'genre': ep.get('genre', 'Sibling series'), **row,
        })
    manifest = {'updatedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'episodes': rows}
    for dest in (BUILD / 'batch30-manifest.json', PREVIEWS / 'batch30-manifest.json'):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def character_sheet(episodes):
    cols, rows = 5, 6
    cell_w, cell_h = 384, 470
    sheet = Image.new('RGB', (cols * cell_w, rows * cell_h), '#171c25')
    for i, ep in enumerate(episodes):
        x0, y0 = (i % cols) * cell_w, (i // cols) * cell_h
        cell = Image.new('RGB', (cell_w, cell_h), '#2b2f3a')
        d = ImageDraw.Draw(cell)
        guest(d, 255, 420, 1.2, episode_id=ep['id'], pose='wave', visual=ep.get('visual'))
        boy(d, 105, 418, 12, 1.2, scale=.72, pose='wave', expression='happy')
        d.rounded_rectangle((14, 428, cell_w - 14, 462), radius=10, fill='#fff3db')
        label = f"{ep['name']} · {ep.get('genre', '')}"
        d.text((cell_w / 2, 445), label[:42], fill='#241f20', anchor='mm')
        sheet.paste(cell, (x0, y0))
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    out = PREVIEWS / 'batch30-characters.png'
    sheet.save(out)
    return out


def prepare(episodes):
    statuses = {}
    if (BUILD / 'batch30-manifest.json').exists():
        try:
            old = json.loads((BUILD / 'batch30-manifest.json').read_text())
            statuses = {e['id']: {k: v for k, v in e.items() if k not in ('id', 'title', 'character', 'genre')}
                        for e in old.get('episodes', [])}
        except Exception:
            statuses = {}
    for ep in episodes:
        (ROOT / 'episodes' / f"{ep['id']}.json").write_text(json.dumps(ep, indent=2) + '\n')
        brief, beats = episode_brief(ep)
        (ROOT / 'briefs' / f"{ep['id']}-acting-brief.md").write_text(brief)
        statuses.setdefault(ep['id'], {'status': 'scripted'})
        print(ep['id'], 'scripted', beats, 'beats', flush=True)
    sheet = character_sheet(episodes)
    write_manifest(episodes, statuses)
    print('character sheet', sheet, flush=True)
    return statuses


def probe(path):
    out = subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_entries', 'format=duration,size',
        '-show_entries', 'stream=codec_type,codec_name,width,height',
        '-of', 'json', str(path)], text=True)
    return json.loads(out)


def render_all(episodes, statuses, limit=None):
    done = 0
    for ep in episodes:
        if limit and done >= limit:
            break
        out_video = PREVIEWS / f"{ep['id']}.mp4"
        if out_video.exists() and statuses.get(ep['id'], {}).get('status') in ('ready_needs_approval', 'approved', 'posted'):
            print(ep['id'], 'already ready, skipping', flush=True)
            continue
        build = BUILD / ep['id']
        build.mkdir(parents=True, exist_ok=True)
        statuses[ep['id']] = {'status': 'voicing', 'updatedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
        write_manifest(episodes, statuses)
        if (build / 'adam-narration.wav').exists() and (build / 'episode-retimed.json').exists():
            print(ep['id'], 'reusing finished Adam narration', flush=True)
        else:
            print(ep['id'], 'voicing with Adam', flush=True)
            subprocess.run([
                str(KOKORO_PY), str(ROOT / 'engine' / 'narrator.py'),
                str(ROOT / 'episodes' / f"{ep['id']}.json"), '--out', str(build),
                '--model', str(MODEL), '--voices', str(VOICES)], check=True)
        statuses[ep['id']] = {'status': 'rendering', 'updatedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
        write_manifest(episodes, statuses)
        print(ep['id'], 'rendering acting video', flush=True)
        subprocess.run([
            sys.executable, str(ROOT / 'engine' / 'produce.py'), 'render',
            str(build / 'episode-retimed.json'), '--out', str(build),
            '--audio', str(build / 'adam-narration.wav'), '--fps', '8',
            '--out-width', '1280'], check=True)
        PREVIEWS.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(build / 'animatic.mp4', out_video)
        info = probe(out_video)
        duration = float(info['format']['duration'])
        streams = {(s['codec_type'], s['codec_name']) for s in info['streams']}
        if ('video', 'h264') not in streams or ('audio', 'aac') not in streams:
            raise SystemExit(f"{ep['id']} missing video or audio stream: {streams}")
        statuses[ep['id']] = {
            'status': 'ready_needs_approval', 'videoFile': f'batch30/{ep["id"]}.mp4',
            'durationSeconds': round(duration, 2),
            'updatedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        }
        write_manifest(episodes, statuses)
        done += 1
        print(ep['id'], 'ready', round(duration, 1), 'seconds', flush=True)
    ready = sum(1 for v in statuses.values() if v.get('status') == 'ready_needs_approval')
    print(f'batch30 ready {ready} of {len(episodes)}', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    episodes = load_episodes()
    statuses = prepare(episodes)
    if not args.prepare_only:
        render_all(episodes, statuses, limit=args.limit)


if __name__ == '__main__':
    main()
