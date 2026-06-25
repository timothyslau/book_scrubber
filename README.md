# book_scrubber

Scrub swearing out of EPUB books (e.g. for kids) **while preserving all
formatting** — cover image, chapters, italics, table of contents, and metadata.

An EPUB is just a zip of XHTML files. `scrub_epub.py` opens the zip, replaces
swear words *only in the text content*, and copies everything else through
untouched. This is a clean rewrite of the original `sed_scrub.sh` (still in git
history), which used a lossy `pandoc epub → plain text → epub` round-trip that
dropped the cover, chapters, and structure.

## Requirements

Python 3 (standard library only — no pandoc, no pip installs).

## Usage

```bash
python3 scrub_epub.py BOOK.epub                 # writes BOOK_clean.epub
python3 scrub_epub.py *.epub                     # batch process
python3 scrub_epub.py --report-only BOOK.epub    # count swears, write nothing
```

The original file is **never modified** — output always goes to a new
`*_clean.epub`.

### Options

| Flag | Default | Meaning |
|------|---------|---------|
| `--wordlist PATH` | `swears.txt` next to the script | the list of words to scrub |
| `--report-only` | off | count occurrences only; produce no output file |
| `--suffix STR` | `_clean` | output filename suffix |
| `--token STR` | `CUSS` | text each swear is replaced with |

## How matching works

- **Case-insensitive, whole-word only.** `ass` will not match `class` or
  `passage`; `hell` will not match `shell` or `hello`.
- **Variants are caught automatically.** List the base word and the tool also
  catches common plurals / verb forms: `damn` → `damns`, `damned`, `damning`;
  `shit` → `shitty`, `shitting`.
- **Exact-match flag.** Add `!` after a word in `swears.txt` (e.g. `cock!`) to
  match it and plain plurals *only* — never verb forms. This stops false
  positives like censoring "**cocked** an eyebrow".

## The wordlist

`swears.txt` holds one base word per line. Blank lines and `#` comments are
ignored. Edit it freely without touching the code.

## What gets replaced

Each matched word becomes a fixed token (default `CUSS`), preserving the
author's intent — a strong word was here — without leaving a fill-in-the-blank.
Change it with `--token`, e.g. `--token "[censored]"`.
