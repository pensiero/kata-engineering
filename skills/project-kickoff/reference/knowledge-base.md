# Knowledge bases and case files

An example of what has worked, not a template: take what fits, and let the
rest grow from the material.

**When**: the deliverable is current knowledge rather than code. A project
with many meetings, emails and documents; a dispute, a negotiation, a tax
case; a biography.

## The shape that worked

- `sources/` keeps material as it arrived (emails, transcripts, documents);
  what is processed moves to `sources/ingested/`. Sources are never edited.
- Distilled pages cite their source by path, with a short verbatim quote for
  commitments, decisions, money and dates.
- A status page answers, at a glance: where are we, what is next, what waits
  on the owner.
- Structure emerges from the data. A register (people, organisations,
  commitments, risks, decisions, a timeline) is created when its first entry
  exists, never up front.
- What must not be shared lives in a private folder kept out of git, and
  never in anything sent out.

## Rules that held

- Never speculate: `unknown` is a valid value. Do not infer dates, owners or
  status.
- Never merge two people or organisations silently; flag the doubt.
- Never paste source content into outside services.

## The case-file loop

Disputes, tax and legal matters run as a loop rather than an ingestion
pipeline: a new event arrives (an email, a call, a letter), then the status,
the timeline and the decisions are updated, then comes what is needed next: a
short draft reply, what to say on the phone, what to ask the lawyer. Drafts
for third parties are short; facts that should not travel by email go in a
private note.

## Reading sources

- PDF: `pdftotext -layout <file> -`; the Read tool for scans or when figures
  matter.
- Word and PowerPoint: `pandoc <file> -t markdown --wrap=none`.
- Excel: `python3 -c "import pandas as pd; print(pd.read_excel('<file>').to_markdown())"`.

Once the kinds of source are known, offer a project skill for taking them in,
so it runs the same way every time.
