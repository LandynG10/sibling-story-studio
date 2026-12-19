"""Character approval gate: render every character before any full video.

Produces one contact sheet per episode showing BOY-01 at all six ages
beside that episode's guest, plus a single combined sheet. The owner
approves these frames before a full episode render is built. Designs
match the approved references: boy age sheet (burnt orange, swoop hair,
huge oval eyes) and the Grinch brother collage (humanized lanky teen,
pale olive skin, spiky dark green hair, teal sweater, small brown dog).
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import Image, ImageDraw
from produce import AGES, boy, dog_max, font, guest

CELL_W, CELL_H = 480, 540


def episode_sheet(episode_id, title):
    sheet = Image.new('RGB', (CELL_W * 3, CELL_H * 2), '#f3e9d7')
    d = ImageDraw.Draw(sheet)
    for i, age in enumerate(AGES):
        cx = (i % 3) * CELL_W
        cy = (i // 3) * CELL_H
        d.rectangle((cx, cy, cx + CELL_W, cy + CELL_H), outline='#211c20', width=3)
        guest(d, cx + 340, cy + 500, 1.0, annoyed=True, episode_id=episode_id)
        boy(d, cx + 165, cy + 500, age, 1.0, scale=1.25 if age <= 8 else 1.1)
        if episode_id == 'grinch':
            dog_max(d, cx + 70, cy + 532, 1.0)
        d.rounded_rectangle((cx + 18, cy + 16, cx + 138, cy + 54), radius=10, fill='#fff3db')
        d.text((cx + 30, cy + 23), f'AGE {age}', font=font(20), fill='#211c20')
    return sheet


def main():
    p = argparse.ArgumentParser(description='Render character approval sheets.')
    p.add_argument('--out', default='studio/build/character-check')
    a = p.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    episodes = [('grinch', 'Grinch brother'), ('santa', 'Santa brother'),
                ('elsa-anna', 'Elsa and Anna sisters')]
    sheets = []
    for episode_id, title in episodes:
        sheet = episode_sheet(episode_id, title)
        path = out / f'{episode_id}-characters.png'
        sheet.save(path)
        sheets.append(sheet)
        print(path)
    combined = Image.new('RGB', (CELL_W * 3, CELL_H * 2 * len(sheets)), '#f3e9d7')
    for i, sheet in enumerate(sheets):
        combined.paste(sheet, (0, i * CELL_H * 2))
    combined_path = out / 'all-characters.png'
    combined.save(combined_path)
    print(combined_path)
    print('Gate: owner approves these frames before any full episode render.')


if __name__ == '__main__':
    main()
