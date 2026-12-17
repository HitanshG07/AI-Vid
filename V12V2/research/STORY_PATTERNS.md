# Story patterns: how top Roblox 3D story Shorts are built (measured)

**Source.** 42 Shorts from 9 channels: SensBloxx 12, Gneef 5, GreenBroRants 5, Xenost 4, Ashyyy 4, VoidCast 4,
Unlucky Guy 3, Dylan Stories 3, W4llyRants 2. Each was transcribed with whisper (word timestamps) and beat-annotated
by hand.

**Where the data is.**
- Per video: `stories/<id>.json`
- Pooled: `stories/_summary_A.json` (SensBloxx, Gneef, GreenBroRants) and `stories/_summary_B.json` (the other 6 channels)
- Speech metrics: `measure/<id>/metrics.json`

**Rule for using this file.** These are structures. We never reuse any plot, character, line or world rule from
these videos. Every new StudVerse story is original and web-checked for originality before scripting.

## 1. Pooled numbers

| Measure | SensBloxx (n=11, excluding the old 39 s outlier) | Other channels (n=30) |
|---|---|---|
| Runtime | 124 s (106–136) | ~150 s (128–172); Xenost comedies ~56 s |
| Narration speed | 205 WPM | 257–266 WPM; comedy ~290 |
| Median sentence length | 5–6 words; one-word beats ("Noon.") | 7 words |
| Reading level | ~grade 2 | grade 2–4 |
| Hook | "In this world, [rule]." 95–100% | rule-statement hook 76%; threat 14% |
| Line 2 | "You see, [playful examples]" ~90% | rare (1 in 21) |
| First concrete stakes | median 14 s | median 9 s (3.5 s in comedies, ~26 s in long dramas) |
| Beats / escalations | 10 / 3 | 9 / 3 (range 1–4) |
| Twist position | ~60% of runtime (43–90%) | ~70% (42–87%); often a 2nd twist at 75–88% |
| Climax position | ~80% | ~70–84% |
| Narrator | 1st person 100%; addresses "you" 81% | 1st person 100%; addresses viewer 48% |
| Named characters | 2 | 3 |
| Endings | happy/warm 64%; all top 8 by views end warm | spread: bittersweet, joke, moral ~19% each; loop 14%; karma 10%; cliffhanger 10% |

**SensBloxx's lowest-view videos are the ones that broke its own template:**
- cliffhanger endings: 0.50M and 0.54M views
- a soft-moral ending: 0.06M views
- its old chaotic meme format

Its two cliffhangers also have the latest twist or climax (90–94%).

## 2. The SensBloxx line grammar

These are stable positions in the script, used as slots. The words that fill them must be ours.

| % runtime | Slot | Function |
|---|---|---|
| 0 | `In this world, <one-sentence rule>.` | The premise is the hook; the title is usually this rule as 3–4 words. |
| 2–10 | `You see, <2–3 playful, concrete examples of the rule>.` | Shows the world working (comedy + clarity for a 5-year-old). |
| ~12–22 | `And there's only one rule: <constraint/danger>.` then `But here's the weird part: <omen>.` | Plants the stakes and the mystery. |
| ~23 | `My name is <Name>, and <mocked trait / weak result of the rule>.` | Underdog hero. |
| ≤35 | An elder, sign or saying planted: `Grandpa always said, "<line>"` | Paid off at the climax (~60% of stories). |
| 45–60 | Reframe twist (the threat is scared, the rule hides another rule, the weakness is the key). | |
| 60–80 | `Nobody could <X>. Nobody except me.` → escalation in 3 rungs (`Then another. And another.`) → climax solved with the planted line or object. | |
| 88–100 | A warm ritual line in the present tense: `Now, every <time>, <people> <gentle act>. Just in case.` | Rewatch and warmth; no cliffhanger. |

**Other devices:**
- **Sound-effect words** (Crack! Whoosh! DONG!) in about half the scripts.
- **Spoken countdowns.**
- **Nickname flips:** a mocking name becomes an honour.
- **One-word sentences** as beat punctuation.

## 3. Beat templates (structures only, % of runtime)

### T1 Underdog Trait Rescue (SensBloxx's core)
- 0 rule; 3 "You see" examples
- 14–25 hero gets the weakest or silliest trait; a bully plus a nickname
- 30–45 a world crisis
- 47–60 a roll-call where every "strong" trait fails
- 60 "Nobody… except me."
- 60–80 the weak trait saves everyone
- 85 the nickname becomes an honour
- 92 a ritual ending

