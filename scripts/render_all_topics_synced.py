"""
Scene-by-scene audio-synced 60 fps Windows 10 + Firefox + SPARSH Backoffice generator
for ALL 8 topic-wise training videos.

Each scene:
  1. Generates its own Hinglish MP3 voiceover via edge-tts (hi-IN-MadhurNeural).
  2. Measures exact MP3 duration via ffprobe.
  3. Renders that scene's 60 fps animation to match exact audio duration (+0.35s breath).
  4. Muxes video+audio together with ffmpeg (apad + -t) so clicks & voice stay 100% in sync.
  5. Concatenates each topic's scenes into videos_voiced/Topic_XX_*_synced_60fps.mp4.
"""

import os
import sys
import math
import asyncio
import subprocess
import edge_tts
from PIL import Image, ImageDraw, ImageFont

# Reuse exact Windows 10 / Firefox / SPARSH drawing helpers from render_synced_win10.py
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import render_synced_win10 as ui

VOICE = os.environ.get("TTS_VOICE", "hi-IN-MadhurNeural")
RATE = os.environ.get("TTS_RATE", "+0%")
FPS = 60
W, H = ui.W, ui.H
WORK = "tmp_all_synced"
OUT_DIR = "videos_voiced"
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT_DIR, exist_ok=True)

fnt = ui.fnt
FONT_B, FONT_R, FONT_M = ui.FONT_B, ui.FONT_R, ui.FONT_M
WHITE, NAVY, NAVY_D, PAGE_BG, BORDER = ui.WHITE, ui.NAVY, ui.NAVY_D, ui.PAGE_BG, ui.BORDER
TEXT, MUTED, BLUE, GREEN, RED, AMBER, TEAL, GOLD = (
    ui.TEXT, ui.MUTED, ui.BLUE, ui.GREEN, ui.RED, ui.AMBER, ui.TEAL, ui.GOLD
)

def draw_list_scene(dr, img, t, i, *, clock, role, tab, url, title, items, note="", btn_lbl="Next", toast=None):
    ui.draw_win10_desktop(dr, img, clock, active_app="firefox", digigov_on=True)
    ui.draw_firefox_frame(dr, url)
    ui.draw_sparsh_header(dr, role, tab)
    dr.rectangle([72, 199, W - 28, H - 54], fill=PAGE_BG)
    dr.rounded_rectangle([96, 214, W - 52, H - 72], radius=10, fill=WHITE, outline=BORDER, width=1)
    dr.text((122, 232), title, font=fnt(FONT_B, 18), fill=NAVY)
    dr.line([(122, 262), (W - 78, 262)], fill=BORDER, width=1)

    n = len(items)
    # Pace item highlighting across 0..0.78 of the exact audio duration
    hi = min(n, int((t / 0.78) * n)) if t < 0.78 else n
    row_h = min(50, max(38, int(265 / max(1, n))))
    y = 278
    for idx, it in enumerate(items):
        done = idx < hi
        cur = (idx == hi and t < 0.78)
        bg = (219, 234, 254) if cur else ((240, 253, 244) if done else (248, 250, 252))
        bd = BLUE if cur else (GREEN if done else BORDER)
        dr.rounded_rectangle([122, y, W - 78, y + row_h - 6], radius=7, fill=bg, outline=bd, width=2 if cur else 1)
        cy = y + (row_h - 6) // 2
        dr.ellipse([138, cy - 11, 160, cy + 11], fill=GREEN if done else (BLUE if cur else MUTED))
        if done:
            ui.draw_check(dr, 149, cy, sz=5, color=WHITE, w=2)
        else:
            dr.text((145, cy - 7), str(idx + 1), font=fnt(FONT_B, 12), fill=WHITE)
        dr.text((174, cy - 8), it, font=fnt(FONT_B if cur else FONT_R, 14), fill=TEXT)
        y += row_h

    if note:
        dr.rounded_rectangle([122, 578, W - 310, 622], radius=8, fill=(254, 243, 199), outline=GOLD, width=1)
        dr.text((138, 592), note, font=fnt(FONT_B, 13), fill=(120, 72, 6))
    ui.draw_btn(dr, (W - 294, 578, W - 78, 622), btn_lbl, GREEN, pressed=(0.82 < t < 0.87))

    if toast and t > 0.85:
        ui.draw_toast(dr, toast[0], toast[1], (t - 0.85) / 0.13, GREEN)

    if t < 0.72:
        row_i = min(n - 1, max(0, hi))
        cy = 278 + row_i * row_h + row_h // 2
        cx = ui.lerp(220, 440, ui.ease_io((t % 0.25) / 0.25))
        ui.draw_cursor(dr, cx, cy, "arrow", 0.0)
    else:
        px, py = ui.move_xy((420, 278 + (n - 1) * row_h), (W - 186, 600), (t - 0.72) / 0.11, arc=24)
        clk = (t - 0.83) / 0.12 if t > 0.83 else 0.0
        ui.draw_cursor(dr, px, py, "hand", clk)

