# LINUX VOICE CLONE STUDIO

A native Linux program that captures how you sound **and how you talk**:
real scenes to read, unscripted moments answered in your own words, your real
sayings and nicknames, and a Type & Speak screen. Everything stays on your
computer. $0.

**Honest status:** recording, My Voice, My Sayings, export and Type & Speak
work. The cloning engine is **Chatterbox-Nano** (Resemble AI), free and MIT
licensed (code and model), running fully on this computer — no account, no
key, $0. One button inside the program downloads the model once (about
1.9 GB); after that it works offline. It uses about 3 GB of memory while
speaking and can take a minute or more per sentence on a slow PC — this is
not instant, and the first sentence also waits for the engine to start.
Every file it makes carries Resemble's hidden PerTh watermark. The upstream
project was retired in August 2026 and is unmaintained; the code stays MIT,
so the exact tested source is carried inside this program with its license
notices (`voice_clone/vendor/`). The later trained clone is **not built**;
this version builds the labeled library it will need.

## Install (clicks only, no terminal)

Double-click **Install-LINUX-VOICE-CLONE-STUDIO.desktop**. It installs the program and
its free pieces by itself (about 2.9 GB on disk counting the download
cache, no account), checks the install really worked, and puts **LINUX VOICE CLONE STUDIO** in the menu.
A progress window stays open the whole time and shows each step while it
works. Open it from
the menu, go to Type & Speak, and click **Download voice engine** once
(about 1.9 GB more, so about 5 GB total). No terminal, ever.

## How to use it

### Record
1. Pick your microphone at the top. Talk — the level bar should move.
   If no microphone is plugged in, the app says so plainly and what to
   check; **Refresh mics** looks again after you plug one in.
2. Click **Check room noise** and stay quiet 3 seconds. Click **Check my
   level** and talk like normal. Same mic, same chair, about a hand's width
   from the mic every time.
3. Choose **Scenes** (132 real moments with a line to read, 6 packs of 22,
   about 40 minutes total; Pack 1 alone is enough for a fast clone) or
   **How I Talk** (83 unscripted moments with no line: greetings, bad news,
   stubbing your toe, hitting your funny bone, winning the lottery, your
   best friend getting married, and level 1/2/3 sequences like your kid kicking
   you a third time after you said stop — acting only, never actually hurt
   yourself).
4. **Record**, talk, **Stop**. **Listen back**. The app warns you plainly if
   it clipped, was too quiet, or the room was loud.
5. Check the exact words (type what you actually said for How I Talk; a
   sound can be written plainly, like `[laugh]`), tick the box, **Keep**.
   Nothing is ever saved with unconfirmed words from the window.

Every clip keeps an untouched raw master plus a gently cleaned copy (ends
trimmed, low rumble out, light compression, gentle EQ, levels matched — no
autotune), with mood, person, trigger, sequence/level, transcript and timing.

### My Voice
Hear, filter, redo or delete clips; see progress toward the fast clone
(about 20 clips) and the 30–60 minute library; export the whole labeled
dataset as a folder or zip (confirmed clips only, sayings and reactions
included). **My Sayings** lives here: what you say, who it is for, when it
comes out, and a button to record it on the spot. It starts empty:
add your own sayings and nicknames, and who each one is for. Nothing is
invented for you.

### Type & Speak
Type your words, pick a mood and who you are talking to (nothing is picked
for you), click your saved sayings for that person to put them in, and the
app shows which of your clips it would use as the voice reference and why.
A clean clip is always picked over one with warnings; if every usable
clip has warnings, the app warns you hard and asks before speaking with
one. Click **Generate** and Chatterbox-Nano speaks your exact words in the voice
of that clip, sentence by sentence, then **Play result** or **Save WAV**.
The window stays usable while it works, and **Cancel** stops the engine
download or a generation that is running (a stopped download keeps what
already came down, and picks up from there next time). Keeping a clip
also works in the background now, with a working bar, never a frozen
window. It never rewrites your text and
never claims an engine can invent your habits, laughs or pain reactions —
saved real reaction clips are the honest path for those. (The engine has
reaction tags on paper, but nobody has verified them by ear yet, so this
program does not advertise them.) Automatically *talking like you* in conversation is a later
layer; this version captures the sayings and responses that layer will need,
and exports them as plain JSON/CSV.

## Where the data lives

`~/.local/share/voice-clone` (clips, metadata, sayings, and the downloaded voice model). The program itself
installs to `~/.local/share/voice-clone-app`. No account, no cloud, no secrets.

The only limits are concrete ones: a voice reference must be a confirmed
clip of at least 6 seconds and not a short reaction (a 1-second laugh is not
enough voice to clone from), and unconfirmed transcripts stay out of the
training export.
