"""Generate crisp, modern PKBN logo.png (512x512) and banner.png (1600x520)."""
import math
import os
from PIL import Image, ImageDraw, ImageFont

OUT = r"C:\Users\TUF GAMING\.gemini\antigravity\scratch\pkbn\assets"
os.makedirs(OUT, exist_ok=True)

def load_font(size, bold=False, mono=False):
    if mono:
        cands = [r"C:\Windows\Fonts\consolab.ttf" if bold else r"C:\Windows\Fonts\consola.ttf"]
    else:
        cands = [r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf"]
    for p in cands:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

BG = (9, 12, 18)
CARD = (16, 21, 32)
GRID = (20, 27, 42)
TEAL = (48, 218, 178)
CYAN = (56, 189, 248)
AMBER = (251, 191, 36)
WHITE = (245, 248, 252)
MUTED = (146, 158, 182)

def draw_iso_cube(d, cx, cy, r, line_w=6):
    """Crisp isometric cube emblem representing 3D control (Blender + Unity)."""
    pts = []
    for k in range(6):
        ang = math.radians(60 * k - 90)
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    # Top face
    d.polygon([pts[0], pts[1], (cx, cy), pts[5]], fill=(36, 140, 120))
    # Left face
    d.polygon([pts[5], (cx, cy), pts[3], pts[4]], fill=(18, 62, 74))
    # Right face
    d.polygon([pts[1], pts[2], pts[3], (cx, cy)], fill=(22, 96, 118))
    # Crisp glowing wireframe edges
    d.polygon(pts, outline=TEAL, width=line_w)
    for k in (1, 3, 5):
        d.line([(cx, cy), pts[k]], fill=TEAL, width=line_w)
    # Center node spark (AI control core)
    sr = max(6, r // 10)
    d.ellipse((cx - sr, cy - sr, cx + sr, cy + sr), fill=WHITE, outline=TEAL, width=3)

# ---------- 1. LOGO (512x512) ----------
logo = Image.new("RGB", (512, 512), BG)
dl = ImageDraw.Draw(logo)
dl.rounded_rectangle((18, 18, 494, 494), radius=96, fill=CARD, outline=(36, 52, 72), width=4)
# Subtle inner grid
for g in range(64, 490, 64):
    dl.line((g, 26, g, 486), fill=GRID, width=1)
    dl.line((26, g, 486, g), fill=GRID, width=1)
draw_iso_cube(dl, 256, 215, 118, line_w=7)
dl.text((256, 396), "PKBN", font=load_font(86, bold=True), fill=WHITE, anchor="mm")
dl.text((256, 448), "UNITY · BLENDER · GU", font=load_font(20, bold=True, mono=True), fill=TEAL, anchor="mm")
logo.save(os.path.join(OUT, "logo.png"))

# ---------- 2. HERO BANNER (1600x520) ----------
W, H = 1600, 520
ban = Image.new("RGB", (W, H), BG)
db = ImageDraw.Draw(ban)

# Subtle perspective studio grid
for gx in range(0, W, 64):
    db.line((gx, 0, gx, H), fill=GRID, width=1)
for gy in range(0, H, 64):
    db.line((0, gy, W, gy), fill=GRID, width=1)

# Soft glowing right-side geometric accent ring
for rad, col in [(290, (14, 34, 40)), (230, (18, 52, 56)), (170, (24, 72, 70))]:
    db.ellipse((1270 - rad, 260 - rad, 1270 + rad, 260 + rad), outline=col, width=3)

# Outer subtle frame
db.rounded_rectangle((20, 20, W - 20, H - 20), radius=28, outline=(36, 50, 72), width=3)

# Left cube emblem
draw_iso_cube(db, 1270, 260, 148, line_w=7)

# Left typography
db.rounded_rectangle((84, 74, 290, 112), radius=8, fill=(20, 62, 56), outline=TEAL, width=2)
db.text((187, 93), "OPEN SOURCE · MIT", font=load_font(18, bold=True, mono=True), fill=TEAL, anchor="mm")
db.text((84, 142), "PKBN", font=load_font(124, bold=True), fill=WHITE)
db.text((88, 286), "AI Control Plane for Unity & Blender", font=load_font(34, bold=True), fill=CYAN)
db.text((88, 336), "CLI  ·  MCP Server  ·  /gu Taste Profiles  ·  Fast-AgX & Bob 1.0.2", font=load_font(23, bold=False, mono=True), fill=MUTED)

# Metric pills
pills = [
    ("-86.7%", "AI TOKENS"),
    ("53×",    "FAST BUILD"),
    ("0 ms",   "/GU TASTE"),
    ("8–12×",  "BOB vs UNITY"),
]
for i, (big, lbl) in enumerate(pills):
    px = 84 + i * 212
    py = 404
    db.rounded_rectangle((px, py, px + 194, py + 72), radius=12, fill=CARD, outline=TEAL if i < 2 else (60, 76, 102), width=2)
    db.text((px + 20, py + 24), big, font=load_font(28, bold=True, mono=True), fill=WHITE if i % 2 == 0 else AMBER, anchor="lm")
    db.text((px + 20, py + 52), lbl, font=load_font(14, bold=True, mono=True), fill=TEAL, anchor="lm")

ban.save(os.path.join(OUT, "banner.png"))
print("BRANDING_OK:", os.listdir(OUT))
