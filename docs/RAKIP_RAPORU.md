# Competitor report (internal, for the automation's maintainer)

Written 12 Dec 2026, before the 17 Dec launch. Sources: the Ricks Clips format teardowns (SozAI transcript,
revid.ai list of the 15 newest Shorts), the MIT "claude-animated-shorts" skill with its measured style bible
(20 reference Shorts), kodlaciz/siluet-stili (Ifverse measurements and comment analysis), the Ömer Bal
stick-figure studio prompt, MoneyPrinterTurbo / ShortGPT / youtube-automation-agent / yt-faceless-automation,
vidIQ and other Shorts/thumbnail data, and YouTube's 2025 "inauthentic content" rule.

## 1. Who we play against
| Rival | Strength | Weakness we can use |
|---|---|---|
| Ricks Clips and its copies (same 2D-bean-in-3D-world look) | 7.7M views per Short after the format switch; a story formula that 20/20 videos follow; sound on every cut; endings that start arguments | Mostly science and "what if". Business and brand stories are open ground. Copies never beat the original (Ifverse: 57 copies, none came close), so we must not be a copy |
| Business documentaries (MagnatesMedia, Company Man, Modern MBA, Business Casual) | Deep research, 9-12 min, strong chapters | Stock footage, slow, no comedy, no cartoon characters. Long, slow production |
| Open-source factories (MoneyPrinterTurbo with ~100k stars, ShortGPT, ...) | Many providers, quick | Stock clips and generic voice = the "mass-produced" content YouTube demonetizes. No fact checking, no chapters, no story editing, no QC |
| Hand-made Claude workflows (claude-animated-shorts) | A measured look, three.js worlds | Manual: 1 video in many hours, at most a few per week. We publish daily, unattended |

## 2. What the winners do (measured), and where we stood on 12 Dec
| Item | Reference | Ours | Action |
|---|---|---|---|
| Short length | median 60-64 s (31-78), all top 5 run 1:00-1:05 | 40-55 s, a real one ran 36.8 s | **lengthen to 50-62 s** |
| Pace | 3.5-4.1 words/s, almost no pauses | edge voice +12 % rate | ok |
| Script | hook = paradox stated as a fact, no setup; setting 1-2 lines; 3-6 escalation beats with mockers; a "Wait...?" mystery beat; the pivot "You see," + an everyday analogy; an ironic payoff in the last 1-2 sentences, ending on the last word | 8 roles, no mocker, no analogy, the ending is a question | **adopt the beats for business stories** |
| Ending | the last line provokes argument; true stories beat "what if" (16M vs 4M avg) | specific question (done) | keep the question short, after a payoff line |
| Titles | "Why / What / The ___ That / How a ___": name a surprising object or outcome, never the answer | "Crocs 30% Stock Crash: $0.79 to $15.50—How They Recovered": numbers and the answer | **curiosity title style for Shorts** |
| Captions | 1 word (sometimes 2-3), hard swap per word, lower middle | up to 3-4 words per chunk | **max 2 words in Shorts** |
| Camera | holds keep pushing in (median 0.14 %/frame); moves are ease-out bursts; impact shakes flip sign every frame for 6-8 frames | bursts plus static holds | **creep in on every hold** |
| Sound | an SFX on nearly every cut (whoosh, clink, laugh); bed 5-10 dB under the voice; -14 LUFS | whoosh only on a place change (my 11 Dec change) | **soft varied tick/swish on every shot cut in Shorts** |
| Thumbnail | ≤3 words beat 4+; an expressive face; one idea; Test & Compare (manual, not in the API) | number + line + badge (up to 6 words) | **≤3 words on the big lines** |
| Shorts algorithm | swipe-away decided in about 1.7-2.3 s; re-watches (loops) are a strong signal | hook text and loop are in place | keep |
| YouTube rule (Jul 2025) | narrated stories with only superficial differences = "inauthentic", no money | research, own characters, own music | **keep the structure varied; never the same opening/closing lines** |

## 3. Error sources found in our own runs (fixed 12 Dec)
- Research read company pages instead of the story's article: fixed.
- A generic "rise of X" fallback made dated lists: fixed.
- Description numbers were not checked (0.88 s): fixed.
- An invented opening scene and melodrama: fixed.
- A hook repeating the next line: fixed.
- Raw 600000000000 counters and a 5 s roll: fixed.
- A fact box repeating the narration: fixed.
- A chance of two uploads a day: fixed.
- Pollinations (free images) now refuses anonymous use: removed.
- HuggingFace hf-inference FLUX/SDXL return 410: kept only as dead fallbacks (marked dead on the first 410).

## 3b. Night of 12-13 Dec: verified with 3 Short dry runs (Google, Airbnb) and 1 long dry run (Samsung)
- Shorts came out at 38 s: the length editor now lifts a short draft to about 55 s.
- Captions crossed full stops: words get the script's punctuation; dashes end a chunk; max 3 words.
- Dates popped up as '11, 2008': now 'AUGUST 2008'.
- Research took 'MC Hammer' and 'Cryptocurrency' pages: story searches take only brand-titled articles, plus
  an exact title lookup ('Samsung Galaxy Note 7').
- The scout proposed unconfirmable anecdotes (wrong barcode, 2011 Note 7): it now proposes only stories famous
  enough for Wikipedia.
- '<0.2%' was read as '0.2': symbols are spoken as words.
- The pacing inspector warned about 'nothing changes' while the camera moved: it now measures motion too.
- A cut at 62 s in QC would have failed the new ~55 s Shorts: the limit is now 95 s.
- GitHub started a scheduled run 10 h late: there are now 5 daily chances, and a late video goes public 30 min
  after it is ready.
- Gemini quota is per model: a used-up model no longer disables the key.
- Translations were rejected for '100.000' / '0,79': European number formats are understood.

## 4. What not to build (not possible or not worth it)
- Pinned or posted comments, and retention per second: these need scopes that the device-flow sign-in does not allow.
- Thumbnail Test & Compare: Studio only, no API. Our rescue job swaps to thumbnail B after 2-5 days instead.
- A three.js / Remotion 3D world: needs a GPU browser and hours per video; it does not fit the free 80-minute runner.

## 5. Next ideas after launch (use the weekly report before changing anything)
- If Shorts views stay under 300 after 2 weeks, test 35-45 s against 55-62 s through the angle-weight learner.
- Mocker lines spoken by a second voice: needs a second TTS voice. Consider it only if the comments ask for it.
