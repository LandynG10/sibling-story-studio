"""Generate unique, agent-readable episode prompts from editorial backlog."""
import argparse,json,pathlib
def build(entry):
    return f"""# {entry['id']} — {entry['sibling']}
Series: {entry['group']}
Working hook: {entry['hook']}
Continuity/research leads (not verified canon): {', '.join(entry['lore'])}
Unique narrative arc: {entry['arc']}

Use studio/assets/character-bible.md (BOY-01) and studio/prompts/production.md. Conduct the lore and media-rights review first; retain source URLs and uncertain items. Write a fresh second-person 5–8-minute script using THIS episode's hook and specific character traits, 750–1150 words at natural pace. Introduce three unique recurring jokes, three visual callbacks and one earned emotional change; do not reuse the pilot's plot. Use the same six-stage male protagonist and narrator; sibling(s) and world change. Deliver a JSON with id, title, continuity, status, target_seconds, guest, rights_status, voice, chapters (age, seconds, location, camera, action, prop, mood, narration). Ages must be one of 1,4,8,12,16,21; chapter seconds must sum to target_seconds. Split chapters into 3–8 second shot plans after recording voice. Include reference-guided poses, original or cleared guest art, SFX cues, thumbnail proposal and three social clip concepts. Do not publish or spend funds.
"""
def main():
    p=argparse.ArgumentParser();p.add_argument('--backlog',default='studio/episodes/backlog.json');p.add_argument('--out',default='studio/build/briefs');a=p.parse_args()
    entries=json.loads(pathlib.Path(a.backlog).read_text())['episodes']; out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True)
    for e in entries:
        if not e['id'].replace('-','').isalnum(): raise ValueError('unsafe episode id')
        (out/(e['id']+'.md')).write_text(build(e))
    print(f'{len(entries)} unique episode prompts written to {out}')
if __name__=='__main__':main()
