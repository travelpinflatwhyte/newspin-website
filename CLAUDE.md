# Newspin: instructions for Claude

Newspin (newspinapp.com) turns big ongoing news stories into sourced timelines. This repo holds the source. Every push to `main` triggers `.github/workflows/deploy.yml`, which runs `python3 build.py` and publishes `dist/` to the `gh-pages` branch (the live site). Never commit `dist/` or the built files at the repo root.

## Layout
- `data/site.json`: site settings, `order` (every story slug must be listed), categories.
- `data/stories/<slug>.json`: one file per story (fields documented in README.md).
- `build.py`: static site generator, no dependencies (Pillow optional for share images).
- `check.py`: data checks run before every deploy (see README).
- `data/glossary.json`: tap-to-explain definitions; add a term when a story starts using new jargon (see README).
- `static/`: `app.js`, `styles.css`, icons.

## Editorial rules (non-negotiable)
1. Every event has at least one source; prefer two independent ones. Open the page before citing it; a search snippet alone is not enough for a new fact.
2. Label status honestly: "Confirmed · <who>", "Reported", "Stated", "Allegation · <who>", "Filed · not ruled on", "Official data", "Market data".
3. If outlets disagree, add a `differs` note rather than picking one.
4. Attribute allegations to whoever made them. Never state an allegation as fact.
5. Do not name private individuals (including people at the centre of scandals who are not public figures).
6. Never put a number, date or quote in a story from memory. If a figure cannot be sourced, leave it out.
7. Neutral language. No opinions, predictions or adjectives such as "shocking" or "historic" unless quoting someone.
8. US election seat counts: take them only from the AP results tool when it is available, give the time of the count, and say counts may change. Do not write that a party controls or won a chamber.
9. Write for general readers: short sentences, explain jargon, add what it means for ordinary people where relevant.

## Update routine (scheduled runs)
1. `git pull` on `main`.
2. For every story with `tone` "hot" or "live", and anything with an `upcoming` date that has passed, search for news since the story's `updated` date. Also check the AI stories (`ai-this-week`, `ai-model-tracker` and the company timelines) for new model releases and company news. Check the Travel stories too (airline disruptions, airport closures, jet fuel prices on the 1st of each month, fare rules); only big, sourced air travel news becomes a new story.
3. Add new events (with `added` set to today's date in IST), update `big`, `delta`, `bigLabel`, `glance`, `keyNumbers`, `status`, `tone`, `next` and `upcoming` where they changed, and set `updated` to today. On the lead card a `delta` starting with ▲ shows green and ▼ red; set `deltaTone` ("good", "bad" or "neutral") when that colour would mislead. If the story has a `heroTitle`, rewrite `heroTitle` and `heroDek` so they say where the story stands now (not where it started) and set `heroAsOf` to today; a lead headline older than the newest event is ignored and the newest event's title is shown instead. Remove `upcoming` items whose date has passed. Mark non-events in `upcoming` (market holidays and the like) with `"minor": true` so they do not lift the story's home-page rank. If the story has a `chart`, give each new event that reports the charted figure a `chartValue` (the same sourced number as in its `numbers`). Mark genuine turning points with `"key": true`; long stories open on key moments only.
4. Market wraps: on trading days, the 5:38 pm run adds the day's event to `india-markets-daily` and the 5:38 am run adds the previous US session to `us-markets-daily`, each with a `session` (see README). Skip weekends and exchange holidays. Never give tips, targets or forecasts.
4b. `ai-model-tracker` uses `"order": "desc"` (newest first on the page); keep events sorted by date in the file as usual. Add each major model launch there and to the company's own timeline.
5. New stories: only the early-morning run (5:38 am IST) looks for them. Scan the past day's top India and world headlines (major wires and Indian papers) for stories we do not already cover. Add at most one new story per day, and only if it has wide impact (on many countries, markets or millions of people) or is unusually interesting to a general reader, and can be sourced well. Routine or local news, single-day incidents with no follow-up, celebrity items and anything thinly sourced do not qualify; when in doubt, skip. In the run's report, list the two or three candidates considered and why each was added or skipped. Other runs do not add new stories. Add a new story's slug to `site.json` `order`. If the story is about one foreign country and its flag file exists in `data/flags/`, set `flag` (see README). Do not add company logos.
5b. People (midday run only, the one that starts around 12:38 pm IST): add one story about a leading public figure per day, category `People`. Take the next unticked name in `people-queue.md`. If a public figure is at the centre of big news that day (a death, an election result, an arrest or a new office), cover them first instead. Frame it as a timeline of what is happening now: an obituary timeline for a death; otherwise "<Name> in 2026" (slug `<name>-2026`), covering the past year's sourced moments plus a few dated background events. Do not write a biography. Check the person's current role from today's sources. Every fact must be sourced, and the editorial rules apply in full; never name private family members, so write "his three children", not their names, unless they are public figures in their own right. Use phases `life`, `leadership`, `world`, `law` and `market`. Set `tone` to "hot" only while the person is in major news; otherwise use "quiet", so routine runs don't keep re-checking every People story. Add the slug to `site.json` `order`, set `people`, then tick the name in `people-queue.md`. This is separate from the one new news story a day in step 5. If the midday run is short of time, skip it; the next day's midday run picks up the same name.
6. Run `python3 check.py` and fix every ERROR (the deploy stops on errors); read the warnings and fix those that apply to today's changes. Then run `python3 build.py`. It must finish with "Built N stories".
7. Commit with a plain summary of what changed (one line per story) and push to `main`. If nothing material changed, do not commit.
8. Finish with a short report: stories updated, new stories, anything uncertain or left out and why.

## Style of code changes
Keep the design as it is unless asked. Owner's choices to preserve: light theme by default (dark only when the reader switches), the theme button's current position, the original story cards, and the brand accent in Travelpin's pin green (`--pin` #4B9C78; `--pin-ink` #2B6F51 for text; #6FC39C in dark mode), not orange.
