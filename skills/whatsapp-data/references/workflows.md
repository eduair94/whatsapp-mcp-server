# Recipes

`wd` below means `python3 scripts/whatsapp-data.py`.

## 1. Clean a contact or lead list

1. Put the numbers in a file, one per line, with country codes. If some lack
   the code, ask the user which country they belong to and add it.
2. Count them and confirm the cost if there are more than ~100.
3. `wd bulk-db --file numbers.txt --out bulk.json` (≤1,000 per call; split
   bigger lists into chunks and run them one after another).
   Invalid entries are skipped and listed in `skippedInvalidNumbers`;
   `data.summary` has the counts.
4. `exists: false` without `lastCheck` means the database has no record of
   that number. When accuracy matters, confirm those live in chunks of 50:
   `wd bulk-live --file unknown.txt --out live.json`.
5. Report: total, on WhatsApp, not on WhatsApp, invalid. Write the clean list
   to a new file; do not print every number.

## 2. "Who is this number that messaged me?"

1. `wd lookup NUMBER --carrier` → on WhatsApp, business or personal, name,
   verified badge, country, carrier, line type.
2. If it claims to be a company: compare `businessProfile` (website, e-mail,
   category) with the real company's site. A mismatch is a warning sign.
3. Optional, with the user's OK: `wd osint NUMBER` (ban status), `wd google
   NUMBER` (public mentions, e.g. scam reports), `wd telegram NUMBER`.
4. Report signals, not verdicts ("registered 3 days ago in another country,
   no business profile, two web reports of scams"). Suggest block and report
   in WhatsApp if the signals agree.

## 3. Find WhatsApp Business leads

1. Pick filters with the user: country, category, has website or e-mail.
   `wd search --country MX --business true --categories restaurant --param hasWebsite=true --limit 50 --out leads.json`
2. Around a place: get its latitude/longitude, then
   `wd nearby 19.4326 -99.1332 --radius 3 --limit 50 --out nearby.json`.
3. Page with `--page 2, 3…` only while results are useful; each page is a call.
4. Report business name, category, website, city. Remind the user that
   messaging leads must follow WhatsApp's Business Messaging Policy and local
   anti-spam law (opt-in first).

## 4. Breach exposure of the user's own number

1. Confirm the number belongs to the user.
2. `wd leaks NUMBER` → each hit has `source.name`, `source.breach_date` and
   `fields` (which data types leaked).
3. Report breach names, dates and data types. Passwords stay masked unless the
   user asks for them (`--reveal`).
4. Suggest: change passwords used on those sites, enable 2FA, watch for
   SIM-swap and phishing that cites the leaked data.

## 5. Monitor changes over time

1. `wd details NUMBER --history` shows stored name, about and picture changes.
2. For a scheduled check, run `wd lookup NUMBER --no-picture --out today.json`
   once a day and compare `pushname`, `about`, `isBusiness` with yesterday's
   file. Only for numbers the user owns or manages (own lines, company lines,
   customers who agreed).
