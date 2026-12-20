# Keeping Open Law India current

## Goal

Keep new bills, public drafts, lifecycle status, and website pages current with minimal owner involvement. Routine, evidence-backed changes should publish automatically. Human attention is reserved for exceptions such as conflicting or missing official evidence.

## Automated operating flow

1. **Discover daily.** Scheduled collectors check official sources: Sansad bill listings and bulletins, state legislature registers, ministry consultation pages, and Gazette of India. The proposal collector also checks the public-proposals repository feed.
2. **Normalize and deduplicate.** Match candidates against all existing bill/proposal records using normalized title, jurisdiction, bill number, session/year, sponsor, and source URL. Update a matching record; create one record per genuinely new bill.
3. **Create or update records automatically.** Add the source document, publication/introduction date, synopsis, current event, lifecycle history, source URL, and checked timestamp. Keep public proposals separate from introduced government/private-member bills.
4. **Detect lifecycle changes.** Re-fetch tracked official sources and compare content hashes and structured event fields. Recognize introduction, passage in each house, assent, Gazette publication, commencement, withdrawal, rejection, and lapse as distinct events.
5. **Publish only supported transitions.** When an official record gives an unambiguous event and bill match, update the bill JSON and publish it directly to the repository. Update the site data and trigger the website rebuild. Retain the primary source URL and event date with each update.
6. **Keep the owner out of the routine loop.** Daily summary and alerts are informational. No approval is needed for a change that passes the evidence and identity checks below.

## Automatic publish conditions

A record or lifecycle update is published without review when all of these hold:

- The evidence is from a configured primary source, such as a Parliament or state legislature site, ministry consultation page, or Gazette.
- Bill identity matches an existing record by stable bill number or official ID, or a new record has a unique official source URL plus matching title, jurisdiction, and date.
- The event is explicitly stated in the official source. Passage in both houses, assent, Gazette publication, and commencement are recorded separately.
- The source date parses, the document is retrievable, and the record passes schema and duplicate checks.
- The change only updates that bill’s record. Each bill remains isolated in its own commit or pull request if the repository branch policy requires PRs.

For enactment, set status to “enacted” only on explicit assent or an official Act/Gazette record. Set “in force” only when commencement is explicit, including any provision-specific commencement. Do not infer either from a bill passing a house.

## Exception handling

A collector creates a machine-readable exception and alerts the maintainer only for a broken source, conflicting official records, uncertain bill identity, unsupported status wording, failed schema checks, or a source document that cannot be retrieved. Leave the existing status unchanged when evidence is unclear. The alert should include the bill, source URL, observed event, and exact reason, so it can be handled in one action.

Temporary upstream outages receive retries at 1 hour and 6 hours. If still unavailable, retain the last verified record and send one alert. Do not generate repeated alerts for the same unresolved exception.

## Current pieces and required build work

- The website already rebuilds on main changes and every six hours, and reads open proposal PRs from `open-law-india-proposals`.
- Bill records use `records/*.json`, one file per bill, with dated lifecycle history.
- The current lifecycle audit workflow only checks records and source reachability. It does not yet discover bills or publish lifecycle changes.
- This plan specifies the target automated flow. Implementation still requires source adapters, stable identity matching, lifecycle parsers, schema validation, duplicate detection, and a publishing credential/workflow.

## Implementation sequence

1. Add a source registry listing official endpoints, jurisdiction, polling cadence, parser, and last successful check.
2. Implement collectors for Parliament/Sansad, central ministry consultations, Gazette, and state legislature sources. Keep each source adapter independent.
3. Add a normalized candidate/event schema and duplicate resolver. Start with official stable identifiers and exact bill numbers.
4. Add idempotent record creation/update. Repeated runs must not duplicate a bill or lifecycle event.
5. Add event transition rules and evidence capture. Keep each discovered or changed bill as one isolated change.
6. Add automated publishing and trigger the website build after successful validation.
7. Add retry/backoff, one-alert-per-exception, run summaries, and a small health dashboard showing sources checked, additions, updates, errors, and last successful run.

## Owner-facing routine

Routine work should require no action. Review an alert only when a source or identity exception prevents a safe update. The daily report should summarize bills added, lifecycle transitions, failed sources, and unresolved exceptions. It must link directly to the affected record and primary evidence.
