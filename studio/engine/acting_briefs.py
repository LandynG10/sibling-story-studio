"""Generate saved acting briefs for every scripted episode.

Run after any narration edit so briefs, beats, captions, and audio stay
in sync. Naming rule: narration says the character name, the Grinch,
Santa, Elsa, Anna, instead of your brother or your sister, so the viewer
stays locked on who is on screen.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from produce import beat_for, split_sentences

ROOT = pathlib.Path(__file__).resolve().parents[1]
EPISODES = ('grinch', 'santa', 'elsa-anna')


def episode_brief(ep):
    lines = [
        f"# {ep['title']} acting brief",
        '',
        'Saved December 18, 2026. Every narration sentence has a visible acting beat.',
        'Characters move and react to the line being spoken. No static standing scenes.',
        'Narration names the character, never your brother or your sister, so the viewer stays engaged.',
        '',
    ]
    total = 0
    for i, chapter in enumerate(ep['chapters']):
        lines += [
            f"## Chapter {i + 1}: age {chapter['age']}, {chapter['location']}",
            f"Chapter action: {chapter['action']}",
            '',
        ]
        sentences = split_sentences(chapter['narration'])
        for j, sentence in enumerate(sentences):
            local = chapter['seconds'] * (j + .5) / len(sentences)
            beat = beat_for(ep, i, chapter, local)
            total += 1
            lines.append(f"{j + 1}. {sentence}")
            lines.append(
                f"   Beat: boy {beat['boy_pose']} ({beat['expression']}), guest {beat['guest_pose']}, "
                f"pet {beat['dog_pose']}, prop {beat['prop']}, extra {beat['extra']}, "
                f"camera {beat['camera']}. Action: {beat['label']}."
            )
        lines.append('')
    lines.append(f"Total sentence beats: {total}.")
    return '\n'.join(lines) + '\n', total


def main():
    out = ROOT / 'briefs'
    out.mkdir(parents=True, exist_ok=True)
    for ep_id in EPISODES:
        ep = json.loads((ROOT / 'episodes' / f'{ep_id}.json').read_text())
        text, total = episode_brief(ep)
        (out / f'{ep_id}-acting-brief.md').write_text(text)
        print(ep_id, total, 'beats')


if __name__ == '__main__':
    main()
