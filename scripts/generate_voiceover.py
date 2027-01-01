import os
import json
import asyncio
import subprocess
import edge_tts

VOICE = os.environ.get("TTS_VOICE", "hi-IN-MadhurNeural")
RATE = os.environ.get("TTS_RATE", "+0%")
OUT_DIR = "videos_voiced"
TMP_DIR = "tmp_audio"
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(TMP_DIR, exist_ok=True)

def get_duration(path):
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True
    )
    return float(res.stdout.strip())

async def synth_one(text, out_mp3):
    comm = edge_tts.Communicate(text, voice=VOICE, rate=RATE)
    await comm.save(out_mp3)

async def main():
    with open("topics.json", "r", encoding="utf-8") as f:
        topics = json.load(f)

    for t in topics:
        tid = t["id"]
        vid_in = t["file"]
        mp3_out = os.path.join(TMP_DIR, f"topic_{tid}.mp3")
        vid_out = os.path.join(OUT_DIR, os.path.basename(vid_in).replace(".mp4", "_voiced.mp4"))

        print(f"[Topic {tid}] Generating Hinglish voiceover ({VOICE})...")
        await synth_one(t["narration"], mp3_out)

        vdur = get_duration(vid_in)
        adur = get_duration(mp3_out)
        print(f"  Video: {vdur:.1f}s | Audio: {adur:.1f}s")

        # Slow video smoothly to match narration duration if audio is longer, so visuals stay in sync
        if adur > vdur + 0.2:
            factor = adur / max(vdur, 0.1)
            cmd = [
                "ffmpeg", "-y", "-i", vid_in, "-i", mp3_out,
                "-filter_complex", f"[0:v]setpts={factor:.4f}*PTS[v]",
                "-map", "[v]", "-map", "1:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-shortest", vid_out
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-i", vid_in, "-i", mp3_out,
                "-map", "0:v", "-map", "1:a",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", vid_out
            ]
        subprocess.run(cmd, check=True)
        print(f"  Saved {vid_out}")

if __name__ == "__main__":
    asyncio.run(main())
