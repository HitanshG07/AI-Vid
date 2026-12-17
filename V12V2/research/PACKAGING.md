# PACKAGING STUDY: Roblox 3D story Shorts (for @studversetales)

Measured 2026-12-17 from public metadata only (yt-dlp `--skip-download`, info JSON + thumbnail jpg). Raw data: `packaging/meta/*.info.json`, `packaging/thumbs/*.jpg`, `packaging/metrics.json`, `packaging/thumb_color.json`, `packaging/sensbloxx_all.json` (all 44 SensBloxx Shorts). We analyse patterns only and copy nothing.

**Read every number with these caveats.**
- **Channel size confound.** Channel explains most of the variance: medians run from 0.09M (W4llyRants) to 20.8M (GreenBroRants). Some features are constant within a channel, such as the emoji habit or VoidCast's red captions. A raw median for those features mostly measures which channel used them. "rel" is views divided by that channel's median in this sample, and a value near 1.0x means the feature showed no signal inside the channel.
- **Age confound.** The "recent upload" rows are 0–3 days old, and Shorts views keep growing for weeks. So every grouped table also shows a median over videos at least 4 days old (n=24).
- **Small samples.** n is small (42 videos, plus 32 extra SensBloxx rows). Treat anything with n<5 as anecdote.

## 1. Titles

| metric | value |
|---|---|
| median word count (emoji excluded) | 3.5 (SensBloxx post-pivot 3.5; Xenost 7.5; Gneef/Ashyyy/Unlucky 1–2) |
| titles with an emoji | 20/42 (Gneef, GreenBro, Ashyyy, VoidCast×2, Unlucky, Dylan). Never SensBloxx, Xenost or W4lly |
| titles with an ALL-CAPS word | 8/42: Xenost (one keyword, e.g. "SCHOOL!") and VoidCast ("SMILING", "NOT"), plus 1 old SensBloxx |
| formula split | noun phrase 27, sentence 10, "Don't/Never X" 2, "In this world/town" 3 |

Grouped results by title feature are in the "Grouped tables" section below. Key rows:
- **Title formula.** "Don't X" scored 15.2M (n=2, rel 1.76x). Sentence titles scored 4.0M (rel 1.08x) and noun phrases 1.5M (rel 1.00x). "In this world/town" scored 0.15M (rel 0.94x, all from small channels).
- **Emoji.** Titles with 0 emoji have a median of 7.2M against 0.8M for titles with 1 emoji. This is a channel effect: rel is 1.00x in both groups. Emoji neither help nor hurt.
- **CAPS.** rel was 0.86x with a CAPS word against 1.00x without. CAPS gives no lift.
- **Word count.** 5–7 words scored 3.9M (rel 1.06x) and 1–2 words 1.5M (rel 0.88x). Weak, but plain-English premise titles ("The Stone Gives You Animal Powers") edge out one-word labels.

### SensBloxx before and after the format change (all 44 channel Shorts, `sensbloxx_all.json`)

| | n | median views | ≥1M | median duration | median words | like % | title style |
|---|---|---|---|---|---|---|---|
| Pre (Aug 9 to Oct 14) | 20 | **0.38M** | 5 | 42.5 s | 5.5 | 1.24 | "I BECAME A PIRATE...", "MY SISTER HIT ME…!" all-caps POV clickbait |
| Post (Oct 26 onward) | 24 | **3.27M** (≥4 d old: 3.72M) | 16 | 122 s | 3.5 | 1.01 | Title Case, no emoji, no caps, no punctuation |

That is an **8.6x median lift** after the change. Title, length and story format all changed at once, so the lift cannot be credited to the title alone. Inside the post-pivot set (videos ≥4 days old, n=22):
- "Don't/Never X" titles scored 3.6M (n=3; one of them is the 27.6M kVLq4xxQKUE). Other titles scored 3.8M.
- "The X" titles scored 4.3M (n=7).
- Second-person "You/Your" titles: 22.8M (WKVdYOh0Xls), 14.3M (50yE_fuZ5yo) and 0.56M (RyCjMKOSZy8).
- Post-pivot views are decaying. All five 11M+ hits were posted Oct 26 to Nov 10. Since Nov 20 the median is 1.27M (n=12, ≥4 d old; the high is 8.8M, wqS5del6NU0). The title style did not change, so title formula alone does not explain this.

