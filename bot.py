import os
import tempfile
import subprocess
from pathlib import Path

from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters
from faster_whisper import WhisperModel
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
import torch

BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("Set BOT_TOKEN as an environment variable before starting the bot.")

# Model initialization can take time and needs substantial RAM.
whisper = WhisperModel("small", device="cpu", compute_type="int8")
translator_name = "facebook/nllb-200-distilled-600M"
tokenizer = AutoTokenizer.from_pretrained(translator_name)
translator = AutoModelForSeq2SeqLM.from_pretrained(translator_name)
target_id = tokenizer.convert_tokens_to_ids("mya_Mymr")

def srt_time(seconds: float) -> str:
    ms = int(seconds * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def translate_zh_to_my(text: str) -> str:
    tokenizer.src_lang = "zho_Hans"
    inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        output = translator.generate(
            **inputs,
            forced_bos_token_id=target_id,
            max_length=256,
            num_beams=3
        )
    return tokenizer.batch_decode(output, skip_special_tokens=True)[0].strip()

async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    media = msg.video or msg.document or msg.audio or msg.voice
    if not media:
        return
    status = await msg.reply_text("ဖိုင်ရပါပြီ။ အသံကို စာသားပြောင်းနေပါတယ်…")
    with tempfile.TemporaryDirectory() as td:
        source = Path(td) / "input_media"
        audio = Path(td) / "audio.wav"
        if msg.video:
            await msg.video.get_file().download_to_drive(custom_path=str(source))
        elif msg.audio:
            await msg.audio.get_file().download_to_drive(custom_path=str(source))
        elif msg.voice:
            await msg.voice.get_file().download_to_drive(custom_path=str(source))
        else:
            await msg.document.get_file().download_to_drive(custom_path=str(source))

        subprocess.run(
            ["ffmpeg", "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", "16000", str(audio)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        segments, _ = whisper.transcribe(str(audio), language="zh", vad_filter=True)
        entries = []
        for i, seg in enumerate(segments, 1):
            original = seg.text.strip()
            if not original:
                continue
            translated = translate_zh_to_my(original)
            entries.append(f"{len(entries)+1}\n{srt_time(seg.start)} --> {srt_time(seg.end)}\n{translated}\n")
        if not entries:
            await status.edit_text("အသံထဲက စကားပြောစာသား မတွေ့ပါဘူး။")
            return
        out = Path(td) / "subtitles.srt"
        out.write_text("\n".join(entries), encoding="utf-8")
        await status.edit_text("စာတန်းထိုးမူကြမ်း ပြီးပါပြီ။")
        with out.open("rb") as f:
            await msg.reply_document(document=f, filename="subtitles.srt")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "မင်္ဂလာပါ။ တရုတ်ဗီဒီယိုအပိုင်းကို ပို့ပေးပါ။ "
        "မြန်မာစာတန်းထိုး SRT မူကြမ်း ပြန်ပို့ပေးပါမယ်။"
    )

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    from telegram.ext import CommandHandler
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.VIDEO | filters.AUDIO | filters.VOICE | filters.Document.ALL, handle_media))
    app.run_polling()

if __name__ == "__main__":
    main()
