import os
import json
import math
import shutil
from fractions import Fraction
import av
from PIL import Image, ImageDraw, ImageFont

REPO = "/home/antigravity/sparsh-pension-guide"
VID_DIR = os.path.join(REPO, "videos")
os.makedirs(VID_DIR, exist_ok=True)

FONT_B = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"

_fcache = {}
def fnt(path, size):
    k = (path, size)
    if k not in _fcache:
        _fcache[k] = ImageFont.truetype(path, size)
    return _fcache[k]

W, H = 1280, 720
FPS = 60

NAVY = (20, 34, 58)
NAVY_DARK = (13, 24, 42)
PAGE_BG = (241, 245, 249)
WHITE = (255, 255, 255)
BORDER = (205, 214, 226)
TEXT = (24, 34, 48)
MUTED = (96, 112, 134)
BLUE = (37, 99, 235)
BLUE_HOV = (29, 78, 216)
GREEN = (22, 163, 74)
GREEN_HOV = (21, 128, 61)
RED = (215, 65, 58)
AMBER = (217, 145, 20)
PURPLE = (124, 58, 237)
TEAL = (13, 148, 136)
TEAL_HOV = (15, 118, 110)
GOLD = (245, 180, 60)
TASKBAR = (20, 26, 36)

def ease_io(t):
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2

def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - pow(1 - t, 3)

def lerp(a, b, t):
    return a + (b - a) * t

def move_xy(p0, p1, t, arc=20):
    e = ease_io(t)
    return lerp(p0[0], p1[0], e), lerp(p0[1], p1[1], e) - arc * math.sin(math.pi * e)

def in_rect(px, py, r):
    return r[0] <= px <= r[2] and r[1] <= py <= r[3]

def typed(full, t):
    return full[:int(round(len(full) * max(0.0, min(1.0, t))))]

def draw_check(dr, cx, cy, sz=7, color=WHITE, w=3):
    dr.line([(cx - sz, cy), (cx - sz * 0.25, cy + sz * 0.72), (cx + sz, cy - sz * 0.72)], fill=color, width=w)

def draw_cursor(dr, x, y, mode="arrow", click_prog=0.0):
    if click_prog > 0:
        r = int(8 + 26 * click_prog)
        dr.ellipse([x - r, y - r, x + r, y + r], outline=(245, 158, 11), width=max(1, int(3 * (1 - click_prog))))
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
    dr.polygon([(px + 2, py + 2) for px, py in pts], fill=(120, 130, 145))
    dr.polygon(pts, fill=WHITE, outline=(15, 23, 42))

