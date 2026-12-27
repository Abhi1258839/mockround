# Phase 6: Voice

You talk to the interviewer and it talks back. Typing is always one click away.

## What was built

| Piece | File | What it does |
|---|---|---|
| Speech to text | `web/lib/voice/listener.ts` | Uses the speech recognition built into Chrome and Edge. Restarts it when it stops by itself and reports a blocked mic, no mic or no connection. |
| Text to speech | `web/lib/voice/speaker.ts` | Reads the interviewer's lines sentence by sentence with the best English voice it finds. |
| Mic level | `web/lib/voice/meter.ts` | Loudness only. Used for the bars and to know when you stopped talking. Nothing is recorded. |
| Turn taking | `web/lib/voice/conversation.ts` | Decides who is talking: when your answer is finished, when you are interrupting, when to say "One moment." |
| Text rules | `web/lib/voice/text.ts` | "big o of n log n" becomes `O(n log n)` for the server; `O(n^2)` becomes "O of n squared" for the voice. |
| Screens | `InterviewerPanel`, `VoiceBar`, `VoiceSetup` | Live transcript, Interrupt, Mute/Talk, Type instead, sound on/off. Mic check, voice and pause length in Setup. |
| Server | `api/app/ai/spoken.py`, `spoken_answer.v1.md` | In voice interviews every AI call is told the answers came from speech recognition, so misheard words don't cost marks. |
| Timing | `POST /sessions/{id}/voice-timing` | Logs how long you waited for each reply. |

## One spoken answer, end to end

1. The interviewer's question arrives as text. `useVoice` passes it to `VoiceConversation.say`, which turns symbols into words and reads it out.
2. You talk. The recogniser sends partial text several times a second and the panel shows it live.
3. You stop. After 2 seconds of silence (your choice in Setup: 1.3, 2 or 3.5) the answer is sent. If your last word was "because" or "the", it waits 2 seconds longer.
4. The text goes to the same endpoint as a typed answer (`/chat` or `/talk`). The judge and interviewer prompts get the voice note.
5. The reply is read out. If it takes over 3.5 seconds, you hear "One moment." first.
6. When the reply starts, the browser posts the timing and the panel shows "Replied in 3.4 s".

**Interrupting:** the mic stays on while the interviewer talks. If you say at least three words that aren't in its line (or just "wait" or "stop"), it goes quiet and keeps your words. The Interrupt button and Esc do the same.

**While you code:** typing in the editor turns the mic off, so muttering isn't sent. Press Talk to turn it on.

## Run and test it

1. Start the API and the website as before (no new keys, packages or database changes).
2. Open http://localhost:3000 in **Chrome or Edge**. Headphones work best.
3. Setup: choose Voice, press "Check your mic", allow the mic and say something. Then start.
4. Automated: `cd web && npm test`; `cd api && uv run pytest`.
5. Timings are in the API log. In PowerShell, filter the log for `voice_turn`; each line has `pause_ms`, `reply_ms`, `voice_ms` and `total_ms`.

## What was and wasn't tested

- Turn taking has unit tests with a fake clock, recogniser and voice.
- The full flow ran in a real Chromium with a **simulated** recogniser and voice: setup, coding, hint, follow-up, interruption, Round 2 at phone width, and a lost connection.
- **Not tested:** a real microphone, real Chrome speech recognition, accents, speaker echo and phones. The cloud machine this was built on has none of them.

## Speed

Wait = pause + AI reply + voice start. The target in CLAUDE.md is under 1.8 s for 95% of turns. With the normal 2 second pause that **cannot be met**, because the pause alone is longer. The quick setting leaves 0.5 s for the AI, which only a very fast model manages. Ways down, in order of effect:

1. A speech service that detects the end of a sentence from its meaning, not from silence.
2. Stream the interviewer's reply and speak the first sentence at once. Today the server checks the whole line before showing it, so the check would have to work sentence by sentence.

## What breaks at scale

- **Browser speech has no guarantee.** Google can limit or change it. Fix: a paid streaming service behind the same `Listener` interface.
- **Firefox can't listen**, and Safari and phones behave differently. Students there type. The same fix applies.
- **Timings are only log lines.** Fix in Phase 8: store them with the usage data and chart p95.
- The server does no audio work, so voice adds almost no load to it.

## Five interview questions

**1. How do you know the student has finished speaking?**
Silence, measured from the mic level when we have one, because the recogniser's text arrives late. The wait grows when the sentence ends on a word like "because". It is a trade-off: a short wait feels quick but cuts people off, and here a cut-off answer gets marked. So the default leans patient and the student can change it.

**2. The mic hears the interviewer through the speakers. Why doesn't it interrupt itself?**
We know exactly what the interviewer is saying. Recognised words are lined up with that text; only words that aren't in it count as the student. With headphones there is no echo at all.

**3. Why the browser's speech and not a WebSocket to a speech service?**
It is free, needs no key and is quick to try. The costs are no control over accuracy, Chrome and Edge only, and audio that may go to Google or Microsoft. `Listener` and `Speaker` are small interfaces, so a service can replace them without changing the turn taking.

**4. How do you keep voice from being unfair to the student?**
Known mishearings like "o of end" are fixed in code. For the rest, the judge is told the text was spoken and reads "cue" as queue, but a fact that wasn't said is still missing. The student sees the text live and can switch to typing, which keeps the words.

**5. How did you test something that depends on a microphone and time?**
The turn-taking class gets its recogniser, voice, meter and callbacks passed in and has no browser code. Tests use fakes and a fake clock, so "2 seconds of silence" takes no time and gives the same result every run. Real speech still needs a person.
