"""
Scene-by-scene audio-synced 60 fps Windows 10 + Firefox + CGDA/SPARSH walkthrough generator.
Each scene:
  1. Synthesizes its own Hinglish MP3 voiceover via edge-tts.
  2. Measures the EXACT audio duration via ffprobe.
  3. Renders that scene's 60 fps animation to match the exact audio duration (+0.4s breath).
  4. Encodes video+audio together with ffmpeg so clicks & voice are 100% synchronized.
"""

import os
import math
import json
import asyncio
import subprocess
import edge_tts
from PIL import Image, ImageDraw, ImageFont

VOICE = os.environ.get("TTS_VOICE", "hi-IN-MadhurNeural")
RATE = os.environ.get("TTS_RATE", "+0%")
FPS = 60
W, H = 1280, 720
WORK = "tmp_win10"
OUT_DIR = "videos_voiced"
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

# Pick available Liberation / DejaVu font on Ubuntu GitHub runner
def find_font(bold=False, mono=False):
    candidates = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"]
        if mono and bold else
        ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"]
        if mono else
        ["/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold else
        ["/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for c in candidates:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(f"No font found in {candidates}")

FONT_B = find_font(bold=True)
FONT_R = find_font(bold=False)
FONT_M = find_font(mono=True)

_fc = {}
def fnt(path, sz):
    k = (path, sz)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, sz)
    return _fc[k]

# Colors
WIN_BLUE_TOP = (0, 102, 190)
WIN_BLUE_BOT = (0, 52, 120)
TASKBAR = (16, 20, 28)
WHITE = (255, 255, 255)
NAVY = (20, 34, 58)
NAVY_D = (12, 22, 40)
PAGE_BG = (241, 245, 249)
BORDER = (203, 213, 225)
TEXT = (24, 34, 48)
MUTED = (96, 112, 134)
BLUE = (37, 99, 235)
GREEN = (22, 163, 74)
RED = (215, 65, 58)
AMBER = (217, 145, 20)
TEAL = (13, 148, 136)
GOLD = (245, 180, 60)
FIREFOX_ORANGE = (255, 113, 57)

def ease_io(t):
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2

def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - pow(1 - t, 3)

def lerp(a, b, t):
    return a + (b - a) * t

def move_xy(p0, p1, t, arc=22):
    e = ease_io(t)
    return lerp(p0[0], p1[0], e), lerp(p0[1], p1[1], e) - arc * math.sin(math.pi * e)

def typed(full, t):
    return full[:int(round(len(full) * max(0.0, min(1.0, t))))]

def draw_check(dr, cx, cy, sz=7, color=WHITE, w=3):
    dr.line([(cx - sz, cy), (cx - sz * 0.25, cy + sz * 0.72), (cx + sz, cy - sz * 0.72)], fill=color, width=w)

def draw_cursor(dr, x, y, mode="arrow", click_p=0.0):
    if click_p > 0:
        r = int(8 + 26 * click_p)
        dr.ellipse([x - r, y - r, x + r, y + r], outline=(245, 158, 11), width=max(1, int(3 * (1 - click_p))))
    if mode == "ibeam":
        dr.line([(x, y - 10), (x, y + 10)], fill=(15, 23, 42), width=2)
        dr.line([(x - 4, y - 10), (x + 4, y - 10)], fill=(15, 23, 42), width=2)
        dr.line([(x - 4, y + 10), (x + 4, y + 10)], fill=(15, 23, 42), width=2)
        return
    if mode == "hand":
        dr.ellipse([x - 4, y - 2, x + 6, y + 16], fill=WHITE, outline=(15, 23, 42))
        dr.rounded_rectangle([x - 7, y + 6, x + 12, y + 20], radius=5, fill=WHITE, outline=(15, 23, 42), width=1)
        dr.rounded_rectangle([x - 3, y - 6, x + 3, y + 10], radius=3, fill=WHITE, outline=(15, 23, 42), width=1)
        return
    pts = [(x, y), (x, y + 22), (x + 5, y + 17), (x + 9, y + 26), (x + 13, y + 24), (x + 9, y + 15), (x + 16, y + 15)]
    dr.polygon([(px + 2, py + 2) for px, py in pts], fill=(90, 100, 120))
    dr.polygon(pts, fill=WHITE, outline=(15, 23, 42))

def build_wallpaper():
    img = Image.new("RGB", (W, H), WIN_BLUE_TOP)
    dr = ImageDraw.Draw(img)
    for y in range(H):
        t = y / max(1, H - 1)
        r = int(lerp(18, 0, t))
        g = int(lerp(116, 48, t))
        b = int(lerp(204, 118, t))
        dr.line([(0, y), (W, y)], fill=(r, g, b))
    # Subtle stylized Windows 10 glow beams on right
    dr.polygon([(700, 150), (1120, 90), (1120, 620), (700, 560)], fill=(12, 138, 224))
    dr.polygon([(760, 170), (1090, 120), (1090, 590), (760, 540)], fill=(8, 124, 210))
    dr.line([(890, 110), (890, 600)], fill=(0, 88, 170), width=12)
    dr.line([(690, 355), (1130, 355)], fill=(0, 88, 170), width=12)
    return img

WALLPAPER = build_wallpaper()

def draw_win10_desktop(dr, img, clock="10:12 AM", active_app="none", digigov_on=False, sel_icon=None):
    img.paste(WALLPAPER, (0, 0))
    icons = [
        ("thispc", "This PC", 36, 28, (96, 165, 250), "PC"),
        ("firefox", "Firefox", 36, 134, FIREFOX_ORANGE, "FF"),
        ("digigov", "DigiGov", 36, 240, GREEN, "DG"),
        ("notes", "SPARSH_Login\nNotes.txt", 36, 346, (226, 232, 240), "TXT"),
        ("trash", "Recycle Bin", 36, 466, (148, 163, 184), "RB"),
    ]
    for iid, lbl, x, y, col, glyph in icons:
        if sel_icon == iid:
            dr.rounded_rectangle([x - 10, y - 6, x + 78, y + 86], radius=6, fill=(255, 255, 255))
            dr.rounded_rectangle([x - 10, y - 6, x + 78, y + 86], radius=6, fill=(37, 99, 235), outline=(147, 197, 253), width=1)
        dr.rounded_rectangle([x + 8, y, x + 58, y + 50], radius=10, fill=col, outline=WHITE, width=2)
        tc = NAVY_D if iid == "notes" else WHITE
        tw = dr.textlength(glyph, font=fnt(FONT_B, 15))
        dr.text((x + 33 - tw / 2, y + 16), glyph, font=fnt(FONT_B, 15), fill=tc)
        for li, line in enumerate(lbl.split("\n")):
            lw = dr.textlength(line, font=fnt(FONT_R, 12))
            dr.text((x + 33 - lw / 2 + 1, y + 57 + li * 15), line, font=fnt(FONT_R, 12), fill=(0, 0, 0))
            dr.text((x + 33 - lw / 2, y + 56 + li * 15), line, font=fnt(FONT_R, 12), fill=WHITE)

    # Windows 10 Taskbar
    dr.rectangle([0, H - 44, W, H], fill=TASKBAR)
    # Start button (4-pane logo)
    sx, sy = 16, H - 31
    for dx, dy in [(0, 0), (10, 0), (0, 10), (10, 10)]:
        dr.rectangle([sx + dx, sy + dy, sx + dx + 8, sy + dy + 8], fill=WHITE)
    # Search box
    dr.rectangle([56, H - 40, 290, H - 4], fill=(242, 244, 247))
    dr.text((70, H - 30), "Type here to search", font=fnt(FONT_R, 13), fill=MUTED)
    # Taskbar icons
    tb_apps = [("firefox", 312, FIREFOX_ORANGE, "F"), ("digigov", 358, GREEN, "D"), ("notepad", 404, (56, 189, 248), "N")]
    for aid, ax, acol, ag in tb_apps:
        if active_app == aid:
            dr.rectangle([ax - 4, H - 44, ax + 34, H], fill=(42, 52, 68))
            dr.line([(ax - 2, H - 2), (ax + 32, H - 2)], fill=(96, 165, 250), width=3)
        dr.rounded_rectangle([ax, H - 34, ax + 30, H - 10], radius=5, fill=acol)
        dr.text((ax + 9, H - 30), ag, font=fnt(FONT_B, 14), fill=WHITE)
    # System tray
    status = "DigiGov: ON | Java OK" if digigov_on else "DigiGov: OFF"
    dr.text((W - 265, H - 29), status, font=fnt(FONT_R, 12), fill=(134, 239, 172) if digigov_on else (226, 232, 240))
    dr.text((W - 95, H - 29), clock, font=fnt(FONT_B, 12), fill=WHITE)

def draw_firefox_frame(dr, url, title="SPARSH | PCDA (Pension)"):
    # Clean Firefox window inside Win10 desktop (leaves taskbar visible!)
    dr.rounded_rectangle([70, 22, W - 26, H - 52], radius=8, fill=WHITE, outline=(100, 116, 139), width=2)
    # Tab bar
    dr.rounded_rectangle([70, 22, W - 26, 58], radius=8, fill=(224, 231, 241))
    dr.rectangle([70, 48, W - 26, 58], fill=(224, 231, 241))
    dr.rounded_rectangle([84, 28, 320, 58], radius=6, fill=WHITE)
    dr.ellipse([96, 36, 110, 50], fill=FIREFOX_ORANGE)
    dr.text((118, 34), title, font=fnt(FONT_B, 12), fill=TEXT)
    dr.text((W - 110, 31), "-   []   x", font=fnt(FONT_R, 14), fill=MUTED)
    # Address bar
    dr.rectangle([72, 58, W - 28, 96], fill=WHITE)
    dr.line([(72, 96), (W - 28, 96)], fill=BORDER, width=1)
    dr.text((88, 69), "<-   ->   O", font=fnt(FONT_B, 13), fill=MUTED)
    dr.rounded_rectangle([176, 64, W - 96, 90], radius=13, fill=(241, 245, 249), outline=BORDER, width=1)
    dr.rounded_rectangle([188, 72, 198, 82], radius=2, fill=GREEN)
    dr.text((206, 69), url, font=fnt(FONT_R, 13), fill=TEXT)

def draw_sparsh_header(dr, role="Initiator ORD-ID", active_tab="dashboard"):
    dr.rectangle([72, 97, W - 28, 152], fill=NAVY)
    dr.ellipse([92, 106, 130, 144], fill=GOLD, outline=WHITE, width=2)
    dr.text((102, 115), "IN", font=fnt(FONT_B, 15), fill=NAVY_D)
    dr.text((144, 105), "Principal Controller of Defence Accounts (Pension)", font=fnt(FONT_B, 18), fill=WHITE)
    dr.text((144, 128), "SPARSH — System for Pension Administration (RAKSHA)", font=fnt(FONT_R, 12), fill=(186, 204, 230))
    dr.rounded_rectangle([W - 210, 111, W - 46, 138], radius=12, fill=(219, 234, 254))
    dr.text((W - 196, 116), f"Role: {role}", font=fnt(FONT_B, 12), fill=BLUE)
    dr.rectangle([72, 152, W - 28, 198], fill=PAGE_BG)
    dr.line([(72, 198), (W - 28, 198)], fill=BORDER, width=1)
    for tid, lbl, col, x, tw in [("worklist", "Worklist", RED, 92, 136), ("mis", "MIS", (100, 116, 139), 240, 100), ("tasks", "Tasks", GREEN, 352, 120)]:
        act = (active_tab == tid)
        dr.rounded_rectangle([x, 160, x + tw, 190], radius=6, fill=col if act else WHITE, outline=col if act else BORDER, width=1)
        dr.text((x + 22, 167), lbl, font=fnt(FONT_B, 14), fill=WHITE if act else TEXT)

def draw_field(dr, r, label, value="", focused=False, blink=False):
    x0, y0, x1, y1 = r
    dr.text((x0, y0 - 18), label, font=fnt(FONT_B, 12), fill=MUTED)
    dr.rounded_rectangle(r, radius=6, fill=WHITE, outline=BLUE if focused else BORDER, width=2 if focused else 1)
    dr.text((x0 + 10, y0 + 9), value, font=fnt(FONT_B, 14), fill=TEXT)
    if focused and blink:
        cx = x0 + 11 + dr.textlength(value, font=fnt(FONT_B, 14))
        dr.line([(cx, y0 + 8), (cx, y1 - 8)], fill=BLUE, width=2)

def draw_btn(dr, r, label, bg=BLUE, fg=WHITE, pressed=False):
    x0, y0, x1, y1 = r
    off = 2 if pressed else 0
    dr.rounded_rectangle([x0, y0 + off, x1, y1 + off], radius=7, fill=bg)
    tw = dr.textlength(label, font=fnt(FONT_B, 14))
    dr.text((x0 + (x1 - x0 - tw) / 2, y0 + off + (y1 - y0 - 15) / 2), label, font=fnt(FONT_B, 14), fill=fg)

def draw_toast(dr, title, body, prog=1.0, col=GREEN):
    e = ease_out(prog)
    x0, x1 = W - 430, W - 48
    y0 = int(lerp(H - 60, H - 170, e))
    dr.rounded_rectangle([x0, y0, x1, y0 + 84], radius=10, fill=WHITE, outline=col, width=2)
    dr.ellipse([x0 + 14, y0 + 24, x0 + 48, y0 + 58], fill=col)
    draw_check(dr, x0 + 31, y0 + 41, sz=7, color=WHITE, w=3)
    dr.text((x0 + 60, y0 + 16), title, font=fnt(FONT_B, 15), fill=col)
    dr.text((x0 + 60, y0 + 44), body, font=fnt(FONT_R, 13), fill=TEXT)

# --- 10 SYNCHRONIZED SCENES ---
SCENES = [
    {
        "id": "01_desktop_firefox",
        "narration": "Namaskar! Sabse pehle Windows 10 desktop par dekhiye. Yahan Firefox, DigiGov, aur SPARSH Login Notes ki file rakhi hai. Ab cursor Firefox icon par jaakar double click karta hai."
    },
    {
        "id": "02_digigov",
        "narration": "Ab digital signature ke liye desktop se DigiGov app open karke Start aur OK par click karte hain. Dhyaan rakhein, Java kabhi update nahi karna hai."
    },
    {
        "id": "03_notes_file",
        "narration": "Ab desktop se SPARSH Login Notes text file kholte hain. Ismein login website, Office Email, Password, OTP, aur chaaron roles — Initiator ORD-ID, Verifier ORD-ID, Initiator SER-ID, aur Verifier SER-ID — ke safe placeholders likhe hain."
    },
    {
        "id": "04_cgda_login",
        "narration": "Ab Firefox mein CGDA SPARSH site par aate hain: backoffice dot sparsh dot defencepension dot gov dot in. Yahan Office Email, Password, aur mobile par aaya OTP enter karke Login par click karte hain."
    },
    {
        "id": "05_dashboard_tasks",
        "narration": "Login hote hi SPARSH Backoffice dashboard khul jata hai. Ab Stage one shuru karne ke liye upar green Tasks tab par click karte hain, aur Manage Claim ke andar Add Retirement Order select karte hain."
    },
    {
        "id": "06_add_order",
        "narration": "Order form mein O slash order slash serial slash year format mein order number dalein, Part-II date bharein, number of retirees hamesha 01 rakhein, aur DO-II PDF attach karke Save button dabayein."
    },
    {
        "id": "07_retiree_details",
        "narration": "Ab Retiree Details mein GPF number bina kisi alphabet ke dalein. NPS case mein PRAN number dalein. Voluntary Retirement ke liye Rule 48 A aur Forenoon select karke Submit aur AAO ko bhej dein."
    },
    {
        "id": "08_verifier_ord",
        "narration": "Stage two mein Verifier ORD-ID yaani AAO sahib apni Worklist se file kholkar DSC Digital Sign PIN dalte hain aur case ko Approve kar dete hain."
    },
    {
        "id": "09_initiator_ser",
        "narration": "Stage three mein Initiator SER-ID Personal, Service, Spouse, Family, Bank, Nominee aur Other Pension sections bharte hain. Har section ke baad upar Save at TOP dabayein, aur Bank Validation successful hone ke baad hi Forward karein."
    },
    {
        "id": "10_verifier_ser_done",
        "narration": "Aakhir mein Stage four: Verifier SER-ID bank validation aur pensioner declaration check karke Final Digital Sign aur Send kar dete hain. Poora pension case aasaani se aur sahi tarah complete ho gaya!"
    },
]

def draw_scene(sid, dr, img, t, i):
    blink = (i // 14) % 2 == 0
    if sid == "01_desktop_firefox":
        draw_win10_desktop(dr, img, "10:12 AM", active_app="firefox" if t > 0.72 else "none", digigov_on=False, sel_icon="firefox" if t > 0.55 else None)
        px, py = move_xy((640, 380), (70, 162), t / 0.62, arc=30)
        clk = (t - 0.66) / 0.22 if t > 0.66 else 0.0
        draw_cursor(dr, px, py, "hand" if t > 0.50 else "arrow", clk)

    elif sid == "02_digigov":
        draw_win10_desktop(dr, img, "10:13 AM", active_app="digigov", digigov_on=(t > 0.72), sel_icon="digigov" if t < 0.3 else None)
        # DigiGov popup window in center
        dr.rounded_rectangle([410, 200, 870, 480], radius=10, fill=WHITE, outline=GREEN, width=2)
        dr.rectangle([412, 202, 868, 246], fill=GREEN)
        dr.text((434, 214), "DigiGov Local Signing Service", font=fnt(FONT_B, 17), fill=WHITE)
        dr.text((440, 274), "Status: " + ("RUNNING (Ready for DSC)" if t > 0.72 else "Stopped — click Start"), font=fnt(FONT_B, 16), fill=GREEN if t > 0.72 else RED)
        dr.rounded_rectangle([440, 316, 840, 360], radius=6, fill=(254, 243, 199), outline=GOLD, width=1)
        dr.text((456, 329), "NOTE: DO NOT UPDATE JAVA PLEASE", font=fnt(FONT_B, 14), fill=(120, 72, 6))
        draw_btn(dr, (440, 396, 610, 444), "Start Service", GREEN, pressed=(0.64 < t < 0.72))
        draw_btn(dr, (630, 396, 840, 444), "OK", BLUE)
        px, py = move_xy((200, 260), (525, 420), t / 0.62, arc=24)
        clk = (t - 0.64) / 0.20 if t > 0.64 else 0.0
        if t > 0.76:
            draw_toast(dr, "DigiGov Started!", "Digital Signature service is active.", (t - 0.76) / 0.16, GREEN)
        draw_cursor(dr, px, py, "hand" if t > 0.45 else "arrow", clk)

    elif sid == "03_notes_file":
        draw_win10_desktop(dr, img, "10:14 AM", active_app="notepad", digigov_on=True)
        dr.rounded_rectangle([240, 100, 1060, 620], radius=8, fill=WHITE, outline=(100, 116, 139), width=2)
        dr.rectangle([242, 102, 1058, 138], fill=(238, 242, 247))
        dr.text((262, 112), "SPARSH_Login_Notes.txt  -  Notepad", font=fnt(FONT_B, 14), fill=TEXT)
        lines = [
            "=== SPARSH LOGIN & ROLE CHECKLIST (SAFE PLACEHOLDERS) ===",
            "",
            "1. Browser     : Open Firefox -> CGDA -> SPARSH Portal",
            "2. URL         : https://backoffice.sparsh.defencepension.gov.in",
            "3. Email ID    : <your-office-email@nic.in>",
            "4. Password    : <your-office-password>",
            "5. OTP         : <6-digit OTP from registered mobile>",
            "",
            "--- 4 ROLES IN ORDER ---",
            "Stage 1 : Initiator ORD-ID   (Add Retirement Order + DO-II)",
            "Stage 2 : Verifier ORD-ID    (AAO - DSC Sign & Approve)",
            "Stage 3 : Initiator SER-ID   (Sections A-H + 24h Bank Check)",
            "Stage 4 : Verifier SER-ID    (Final DSC Sign & Send)",
            "",
            "DSC PIN : <enter your token PIN when DigiGov prompts>",
        ]
        shown = int(len(lines) * min(1.0, t / 0.78)) + 1
        y = 158
        for ln in lines[:shown]:
            col = BLUE if ln.startswith("===") or ln.startswith("---") else TEXT
            dr.text((268, y), ln, font=fnt(FONT_M, 15), fill=col)
            y += 28
        px, py = lerp(340, 680, ease_io(t)), lerp(200, 520, ease_io(t))
        draw_cursor(dr, px, py, "ibeam", 0.0)

    elif sid == "04_cgda_login":
        draw_win10_desktop(dr, img, "10:15 AM", active_app="firefox", digigov_on=True)
        draw_firefox_frame(dr, "https://backoffice.sparsh.defencepension.gov.in", "CGDA SPARSH Login")
        dr.rectangle([72, 97, W - 28, H - 54], fill=PAGE_BG)
        dr.rectangle([72, 97, W - 28, 156], fill=NAVY)
        dr.text((110, 115), "PCDA (Pension)  —  SPARSH Backoffice Sign In", font=fnt(FONT_B, 20), fill=WHITE)
        dr.rounded_rectangle([420, 210, 880, 590], radius=12, fill=WHITE, outline=BORDER, width=1)
        dr.text((460, 236), "Officer Login", font=fnt(FONT_B, 22), fill=NAVY)
        draw_field(dr, (460, 294, 840, 336), "Office Email ID", typed("<office-email@nic.in>", t / 0.25), t < 0.25, blink)
        draw_field(dr, (460, 376, 840, 418), "Password", typed("************", (t - 0.25) / 0.22), 0.25 <= t < 0.47, blink)
        draw_field(dr, (460, 458, 840, 500), "Mobile OTP", typed("482910", (t - 0.47) / 0.18), 0.47 <= t < 0.65, blink)
        draw_btn(dr, (460, 524, 840, 566), "Login to SPARSH", BLUE, pressed=(0.78 < t < 0.85))
        if t > 0.84:
            draw_toast(dr, "Login Successful!", "Opening SPARSH Backoffice dashboard...", (t - 0.84) / 0.14, GREEN)
        px, py = move_xy((620, 330), (650, 545), max(0.0, (t - 0.60) / 0.20), arc=16)
        clk = (t - 0.79) / 0.15 if t > 0.79 else 0.0
        draw_cursor(dr, px, py, "hand" if t > 0.64 else "ibeam", clk)

    elif sid == "05_dashboard_tasks":
        draw_win10_desktop(dr, img, "10:16 AM", active_app="firefox", digigov_on=True)
        draw_firefox_frame(dr, "https://backoffice.sparsh.defencepension.gov.in/CGDA/Dashboard")
        draw_sparsh_header(dr, "Initiator ORD-ID", "tasks" if t > 0.45 else "dashboard")
        dr.rectangle([72, 199, W - 28, H - 54], fill=PAGE_BG)
        if t < 0.45:
            for x, y, lbl, num, c in [(100, 232, "Claims Pending", "0", RED), (380, 232, "Verification", "1", BLUE), (660, 232, "Sanctioned", "12", GREEN), (940, 232, "PFMS Success", "94", TEAL)]:
                dr.rounded_rectangle([x, y, x + 260, y + 92], radius=10, fill=c)
                dr.text((x + 18, y + 18), lbl, font=fnt(FONT_B, 16), fill=WHITE)
                dr.text((x + 190, y + 34), num, font=fnt(FONT_B, 32), fill=WHITE)
            px, py = move_xy((780, 420), (412, 175), t / 0.40, arc=30)
            clk = (t - 0.39) / 0.06 if t > 0.39 else 0.0
        else:
            dr.rounded_rectangle([100, 224, 520, 440], radius=10, fill=WHITE, outline=BORDER, width=1)
            dr.text((124, 244), "Tasks > Manage Claim", font=fnt(FONT_B, 17), fill=NAVY)
            dr.rounded_rectangle([124, 286, 496, 336], radius=7, fill=(219, 234, 254), outline=BLUE, width=2)
            dr.text((142, 302), "Add Retirement Order", font=fnt(FONT_B, 16), fill=BLUE)
            dr.rounded_rectangle([124, 354, 496, 404], radius=7, fill=PAGE_BG, outline=BORDER, width=1)
            dr.text((142, 370), "Track Claim / Download PPO", font=fnt(FONT_R, 15), fill=TEXT)
            px, py = move_xy((412, 175), (300, 310), (t - 0.45) / 0.35, arc=20)
            clk = (t - 0.80) / 0.14 if t > 0.80 else 0.0
        draw_cursor(dr, px, py, "hand", clk)

    elif sid == "06_add_order":
        draw_win10_desktop(dr, img, "10:17 AM", active_app="firefox", digigov_on=True)
        draw_firefox_frame(dr, "https://backoffice.sparsh.defencepension.gov.in/ManageClaim")
        draw_sparsh_header(dr, "Initiator ORD-ID", "tasks")
        dr.rectangle([72, 199, W - 28, H - 54], fill=PAGE_BG)
        dr.rounded_rectangle([100, 218, W - 56, H - 76], radius=10, fill=WHITE, outline=BORDER, width=1)
        dr.text((128, 236), "Add Retirement Order", font=fnt(FONT_B, 19), fill=NAVY)
        draw_field(dr, (128, 294, 470, 336), "Order No. (O/Order/Sl/Year)", typed("O/0023/0002/2026", t / 0.28), t < 0.28, blink)
        draw_field(dr, (500, 294, 760, 336), "Part-II Order Date", typed("15/06/2026", (t - 0.26) / 0.18), 0.26 <= t < 0.44, blink)
        draw_field(dr, (790, 294, 990, 336), "No. of Retirees", typed("01", (t - 0.44) / 0.08), 0.44 <= t < 0.52, blink)
        up = min(1.0, max(0.0, (t - 0.56) / 0.20))
        dr.rounded_rectangle([128, 386, 620, 430], radius=6, fill=(240, 253, 244) if up >= 1 else PAGE_BG, outline=GREEN if up >= 1 else BORDER, width=2 if up >= 1 else 1)
        if up >= 1:
            draw_check(dr, 152, 408, sz=7, color=GREEN, w=3)
            dr.text((170, 399), "DO-II_Retirement_Order.pdf attached", font=fnt(FONT_B, 14), fill=GREEN)
        elif up > 0:
            dr.text((146, 393), "Uploading DO-II.pdf...", font=fnt(FONT_B, 12), fill=TEAL)
            dr.rounded_rectangle([146, 414, int(146 + 440 * up), 423], radius=4, fill=TEAL)
        else:
            dr.text((146, 399), "Attach DO-II PDF copy...", font=fnt(FONT_R, 14), fill=MUTED)
        draw_btn(dr, (128, 514, 270, 558), "Save Order", BLUE, pressed=(0.80 < t < 0.86))
        if t > 0.85:
            draw_toast(dr, "Order Saved!", "Now click Add Retiree Details.", (t - 0.85) / 0.12, GREEN)
        px, py = move_xy((450, 380), (199, 536), max(0.0, (t - 0.68) / 0.14), arc=20)
        draw_cursor(dr, px, py, "hand" if t > 0.55 else "ibeam", (t - 0.81) / 0.12 if t > 0.81 else 0.0)

    elif sid == "07_retiree_details":
        draw_win10_desktop(dr, img, "10:18 AM", active_app="firefox", digigov_on=True)
        draw_firefox_frame(dr, "https://backoffice.sparsh.defencepension.gov.in/RetireeDetails")
        draw_sparsh_header(dr, "Initiator ORD-ID", "tasks")
        dr.rectangle([72, 199, W - 28, H - 54], fill=PAGE_BG)
        dr.rounded_rectangle([100, 218, W - 56, H - 76], radius=10, fill=WHITE, outline=BORDER, width=1)
        dr.text((128, 236), "Add Retiree Details  (GPF digits only | NPS = PRAN No.)", font=fnt(FONT_B, 18), fill=NAVY)
        draw_field(dr, (128, 294, 440, 336), "GPF Number", typed("163210", t / 0.25), t < 0.25, blink)
        draw_field(dr, (470, 294, 820, 336), "Nature of Retirement", "Vol. Ret. Rule 48(A)" if t > 0.45 else "Select...", 0.25 <= t < 0.45, False)
        draw_field(dr, (850, 294, 1020, 336), "Time (FN/AN)", "FN" if t > 0.55 else "Select", False)
        draw_field(dr, (128, 384, 440, 426), "Name (Match Service Book)", typed("Sample Employee", (t - 0.55) / 0.18), 0.55 <= t < 0.73, blink)
        draw_btn(dr, (128, 514, 300, 558), "Submit & Send to AAO", GREEN, pressed=(0.82 < t < 0.87))
        if t > 0.86:
            draw_toast(dr, "Stage 1 Complete!", "Sent to Verifier ORD-ID (AAO).", (t - 0.86) / 0.12, GREEN)
        px, py = move_xy((620, 315), (214, 536), max(0.0, (t - 0.68) / 0.14), arc=22)
        draw_cursor(dr, px, py, "hand" if t > 0.62 else "ibeam", (t - 0.82) / 0.12 if t > 0.82 else 0.0)

    elif sid in ("08_verifier_ord", "10_verifier_ser_done"):
        is_final = (sid == "10_verifier_ser_done")
        role = "Verifier SER-ID" if is_final else "Verifier ORD-ID"
        draw_win10_desktop(dr, img, "10:24 AM" if is_final else "10:20 AM", active_app="firefox", digigov_on=True)
        draw_firefox_frame(dr, "https://backoffice.sparsh.defencepension.gov.in/Worklist")
        draw_sparsh_header(dr, role, "worklist")
        dr.rectangle([72, 199, W - 28, H - 54], fill=PAGE_BG)
        dr.rounded_rectangle([100, 218, W - 56, H - 76], radius=10, fill=WHITE, outline=BORDER, width=1)
        dr.text((128, 236), f"Worklist  —  {role}", font=fnt(FONT_B, 19), fill=NAVY)
        dr.rectangle([128, 278, W - 84, 320], fill=NAVY)
        for lbl, x in [("Order No.", 148), ("Employee", 380), ("Bank Check", 620), ("Status", 840)]:
            dr.text((x, 290), lbl, font=fnt(FONT_B, 14), fill=WHITE)
        dr.rectangle([128, 320, W - 84, 384], fill=(239, 246, 255), outline=BLUE, width=2)
        dr.text((148, 343), "O/0023/0002/2026", font=fnt(FONT_B, 15), fill=BLUE)
        dr.text((380, 343), "Sample Employee", font=fnt(FONT_R, 15), fill=TEXT)
        dr.rounded_rectangle([620, 336, 770, 368], radius=10, fill=GREEN if is_final else AMBER)
        dr.text((642, 344), "Validated" if is_final else "Pending", font=fnt(FONT_B, 13), fill=WHITE)
        dr.text((840, 343), "Ready to Send" if is_final else "Pending AAO", font=fnt(FONT_B, 14), fill=NAVY)
        btn_txt = "Final DSC Sign & Send" if is_final else "DSC Sign & Approve"
        draw_btn(dr, (128, 438, 380, 486), btn_txt, GREEN, pressed=(0.68 < t < 0.74))
        if t > 0.74:
            draw_toast(dr, "ALL 4 STAGES DONE!" if is_final else "Approved by AAO!", "Case sent to PCDA successfully." if is_final else "Now switch to Initiator SER-ID.", (t - 0.74) / 0.16, GREEN)
        px, py = move_xy((660, 350), (254, 462), t / 0.66, arc=26)
        draw_cursor(dr, px, py, "hand", (t - 0.68) / 0.14 if t > 0.68 else 0.0)

    elif sid == "09_initiator_ser":
        draw_win10_desktop(dr, img, "10:22 AM", active_app="firefox", digigov_on=True)
        draw_firefox_frame(dr, "https://backoffice.sparsh.defencepension.gov.in/ServiceDetails")
        draw_sparsh_header(dr, "Initiator SER-ID", "worklist")
        dr.rectangle([72, 199, W - 28, H - 54], fill=PAGE_BG)
        dr.rounded_rectangle([100, 218, W - 56, H - 76], radius=10, fill=WHITE, outline=BORDER, width=1)
        dr.text((128, 236), "Pension Data Sections (A to H)", font=fnt(FONT_B, 18), fill=NAVY)
        draw_btn(dr, (W - 236, 228, W - 84, 264), "Save at TOP", BLUE)
        secs = ["A. Personal", "B. Service", "C. Spouse", "D. Family", "E. Bank", "F. Nominee", "G. Other", "H. Declare"]
        cur = min(7, int(t * 9.0))
        sx = 128
        for k, s in enumerate(secs):
            bg = TEAL if k == cur else ((220, 252, 231) if k < cur else PAGE_BG)
            fg = WHITE if k == cur else (GREEN if k < cur else MUTED)
            dr.rounded_rectangle([sx, 286, sx + 122, 324], radius=6, fill=bg, outline=TEAL if k == cur else BORDER, width=1)
            dr.text((sx + 10, 297), s, font=fnt(FONT_B, 13), fill=fg)
            sx += 130
        bp = min(1.0, max(0.0, (t - 0.42) / 0.36))
        dr.rounded_rectangle([128, 360, 740, 412], radius=8, fill=(240, 253, 244) if bp >= 1 else (254, 243, 199), outline=GREEN if bp >= 1 else AMBER, width=1)
        if bp >= 1:
            draw_check(dr, 154, 386, sz=8, color=GREEN, w=3)
            dr.text((174, 377), "Bank Validation: SUCCESSFUL (Safe to Forward!)", font=fnt(FONT_B, 15), fill=GREEN)
        else:
            dr.text((146, 368), "Waiting for Bank Validation (up to 24 hrs)...", font=fnt(FONT_B, 13), fill=(146, 64, 14))
            dr.rounded_rectangle([146, 392, int(146 + 560 * max(0.06, bp)), 401], radius=4, fill=AMBER)
        draw_btn(dr, (128, 456, 340, 504), "Forward to Verifier", GREEN if bp >= 1 else (148, 163, 184), pressed=(0.82 < t < 0.87))
        if t > 0.86:
            draw_toast(dr, "Forwarded!", "Stage 3 complete -> Verifier SER-ID.", (t - 0.86) / 0.12, GREEN)
        px, py = move_xy((200 + cur * 110, 304), (234, 480), max(0.0, (t - 0.72) / 0.10), arc=20)
        draw_cursor(dr, px, py, "hand", (t - 0.82) / 0.12 if t > 0.82 else 0.0)

def ffprobe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True
    )
    return float(r.stdout.strip())

async def synth_with_retry(text, out_mp3, retries=3):
    for attempt in range(1, retries + 1):
        try:
            comm = edge_tts.Communicate(text, voice=VOICE, rate=RATE)
            await comm.save(out_mp3)
            return
        except Exception as e:
            print(f"  edge-tts attempt {attempt} failed: {e}")
            if attempt == retries:
                raise
            await asyncio.sleep(2 * attempt)

async def main():
    seg_files = []
    for sc in SCENES:
        sid = sc["id"]
        mp3 = os.path.join(WORK, f"{sid}.mp3")
        seg_mp4 = os.path.join(WORK, f"{sid}_synced.mp4")

        print(f"[{sid}] Generating voiceover ({VOICE})...")
        await synth_with_retry(sc["narration"], mp3)
        adur = ffprobe_dur(mp3)
        dur = adur + 0.35
        n_frames = max(60, int(round(dur * FPS)))
        print(f"  Exact audio={adur:.2f}s (+0.35s breath) -> rendering {n_frames} frames @ {FPS}fps")

        ff = subprocess.Popen([
            "ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", mp3,
            "-af", "apad=pad_dur=0.5",
            "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "1",
            seg_mp4
        ], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

        try:
            for i in range(n_frames):
                t = i / max(1, n_frames - 1)
                img = Image.new("RGB", (W, H), PAGE_BG)
                dr = ImageDraw.Draw(img)
                draw_scene(sid, dr, img, t, i)
                ff.stdin.write(img.tobytes())
        except BrokenPipeError:
            pass
        finally:
            try:
                ff.stdin.close()
            except Exception:
                pass
        stderr_out = ff.stderr.read().decode("utf-8", errors="replace")
        rc = ff.wait()
        if rc != 0:
            print(stderr_out[-1000:])
            raise RuntimeError(f"ffmpeg failed on {sid} with code {rc}")
        seg_files.append(seg_mp4)
        print(f"  Done {seg_mp4}")

    concat_txt = os.path.join(WORK, "concat.txt")
    with open(concat_txt, "w") as f:
        for sf in seg_files:
            f.write(f"file '{os.path.abspath(sf)}'\n")

    final_out = os.path.join(OUT_DIR, "SPARSH_Win10_Synced_Login_and_Workflow_60fps.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-c", "copy", final_out
    ], check=True)
    print(f"SUCCESS: {final_out} ({os.path.getsize(final_out)/(1024*1024):.2f} MB)")

if __name__ == "__main__":
    asyncio.run(main())
