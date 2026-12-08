"""Draw the app icons: the 🌱 seedling on a green gradient (the owner's choice, option A).
Uses the Noto Color Emoji font when available; otherwise falls back to a hand-drawn sprout."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import os, sys
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
TOP, BOTTOM = (13, 122, 99), (23, 48, 42)          # #0D7A63 -> #17302A, top-left to bottom-right
EMOJI_FONT = '/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'

def gradient(S):
    g = Image.new('RGB', (S, S)); px = g.load()
    for y in range(S):
        for x in range(S):
            t = (x + y) / (2 * (S - 1))
            px[x, y] = tuple(round(TOP[i] + (BOTTOM[i] - TOP[i]) * t) for i in range(3))
    return g.convert('RGBA')

def seedling():
    """The 🌱 glyph as an RGBA image (Noto Color Emoji is a bitmap font drawn at 109 px)."""
    try:
        f = ImageFont.truetype(EMOJI_FONT, 109)
        g = Image.new('RGBA', (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((16, 12), '🌱', font=f, embedded_color=True)
        return g.crop(g.getbbox())
    except Exception:
        g = Image.new('RGBA', (300, 300), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
        d.rounded_rectangle([140, 120, 162, 300], radius=10, fill=(60, 170, 120))
        d.ellipse([20, 60, 155, 175], fill=(120, 205, 90)); d.ellipse([145, 10, 290, 140], fill=(88, 190, 80))
        return g

BASE = gradient(256).resize((1024, 1024), Image.BICUBIC)
SPROUT = seedling()

def draw(size, pad_ratio):
    S = 1024
    im = BASE.copy()
    w = int(S * (1 - 2 * pad_ratio) * 0.62)
    sp = SPROUT.resize((w, int(w * SPROUT.height / SPROUT.width)), Image.LANCZOS)
    shadow = Image.new('RGBA', sp.size, (0, 0, 0, 0)); shadow.putalpha(sp.getchannel('A').point(lambda a: int(a * 0.35)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    x, y = (S - sp.width) // 2, (S - sp.height) // 2 + int(S * 0.02)
    im.alpha_composite(shadow, (x, y + 24)); im.alpha_composite(sp, (x, y))
    return im.resize((size, size), Image.LANCZOS)

draw(192, 0.04).save(f'{out}/icon-192.png')
draw(512, 0.04).save(f'{out}/icon-512.png')
draw(512, 0.14).save(f'{out}/icon-maskable-512.png')
draw(180, 0.04).convert('RGB').save(f'{out}/apple-touch-icon.png')
draw(64, 0.02).save(f'{out}/favicon.png')
