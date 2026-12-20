# Keeping Open Law India current

## Goal

Keep bill discovery, lifecycle records, public proposals, and the website moving with routine monitoring and very little manual coordination. A scheduled check can surface evidence and likely changes. A person still confirms legal events before a bill is marked enacted or an Act is treated as in force.

## Current automation

- The website rebuilds on pushes to its main branch and every six hours. It reads open proposal PRs from `open-law-india-proposals` and publishes the generated pages.
- Bill records live in `records/*.json`, one file per bill. Each record should preserve its original introduction or publication date and carry dated lifecycle history.
- Public proposal entries are separate from government bills and from enacted law.
- This repository includes a scheduled source and record audit. It checks record structure, consultation deadlines, and whether cited URLs respond. It does not change legal status.

## Operating flow

1. **Discover** new candidate bills or public drafts from primary legislative registers, official gazettes, official consultation notices, and established independent publishers.
2. **Check for duplicates** across the bill records and public proposal repository by title, jurisdiction, date, and source URL.
3. **Add one bill per PR** with the original source date, a useful summary, PDF or source text, clear proposal type, and initial lifecycle event.
4. **Monitor tracked sources daily**. The scheduled audit reports missing fields, unreachable links, and expired consultation deadlines. Website pages rebuild on their existing schedule.
5. **Review lifecycle evidence**. Parliament passage, state-house passage, assent, Gazette publication, commencement, withdrawal, lapse, and rejection are separate events. An official source must support each status change.
6. **Update one bill per PR** when a verified lifecycle event occurs. Keep older dates intact. Once enacted, merge the record update. Do not mark a law in force unless commencement is supported.
7. **Publish and confirm**. The website workflow rebuilds after relevant changes. Check the generated page and live URL after deploy.

## What the scheduled audit does

The workflow runs once a day and can also be run manually. It validates JSON records, checks required fields and date formats, checks consultation deadlines, and fetches each unique HTTPS source URL. It uploads a Markdown report as a workflow artifact and prints it into the GitHub Actions run summary. A source failure is a review flag, not evidence that a bill changed or a source was withdrawn.

## Boundaries that keep updates reliable

- Do not infer a bill’s status from a news headline, search snippet, or URL filename.
- Do not convert a proposal or draft consultation text into a government bill record without evidence of sponsorship or legislative introduction.
- Do not interpret assent as proof that every provision has commenced.
- If a primary source changes or a source is unavailable, flag it for review. Keep the current status until evidence establishes a new event.
- Keep one PR per bill, including independent public drafts. Use explicit labels in text for government, private-member, public-consultation, model-law, or civil-society drafts.

## Rollout

### In place with this update

- Daily record and source checks with a manual run option.
- A report artifact and Actions summary with items requiring attention.
- Existing scheduled website rebuild and open-proposal ingestion.

### Next improvement

Add source-specific discovery adapters for Sansad bill lists, state legislature bill registers, and ministry consultation indexes. Each adapter should only propose candidate records and attach source evidence. It should create one draft PR per candidate and never mark a bill enacted automatically.

### Later improvement

Add source-specific lifecycle adapters for parliamentary passage, state passage, assent, Gazette, commencement, and lapse. Each adapter must match a record to an official event unambiguously. Ambiguous matches should generate review flags. Status changes should remain PRs, one bill per PR.

## Routine review

Check the daily workflow report only when it flags a broken source, invalid record, or a likely lifecycle event. Review each suggested change against the linked primary source, then merge the bill-specific PR. Check the website after the Pages run completes.
