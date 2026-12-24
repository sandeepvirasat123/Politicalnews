# Daily reel script

`reels/<YYYY-MM-DD>.json`, same shape as `example.json`. Checked by `python reel.py reels/<name>.json`; test pictures with `KOKORO_DIR=<folder> python reel.py reels/<name>.json stills.jpg`.

- 4 to 7 scenes, 25 to 50 seconds in all. `say` is spoken Hindi (Devanagari only) with every number and short form written as spoken: "पच्चीस हज़ार", "आर बी आई". Last line: "मैं हूँ ख़बरी, ख़बर दोनों तरफ़ से।"
- `lines`: 1 to 3 per card, `[text, big|mid|small, main|good|alert|soft]`, digits allowed. `label`: 1 to 3 words. `icon`: a file name in `assets/icons` without `.webp`; a different one in each scene.
- `category`: money, scheme, jobs, education, tech, business, good_news, weather or science. No politics, religion or crime.
- `facts`: every claim and number used, in English with digits, each with pages from at least 2 different news or official websites that were really opened.
- `caption`: Hindi, says it is AI-made, names the sources, at most 5 hashtags, the last one #KhabarDonoTaraf. `link`: the best source page.
