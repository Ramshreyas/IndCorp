# Send-email to Shivakumar CA — 5-document trial (draft)

> **Superseded 2026-12-21.** The handoff moved to Google Drive (`IndCorp/Gold/Shakedown`). Use
> `docs/gold/SHARE-NOTE.txt` (send-note) + `docs/gold/VENDOR-HOWTO.html` (Drive flow) instead. This
> email draft is kept for history only.

Drafted 2026-12-18. Fill in `[CA email]` (from WhatsApp), `[Your name]`, and `[Company]`, then send.
The 5 zips live in `dossier/` as `<doc_id>__shivakumar-ca.zip` (63 MB total).

## Attachment logistics

Gmail's 25 MB cap is on the **encoded** message (~33% larger than the file), so the 19 MB bajaj zip
exceeds one Gmail attachment on its own. Two options:

- **Preferred — one WeTransfer link.** Upload all 5 zips to WeTransfer (free, 2 GB) and paste the
  link in the email. Simple, one message, no size juggling.
- **Gmail attachments (4 messages).** 1) bajaj (19 MB) alone; 2) le-travenues (14.9 MB);
  3) waaree (11.4 MB); 4) bazaar-style (10.5 MB) + belstar (7.9 MB). Attach
  `VENDOR-HOWTO.html` (or a PDF print of it) and `DATA-TERMS.md` to the first message.

## Email body (copy verbatim)

> **Subject:** DRHP annotation trial — 5 documents (Shivakumar CA)
>
> Hi [name],
>
> As discussed on WhatsApp, here are the 5 DRHP documents for the blind trial — one zip per
> company, at ₹3,000 per report including GST. The rest we settle after the trial's accuracy is
> reviewed.
>
> What you're receiving:
> - 5 zip files, each with one `index.html` (the form) and one `source.pdf` (the DRHP itself).
> - A short "how to fill and return" guide, and the simple data-handling terms.
>
> What to do:
> 1. Unzip each file, open `index.html` in Chrome or Edge, and fill every field — value, page
>    number, and the exact sentence copied from the page. Where the document is silent, mark "not
>    disclosed"; never guess.
> 2. Click **Finish & submit** when a form is complete — your browser saves a `.fill.json` file.
> 3. Email the 5 `.fill.json` files back to me (a reply is fine), plus a one-line note of roughly
>    how long each company took you.
>
> The documents are public SEBI filings; the simple terms are attached. Happy to walk through one
> document together on a call if anything is unclear.
>
> Thank you,
> [Your name]
> [Company]

## What to attach

| message | attachments |
|---|---|
| (with the link or 1st zip) | `VENDOR-HOWTO.html`, `DATA-TERMS.md` (or PDF prints) |
| all | the 5 zips (WeTransfer link, or the 4-message split above) |

## Return path (for when the fills come back)

Save each `*.fill.json` locally, then:

```bash
python scripts/24_submit_gold.py --dry-run <fill.json>   # validate, no writes
python scripts/24_submit_gold.py --fill <fill.json>      # gate → gold/<doc>/<annotator>.label.json → branch + PR
```

Then measure hrs/doc (from the CA's one-liner) and teacher-vs-human precision/recall against the
teacher packs in `data/gold/*.pilot.form.html`.