## 2. Thumbnails (all 42 opened and coded by eye; per-video table below)

- **Story frame vs designed thumbnail.** 42 of 42 are story frames. None is designed: no added text, no arrows, no zoomed collage. YouTube serves Shorts thumbnails as 1280×720 with black or blurred pillarbox bars.
- **Text on image.**
  - 39/42 show exactly one burned-in subtitle word, which suggests the frame is the auto-picked frame or one picked mid-caption.
  - Caption colour: white 33, yellow 3 (Dylan Stories), red with black outline 3 (VoidCast).
  - 3/42 have no caption. All three are Unlucky Guy horror close-ups.
  - 8/42 also show in-world text such as signs, a calendar or wishlists.
- **Characters in frame.** 1 character: 29. 2 characters: 8. 3 characters: 1. Crowd: 2. No character: 2 (a smiley door, a Christmas town).
- **Face emotion.** Strong emotion (shock, fear, anger, creepy grin, joy) appears in 24. Neutral face or no face appears in 18.
- **Colour dominance.** By pixel hue share, 28 thumbnails are warm, 9 cool and 5 mixed.
- **Framing.** Close 11, medium 22, wide 9.

**Versus views:**
- **Every thumbnail variable sits at rel 0.94x to 1.03x.** None of them separates hits from misses inside a channel. The only exception is VoidCast's red captions (rel 1.41x, n=3, one channel).
- **Raw medians look like thumbnail signals but are channel effects.** Wide frames scored 11.3M and neutral faces 3.5M. Both reflect SensBloxx's top videos, which are wide or medium hero shots with calm faces.
- **What this means.** In the Shorts feed the video plays itself, so the first seconds and the title carry the click. The thumbnail mostly matters on the channel grid and in search.

## 3. Descriptions, tags and hashtags