def draw_window(dr, role_text, active_tab, pill_text, clock_str="10:15 AM"):
    dr.rectangle([0, 0, W, 34], fill=(214, 222, 234))
    dr.rounded_rectangle([14, 6, 250, 36], radius=8, fill=WHITE)
    dr.ellipse([26, 14, 40, 28], fill=GOLD)
    dr.text((48, 12), "SPARSH | PCDA (Pension)", font=fnt(FONT_B, 12), fill=TEXT)
    dr.text((230, 11), "x", font=fnt(FONT_R, 13), fill=MUTED)
    dr.text((270, 12), "+  DigiGov Local Service", font=fnt(FONT_R, 12), fill=MUTED)
    dr.text((W - 96, 9), "-    []    x", font=fnt(FONT_R, 14), fill=MUTED)

    dr.rectangle([0, 34, W, 72], fill=WHITE)
    dr.line([(0, 72), (W, 72)], fill=BORDER, width=1)
    dr.text((18, 44), "<-   ->   O", font=fnt(FONT_B, 13), fill=MUTED)
    dr.rounded_rectangle([108, 40, 740, 66], radius=13, fill=(241, 245, 249), outline=BORDER, width=1)
    dr.rounded_rectangle([120, 48, 130, 58], radius=2, fill=GREEN)
    dr.text((138, 45), "https://backoffice.sparsh.defencepension.gov.in", font=fnt(FONT_R, 13), fill=TEXT)
    dr.rounded_rectangle([760, 40, W - 180, 66], radius=13, fill=(254, 243, 199), outline=GOLD, width=1)
    dr.text((774, 45), pill_text, font=fnt(FONT_B, 12), fill=(120, 72, 6))
    dr.rounded_rectangle([W - 168, 40, W - 14, 66], radius=13, fill=(219, 234, 254), outline=BLUE, width=1)
    dr.text((W - 156, 45), role_text, font=fnt(FONT_B, 12), fill=BLUE)

    dr.rectangle([0, 72, W, 132], fill=NAVY)
    dr.ellipse([24, 82, 66, 124], fill=GOLD, outline=WHITE, width=2)
    dr.text((35, 93), "IN", font=fnt(FONT_B, 16), fill=NAVY_DARK)
    dr.text((80, 81), "Principal Controller of Defence Accounts (Pension)", font=fnt(FONT_B, 19), fill=WHITE)
    dr.text((80, 106), "SPARSH — System for Pension Administration (RAKSHA)", font=fnt(FONT_R, 13), fill=(186, 204, 230))
    dr.text((W - 210, 93), "Demo Officer   |   Logout", font=fnt(FONT_B, 13), fill=(224, 234, 248))

    dr.rectangle([0, 132, W, 186], fill=WHITE)
    dr.line([(0, 186), (W, 186)], fill=BORDER, width=1)
    for tid, lbl, col, r in [
        ("worklist", "Worklist", RED, (36, 141, 186, 177)),
        ("mis", "Management Info. System", (100, 116, 139), (202, 141, 452, 177)),
        ("tasks", "Tasks", GREEN, (468, 141, 598, 177)),
    ]:
        act = (active_tab == tid)
        dr.rounded_rectangle(r, radius=6, fill=col if act else (244, 247, 251), outline=col if act else BORDER, width=1)
        dr.text((r[0] + 22, r[1] + 9), lbl, font=fnt(FONT_B, 15), fill=WHITE if act else TEXT)

    dr.rectangle([0, H - 40, W, H], fill=TASKBAR)
    dr.rounded_rectangle([16, H - 32, 42, H - 8], radius=4, fill=(56, 189, 248))
    dr.rounded_rectangle([58, H - 32, 84, H - 8], radius=6, fill=GOLD)
    dr.text((64, H - 28), "S", font=fnt(FONT_B, 14), fill=NAVY_DARK)
    dr.rounded_rectangle([98, H - 32, 124, H - 8], radius=6, fill=GREEN)
    dr.text((103, H - 28), "D", font=fnt(FONT_B, 14), fill=WHITE)
    dr.text((140, H - 27), "DigiGov Active  |  Java OK", font=fnt(FONT_R, 12), fill=(180, 198, 220))
    dr.text((W - 115, H - 27), clock_str, font=fnt(FONT_B, 12), fill=(226, 232, 240))

def draw_page(dr):
    dr.rectangle([0, 187, W, H - 40], fill=PAGE_BG)

def draw_btn(dr, r, label, bg=BLUE, hov_bg=BLUE_HOV, px=-99, py=-99, pressed=False, fg=WHITE):
    x0, y0, x1, y1 = r
    off = 2 if pressed else 0
    is_h = in_rect(px, py, r)
    dr.rounded_rectangle([x0, y0 + off, x1, y1 + off], radius=7, fill=hov_bg if is_h else bg)
    f = fnt(FONT_B, 15)
    tw = dr.textlength(label, font=f)
    dr.text((x0 + (x1 - x0 - tw) / 2, y0 + off + (y1 - y0 - 16) / 2), label, font=f, fill=fg)

def draw_field(dr, r, label, value="", focused=False, blink=False):
    x0, y0, x1, y1 = r
    dr.text((x0, y0 - 20), label, font=fnt(FONT_B, 13), fill=MUTED)
    if focused:
        dr.rounded_rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], radius=8, fill=(219, 234, 254))
    dr.rounded_rectangle(r, radius=6, fill=WHITE, outline=BLUE if focused else BORDER, width=2 if focused else 1)
    f = fnt(FONT_B, 15)
    dr.text((x0 + 12, y0 + 11), value, font=f, fill=TEXT)
    if focused and blink:
        cx = x0 + 13 + dr.textlength(value, font=f)
        dr.line([(cx, y0 + 9), (cx, y1 - 9)], fill=BLUE, width=2)

