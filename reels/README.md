# Daily reel script

Five a day: `reels/<YYYY-MM-DD>-1.json` (9 AM), `-2` (12), `-3` (3 PM), `-4` (6 PM) and `-5` (8 PM), same shape as `example.json`. Checked by `python reel.py reels/<name>.json`; test pictures with `KOKORO_DIR=<folder> python reel.py reels/<name>.json stills.jpg`.

- 4 to 7 scenes, 25 to 50 seconds in all. `say` is spoken Hindi (Devanagari only) with every number and short form written as spoken: "पच्चीस हज़ार", "आर बी आई". The first line must make a viewer stop within 2 seconds: a question or the main benefit, no greeting. The last scene asks people to follow: "ऐसी काम की ख़बरों के लिए फ़ॉलो करें। मैं हूँ ख़बरी।" with a card such as "फॉलो करें" and "@khabardonotaraf".
- `lines`: 1 to 3 per card, `[text, big|mid|small, main|good|alert|soft]`, digits allowed. `label`: 1 to 3 words. `icon`: a file name in `assets/icons` without `.webp`; a different one in each scene.
- `category`: money, scheme, jobs, education, tech, business, good_news, weather or science. No politics, religion or crime.
- `facts`: every claim and number used, in English with digits, each with pages from at least 2 different news or official websites that were really opened.
- `caption`: Hindi, 80 to 150 words. First line is the hook, then 4 to 6 short points starting with ✅ (who, how much, when, how, conditions), one real question to readers, the line "👉 पैसे, सरकारी योजना और नौकरी की काम की खबरों के लिए Khabar Dono Taraf को फॉलो करें।". It says it is AI-made, names the sources, at most 5 hashtags, the last one #KhabarDonoTaraf. `link`: the best source page.
