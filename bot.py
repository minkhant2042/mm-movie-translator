import os, tempfile, subprocess
from pathlib import Path
from groq import Groq
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not BOT_TOKEN or not GROQ_API_KEY:
    raise RuntimeError("Set BOT_TOKEN and GROQ_API_KEY as environment variables.")

client = Groq(api_key=GROQ_API_KEY)
ASR_MODEL = os.getenv("TRANSCRIPTION_MODEL", "whisper-large-v3-turbo")
CHAT_MODEL = os.getenv("TRANSLATION_MODEL", "llama-3.3-70b-versatile")

PROMPT = """Translate the following Chinese dialogue into natural, concise spoken Burmese.
Use Yangon urban conversational phrasing, not stiff literal translation. Preserve meaning,
tone, humor, relationships and names. Do not add explanations or speaker labels.
Return only the Burmese subtitle line."""

def stamp(seconds):
    ms = max(0, int(float(seconds) * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def translate(text):
    r = client.chat.completions.create(
        model=CHAT_MODEL, temperature=0.25,
        messages=[{"role":"system","content":PROMPT},{"role":"user","content":text}]
    )
    return (r.choices[0].message.content or "").strip()

def transcribe(path):
    with open(path, "rb") as f:
        r = client.audio.transcriptions.create(
            file=(Path(path).name, f.read()), model=ASR_MODEL, language="zh",
            response_format="verbose_json", timestamp_granularities=["segment"]
        )
    return r.segments or []

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("တရုတ်ဗီဒီယိုအပိုင်းတို ပို့ပေးပါ။ တရုတ်စကားပြောသံကို နားထောင်ပြီး မြန်မာ SRT မူကြမ်း ပြန်ပို့ပေးပါမယ်။ ပထမဆုံး ၁–၂ မိနစ်စာနဲ့ စမ်းပါ။")

async def video_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    media = msg.video or msg.document
    if not media: return
    name = getattr(media, "file_name", "") or "clip.mp4"
    if msg.document and not name.lower().endswith((".mp4",".mov",".mkv",".webm")):
        await msg.reply_text("MP4/MOV/MKV/WEBM video ဖိုင်ကို ပို့ပေးပါ။"); return
    status = await msg.reply_text("Video ရပါပြီ။ စာတန်းထိုး ဖန်တီးနေပါတယ်…")
    try:
        with tempfile.TemporaryDirectory() as td:
            src, audio, out = Path(td)/"clip", Path(td)/"audio.mp3", Path(td)/"myanmar.srt"
            await media.get_file().download_to_drive(custom_path=str(src))
            subprocess.run(["ffmpeg","-y","-i",str(src),"-vn","-ac","1","-ar","16000","-b:a","64k",str(audio)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            segs = transcribe(str(audio))
            rows = []
            for seg in segs:
                text = (seg.get("text","") if isinstance(seg,dict) else getattr(seg,"text","")).strip()
                start = seg.get("start",0) if isinstance(seg,dict) else getattr(seg,"start",0)
                end = seg.get("end",0) if isinstance(seg,dict) else getattr(seg,"end",0)
                if text:
                    my = translate(text)
                    if my: rows.append(f"{len(rows)+1}\n{stamp(start)} --> {stamp(end)}\n{my}\n")
            if not rows:
                await status.edit_text("စကားပြောသံ မတွေ့ပါဘူး။ အသံပါတဲ့ video နဲ့ ထပ်စမ်းပါ။"); return
            out.write_text("\n".join(rows), encoding="utf-8")
            await status.edit_text("ပြီးပါပြီ။ စာတန်းထိုးမူကြမ်းကို စစ်ဆေးပြင်ဆင်နိုင်ပါတယ်။")
            with out.open("rb") as f:
                await msg.reply_document(document=f, filename="myanmar_subtitles.srt")
    except Exception as e:
        print(type(e).__name__, str(e))
        await status.edit_text("လုပ်ဆောင်ရာမှာ အမှားဖြစ်ပါတယ်။ API quota၊ model ရရှိမှု၊ video ဖိုင်အရွယ်အစားကို စစ်ဖို့လိုပါတယ်။")

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.VIDEO | filters.Document.VIDEO, video_handler))
    app.run_polling()

if __name__ == "__main__":
    main()
