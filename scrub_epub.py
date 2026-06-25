#!/usr/bin/env python3
"""Scrub swearing out of EPUB books while preserving all formatting.

An EPUB is just a zip of XHTML files. Unlike a pandoc epub->plain->epub round
trip (which flattens the book and drops the cover, chapters, italics, and
metadata), this edits the text *inside the zip in place* and copies everything
else through untouched.

Censoring replaces the whole word with a fixed token (default "CUSS"), so the
author's intent (a swear happened here) is preserved without leaving a
fill-in-the-blank like "d---":
    "damn" -> "CUSS",  "Shitting" -> "CUSS"

Matching is case-insensitive, whole-word only, and also catches common
plural/verb variants (damn -> damns, damned, damning; shit -> shitty, shitting).

Usage:
    python3 scrub_epub.py BOOK.epub [MORE.epub ...]
        --wordlist PATH    wordlist file (default: swears.txt next to this script)
        --report-only      count occurrences only; write no output
        --suffix STR       output filename suffix (default: "_clean")
        --token STR        replacement text for each swear (default: "CUSS")
"""

import argparse
import collections
import os
import re
import sys
import zipfile

# Extensions whose contents we rewrite. Everything else (images, CSS, fonts,
# OPF, NCX, container.xml) is copied through byte-for-byte.
TEXT_EXTS = (".xhtml", ".html", ".htm")


def load_wordlist(path):
    words = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.split("#", 1)[0].strip()
            if line:
                words.append(line.lower())
    if not words:
        sys.exit(f"No words found in wordlist: {path}")
    return words


def build_regex(words):
    """One case-insensitive alternation of whole words + plural/verb variants.

    Per word we allow an optional doubled final consonant plus a common suffix:
        \\bword(?:<lastchar>)?(?:s|es|ed|ing|ings|er|ers|y|in')?\\b
    The doubled consonant catches shit->shitting/shitty; the suffix group
    catches plurals and verb forms. The trailing \\b keeps "ass" from matching
    "class" or "passage".

    A word ending in "!" in the wordlist is *exact*: it matches the word and
    simple plurals (s/es) only, never verb forms. Use this to stop false
    positives like "cock!" censoring "cocked an eyebrow".
    """
    full_suffix = r"(?:s|es|ed|ing|ings|er|ers|y|in')?"
    plural_only = r"(?:s|es)?"
    parts = []
    for w in words:
        if w.endswith("!"):
            w = w[:-1]
            parts.append(r"\b" + re.escape(w) + plural_only + r"\b")
        else:
            last = re.escape(w[-1])
            parts.append(
                r"\b" + re.escape(w) + r"(?:" + last + r")?" + full_suffix + r"\b"
            )
    return re.compile("|".join(parts), re.IGNORECASE)


def scrub_html(html, regex, counter, token):
    """Replace swears (with `token`) only in text *between* tags, never markup."""

    def repl_segment(m):
        text = m.group(1)

        def repl_word(wm):
            counter[wm.group(0).lower()] += 1
            return token

        return ">" + regex.sub(repl_word, text) + "<"

    return re.sub(r">([^<]+)<", repl_segment, html)


def process_epub(in_path, regex, report_only, suffix, token):
    counter = collections.Counter()
    out_path = None

    with zipfile.ZipFile(in_path, "r") as zin:
        names = zin.namelist()
        if report_only:
            for name in names:
                if name.lower().endswith(TEXT_EXTS):
                    html = zin.read(name).decode("utf-8", "replace")
                    scrub_html(html, regex, counter, token)  # counts only
        else:
            base, ext = os.path.splitext(in_path)
            out_path = base + suffix + ext
            # Write mimetype first and STORED (uncompressed) so the EPUB stays
            # valid; everything else is deflated.
            with zipfile.ZipFile(out_path, "w") as zout:
                for name in names:
                    info = zin.getinfo(name)
                    data = zin.read(name)
                    if name.lower().endswith(TEXT_EXTS):
                        html = data.decode("utf-8", "replace")
                        data = scrub_html(html, regex, counter, token).encode("utf-8")
                    compress = (
                        zipfile.ZIP_STORED
                        if name == "mimetype"
                        else zipfile.ZIP_DEFLATED
                    )
                    zout.writestr(name, data, compress_type=compress)

    return counter, out_path


def print_report(in_path, counter, out_path):
    total = sum(counter.values())
    print(f"\n{os.path.basename(in_path)} — {total} replacement(s)")
    if counter:
        width = max(len(w) for w in counter)
        for word, n in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0])):
            print(f"  {word.ljust(width)}  {n}")
    if out_path:
        print(f"  -> {os.path.basename(out_path)}")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Scrub swearing out of EPUB files.")
    ap.add_argument("epubs", nargs="+", help="EPUB file(s) to scrub")
    ap.add_argument("--wordlist", default=os.path.join(here, "swears.txt"))
    ap.add_argument("--report-only", action="store_true",
                    help="count occurrences only; write no output")
    ap.add_argument("--suffix", default="_clean",
                    help='output filename suffix (default: "_clean")')
    ap.add_argument("--token", default="CUSS",
                    help='replacement text for each swear (default: "CUSS")')
    args = ap.parse_args()

    regex = build_regex(load_wordlist(args.wordlist))

    for epub in args.epubs:
        if not os.path.isfile(epub):
            print(f"skip (not found): {epub}", file=sys.stderr)
            continue
        counter, out_path = process_epub(
            epub, regex, args.report_only, args.suffix, args.token)
        print_report(epub, counter, out_path)


if __name__ == "__main__":
    main()
