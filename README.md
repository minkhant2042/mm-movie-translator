# MM Movie Translator (starter)

Telegram bot starter for creating Burmese subtitle drafts from uploaded video clips.

## Important
- This is a starter project, not a deployed bot.
- Speech recognition and Burmese translation quality depend on the model and audio.
- The free hosting tier may sleep, limit memory/runtime, or stop long jobs.
- Never commit your Telegram bot token. Add it as an environment variable named `BOT_TOKEN`.

## Local setup
1. Install Python 3.11+
2. `pip install -r requirements.txt`
3. Set `BOT_TOKEN` in your environment.
4. Run `python bot.py`

The first version accepts a video/audio file, extracts audio with ffmpeg, transcribes Chinese speech with Whisper, then translates each segment to Burmese using NLLB. It returns an `.srt` draft.

## Current limitations
- Long videos may exceed Telegram or hosting limits.
- Translation is a first draft; it will need review for natural Yangon colloquial speech.
- Segment timing is relative to each uploaded clip. Combining multiple clips needs an offset/merge feature.
