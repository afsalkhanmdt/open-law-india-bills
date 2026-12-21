# Open Law India daily publication

All three public repositories run on GitHub Actions from main. The native workflows use no AI inference or shared write key. The separate watchdog and supplemental discovery tasks use AI. The automatic GitHub token expires with its job. Each writer commits only in its own repository.

| Target IST | UTC cron | Work |
|---|---|---|
| 05:47 | `17 0 * * *` | [Bills](https://github.com/afsalkhanmdt/open-law-india-bills/actions/workflows/register.yml) reads Parliament, Kerala and Delhi, then commits changed JSON together. |
| 05:57 | `27 0 * * *` | [Citizen proposals](https://github.com/afsalkhanmdt/open-law-india-proposals/actions/workflows/register.yml) tracks submissions and revisions, including closures. |
| 06:43 | `13 1 * * *` | [Pages](https://github.com/afsalkhanmdt/open-law-india-web/actions/workflows/publish-pages.yml) checks out both repositories, generates pages and XML sitemaps, checks JavaScript and deploys. |
| 08:00 | ChatGPT watchdog | Check for missing runs and recover failures. |
| 09:00 | ChatGPT discovery | Search for gaps, verify evidence and commit confirmed records. |
| 10:13 | `43 4 * * *` | Compare public data-revisions.txt with both main heads. Rebuild if different or unavailable. |

Times are scheduled starts. GitHub may delay jobs. The website uses the last committed snapshots at checkout. Late updates appear at the next build. The revision file contains the two source commits included in the deployment. Site pushes also rebuild. Each repository records its first successful sync or deployment month to keep an activity trail during quiet periods. GitHub can [disable schedules after 60 days of inactivity](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows).

## Coverage and evidence

* [Lok Sabha](https://sansad.in/ls/legislation/bills) and [Rajya Sabha](https://sansad.in/rs/legislation/bills) use Sansad's public getBills register with the Government filter. Both views share a backend. Pages are sorted by introduction. The initial import covers 2026, then each current year and older unresolved records. The key combines originating House, introduction year and number. Normalized titles and dates guard existing matches. The three original paths are preserved. Each record retains dated history and official document links when supplied.
* Introduction, committee referral/report, passage by each House and assent require dated evidence. Equivalent Passed and Assented labels with identical dated assent histories collapse. Withdrawn, Lapsed, Rejected or Negatived labels without dates record when observed. Commencement is never inferred. Gazette links are retained when available. No separate Gazette crawl, private member coverage or nationwide state coverage is implied.
* Parliamentary agenda items have agenda=true and a bulletin date. The first matching government register entry adds the House and number to the same path, updates the introduction date and preserves the agenda event. Keep agenda rows separate from confirmed introductions.
* [Delhi](https://delhiassembly.delhi.gov.in/dlas-govt-bills) tracks recent government bills from 18 December 2026 and their dated passage and assent on the current register page. Missing pending entries and evidence changes trigger alerts. Assam and Maharashtra rely on targeted supplemental checks.
* [Kerala](https://www.niyamasabha.org/codes/bills_pub.htm) covers English publication entries in the 16th Assembly by Assembly and number. Only publication is verified here. A new Assembly needs a new identifier mapping. Maharashtra and the ministry consultation remain curated website entries.
* [Citizen submissions](https://github.com/afsalkhanmdt/open-law-india-proposals/pulls) use the public proposal title prefix or label and one Markdown draft under proposals/india. Each PR number has a record pinned to a revision. The site renders escaped Markdown from open submissions. Closing removes the listing. No PR code runs or merges. This feed does not search unrelated websites for drafts.

## Operations

Inspect the Actions logs or run the relevant workflow manually on main. After repairing a collector, run that collector first, then Pages for immediate publication. Check records/ and [recent history](https://openlawindia.org/recent/). A repeat with identical evidence should leave JSON unchanged.

Network reads retry three times with backoff. A failed sync step stops publication of that job's changes. A failed Kerala fetch preserves existing Kerala records while Parliament can advance. Ambiguous records are held individually. A failed build leaves the prior site online. A rejected push retries once without force. The next run starts from a fresh checkout.

Each repository maintains a single open GitHub issue for current exceptions and mentions the owner, with a link to the run. Unchanged exceptions produce no new comments. Recovery closes the issue. GitHub notification settings govern delivery. If issue creation itself fails, check failed Actions notifications. A disabled schedule or a GitHub outage cannot alert from inside the stopped workflow.
