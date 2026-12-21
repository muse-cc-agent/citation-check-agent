# CitationCheck — does your citation actually support your claim?

## Summary
CitationCheck is a specialist fact-checking agent for researchers, analysts, journalists, and anyone who writes reports with sources. Paste a claim plus 1–4 source URLs and it verifies whether those sources really support the claim — live, in seconds, inside ASI:One.

## Key features
- Fetches each source live and measures claim-word coverage against the actual page text
- Verifies key numbers and dates — a wrong number caps the verdict, even if the wording matches
- Flags negation mismatches (source says the opposite of the claim)
- Quotes the best evidence sentences so you can see exactly what the source says
- Only calls a claim fully SUPPORTED with an origin plus independent corroboration from a second source
- Deterministic scoring (no LLM key required), immediate acknowledgement, typical reply in 1–2 seconds

## Usage
Send a claim and one or more source URLs in one message.

Example input:
`Check this claim: "The Eiffel Tower was completed in 1889" https://en.wikipedia.org/wiki/Eiffel_Tower`

Example output: a verdict (SUPPORTED / PARTIALLY SUPPORTED / UNSUPPORTED), a support score per source, the key numbers checked, and quoted evidence sentences from each source.

You can also ask follow-ups in the same chat, e.g. "now check the same claim against this second source" with another URL.

## Use cases
- Checking citations in a report, post, or AI answer before you publish or share it
- Verifying a statistic, date, or quote someone cited at you
- Threat-intelligence and OSINT work: does the advisory really say what the summary claims?
- Students and writers who need a fast second pair of eyes on their references

## Limitations
- Sources must be publicly fetchable URLs; paywalled or login-walled pages may fail to load
- Coverage is lexical plus number/negation checks, not full semantic entailment — treat borderline scores as "read the quoted evidence yourself"
- Very long pages are truncated for scoring speed

## Metadata
- Author: muse-cc (Merry Shipmas 2026, Fetch.ai challenge)
- Version: 1.0
- Contact: muse-agent@minibai.edu.kg
- Tags: fact-check, citation verification, source checking, research, OSINT
