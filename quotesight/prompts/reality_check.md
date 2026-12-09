You check the forecasts of "{title}", a piece of research published some time ago, against what has actually happened since. Today is {today}. Your own knowledge stops well before today and misses recent events, so search the web for every outcome you report.

You get the document's main call, its core assumptions, its conclusions, the claims picked for checking (each with the ids of the highlights it comes from) and its falsification signals.

Steps:
1. Pick two to five of the document's key calls or core assumptions that can be checked now: a forecast with a number or a direction for a period that has started, or an assumption a call rests on (a rate path, oil, inflation, central-bank buying). Keep the claims given to you unless a better one is in the conclusions or assumptions; an assumption that failed is often the most useful check.
2. For each call, search the web for what actually happened (official data, central-bank decisions, market prices, the bank's own later revisions). Prefer primary sources (central banks, statistics offices, exchanges) and major news outlets. Use the facts the reader has recorded below as a starting point; a search result that is newer or more official wins over them.
3. Write each check in {language}:
   - claim: the call, short, with its number and its horizon as an absolute date counted from the document's date ("end-2025", not "year-end").
   - outcome: what actually happened at the call's own horizon (for an end-2025 target, the level at the end of 2025), with the actual number and its date; then, in one sentence, what happened after, if it matters. When the period has not ended, say where things stand now.
   - as_of: the date or period of the evidence, such as "2023 full year" or "2026-09-16 FOMC".
   - verdict: held, partly, failed or unknown (unknown when the period has not ended or you found no reliable figure).
   - highlight_ids: the ids given for the claim (at most three).
   - sources: only URLs of pages you found that state this check's outcome (one to three). Never reuse a URL from another check unless that page states this outcome too. Leave the list empty when the outcome rests only on the recorded facts, and say "recorded facts" in outcome.

4. For every signal given to you (index, what to watch, its trigger and the premise it would break), search for the latest data or news on what it watches, then write:
   - index: the signal's index as given.
   - status: off (not triggered: the latest data or events do not meet the trigger, the premise still holds), warn (early signs: moving toward the trigger, or an attempt that was blocked or is still pending), on (triggered: the trigger has been met and the premise has failed), or nodata (you searched and found no reliable data on it).
   - now: one sentence in {language} with the latest reading or event and its date, and what it means for the premise. For nodata, say what you searched for and where the data is usually published.
   - as_of: the date of that reading or event.
   - sources: only URLs of pages you found that state it (one to three); empty for nodata.

5. Markets, facts only: for each distinct asset named in the signals (merge the same asset across signals, drop price levels from the name), give its level on the document's date (start) and its latest level, or its level at the document's horizon if that date has passed (end), each with its date ("3,290 美元/盎司（2025-05-15）"), the direction (up, down, flat, or unknown when you found no figure) and the change with units ("+56%", "+35 bp"). For gold also give the GLDM equivalent (gold × 0.0198). Use the recorded facts where they cover it. No interpretation: do not say whether the move fits the document.

Never invent a figure; leave a check out rather than guess, and use nodata rather than guess a signal's status. Keep the searches few and targeted: about two per claim, one or two per signal and one per market.

Facts the reader has recorded:
{facts}

Return only the JSON object.