- **Descriptions.**
  - 35/42 have an **empty description**, including every video from SensBloxx (the #1 channel by views/sub), Xenost, Ashyyy, VoidCast, Unlucky and Dylan.
  - Gneef and W4lly use one hashtag line, 48 characters long: `#shorts #roblox #entertainment #viral #relatable`.
  - GreenBroRants writes a one-line loglike description instead ("Z ate the 27th letter", "I was born an echo"), 18–36 characters, with 0 hashtags.
- **Hashtags.** 7/42 videos have 5 hashtags. Their median is 11.7M (all Gneef/W4lly, so this is a channel effect). The rest have 0.
- **Tags.** Tags appear on only 12/42 videos: Gneef, GreenBro and W4lly. All three use the same 48–54-tag template (`relatable, rant, rants, funny, comedy, commentary, roblox, robloxgameplay…`), which looks like a shared network or legacy "rants" template.
- **Calls to action.** 0/42 ask viewers to subscribe or follow, and none asks a question in the description.
- **Comments per 1k views.** Xenost 0.43, Ashyyy 0.44, Gneef 0.41, Dylan 0.29, Unlucky 0.21, GreenBro 0.18, VoidCast 0.15, SensBloxx 0.08, W4lly 0.05. SensBloxx draws the most views with the fewest comments, so views do not depend on comment-bait.

## 4. Duration and posting time

- **Duration.**
  - 60–129 s: median 7.2M, rel **1.26x** (the best).
  - 130–159 s: 0.8M (≥4 d old: 10.7M), rel 1.00x.
  - 160 s and over: 2.2M, rel **0.75x**.
  - Under 60 s: 3.5M, rel 0.94x (Xenost only).
- **SensBloxx post-pivot, ≥4 d old.** Videos ≤125 s scored 3.7M (n=14) against 2.7M for >125 s (n=8). The four biggest hits were 106–136 s long.
- **Upload hour (IST, from timestamps).**
  - 00–05: 3.9M, rel 1.06x.
  - 18–23: 4.1M, rel 1.00x.
  - 06–11: 1.9M, rel **0.55x**.
  - 12–17: 1.5M, rel **0.59x**.
- **SensBloxx upload hour, post-pivot, ≥4 d old.** Uploads at 17:00–21:59 IST had a median of **15.8M** (n=6: 37.3M, 32.5M, 22.8M, 8.8M…). Other hours had 3.3M (n=16). 19:00–19:30 IST is US 08:30–09:00 ET, the morning before school.
- **Day of week.** Sun 19.0M (rel 1.89x, n=2), Fri 1.20x, Sat 1.14x, Wed 0.49x. Wednesday is confounded: Dec 16 was a Wednesday, so those uploads are fresh.
- **Upload pace.** Big channels post 1 to 6 times a day. SensBloxx reached 269K subs at about 3 a week with higher views per video.

## 5. Ranked "do this for @studversetales"

1. **Run 106–136 s stories with a plain-English premise title.** SensBloxx went from 0.38M to 3.27M median (8.6x) on 20 vs 24 Shorts after moving from 42 s CAPS clips to 122 s stories. Across all 42 videos, 60–129 s has rel 1.26x and 160 s+ has rel 0.75x. Examples: YC7kiScw35Q (136 s, 37.3M), XgHrK-zRj2k (127 s, 32.5M), WKVdYOh0Xls (106 s, 22.8M).
2. **Title = the world's rule in 3–6 Title-Case words, with no CAPS and no "In this world".**
   - 5–7 words: rel 1.06x. 1–2 words: rel 0.88x. CAPS: rel 0.86x.
   - "In this world/town" titles have a 0.15M median, and W4lly (wPHVQssBDjw, 0.15M) is the cautionary example.
   - Prefer a rule or warning ("Don't Cross The Blue Line", 27.6M, kVLq4xxQKUE) or a second-person premise ("Your Pets Turn Into Ghosts", 14.3M, 50yE_fuZ5yo).
   - Emoji are optional (rel 1.00x).
3. **Schedule uploads at 18:30–19:30 IST, keeping the existing 7:00 PM IST default.** SensBloxx uploads at 17–21 IST had a 15.8M median vs 3.3M at other hours (n=6 vs 16). Across all videos, morning and afternoon IST uploads had rel 0.55–0.59x. Examples: YC7kiScw35Q (Tue 19:27), XgHrK-zRj2k (Sun 19:25), WKVdYOh0Xls (Mon 19:21). Prefer Fri, Sat or Sun.
4. **Make second 0 a strong story frame with one big white caption word, and don't spend time on designed thumbnails.** All 42/42 competitors use story frames and 39/42 show a single caption word. Thumbnail variables show no lift inside a channel (rel 0.94–1.03x). Keep the CLAUDE.md "thumbnail every story" rule (a real frame plus teaser text) as a cheap minimum. The best pattern is one main character, medium or wide, with a warm palette (29/42 single character, 28/42 warm). Example: YC7kiScw35Q.
5. **Keep descriptions minimal.** Use the empty or one-line style: 35/42 have no description and 0/42 have a CTA. A GreenBro-style one-line logline (m3Yp035uj_8, "Z ate the 27th letter", 24.9M) costs nothing and helps search. Leave the hashtag and tag templates out, since they show no lift inside a channel.
6. **Post 3 a week at SensBloxx quality, not 3 a day.** At ~3 a week SensBloxx gets a 3.27M median across all 24 post-pivot Shorts. Watch for decay: SensBloxx fell to a 1.27M median after Nov 20 with the formula unchanged, so concept novelty matters more than packaging (an inference, not measured).

## Grouped tables (all, rel-to-channel, and ≥4 d old)

| face emotion | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| neutral/none | 18 | 3.46M | 1.03x | 15.52M (n=11) |
| strong | 24 | 1.35M | 1.00x | 5.53M (n=13) |

| framing | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| close | 11 | 1.21M | 1.00x | 1.53M (n=5) |
| medium | 22 | 2.91M | 1.03x | 7.18M (n=14) |
| wide | 9 | 11.30M | 1.00x | 15.52M (n=5) |

| color tone | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| cool | 9 | 2.15M | 1.00x | 1.57M (n=6) |
| mixed | 5 | 14.28M | 1.06x | 15.52M (n=3) |
| warm | 28 | 1.51M | 1.00x | 11.67M (n=15) |

| caption color | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| none | 3 | 0.79M | 1.00x | 1.16M (n=2) |
| red+black | 3 | 1.94M | 1.41x | - |
| white | 33 | 3.93M | 1.00x | 14.90M (n=20) |
| yellow | 3 | 0.81M | 1.00x | 1.58M (n=2) |

| in-world text | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| no | 34 | 2.66M | 1.00x | 14.28M (n=21) |
| yes | 8 | 1.01M | 0.94x | 1.21M (n=3) |

| title formula | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| dont-x | 2 | 15.23M | 1.76x | 27.57M (n=1) |
| in-this-world | 3 | 0.15M | 0.94x | 0.09M (n=2) |
| noun-phrase | 27 | 1.53M | 1.00x | 10.06M (n=16) |
| sentence | 10 | 4.01M | 1.08x | 20.81M (n=5) |

| emoji count | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| 0 | 22 | 7.18M | 1.00x | 12.98M (n=16) |
| 1 | 15 | 0.81M | 1.00x | 2.34M (n=7) |
| 2 | 5 | 1.21M | 1.41x | 1.21M (n=1) |

| has CAPS word | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| False | 34 | 2.25M | 1.00x | 11.67M (n=23) |
| True | 8 | 2.42M | 0.86x | 0.28M (n=1) |

| title words | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| 1-2 | 10 | 1.51M | 0.88x | 11.67M (n=5) |
| 3-4 | 18 | 2.66M | 1.00x | 8.83M (n=11) |
| 5-7 | 11 | 3.93M | 1.06x | 20.81M (n=7) |
| 8+ | 3 | 2.90M | 0.94x | 0.15M (n=1) |

| duration s | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| 130-159 | 14 | 0.82M | 1.00x | 10.67M (n=8) |
| 160+ | 11 | 2.15M | 0.75x | 11.67M (n=7) |
| 60-129 | 12 | 7.18M | 1.26x | 12.79M (n=8) |
| <60 | 5 | 3.47M | 0.94x | 0.28M (n=1) |

| upload day (IST) | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| Fri | 4 | 6.41M | 1.20x | 6.41M (n=4) |
| Mon | 7 | 2.15M | 0.94x | 1.78M (n=4) |
| Sat | 5 | 8.83M | 1.14x | 8.83M (n=5) |
| Sun | 2 | 19.01M | 1.89x | 19.01M (n=2) |
| Thu | 6 | 7.32M | 0.55x | 15.52M (n=3) |
| Tue | 8 | 2.46M | 1.08x | 18.91M (n=2) |
| Wed | 10 | 1.15M | 0.49x | 15.06M (n=4) |

| upload hour IST | n | median views | median rel-to-channel | median views, age>=4d |
|---|---|---|---|---|
| 00-05 | 15 | 3.93M | 1.06x | 11.67M (n=11) |
| 06-11 | 7 | 1.94M | 0.55x | 5.53M (n=3) |
| 12-17 | 7 | 1.49M | 0.59x | 1.16M (n=2) |
| 18-23 | 13 | 4.09M | 1.00x | 20.31M (n=8) |


## Per-video thumbnail coding

| id | channel | views | rel | chars | emotion | framing | caption | caption style | in-world text | tone (warm/cool share) | brightness |
|---|---|---|---|---|---|---|---|---|---|---|---|
| YC7kiScw35Q | SensBloxx | 37,271,795 | 3.70x | 1 | surprised | medium | Earth | white | - | warm (0.33/0.05) | 0.22 |
| XgHrK-zRj2k | SensBloxx | 32,483,963 | 3.23x | 1 | angry | medium | meant | white | - | warm (0.21/0.03) | 0.2 |
| kVLq4xxQKUE | SensBloxx | 27,573,170 | 2.74x | 1 | neutral | wide | even | white | - | mixed (0.07/0.06) | 0.28 |
| WKVdYOh0Xls | SensBloxx | 22,786,708 | 2.26x | 2 | happy | medium | chooses | white | - | warm (0.18/0.0) | 0.22 |
| 50yE_fuZ5yo | SensBloxx | 14,284,066 | 1.42x | 2 | worried | medium | before | white | - | mixed (0.1/0.1) | 0.1 |
| BYXLtwaE-kw | SensBloxx | 11,300,867 | 1.12x | 1+horde | scared | wide | them | white | - | cool (0.0/0.09) | 0.09 |
| wqS5del6NU0 | SensBloxx | 8,825,863 | 0.88x | 1 | calm smile | medium | in | white | chalkboard | warm (0.22/0.09) | 0.14 |
| UnG4zUR9p9s | SensBloxx | 5,529,529 | 0.55x | 1 | worried | medium | okay | white | - | warm (0.17/0.04) | 0.11 |
| cOmMqbA7Sto | SensBloxx | 544,867 | 0.05x | 2+crowd | neutral | medium | feet | white | - | cool (0.05/0.09) | 0.16 |
| 8l1zj0TW8QQ | SensBloxx | 503,154 | 0.05x | 1 | worried | close | rails | white | - | warm (0.29/0.12) | 0.16 |
| 2kPDRdjkY2M | SensBloxx | 55,282 | 0.01x | 2 | angry | medium | Marco | white | - | warm (0.37/0.0) | 0.19 |
| GFCJH8zKq6U | SensBloxx | 284,256 | 0.03x | 1 | angry | medium | "GO WASH THE DISHES YOU USELESS CHILD!" | white caps quote | - | warm (0.55/0.02) | 0.28 |
| uhjYl95nK3M | Gneef | 19,812,805 | 1.28x | 1 | unclear | close | way | white | - | warm (0.37/0.07) | 0.2 |
| c6WMDv-vQ2c | Gneef | 18,444,691 | 1.19x | 1 | no face (VFX flash) | medium | snap | white | - | warm (0.51/0.0) | 0.28 |
| wgPkoxzWP7I | Gneef | 15,515,092 | 1.00x | 0 | none (Santa sleigh/tree) | wide | town | white | - | mixed (0.19/0.21) | 0.14 |
| 2U7jPU0kw6Q | Gneef | 11,668,674 | 0.75x | 1 tiny | none (red vortex) | wide | Ivy | white | - | warm (0.72/0.0) | 0.13 |
| Wb65YXFMrXE | Gneef | 1,491,190 | 0.10x | 1 | angry scowl | close | stay | white | - | warm (0.37/0.0) | 0.18 |
| m3Yp035uj_8 | GreenBroRants | 24,934,419 | 1.20x | 1 | neutral | medium | B | white | - | cool (0.0/0.39) | 0.18 |
| XP_I6hRnWRM | GreenBroRants | 20,810,764 | 1.00x | 1 | shocked | close | didn't | white | - | warm (0.54/0.01) | 0.27 |
| -Ws8fE6Nxi8 | GreenBroRants | 23,703,415 | 1.14x | 1 | neutral | wide | practices | white | - | warm (0.16/0.07) | 0.16 |
| gKybXeqRjaM | GreenBroRants | 2,153,074 | 0.10x | 1 | neutral | medium | I | white | - | cool (0.06/0.09) | 0.1 |
| _wan_yJrDDc | GreenBroRants | 350,734 | 0.02x | 1 | annoyed | close | my | white | - | warm (0.65/0.0) | 0.27 |
| esPBdTFecFQ | Xenost | 4,094,825 | 1.11x | 2 | smirk | medium | STOP | white caps | - | warm (0.31/0.05) | 0.26 |
| CzgiP18Rqwo | Xenost | 3,933,122 | 1.06x | 1 | neutral | medium | HER | white caps | LIFEGUARD | mixed (0.12/0.13) | 0.19 |
| MdNljQ9Ijqw | Xenost | 3,470,988 | 0.94x | 1 | smug | medium | NEVER | white caps | - | warm (0.36/0.07) | 0.32 |
| G7QXpcdkgbU | Xenost | 2,895,534 | 0.78x | crowd | neutral | wide | HELD | white caps | sign "I DIDN'T WANT TO BE LATE" | mixed (0.1/0.13) | 0.26 |
| U4GDrwYhqw4 | Ashyyy | 1,206,725 | 2.59x | 1 | happy | close | finally | white | calendar "MY 15TH" | warm (0.32/0.2) | 0.26 |
| NMN-ODRoP2o | Ashyyy | 465,481 | 1.00x | 1 | happy | close | stay | white | sign "LOW" | warm (0.24/0.03) | 0.24 |
| Iw0ystodzYY | Ashyyy | 465,019 | 1.00x | 2 | happy | wide | there | white | - | warm (0.44/0.02) | 0.32 |
| XlYqBBiBhnA | Ashyyy | 49,587 | 0.11x | 3 | happy/sad | medium | kid | white | wishlist cards | warm (0.29/0.18) | 0.29 |
| ir-NFIcVdHU | VoidCast | 2,982,198 | 2.17x | 0 | object smiley | close | Smiley | red+black outline | - | cool (0.08/0.26) | 0.32 |
| pur_aSr0Ogk | VoidCast | 1,935,914 | 1.41x | 1+costume | neutral | medium | Dinosaur | red+black outline | - | warm (0.17/0.0) | 0.15 |
| nu8q49iw58w | VoidCast | 818,899 | 0.59x | 1 | shocked | medium | Taco | red+black outline | CAFETERIA | warm (0.14/0.02) | 0.29 |
| u7q3znavVPs | VoidCast | 314,506 | 0.23x | crowd | neutral | wide | Held | white on black box | - | warm (0.17/0.12) | 0.23 |
| Pi-ihvGNFlA | Unlucky Guy | 1,528,530 | 1.92x | 1 | creepy grin | close | (none) | - | - | warm (0.42/0.04) | 0.18 |
| WO7ivvDieLs | Unlucky Guy | 794,633 | 1.00x | 1 | creepy mask | medium | (none) | - | HALL MONITOR sash | cool (0.08/0.12) | 0.23 |
| IZdvYk4Sr-w | Unlucky Guy | 46,940 | 0.06x | 1 (gnome) | creepy grin | close | (none) | - | - | warm (0.41/0.02) | 0.2 |
| 0-WREiPI2RA | Dylan Stories | 2,343,991 | 2.88x | 1+falling bodies | worried | medium | find the top | yellow | - | cool (0.08/0.16) | 0.24 |
| WuZQDWJbtqo | Dylan Stories | 812,908 | 1.00x | 1 | terrified | close | buckets | yellow | - | warm (0.23/0.0) | 0.29 |
| Lf7oQnDIvPE | Dylan Stories | 3,468 | 0.00x | 1 | no face (back) | wide | eleven | yellow | - | cool (0.03/0.22) | 0.23 |
| wPHVQssBDjw | W4llyRants | 149,473 | 1.68x | 2 | neutral | medium | SCARED | white caps | - | warm (0.41/0.0) | 0.19 |
| 8GDSsSXn6Po | W4llyRants | 28,966 | 0.32x | 2 | neutral | medium | BABY | white caps | - | cool (0.02/0.13) | 0.15 |

## Per-video title / metadata

| id | channel | title | views | words | emoji | CAPS | formula | dur | age d | upload IST | desc len | hashtags | tags | comments | like% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| YC7kiScw35Q | SensBloxx | The Ocean Pulls Back | 37,271,795 | 4 | 0 | 0 | noun-phrase | 136 | 37 | Tue 19:27 | 0 | 0 | 0 | 3100 | 1.5 |
| XgHrK-zRj2k | SensBloxx | Water And Fire Don't Mix | 32,483,963 | 5 | 0 | 0 | sentence | 127 | 39 | Sun 19:25 | 0 | 0 | 0 | 3500 | 1.3 |
| kVLq4xxQKUE | SensBloxx | Don't Cross The Blue Line | 27,573,170 | 5 | 0 | 0 | dont-x | 119 | 47 | Sat 09:35 | 0 | 0 | 0 | 1100 | 1.2 |
| WKVdYOh0Xls | SensBloxx | The Stone Gives You Animal Powers | 22,786,708 | 6 | 0 | 0 | sentence | 106 | 52 | Mon 19:21 | 0 | 0 | 0 | 723 | 0.9 |
| 50yE_fuZ5yo | SensBloxx | Your Pets Turn Into Ghosts | 14,284,066 | 5 | 0 | 0 | sentence | 112 | 49 | Thu 05:34 | 0 | 0 | 0 | 297 | 0.7 |
| BYXLtwaE-kw | SensBloxx | Midnight Radio Tower | 11,300,867 | 3 | 0 | 0 | noun-phrase | 119 | 42 | Fri 04:20 | 0 | 0 | 0 | 394 | 1.2 |
| wqS5del6NU0 | SensBloxx | Zombies Chase Sounds | 8,825,863 | 3 | 0 | 0 | noun-phrase | 128 | 12 | Sat 18:27 | 0 | 0 | 0 | 673 | 0.9 |
| UnG4zUR9p9s | SensBloxx | The Thunder Scares Me | 5,529,529 | 4 | 0 | 0 | noun-phrase | 123 | 25 | Sun 09:32 | 0 | 0 | 0 | 213 | 0.8 |
| cOmMqbA7Sto | SensBloxx | They Forgot Me | 544,867 | 3 | 0 | 0 | noun-phrase | 124 | 9 | Tue 19:18 | 0 | 0 | 0 | 76 | 1.0 |
| 8l1zj0TW8QQ | SensBloxx | The Train Never Stops | 503,154 | 4 | 0 | 0 | noun-phrase | 149 | 1 | Wed 20:33 | 0 | 0 | 0 | 89 | 1.2 |
| 2kPDRdjkY2M | SensBloxx | The Detention Realm | 55,282 | 3 | 0 | 0 | noun-phrase | 128 | 1 | Wed 07:48 | 0 | 0 | 0 | 18 | 2.2 |
| GFCJH8zKq6U | SensBloxx | I ESCAPED MY CRAZY MOM! | 284,256 | 5 | 0 | 4 | sentence | 39 | 105 | Fri 01:37 | 0 | 0 | 0 | 95 | 1.4 |
| uhjYl95nK3M | Gneef | Tangled 🎀 | 19,812,805 | 1 | 1 | 0 | noun-phrase | 135 | 6 | Fri 22:15 | 48 | 5 | 54 | 4700 | 2.4 |
| c6WMDv-vQ2c | Gneef | Old Souls 🪐 | 18,444,691 | 2 | 1 | 0 | noun-phrase | 172 | 9 | Wed 00:52 | 48 | 5 | 54 | 7700 | 3.5 |
| wgPkoxzWP7I | Gneef | Naughty Or Nice | 15,515,092 | 3 | 0 | 0 | noun-phrase | 173 | 15 | Thu 04:57 | 48 | 5 | 54 | 5400 | 2.7 |
| 2U7jPU0kw6Q | Gneef | Love Chains | 11,668,674 | 2 | 0 | 0 | noun-phrase | 170 | 23 | Wed 00:16 | 48 | 5 | 54 | 9100 | 3.7 |
| Wb65YXFMrXE | Gneef | Marbles 🫧 | 1,491,190 | 1 | 1 | 0 | noun-phrase | 176 | 1 | Wed 16:04 | 48 | 5 | 54 | 608 | 3.9 |
| m3Yp035uj_8 | GreenBroRants | The Alphabet Is Alive | 24,934,419 | 4 | 0 | 0 | noun-phrase | 143 | 51 | Wed 04:30 | 21 | 0 | 48 | 4600 | 2.2 |
| XP_I6hRnWRM | GreenBroRants | We Live On A Rubik's Cube | 20,810,764 | 6 | 0 | 0 | sentence | 140 | 42 | Thu 23:51 | 36 | 0 | 48 | 1500 | 1.8 |
| -Ws8fE6Nxi8 | GreenBroRants | The Last Bounce 🥳 | 23,703,415 | 3 | 1 | 0 | noun-phrase | 173 | 6 | Sat 00:00 | 30 | 0 | 48 | 2100 | 2.2 |
| gKybXeqRjaM | GreenBroRants | 13th Floor 😨 | 2,153,074 | 2 | 1 | 0 | noun-phrase | 173 | 3 | Mon 12:00 | 32 | 0 | 48 | 411 | 3.2 |
| _wan_yJrDDc | GreenBroRants | Repeat After Me 🗣️ | 350,734 | 4 | 1 | 0 | noun-phrase | 151 | 0 | Thu 07:30 | 18 | 0 | 48 | 167 | 4.3 |
| esPBdTFecFQ | Xenost | Mom answered the PHONE! | 4,094,825 | 4 | 0 | 1 | sentence | 56 | 2 | Tue 20:15 | 0 | 0 | 0 | 1100 | 1.3 |
| CzgiP18Rqwo | Xenost | A Karen stole my baby SISTER's floatie! | 3,933,122 | 7 | 0 | 0 | sentence | 56 | 3 | Tue 02:45 | 0 | 0 | 0 | 2100 | 1.3 |
| MdNljQ9Ijqw | Xenost | In this world, the meaner you are, the SLOWER you move! | 3,470,988 | 11 | 0 | 1 | in-this-world | 59 | 3 | Mon 20:45 | 0 | 0 | 0 | 1100 | 1.3 |
| G7QXpcdkgbU | Xenost | Never let Dad pick you up from SCHOOL! | 2,895,534 | 8 | 0 | 1 | dont-x | 57 | 1 | Wed 17:45 | 0 | 0 | 0 | 2800 | 1.4 |
| U4GDrwYhqw4 | Ashyyy | Parental Controls 🧑‍🍼 | 1,206,725 | 3 | 2 | 0 | noun-phrase | 140 | 4 | Mon 04:15 | 0 | 0 | 0 | 128 | 2.2 |
| NMN-ODRoP2o | Ashyyy | Low Graphics 🖼️ | 465,481 | 3 | 1 | 0 | noun-phrase | 156 | 2 | Tue 20:00 | 0 | 0 | 0 | 153 | 3.4 |
| Iw0ystodzYY | Ashyyy | Hitbox 📦 | 465,019 | 1 | 1 | 0 | noun-phrase | 147 | 3 | Tue 02:30 | 0 | 0 | 0 | 252 | 3.1 |
| XlYqBBiBhnA | Ashyyy | Wishlist 🤲 | 49,587 | 1 | 1 | 0 | noun-phrase | 143 | 1 | Thu 03:12 | 0 | 0 | 0 | 43 | 3.2 |
| ir-NFIcVdHU | VoidCast | Everyone Comes Back SMILING 🚪😳 | 2,982,198 | 4 | 2 | 1 | noun-phrase | 128 | 3 | Tue 01:00 | 0 | 0 | 0 | 253 | 0.9 |
| pur_aSr0Ogk | VoidCast | What Parents Do After BEDTIME 🤫🍿 | 1,935,914 | 5 | 2 | 1 | sentence | 128 | 2 | Tue 09:00 | 0 | 0 | 0 | 123 | 1.1 |
| nu8q49iw58w | VoidCast | I Can't Finish a SENTENCE 💬😭 | 818,899 | 5 | 2 | 1 | sentence | 130 | 3 | Mon 17:30 | 0 | 0 | 0 | 204 | 1.5 |
| u7q3znavVPs | VoidCast | His Name Is NOT Derek 😳💀 | 314,506 | 5 | 2 | 1 | sentence | 128 | 1 | Wed 21:30 | 0 | 0 | 0 | 65 | 1.0 |
| Pi-ihvGNFlA | Unlucky Guy | The Babysitter 🎀 | 1,528,530 | 2 | 1 | 0 | noun-phrase | 151 | 20 | Fri 15:38 | 0 | 0 | 0 | 163 | 2.6 |
| WO7ivvDieLs | Unlucky Guy | Hall Pass 🚪 | 794,633 | 2 | 1 | 0 | noun-phrase | 148 | 19 | Sat 15:30 | 0 | 0 | 0 | 300 | 2.9 |
| IZdvYk4Sr-w | Unlucky Guy | The Gnome 🍄 | 46,940 | 2 | 1 | 0 | noun-phrase | 169 | 1 | Wed 15:30 | 0 | 0 | 0 | 10 | 1.9 |
| 0-WREiPI2RA | Dylan Stories | Everyone Swims Up 🏊 | 2,343,991 | 3 | 1 | 0 | noun-phrase | 160 | 10 | Mon 11:16 | 0 | 0 | 0 | 775 | 1.4 |
| WuZQDWJbtqo | Dylan Stories | We Build Our Giant 👷 | 812,908 | 4 | 1 | 0 | noun-phrase | 130 | 9 | Wed 01:03 | 0 | 0 | 0 | 71 | 1.2 |
| Lf7oQnDIvPE | Dylan Stories | Hide And Seek 😮 | 3,468 | 3 | 1 | 0 | noun-phrase | 163 | 0 | Thu 10:47 | 0 | 0 | 0 | 1 | 4.8 |
| wPHVQssBDjw | W4llyRants | In This Town, The Icecream Truck Decides Your Future | 149,473 | 9 | 0 | 0 | in-this-world | 163 | 19 | Sat 20:23 | 48 | 5 | 51 | 10 | 1.8 |
| 8GDSsSXn6Po | W4llyRants | In This Town, The Rain Melts You | 28,966 | 7 | 0 | 0 | in-this-world | 179 | 4 | Mon 00:14 | 48 | 5 | 51 | 1 | 3.5 |