### T2 Rule, then the weird part, then a planted heirloom
- 0 rule; 8 "only one rule"; 22 "weird part" omen
- 24–38 the hero, a mocked hobby, an elder's saying or object
- 50–60 a reframe twist
- 75–85 the climax is solved with the planted item or saying
- 92 a town ritual

### T3 Villain Reframe
- 0–20 a feared creature or force
- 20–45 rumours and near-misses
- 45–58 it turns out to be scared, hurt or in need
- 60–85 the hero helps instead of fighting
- 90 coexistence ritual

### T4 Hidden Real Rule / Rescue the Vanished
- 0–25 the rule, and people vanish
- 25–35 someone close vanishes
- 35–45 the hero goes in on purpose
- 45–60 discovers the real rule
- 60–85 a rescue
- 90 the system is reformed

### T5 Flaw-Is-the-Key (common across channels)
- 0–12 rule gags
- 12–25 the hero's name and flaw
- 25–35 a flaw montage plus a mocking nickname
- 35–45 the villain
- 45–62 the crisis
- 63 the flaw becomes the power
- 63–80 saves even the mockers
- 75–88 a hidden rule or an elder's backstory
- 88–94 "For N years I wished X. Turns out Y."
- comic callback

### T6 Lost-Sibling Ritual Mystery (darker; tone down for kids)
- 0–20 a feared rule
- 20–30 a sibling is lost to it
- 30–45 an eerie figure with a catchphrase
- 45–60 clues
- 55–70 the hero walks into the danger
- ~75 the feared figure is the rescuer; the system is the villain
- catchphrase returns with a new meaning

### T7 Rumoured Monster, Mundane Answer
- 0–15 a forbidden mystery plus a rumour
- people return "changed"
- the hero's turn
- 45–65 a failed dodge
- ~67 a brave leap
- ~76 the mundane truth
- the dare is called back

### T8 Perspective Flip
- the threat is a world law, and a society is built around it
- the hero breaks a taboo
- 68–90 the hero is someone else's monster
- the last line bookends the first, ironically

### T9 Countdown Check
- the rule is broken against the hero within 3 lines
- time-stamped checks on loved ones
- twist: the danger is something the hero loved or let in
- the deadline rewrites reality
- the opening line returns with an exception

### T10 Fast Gag Ladder (under 60 s comedy, Xenost)
- the problem in 3–4 s
- a loophole or literal reading at 10–28%
- 3–4 gags that keep escalating
- a sibling, baby or pun turnaround at ~65%
- the villain is left in a running humiliation

### T11 Stacked-Reveal Dark Turn (Gneef/GreenBro)
- a dense rule stack
- twist 1 ~58%, twist 2 ~75%
- a planted rule used as a weapon
- the final line inverts the opening

### T12 Scale-Reveal Coda
- a countdown climax
- the last ~10% reveals the world is a toy or game

### T13 Forced-Bond Countdown Romance
- a binding rule with a deadline
- paired with a rival
- bell countdown, isolation
- a bond by choice
- a reveal

## 4. Recommended StudVerse default (fits "5-year-old clarity + 20–40 emotional depth")

**Length and pace**
- 106–136 s, at 200–215 WPM.
- 5–6 word sentences, with one-word beat lines.
- First person, past tense for events, present tense for rules.

**Script outline**
- An "In this world…" rule hook plus a "You see" line within 6 s.
- Stakes by ~14 s.
- Hero by ~23%, with a mocked weakness that has an emotional cost (the depth layer).
- A plant by ≤35%.
- A reframe twist at 50–60%.
- 3 escalations.
- The climax at ~80% pays off the plant.
- A warm ritual ending with an earned meaning (owner rule: complete, meaningful stories).
- Avoid cliffhangers and soft-moral endings (the weakest SensBloxx results).

**Optional darker variant (T6, T11)**
- Add a second twist at 75–88% and invert the opening line.
- Keep it kid-safe.

## 5. Packaging

From `PACKAGING.md`: the title is the rule or a warning in 3–6 Title Case words, with no CAPS and no "In this world"
in the title. The thumbnail is a real story frame with one big white word. The description is empty or one logline.
Post at 18:30–19:30 IST, about 3 a week.
