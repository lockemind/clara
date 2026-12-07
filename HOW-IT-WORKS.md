# How Clara works

A plain-language overview. For the details, see [ARCHITECTURE.md](ARCHITECTURE.md).

Clara works in two phases: during the call it only records, and after the call it turns the recording into a transcript on your Mac.

## 1. During the call: recording

`clara start` records two separate audio files:

- **Your microphone** (`me.wav`): only you.
- **The call audio** (`others.wav`): everyone else. macOS lets an app "tap" the sound other apps play, before it reaches your headphones, so Clara records what your Mac plays without changing anything: any headset works, and swapping headsets mid-call doesn't stop the recording. Both files run on your mic's clock, so they stay in step to the sample. macOS asks once whether Clara may record system audio.

On macOS older than 14.2, or if you choose it, the call audio goes through BlackHole instead, a virtual audio device: `clara start` makes a temporary output called "Clara Call Output" that plays to your headphones and BlackHole at once and switches your Mac to it, and `clara stop` switches back and removes it. Then the call app's speaker must stay on the system default.

Because you're on a separate file, Clara always knows which lines are yours ("Me"). After 30 seconds it checks that neither file is pure silence, and warns you if the mic or the call audio isn't coming through.

`clara stop` ends the recording, and the transcription starts in the background.

You can do both from the menu bar instead, with Clara's own app: a red dot shows while recording, **Start** lets you pick the kind of summary, then asks for the call's name, and **Stop recording** ends it. The app is signed with a certificate made just for your Mac, so macOS remembers that it may use the microphone even after Clara is upgraded.

## 2. After the call: making the transcript

All of this runs on your Mac; no audio leaves the machine.

1. **Cut into pieces.** A speech detector finds where people talk and cuts the audio at the pauses, into clips of up to 28 seconds. Silence is skipped.
2. **Drop leaked audio.** If a clip on your mic is much quieter than the call at that moment, it's the call leaking into your mic, not you, so it's dropped.
3. **Tell the remote people apart.** A speaker model listens to the call audio and groups the clips by voice: "Speaker 1", "Speaker 2"… It also makes a voice fingerprint for each speaker.
4. **Put names on voices.** Each fingerprint is compared with the voices Clara already knows. A close match gets the person's name; anyone else stays "Speaker N".
5. **Choose the language.** For each clip, Whisper (the speech-to-text model) estimates whether it's English or Portuguese. Whisper is unreliable on very short clips, so the language is chosen across the whole call for each person. A short "ok" can't flip a Portuguese conversation to English, while a full sentence in English can.
6. **Write down the words.** Whisper transcribes each clip in its chosen language.
7. **Throw out junk.** Whisper sometimes invents text over noise ("Thanks for watching!", "Mm-hmm", repeated words, low-confidence guesses), and those lines are removed.
8. **Assemble.** Each person's lines are joined into turns, ordered by time, and saved as a Markdown file in `~/Calls`. The file starts with a small header (`summary: local`, `cloud` or `off`) that remembers what kind of summary the call was recorded for. The call's voice fingerprints are saved alongside it.

## 3. After the transcript: the summary

If you've chosen to, Clara then writes a second file next to the transcript, `<call>.summary.md`, with three parts: what happened, who has to do what next (with timestamps), and things mentioned that are worth looking up (books, films, sites, products, talks).

Nothing is summarised until you choose how, with `clara setup` (the installer runs it). There are two kinds:

- **Private** (`local`, or `clara start --private`): written on this Mac, by a model Clara runs itself or by a model server running on this Mac. Clara refuses any address for it that isn't this Mac's own, so a private call can't leave by mistake. Local models are less accurate, so the summary says to check it against the transcript.
- **Cloud** (`cloud`, or `clara start --cloud`): **the transcript text is sent** to the provider you picked: Claude (through the `claude` app or the Anthropic API with your key) or another server you name. The audio isn't sent, nor the voices. Setup shows this and asks before turning it on. API keys are kept in the Mac's Keychain, never in the config file.

`clara start --no-summary` skips it, and `clara summarize <call>` (or **Summarize a call** in the menu bar) writes one later. The summary's first line says which model wrote it, and where.

Two checks guard the later summary. It won't replace a summary that already exists unless you say so (`--overwrite`, or **Replace** in the menu). And it won't send a call recorded as private or with no summary to the cloud without asking first, naming where it would go; Cancel is the default. A call that's old enough that Clara can't tell how it was recorded gets the same question. Summaries run one at a time, so starting several just queues them.

## 4. Recordings made elsewhere

`clara import` (or **Import recordings…** in the menu bar) takes audio files, such as talks recorded on your phone, and transcribes them the same way. The original file is copied, never changed. Everyone is on one track, so nobody is "Me": the speaker model tells people apart from the start. Clara remembers what it imported, so importing a folder again only picks up the new files. Nothing is transcribed while you're recording a call; imports wait until it stops.

## 5. How Clara learns names

- The first time someone new speaks, they're "Speaker 2". You run `clara name <call> "Speaker 2" "Ana"` once.
- That renames them in the transcript and saves their voice in `~/.config/clara/voices.json`.
- In every later call, Ana is named automatically.
- The same person scores about 0.9 against their saved voice and different people at most 0.6, so the cut-off at 0.7 sits in the gap between them.

## In one picture

```
call ──► mic file ──────────────────────────────────────┐
     └─► call file ─► group by voice ─► match known ──┐  │
                                         names        ▼  ▼
                         cut at pauses ─► pick language ─► write words ─► drop junk ─► ~/Calls/<call>.md
                                                                                               │  the cloud provider you chose, or a model on this Mac with --private
                                                                                               ▼
                                                                                       ~/Calls/<call>.summary.md
```

## What it can't do yet

- People sharing your mic in the same room all count as "Me".
- In an imported recording you're not "Me" either; name your own voice like anyone else's.
- Someone with very little speech gets a voice fingerprint too weak to match.
- A single short English sentence inside a Portuguese conversation may be written as Portuguese.