def draw_form_scene(dr, img, t, i, *, clock, role, tab, url, title, fields, note="", btn_lbl="Submit", toast=None):
    blink = (i // 14) % 2 == 0
    ui.draw_win10_desktop(dr, img, clock, active_app="firefox", digigov_on=True)
    ui.draw_firefox_frame(dr, url)
    ui.draw_sparsh_header(dr, role, tab)
    dr.rectangle([72, 199, W - 28, H - 54], fill=PAGE_BG)
    dr.rounded_rectangle([96, 214, W - 52, H - 72], radius=10, fill=WHITE, outline=BORDER, width=1)
    dr.text((122, 232), title, font=fnt(FONT_B, 18), fill=NAVY)
    dr.line([(122, 262), (W - 78, 262)], fill=BORDER, width=1)

    nf = len(fields)
    seg = 0.72 / max(1, nf)
    for idx, (lbl, full_val, r) in enumerate(fields):
        start = idx * seg
        val = ui.typed(full_val, (t - start) / max(0.08, seg))
        foc = start <= t < start + seg
        ui.draw_field(dr, r, lbl, val, foc, blink)

    if note:
        dr.rounded_rectangle([122, 502, W - 78, 544], radius=8, fill=(254, 243, 199), outline=GOLD, width=1)
        dr.text((138, 515), note, font=fnt(FONT_B, 13), fill=(120, 72, 6))

    ui.draw_btn(dr, (122, 566, 360, 612), btn_lbl, GREEN, pressed=(0.82 < t < 0.87))
    if toast and t > 0.85:
        ui.draw_toast(dr, toast[0], toast[1], (t - 0.85) / 0.13, GREEN)

    if t < 0.72:
        fi = min(nf - 1, int(t / seg))
        fr = fields[fi][2]
        px, py = fr[0] + 150, fr[1] + 22
        ui.draw_cursor(dr, px, py, "ibeam", 0.0)
    else:
        lr = fields[-1][2]
        px, py = ui.move_xy((lr[0] + 150, lr[1] + 22), (241, 589), (t - 0.72) / 0.11, arc=22)
        clk = (t - 0.83) / 0.12 if t > 0.83 else 0.0
        ui.draw_cursor(dr, px, py, "hand", clk)

# --- DEFINE ALL 8 TOPIC-WISE SYNCED VIDEOS ---
TOPICS = [
    {
        "out": "Topic_01_Login_and_4Stage_Workflow_synced_60fps.mp4",
        "scenes": [
            {"id": "t01_s1", "narration": ui.SCENES[0]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("01_desktop_firefox", dr, img, t, i)},
            {"id": "t01_s2", "narration": ui.SCENES[1]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("02_digigov", dr, img, t, i)},
            {"id": "t01_s3", "narration": ui.SCENES[2]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("03_notes_file", dr, img, t, i)},
            {"id": "t01_s4", "narration": ui.SCENES[3]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("04_cgda_login", dr, img, t, i)},
            {"id": "t01_s5", "narration": ui.SCENES[4]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("05_dashboard_tasks", dr, img, t, i)},
            {"id": "t01_s6", "narration": ui.SCENES[5]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("06_add_order", dr, img, t, i)},
            {"id": "t01_s7", "narration": ui.SCENES[6]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("07_retiree_details", dr, img, t, i)},
            {"id": "t01_s8", "narration": ui.SCENES[7]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("08_verifier_ord", dr, img, t, i)},
            {"id": "t01_s9", "narration": ui.SCENES[8]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("09_initiator_ser", dr, img, t, i)},
            {"id": "t01_s10", "narration": ui.SCENES[9]["narration"], "draw": lambda dr, img, t, i: ui.draw_scene("10_verifier_ser_done", dr, img, t, i)},
        ],
    },
    {
        "out": "Topic_02_Documents_and_Scan_Sequence_synced_60fps.mp4",
        "scenes": [
            {
                "id": "t02_s1",
                "narration": "Topic do: Documents verify kaise karein. Naam attestation ya appointment letter se milayein. Date of birth aur GS number medical sheet se check karein. Spouse ka naam aur DOB marriage DO-II se, aur bacchon ka birth DO-II se dekhein. Bank details ke liye passbook aur cancelled cheque dono verify karein, aur vigilance clearance zaroor check karein.",
                "draw": lambda dr, img, t, i: draw_list_scene(
                    dr, img, t, i, clock="10:30 AM", role="Initiator SER-ID", tab="tasks",
                    url="https://backoffice.sparsh.defencepension.gov.in/Checklist",
                    title="Step 1: Source Documents Cross-Check (Upload se pehle)",
                    items=[
                        "Name  ->  Attestation ya Appointment Letter se match karein",
                        "DOB & GS No.  ->  Medical Sheet se verify karein",
                        "Spouse Name & DOB  ->  Marriage DO-II se check karein",
                        "Children Name & DOB  ->  Birth DO-II se check karein",
                        "Bank Details  ->  Passbook & Cancelled Cheque dono check karein",
                        "Vigilance Clearance  ->  MUST HAVE before processing!",
                    ],
                    note="Tip: Thumb impression cheque par ho to Bank Passbook upload karein.",
                    btn_lbl="Next: Scan Order",
                    toast=("Cross-Check Done!", "Ab exact 8-step scanning sequence dekhein."),
                ),
            },
            {
                "id": "t02_s2",
                "narration": "Ab scan sequence dekhein. Sabse pehle Data Sheet, doosra Retirement DO-II, teesra Cancelled Cheque, chautha Descriptive Roll of Pensioner, paanchwa Joint Photo with Spouse, chhatha Spouse Descriptive Roll, saatwa Commutation Application, aur aathwa SPARSH Declaration Form. Ye chhe documents portal par upload hote hain.",
                "draw": lambda dr, img, t, i: draw_list_scene(
                    dr, img, t, i, clock="10:31 AM", role="Initiator SER-ID", tab="tasks",
                    url="https://backoffice.sparsh.defencepension.gov.in/ScanOrder",
                    title="Step 2: Exact Scanning Sequence (1 to 8)",
                    items=[
                        "1. Data Sheet   ->   2. DO-II (Retirement Order)",
                        "3. Cancelled Cheque (mandatory)",
                        "4. Descriptive Roll of Pensioner",
                        "5. Joint Photo with Spouse (or children if no spouse)",
                        "6. Descriptive Roll of Spouse",
                        "7. Commutation Application  &  8. SPARSH Declaration Form",
                    ],
                    note="Record-only (NOT uploaded): Data Sheet, EOL, Family Details, DCRG, MACP.",
                    btn_lbl="Save Scans",
                    toast=("Scan Sequence Ready!", "All 6 upload docs + 5 record docs clear."),
                ),
            },
        ],
    },
    {
        "out": "Topic_03_Filling_Pension_Data_SER_ID_synced_60fps.mp4",
        "scenes": [
            {
                "id": "t03_s1",
                "narration": "Topic teen: Initiator SER-ID mein Sections A se D kaise bharein. Section A Personal Details mein naam, DOB, Aadhaar, PAN, address, CGHS ya FMA bharein aur Descriptive Roll aur Joint Photo upload karein. Section B Service Details mein MACP, joining date, withheld gratuity serial 58, aur commutation PDF lagayein. Section C Spouse Details mein same Spouse Descriptive Roll dono jagah upload karein. Aur Section D Family Details mein har bacche ko add karein.",
                "draw": lambda dr, img, t, i: draw_list_scene(
                    dr, img, t, i, clock="10:35 AM", role="Initiator SER-ID", tab="worklist",
                    url="https://backoffice.sparsh.defencepension.gov.in/ServiceDetails/A-D",
                    title="Initiator SER-ID — Sections A to D",
                    items=[
                        "A. Personal: Name, DOB, Aadhaar, PAN, CGHS/FMA + Desc. Roll & Joint Photo",
                        "B. Service: MACP, DOJ, Withheld Gratuity (Sl. No. 58), Commutation PDF",
                        "C. Spouse: Details + SAME Spouse Desc. Roll (blank if unmarried)",
                        "D. Family: Children Name, DOB, Relation & Disability Status",
                    ],
                    note="IMPORTANT: Har section ke baad upar 'Save at TOP' zaroor dabayein!",
                    btn_lbl="Save at TOP",
                    toast=("Sections A-D Saved!", "Ab Sections E se H aur Bank Validation."),
                ),
            },
            {
                "id": "t03_s2",
                "narration": "Ab Sections E se H dekhte hain. Section E Bank Details mein account number aur IFSC code daal kar Save at TOP dabayein. Section F Nominee Details mein DCRG select karke share percentage bharein. Section G Other Pension mein Yes ya No chunein. Aur Section H Declaration mein chaubis ghante wait karke Bank Validation successful hone ke baad hi cancelled cheque upload karein aur case forward karein.",
                "draw": lambda dr, img, t, i: draw_list_scene(
                    dr, img, t, i, clock="10:36 AM", role="Initiator SER-ID", tab="worklist",
                    url="https://backoffice.sparsh.defencepension.gov.in/ServiceDetails/E-H",
                    title="Initiator SER-ID — Sections E to H & Bank Validation",
                    items=[
                        "E. Bank Details: Account No. + IFSC Code  ->  Save at TOP",
                        "F. Nominee Details: Select DCRG -> Add Nominee & Share %",
                        "G. Other Pension: Receiving any other pension? (Yes / No)",
                        "H. Declaration: Wait 24h for Bank Validation -> Upload Cheque -> Forward!",
                    ],
                    note="WARNING: Bank Validation successful hone se pehle FORWARD mat karein!",
                    btn_lbl="Forward to Verifier",
                    toast=("Forwarded!", "Sections A-H complete & sent to Verifier."),
                ),
            },
        ],
    },
    {
        "out": "Topic_04_Returned_Cases_and_Data_Correction_synced_60fps.mp4",
        "scenes": [
            {
                "id": "t04_s1",
                "narration": "Topic chaar: Wapas aane wale cases yaani discrepancy cases. Initiator SER-ID se login karein, Worklist mein upar teen lines menu se Inbox aur phir Correspondence kholein. Case open karke discrepancy theek karein, Next-Next dabayein, Save karein aur forward kar dein. Iske baad Verifier SER-ID same path kholkar Digital Sign aur Approve karke send kar denge.",
                "draw": lambda dr, img, t, i: draw_list_scene(
                    dr, img, t, i, clock="10:40 AM", role="Initiator SER-ID", tab="worklist",
                    url="https://backoffice.sparsh.defencepension.gov.in/Inbox/Correspondence",
                    title="Wapas Aane Wale Case (Discrepancy Fix)",
                    items=[
                        "Login with Initiator SER-ID + mobile OTP",
                        "Worklist -> Top-left 3 lines Menu -> Inbox -> Correspondence",
                        "Open pending case & read the discrepancy note carefully",
                        "Fix the mistake -> Next -> Next -> Save -> Forward -> Send",
                        "Verifier SER-ID: Same path -> Digital Sign -> Approve -> Send",
                    ],
                    note="Pending Family Pension cases bhi Inbox -> Correspondence mein dikhte hain.",
                    btn_lbl="Forward Fixed",
                    toast=("Discrepancy Fixed!", "Case forwarded to Verifier SER-ID."),
                ),
            },
            {
                "id": "t04_s2",
                "narration": "Sanction ke baad agar data correction karna ho, toh Tasks mein Initiate Data Correction kholein. GPF ya PPO number enter karke sahi data proof ke saath update karein. Yaad rakhein, pehle Service Book mein entry karein, bina proof correction accept nahi hota, aur 2016 se pehle retire hue log directly SPARSH se process nahi hote.",
                "draw": lambda dr, img, t, i: draw_form_scene(
                    dr, img, t, i, clock="10:42 AM", role="Initiator SER-ID", tab="tasks",
                    url="https://backoffice.sparsh.defencepension.gov.in/DataCorrection",
                    title="Tasks  >  Initiate Data Correction (After Sanction)",
                    fields=[
                        ("GPF / PPO Number", "163210", (122, 306, 460, 348)),
                        ("Field to Correct", "Spouse DOB (DO-II proof)", (490, 306, 930, 348)),
                        ("Updated in Service Book FIRST?", "Yes - Service Book updated", (122, 404, 620, 446)),
                    ],
                    note="Rule: Pre-2016 retirees cannot be processed directly on SPARSH.",
                    btn_lbl="Submit Correction",
                    toast=("Correction Submitted!", "Sent to Verifier SER-ID for DSC sign."),
                ),
            },
        ],
    },
    {
        "out": "Topic_05_Track_Claim_PPO_Search_PDV_synced_60fps.mp4",
        "scenes": [
            {
                "id": "t05_s1",
                "narration": "Topic paanch: PPO download aur Pensioner Search. Normal case ka PPO download karne ke liye Tasks mein Track Claim kholein aur Pension ID par click karein. Death case ke liye Search Parameters mein Order Type Death select karein. Agar sirf PPO number ya bank account pata ho, toh Pensioner Search use karein.",
                "draw": lambda dr, img, t, i: draw_form_scene(
                    dr, img, t, i, clock="10:45 AM", role="Initiator SER-ID", tab="tasks",
                    url="https://backoffice.sparsh.defencepension.gov.in/TrackClaim",
                    title="Tasks  >  Pensioner Search & Track Claim (PPO)",
                    fields=[
                        ("SPARSH PPO / Bank A/C No.", "202600012345", (122, 306, 480, 348)),
                        ("Order Type (for Death case)", "Death", (510, 306, 800, 348)),
                        ("Action", "Click Pension ID -> Download PPO", (122, 404, 620, 446)),
                    ],
                    note="Migrated PPO = purana legacy PPO ab SPARSH par upload hai.",
                    btn_lbl="Download PPO",
                    toast=("PPO Ready!", "Normal & Death PPO download available."),
                ),
            },
            {
                "id": "t05_s2",
                "narration": "Ab pensioner side se PDV kaise hota hai dekhein. Official portal sparsh dot defencepension dot gov dot in kholein. PCDA se SMS par aaye User ID aur default password se login karein. Naya password banayein aur confirm karein. Phir OTP ke saath dobara login karke apni details verify aur submit kar dein.",
                "draw": lambda dr, img, t, i: draw_list_scene(
                    dr, img, t, i, clock="10:47 AM", role="Pensioner Side", tab="tasks",
                    url="https://sparsh.defencepension.gov.in",
                    title="Pensioner Personal Data Verification (PDV)",
                    items=[
                        "Open official portal: sparsh.defencepension.gov.in",
                        "First Login with User ID & SMS default password from PCDA",
                        "Set a new strong password & confirm",
                        "Re-login with User ID + new password + OTP",
                        "Verify personal, family & bank details -> Submit PDV!",
                    ],
                    note="PDV submit hone ke baad hi profile fully verified maani jaati hai.",
                    btn_lbl="Submit PDV",
                    toast=("PDV Verified!", "Pensioner profile is now active."),
                ),
            },
        ],
    },
    {
        "out": "Topic_06_Cancellation_Order_synced_60fps.mp4",
        "scenes": [
            {
                "id": "t06_s1",
                "narration": "Topic chheh: Cancellation Order process. Initiator ORD-ID se login karke Tasks mein Cancellation Order aur Add Cancellation Order kholein. Order number, date aur number of retirees dalein, aur DO-II file attach karke Save karein. Phir GPF ya PRAN number par click karke purana order select karein aur Submit karein. Aakhir mein Verifier ORD-ID Worklist se DSC sign aur approve kar denge.",
                "draw": lambda dr, img, t, i: draw_form_scene(
                    dr, img, t, i, clock="10:50 AM", role="Initiator ORD-ID", tab="tasks",
                    url="https://backoffice.sparsh.defencepension.gov.in/CancellationOrder",
                    title="Tasks  >  Cancellation Order  >  Add Cancellation Order",
                    fields=[
                        ("Order No. to Cancel", "O/0023/0002/2026", (122, 306, 460, 348)),
                        ("Order Date", "15/06/2026", (490, 306, 750, 348)),
                        ("GPF / PRAN No.", "163210", (780, 306, 1040, 348)),
                        ("Attached DO-II Copy", "DO-II_Cancellation.pdf", (122, 404, 620, 446)),
                    ],
                    note="Approval: Verifier ORD-ID Worklist -> DSC Sign & Approve.",
                    btn_lbl="Submit Cancellation",
                    toast=("Sent to Verifier!", "Cancellation order awaiting AAO sign."),
                ),
            },
        ],
    },
    {
        "out": "Topic_07_Rules_Commutation_Family_ExGratia_synced_60fps.mp4",
        "scenes": [
            {
                "id": "t07_s1",
                "narration": "Topic saat: Zaroori pension rules. Commutation 15 saal mein restore hota hai, aur retirement ke ek saal baad commute karne ke liye Medical Board fitness certificate chahiye. FMA se CGHS ya CGHS se FMA change life mein sirf ek baar hota hai, aur koi arrear nahi milta. Widow, unmarried ya divorced daughter tabhi eligible hain jab income nau hazaar se kam ho. Disabled child shaadi ke baad bhi eligible hai, aur twins ko 50-50 share milta hai.",
                "draw": lambda dr, img, t, i: draw_list_scene(
                    dr, img, t, i, clock="10:55 AM", role="Reference Guide", tab="mis",
                    url="https://backoffice.sparsh.defencepension.gov.in/Rules",
                    title="Commutation, FMA/CGHS & Family Pension Rules",
                    items=[
                        "Commutation: Restoration = 15 yrs | After 1 yr = Medical Board Cert.",
                        "FMA <-> CGHS: Lifetime mein SIRF EK BAAR (no arrear; 2 pensions = 1 FMA)",
                        "Daughter Pension (Widow/Unmarried/Divorced): income < Rs 9,000/month",
                        "Parents' Pension: No spouse/child & combined income < Rs 9,000/month",
                        "Disabled Child: Eligible even after marriage | Twins: 50/50 share",
                        "No MACP for Officers | Pending case: No commutation/gratuity till clear",
                    ],
                    note="FMA Path: Tasks -> Service Request Mgmt -> Register -> Validation.",
                    btn_lbl="Next: Ex-Gratia",
                    toast=("Rules Reviewed!", "Ab Ex-Gratia 7-document checklist dekhein."),
                ),
            },
            {
                "id": "t07_s2",
                "narration": "Ex-Gratia ke liye saat documents zaroor collect karein: Pension Slip, File Received Report, Medical Documents jismein Certificate of Attributability ho, PPO, MoD BRDB Sanction Letter, DGBR ki recommendation, aur PCDA Pensions Allahabad ka concurrence letter.",
                "draw": lambda dr, img, t, i: draw_list_scene(
                    dr, img, t, i, clock="10:56 AM", role="Reference Guide", tab="mis",
                    url="https://backoffice.sparsh.defencepension.gov.in/ExGratia",
                    title="Ex-Gratia Required Documents Checklist (7 Docs)",
                    items=[
                        "1. Pension Slip   &   2. File Received Report",
                        "3. Medical Docs (Certificate of Attributability)",
                        "4. PPO (Pension Payment Order)",
                        "5. MoD (BRDB) Ex-Gratia Sanction Letter",
                        "6. Recommendation of DGBR for payment of Ex-Gratia",
                        "7. Concurrence of PCDA (Pensions) Allahabad",
                    ],
                    note="Always confirm latest category/limit with official MoD circular.",
                    btn_lbl="Checklist Done",
                    toast=("Ex-Gratia Ready!", "All 7 documents verified."),
                ),
            },
        ],
    },
    {
        "out": "Topic_08_OMEX_Part_II_Officers_synced_60fps.mp4",
        "scenes": [
            {
                "id": "t08_s1",
                "narration": "Topic aath: OMEX Part-II order process, jo sirf Officers ke liye hota hai aur DO-II number 500 se shuru hota hai. Form open karke PT order number, year, GS number, dates aur amount dalein. Multiple officers ke liye Tab dabakar entry karein. Serial number 1, Tab, 2, Tab, 3 allot karke close karein. Correction ke liye Routing House Keeping mein Amend DO-II Particulars kholein aur Exit karke reopen zaroor verify karein.",
                "draw": lambda dr, img, t, i: draw_form_scene(
                    dr, img, t, i, clock="11:00 AM", role="Officers Only", tab="tasks",
                    url="https://backoffice.sparsh.defencepension.gov.in/OMEX",
                    title="OMEX Part-II Order Entry (DO-II starts with 500)",
                    fields=[
                        ("PT Order No. / Year", "501 / 2026", (122, 306, 420, 348)),
                        ("GS Number", "GS-12345", (450, 306, 730, 348)),
                        ("Serial Allotment", "1 [Tab] 2 [Tab] 3 -> Close", (760, 306, 1180, 348)),
                        ("Correction Path", "Routing House Keeping -> Amend DO-II", (122, 404, 680, 446)),
                    ],
                    note="Reminder: Copy to PAO bhejna na bhoolein!",
                    btn_lbl="Close & Copy PAO",
                    toast=("OMEX Complete!", "Exit & Reopen karke amend verify karein."),
                ),
            },
        ],
    },
]

async def render_topic(topic):
    out_name = topic["out"]
    seg_files = []
    for sc in topic["scenes"]:
        sid = sc["id"]
        mp3 = os.path.join(WORK, f"{sid}.mp3")
        seg_mp4 = os.path.join(WORK, f"{sid}_synced.mp4")

        print(f"[{out_name} :: {sid}] Synthesizing {VOICE}...")
        await ui.synth_with_retry(sc["narration"], mp3)
        adur = ui.ffprobe_dur(mp3)
        dur = adur + 0.35
        n_frames = max(60, int(round(dur * FPS)))
        print(f"  Audio={adur:.2f}s (+0.35s breath) -> {n_frames} frames @ {FPS}fps")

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
                sc["draw"](dr, img, t, i)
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

    concat_txt = os.path.join(WORK, f"{out_name}.txt")
    with open(concat_txt, "w") as f:
        for sf in seg_files:
            f.write(f"file '{os.path.abspath(sf)}'\n")

    final_out = os.path.join(OUT_DIR, out_name)
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-c", "copy", final_out
    ], check=True)
    print(f"DONE: {final_out} ({os.path.getsize(final_out)/(1024*1024):.2f} MB)")

async def main():
    only = os.environ.get("ONLY_TOPIC", "").strip()
    for t in TOPICS:
        if only and not t["out"].startswith(only):
            continue
        await render_topic(t)

if __name__ == "__main__":
    asyncio.run(main())