def draw_toast(dr, title, body, prog=1.0, col=GREEN):
    e = ease_out(prog)
    x0, x1 = W - 410, W - 32
    y0 = int(lerp(H - 20, H - 152, e))
    y1 = y0 + 96
    dr.rounded_rectangle([x0 + 3, y0 + 4, x1 + 3, y1 + 4], radius=10, fill=(203, 213, 225))
    dr.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=WHITE, outline=col, width=2)
    dr.ellipse([x0 + 16, y0 + 26, x0 + 52, y0 + 62], fill=col)
    draw_check(dr, x0 + 34, y0 + 44, sz=8, color=WHITE, w=3)
    dr.text((x0 + 66, y0 + 20), title, font=fnt(FONT_B, 16), fill=col)
    dr.text((x0 + 66, y0 + 48), body, font=fnt(FONT_R, 14), fill=TEXT)

def draw_wrapped(dr, text, xy, font, fill, max_w, gap=6):
    x, y = xy
    words, lines, cur = text.split(), [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if dr.textlength(cand, font=font) <= max_w:
            cur = cand
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    for ln in lines:
        dr.text((x, y), ln, font=font, fill=fill)
        bb = dr.textbbox((x, y), ln, font=font)
        y += (bb[3] - bb[1]) + gap
    return y

def save_topic_mp4(filename, scene_builders):
    out_path = os.path.join(VID_DIR, filename)
    container = av.open(out_path, mode="w")
    vstream = container.add_stream("libx264", rate=FPS)
    vstream.width, vstream.height, vstream.pix_fmt = W, H, "yuv420p"
    vstream.options = {"crf": "21", "preset": "fast"}

    pts = 0
    prev_last = None
    for sec, fn, fade in scene_builders:
        n = int(sec * FPS)
        for i in range(n):
            t = i / max(1, n - 1)
            img = Image.new("RGB", (W, H), PAGE_BG)
            dr = ImageDraw.Draw(img)
            fn(dr, t, i)
            if prev_last is not None and i < fade:
                out_img = Image.blend(prev_last, img, ease_out((i + 1) / (fade + 1)))
            else:
                out_img = img
            vf = av.VideoFrame.from_image(out_img)
            vf.pts = pts
            vf.time_base = Fraction(1, FPS)
            for p in vstream.encode(vf):
                container.mux(p)
            pts += 1
            if i == n - 1:
                prev_last = img
    for p in vstream.encode():
        container.mux(p)
    container.close()
    print(f"Created {filename} ({os.path.getsize(out_path)/(1024*1024):.2f} MB, {pts/FPS:.1f}s @ {FPS}fps)")

def card_screen(role, tab, pill, clock, title, items, note="", active_fn=None, toast=None, btn_lbl=None):
    def fn(dr, t, i):
        draw_window(dr, role, tab, pill, clock)
        draw_page(dr)
        dr.rounded_rectangle([36, 206, W - 36, 650], radius=10, fill=WHITE, outline=BORDER, width=1)
        dr.text((62, 226), title, font=fnt(FONT_B, 19), fill=NAVY)
        dr.line([(62, 260), (W - 62, 260)], fill=BORDER, width=1)

        hi = active_fn(t) if active_fn else -1
        y = 280
        row_h = min(56, max(40, int(290 / max(1, len(items)))))
        for idx, it in enumerate(items):
            done = idx < hi
            cur = idx == hi
            bg = (219, 234, 254) if cur else ((240, 253, 244) if done else (248, 250, 252))
            bd = BLUE if cur else (GREEN if done else BORDER)
            dr.rounded_rectangle([62, y, W - 62, y + row_h - 6], radius=7, fill=bg, outline=bd, width=2 if cur else 1)
            dr.ellipse([80, y + (row_h - 28) // 2, 104, y + (row_h - 28) // 2 + 24], fill=GREEN if done else (BLUE if cur else MUTED))
            if done:
                draw_check(dr, 92, y + (row_h - 28) // 2 + 12, sz=6, color=WHITE, w=2)
            else:
                dr.text((88, y + (row_h - 28) // 2 + 4), str(idx + 1), font=fnt(FONT_B, 13), fill=WHITE)
            dr.text((120, y + (row_h - 28) // 2 + 4), it, font=fnt(FONT_B if cur else FONT_R, 15), fill=TEXT)
            y += row_h

        if note:
            dr.rounded_rectangle([62, 580, W - 340 if btn_lbl else W - 62, 628], radius=8, fill=(254, 243, 199), outline=GOLD, width=1)
            dr.text((78, 595), note, font=fnt(FONT_B, 14), fill=(120, 72, 6))
        if btn_lbl:
            draw_btn(dr, (W - 310, 580, W - 62, 628), btn_lbl, GREEN, GREEN_HOV, px=(W - 180 if t > 0.72 else -99), py=604, pressed=(0.80 < t < 0.85))
        if toast and t > 0.84:
            draw_toast(dr, toast[0], toast[1], (t - 0.84) / 0.10, GREEN)

        # Smooth cursor moving down list rows toward button
        if btn_lbl and t > 0.65:
            px, py = move_xy((240, 280 + max(0, hi) * row_h), (W - 180, 604), (t - 0.65) / 0.16, arc=22)
            clk = (t - 0.81) / 0.12 if t > 0.81 else 0.0
            draw_cursor(dr, px, py, "hand", clk)
        else:
            cy = 280 + min(len(items) - 1, max(0, hi)) * row_h + row_h // 2
            cx = lerp(180, 420, ease_io(t))
            draw_cursor(dr, cx, cy, "arrow", 0.0)
    return fn

def form_scene(role, tab, pill, clock, title, fields, btn_lbl, toast):
    def fn(dr, t, i):
        blink = (i // 14) % 2 == 0
        draw_window(dr, role, tab, pill, clock)
        draw_page(dr)
        dr.rounded_rectangle([36, 206, W - 36, 650], radius=10, fill=WHITE, outline=BORDER, width=1)
        dr.text((62, 226), title, font=fnt(FONT_B, 18), fill=NAVY)
        dr.line([(62, 258), (W - 62, 258)], fill=BORDER, width=1)

        nf = len(fields)
        seg = 0.70 / max(1, nf)
        for idx, (lbl, full_val, r) in enumerate(fields):
            start = idx * seg
            val = typed(full_val, (t - start) / max(0.08, seg))
            foc = start <= t < start + seg
            draw_field(dr, r, lbl, val, foc, blink)

        px, py = -99, -99
        mode, clk = "ibeam", 0.0
        if t >= 0.70:
            px, py = move_xy((fields[-1][2][0] + 100, fields[-1][2][1] + 20), (160, 570), (t - 0.70) / 0.14, arc=20)
            mode = "hand"
            clk = (t - 0.83) / 0.10 if t > 0.83 else 0.0
        else:
            fi = min(nf - 1, int(t / seg))
            fr = fields[fi][2]
            px, py = fr[0] + 160, fr[1] + 22
        draw_btn(dr, (62, 546, 268, 594), btn_lbl, GREEN, GREEN_HOV, px, py, pressed=(0.82 < t < 0.87))
        if t > 0.86:
            draw_toast(dr, toast[0], toast[1], (t - 0.86) / 0.10, GREEN)
        draw_cursor(dr, px, py, mode, clk)
    return fn

# Copy verified Topic 1 30fps video directly if already built
t1_src = "/home/antigravity/sparsh_videos/out/SPARSH_Real_Computer_30fps.mp4"
t1_dst = os.path.join(VID_DIR, "Topic_01_Login_and_4Stage_Workflow.mp4")
if os.path.exists(t1_src):
    shutil.copy2(t1_src, t1_dst)
    print("Copied Topic_01_Login_and_4Stage_Workflow.mp4")

# Topic 2: Documents & Scan Sequence
save_topic_mp4("Topic_02_Documents_and_Scan_Sequence.mp4", [
    (6.0, card_screen("Initiator SER-ID", "tasks", "Topic 2: Check Docs", "10:30 AM",
        "Cross-Check Source Documents (Upload se pehle)",
        [
            "Name  ->  Attestation ya Appointment Letter se match karein",
            "DOB & GS No.  ->  Medical Sheet se verify karein",
            "Spouse Name & DOB  ->  Marriage DO-II se check karein",
            "Children Name & DOB  ->  Birth DO-II se check karein",
            "Bank Details  ->  Passbook & Cancelled Cheque dono check karein",
            "Vigilance Clearance  ->  MUST HAVE! Iske bina case complete nahi"
        ],
        note="Thumb impression cheque par? Bank Passbook upload karein!",
        active_fn=lambda t: int(t * 6.5),
        toast=("Checklist Ready!", "Ab documents scan sequence dekhein."),
        btn_lbl="Next: Scan Order"), 0),
    (6.0, card_screen("Initiator SER-ID", "tasks", "Topic 2: Scan Order", "10:31 AM",
        "Exact Document Scanning Sequence (1 to 8)",
        [
            "1. Data Sheet   ->   2. DO-II (Retirement Order)",
            "3. Cancelled Cheque   ->   4. Descriptive Roll of Pensioner",
            "5. Joint Photo with Spouse (or children if no spouse)",
            "6. Descriptive Roll of Spouse",
            "7. Commutation Application (optional - employee choice)",
            "8. SPARSH Declaration Form"
        ],
        note="PORTAL UPLOAD: DO-II, Desc Roll, Joint Photo, Commutation, Cheque, Declaration",
        active_fn=lambda t: int(t * 6.5),
        toast=("Scan Complete!", "Data Sheet, EOL, Family, DCRG & MACP sirf PC record."),
        btn_lbl="Save All Scans"), 10),
])

# Topic 3: Filling Pension Data (A-H)
save_topic_mp4("Topic_03_Filling_Pension_Data_SER_ID.mp4", [
    (6.5, card_screen("Initiator SER-ID", "worklist", "Topic 3: Sections A-D", "10:35 AM",
        "Sections A to D — Personal, Service, Spouse & Family",
        [
            "A. Personal: Name, DOB, Aadhaar, PAN, Address, CGHS/FMA + Desc. Roll & Joint Photo",
            "B. Service: MACP, DOJ, Withheld Gratuity (Sl. No. 58), Commutation % & PDF",
            "C. Spouse: Details + SAME Spouse Desc. Roll in both Sign & Photo (blank if unmarried)",
            "D. Family: Children Name, DOB, Relation, Disability Status -> Add one by one"
        ],
        note="IMPORTANT: Har section ke baad upar 'Save at TOP' zaroor dabayein!",
        active_fn=lambda t: int(t * 4.5),
        toast=("A-D Saved!", "Ab Sections E-H aur Bank Validation."),
        btn_lbl="Save at TOP"), 0),
    (6.5, card_screen("Initiator SER-ID", "worklist", "Topic 3: Sections E-H", "10:36 AM",
        "Sections E to H — Bank, Nominee, Other & Declaration",
        [
            "E. Bank Details: Account No. + IFSC Code -> Save at TOP",
            "F. Nominee Details: Select DCRG -> Add Nominee & Share % -> Save at TOP",
            "G. Other Pension: Receiving any other pension? (Yes / No) -> Save at TOP",
            "H. Declaration: WAIT 24 hrs for Bank Validation -> Upload Cancelled Cheque -> Forward!"
        ],
        note="WARNING: Bank Validation successful hone se pehle case FORWARD mat karein!",
        active_fn=lambda t: int(t * 4.5),
        toast=("Topic 3 Complete!", "Cross-check all data before forwarding."),
        btn_lbl="Forward Case"), 10),
])

# Topic 4: Returned Cases & Data Correction
save_topic_mp4("Topic_04_Returned_Cases_and_Data_Correction.mp4", [
    (6.0, card_screen("Initiator SER-ID", "worklist", "Topic 4: Returned Case", "10:40 AM",
        "Wapas Aane Wale Cases (Discrepancy Fix)",
        [
            "Initiator SER-ID se login + OTP karein",
            "Worklist -> Top-left 3 lines (Menu) -> Inbox -> Correspondence",
            "Pending case kholein aur discrepancy theek karein",
            "Next -> Next -> Save -> Forward -> Send",
            "Verifier SER-ID: Same path -> Digital Sign -> Approve -> OK -> Send"
        ],
        note="Pending Family Pension cases bhi Inbox -> Correspondence mein dikhte hain!",
        active_fn=lambda t: int(t * 5.5),
        toast=("Discrepancy Fixed!", "Case wapas approve & send ho gaya."),
        btn_lbl="Forward Fixed"), 0),
    (6.0, form_scene("Initiator SER-ID", "tasks", "Topic 4: Data Correction", "10:42 AM",
        "Tasks  >  Initiate Data Correction  (After Sanction)",
        [
            ("GPF / PPO Number", "163210", (62, 310, 420, 354)),
            ("Field to Correct", "Spouse DOB (with DO-II Proof)", (454, 310, 920, 354)),
            ("Service Book Entry?", "Yes - Updated FIRST in Service Book", (62, 412, 560, 456)),
        ],
        "Submit Correction",
        ("Correction Submitted!", "Pre-2016 retirees direct SPARSH se process nahi hote.")), 10),
])

# Topic 5: Track Claim, PPO Search & PDV
save_topic_mp4("Topic_05_Track_Claim_PPO_Search_PDV.mp4", [
    (6.0, form_scene("Initiator SER-ID", "tasks", "Topic 5: Search & PPO", "10:45 AM",
        "Tasks  >  Pensioner Search & Track Claim (Download PPO)",
        [
            ("SPARSH PPO / Bank A/C No.", "202600012345", (62, 310, 450, 354)),
            ("Order Type (for Death case)", "Death", (484, 310, 780, 354)),
            ("Download PPO", "Click Pension ID -> Download PPO PDF", (62, 412, 620, 456)),
        ],
        "Search & Download PPO",
        ("PPO Downloaded!", "Normal & Death dono cases ka PPO yahan milta hai.")), 0),
    (5.5, card_screen("Pensioner Portal", "tasks", "Topic 5: PDV Login", "10:47 AM",
        "Pensioner Side: Personal Data Verification (PDV)",
        [
            "Open official portal: sparsh.defencepension.gov.in",
            "Login with User ID & default password received by SMS from PCDA",
            "Set new password & confirm",
            "Re-login with User ID + new password + OTP",
            "Verify personal, family & bank data -> Submit PDV!"
        ],
        note="Migrated PPO = purana legacy PPO ab SPARSH par upload ho chuka hai.",
        active_fn=lambda t: int(t * 5.5),
        toast=("PDV Verified!", "Pensioner profile fully active."),
        btn_lbl="Submit PDV"), 10),
])

# Topic 6: Cancellation Order
save_topic_mp4("Topic_06_Cancellation_Order.mp4", [
    (6.5, form_scene("Initiator ORD-ID", "tasks", "Topic 6: Cancel Order", "10:50 AM",
        "Tasks  >  Cancellation Order  >  Add Cancellation Order",
        [
            ("Order No. to Cancel", "O/0023/0002/2026", (62, 310, 420, 354)),
            ("Order Date", "15/06/2026", (454, 310, 720, 354)),
            ("GPF / PRAN No.", "163210", (754, 310, 1020, 354)),
            ("Attached File", "DO-II_Cancellation.pdf", (62, 412, 560, 456)),
        ],
        "Submit Cancellation",
        ("Sent to Verifier ORD-ID", "AAO Worklist se Digital Sign & Approve karein.")), 0),
])

# Topic 7: Rules, Commutation, Family Pension & Ex-Gratia
save_topic_mp4("Topic_07_Rules_Commutation_Family_ExGratia.mp4", [
    (6.5, card_screen("Reference Guide", "mis", "Topic 7: Pension Rules", "10:55 AM",
        "Commutation, FMA/CGHS & Family Pension Rules",
        [
            "Commutation: Restoration = 15 yrs | After 1 yr = Medical Board Certificate",
            "FMA <-> CGHS: Lifetime mein SIRF EK BAAR change (no arrear; 2 pensions = 1 FMA)",
            "Widow / Unmarried / Divorced Daughter: Eligible if income < Rs 9,000/month",
            "Parents' Pension: No spouse/child & combined income < Rs 9,000/month",
            "Disabled Child: Shaadi ke baad bhi eligible | Twins: 50/50 share",
            "No MACP for Officers | Pending case: No commutation/gratuity till cleared"
        ],
        note="Change of FMA: Tasks -> Service Request Mgmt -> Register -> Validation.",
        active_fn=lambda t: int(t * 6.5),
        toast=("Rules Reviewed!", "Ab Ex-Gratia 7-document checklist dekhein."),
        btn_lbl="Next: Ex-Gratia"), 0),
    (6.0, card_screen("Reference Guide", "mis", "Topic 7: Ex-Gratia", "10:56 AM",
        "Ex-Gratia Required Documents Checklist (7 Docs)",
        [
            "1. Pension Slip   &   2. File Received Report",
            "3. Medical Docs (Certificate of Attributability)",
            "4. PPO (Pension Payment Order)",
            "5. MoD (BRDB) Ex-Gratia Sanction Letter",
            "6. Recommendation of DGBR for payment",
            "7. Concurrence of PCDA (Pensions) Allahabad"
        ],
        note="Always verify latest category/limit with official MoD circular.",
        active_fn=lambda t: int(t * 6.5),
        toast=("Checklist Ready!", "All 7 Ex-Gratia documents covered."),
        btn_lbl="Done"), 10),
])

# Topic 8: OMEX Part-II Order (Officers)
save_topic_mp4("Topic_08_OMEX_Part_II_Officers.mp4", [
    (6.5, form_scene("Officers Only", "tasks", "Topic 8: OMEX Entry", "11:00 AM",
        "OMEX Part-II Order Entry (DO-II No. starts with 500)",
        [
            ("PT Order No. / Year", "501 / 2026", (62, 310, 380, 354)),
            ("GS No.", "GS-12345", (414, 310, 700, 354)),
            ("Serial Allotment", "1 [Tab] 2 [Tab] 3 -> Close Form", (734, 310, 1180, 354)),
            ("For Correction Path", "Routing House Keeping -> Amend DO-II", (62, 412, 620, 456)),
        ],
        "Close & Copy to PAO",
        ("OMEX Updated!", "Correction ke baad Exit & Reopen karke verify karein.")), 0),
])

# Save topics.json with complete Hinglish narration scripts for BOTH the web player AND GitHub Actions edge-tts!
TOPICS_DATA = [
    {
        "id": "01",
        "file": "videos/Topic_01_Login_and_4Stage_Workflow.mp4",
        "title": "Login & 4-Stage SPARSH Workflow",
        "subtitle": "Initiator ORD-ID se Verifier SER-ID tak smooth screen-recording guide",
        "narration": "Namaskar! Is pehle video mein hum dekhenge SPARSH Backoffice portal ka poora chaar stage ka pension approval workflow. Stage one mein Initiator ORD-ID se login karke Tasks tab kholein, Manage Claim mein Add Retirement Order par click karein. Order number O slash order slash serial slash year format mein dalein, Part-II date dalein, number of retirees 01 rakhein aur DO-II PDF attach karke Save karein. Phir Retiree Details mein GPF number bina kisi letter ke dalein, Voluntary Retirement ke liye Rule 48 A aur Forenoon select karke Submit aur AAO ko bhej dein. Stage two mein Verifier ORD-ID yaani AAO sahib Worklist se file kholkar Digital Sign aur Approve karte hain. Stage three mein Initiator SER-ID sections A se H bharte hain aur Bank Validation successful hone ke baad forward karte hain. Aur stage four mein Verifier SER-ID final check, digital sign aur send kar dete hain!"
    },
    {
        "id": "02",
        "file": "videos/Topic_02_Documents_and_Scan_Sequence.mp4",
        "title": "Documents & Scanning Sequence",
        "subtitle": "Cross-check rules, Vigilance Clearance & exact 8-step scan order",
        "narration": "Is doosre video mein hum dekhenge kaunse documents check karne hain aur scan ka sahi sequence kya hai. Naam attestation letter se milayein, date of birth aur GS number medical sheet se dekhein, spouse ka naam aur DOB marriage DO-II se aur bacchon ka birth DO-II se check karein. Passbook aur cancelled cheque dono verify karein, lekin upload sirf cancelled cheque karein. Vigilance clearance hona bahut zaroori hai. Scan sequence hai: Data Sheet, Retirement DO-II, Cancelled Cheque, Pensioner Descriptive Roll, Joint Photo with Spouse, Spouse Descriptive Roll, Commutation Application, aur SPARSH Declaration Form. Data Sheet, EOL Statement, Details of Family, DCRG aur MACP Certificate sirf computer record ke liye scan karein, portal par upload na karein."
    },
    {
        "id": "03",
        "file": "videos/Topic_03_Filling_Pension_Data_SER_ID.mp4",
        "title": "Filling Pension Data (Sections A–H)",
        "subtitle": "Save at TOP rule & 24-hour Bank Validation check",
        "narration": "Teesre video mein hum Initiator SER-ID ke sections A se H dekhenge. Section A Personal Details mein naam, DOB, Aadhaar, PAN, address, CGHS ya FMA bharein aur Descriptive Roll aur Joint Photo upload karein. Section B Service Details mein MACP, date of joining, withheld gratuity serial number 58, aur commutation PDF attach karein. Section C Spouse Details mein same Spouse Descriptive Roll dono jagah upload karein, unmarried hone par khaali chhod dein. Section D Family Details mein bacchon ki entry ek-ek karke add karein. Section E Bank, F Nominee DCRG, aur G Other Pension bharkar har baar upar Save at TOP button dabayein. Chaubis ghante wait karke Bank Validation successful hone par hi cancelled cheque upload karein aur case forward karein."
    },
    {
        "id": "04",
        "file": "videos/Topic_04_Returned_Cases_and_Data_Correction.mp4",
        "title": "Returned Cases & Data Correction",
        "subtitle": "Inbox Correspondence fixes & Service Book golden rules",
        "narration": "Chauthe video mein dekhte hain wapas aane wale cases aur data correction. Agar discrepancy ke saath case wapas aaye, toh Initiator SER-ID mein Worklist kholkar upar teen lines menu se Inbox aur phir Correspondence open karein. Discrepancy theek karke Next-Next, Save aur Forward kar dein. Phir Verifier SER-ID same path se digital sign aur approve karein. Sanction ke baad data correction ke liye Tasks mein Initiate Data Correction kholein aur GPF ya PPO number se search karein. Yaad rakhein: koi bhi badlaav karne se pehle Service Book mein entry zaroor karein, bina proof correction accept nahi hota, aur 2016 se pehle retire hue log directly SPARSH se process nahi hote."
    },
    {
        "id": "05",
        "file": "videos/Topic_05_Track_Claim_PPO_Search_PDV.mp4",
        "title": "Track Claim, PPO Download & PDV",
        "subtitle": "PPO dhoondhna (normal/death), unit search & pensioner PDV",
        "narration": "Paanchvein video mein hum Track Claim, PPO download, Pensioner Search aur PDV dekhenge. PPO download karne ke liye Tasks mein Track Claim kholein aur Pension ID par click kar dein. Death case ke liye Search Parameters mein Order Type Death select karein. Agar sirf PPO number ya bank account pata ho, toh Pensioner Search use karein. Pensioner side PDV ke liye official site sparsh dot defencepension dot gov dot in kholein, PCDA se SMS par aaye credentials se login karein, naya password set karein, OTP ke saath dobara login karke apni details verify aur submit kar dein."
    },
    {
        "id": "06",
        "file": "videos/Topic_06_Cancellation_Order.mp4",
        "title": "Cancellation Order Workflow",
        "subtitle": "Adding, attaching DO-II & approving a cancellation order",
        "narration": "Chhathe video mein Cancellation Order ka process dekhte hain. Initiator ORD-ID se login karke Tasks mein Cancellation Order aur phir Add Cancellation Order kholein. Order number, date aur number of retirees dalein, DO-II copy attach karke Save karein. Phir GPF ya PRAN number par click karke purana order select karein aur Submit kar dein. Aakhir mein Verifier ORD-ID apni Worklist se order ko digital sign aur approve kar denge."
    },
    {
        "id": "07",
        "file": "videos/Topic_07_Rules_Commutation_Family_ExGratia.mp4",
        "title": "Rules: Commutation, Family & Ex-Gratia",
        "subtitle": "15-year restoration, Rs 9,000 limit & 7-doc Ex-Gratia checklist",
        "narration": "Saatvein video mein hum sabhi zaroori pension rules dekhenge. Commutation 15 saal mein restore hota hai, aur retirement ke ek saal baad commute karne ke liye Medical Board ka fitness certificate chahiye. FMA se CGHS ya CGHS se FMA change life mein sirf ek baar hota hai aur koi arrear nahi milta. Widow, unmarried ya divorced daughter tabhi eligible hain jab status parent ke lifetime mein hua ho aur income nau hazaar se kam ho. Disabled child shaadi ke baad bhi eligible hai, aur twins ko 50-50 share milta hai. Ex-Gratia ke liye saat documents chahiye: Pension Slip, File Received Report, Medical Docs, PPO, MoD BRDB Sanction Letter, DGBR Recommendation, aur PCDA Allahabad ka concurrence letter."
    },
    {
        "id": "08",
        "file": "videos/Topic_08_OMEX_Part_II_Officers.mp4",
        "title": "OMEX Part-II Order (Officers)",
        "subtitle": "500-series DO-II entry, serial allotment & amendments",
        "narration": "Aakhiri video mein hum OMEX Part-II order process dekhte hain, jo sirf Officers ke liye hota hai aur 500 series se shuru hota hai. Form open karke PT order number, year, GS number, dates aur amount dalein. Multiple officers ke liye Tab dabakar agli entry karein. Serial number 1, Tab, 2, Tab, 3 allot karke form close karein. Correction ke liye Routing House Keeping mein Amend DO-II Particulars kholein, edit karein, aur Exit karke reopen zaroor verify karein."
    }
]

with open(os.path.join(REPO, "topics.json"), "w", encoding="utf-8") as f:
    json.dump(TOPICS_DATA, f, indent=2, ensure_ascii=False)
print("Saved topics.json")
