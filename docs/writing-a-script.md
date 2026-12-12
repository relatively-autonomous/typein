# Writing a script

A script is a plain UTF-8 text file. One non-blank line is one screen.

```
This is the first screen.
The main idea is simple.
... and it changes how we work.
```

## Normalisation

Before layout, every line is folded to ASCII:

| input | becomes |
|---|---|
| smart quotes `‘ ’ “ ”` | `' "` |
| em dash `—` / en dash `–` | `--` / `-` |
| ellipsis `…` | `...` |
| `*italics*` | `italics` |
| leading `- ` or `* ` (pasted bullets) | stripped |
| multiple spaces | one |
| non-ASCII characters | removed |

Trailing whitespace is collapsed. A line that normalises to nothing is skipped.
This means you can paste from a word processor and the video will render the
ASCII equivalents.

## Highlighting

`project.toml` names one phrase:

```toml
[text]
highlight = "main idea"
```

Every **unquoted** occurrence is coloured (yellow by default). Matching is
case-insensitive, so `Main idea` also matches. A mention wrapped in
quotes — `But "main idea" is…` — stays the default colour, which lets you
talk about the phrase without highlighting it.

The phrase is an **atomic wrap token**: a line break can never fall between its
words. A trailing punctuation mark is part of the same token, so `idea.`
stays with `main` and the highlight cannot silently disappear across a row.

Pick a phrase that is meaningful as a unit. Multi-word phrases work; the
wrapping and highlighting are tuned for a two-word phrase.

## Wrapping and the four-row rule

The screen is 12.4 world units wide at 34 px, which is 26 character cells. A
line is wrapped with a balanced minimum-raggedness algorithm, not a greedy fill,
so rows come out close to equal length. Aim for **1–3 rows**; four is the
practical maximum before a screen reads as a wall of text.

If a *single token* is longer than 26 characters it cannot wrap, and the whole
screen is scaled down to fit. `typein check` reports this as `scaled 1` or
higher. The fix is always to shorten the text — never accept the shrink. A
line whose words are individually long must be split across screens; no setting
will make an over-long token wrap.

Rows are left-aligned and vertically centred. There is no italics, no bold and
no inline colour other than the phrase; a line starting with `[` is rendered in
grey (`#888888`) so asides read as a different voice:

```
[Maybe this is where the real work is.]
```

## Cues

A line of the form `{{ ... }}` is not a screen; it is a cue. There are two
flavours:

**Insert cues** split the text into independent type-in pieces. The scene
module asserts the exact cue list and the number of text blocks:

```
... text before ...
{{ insert intro }}
... text after ...
```

Each piece is rendered as its own Manim scene, so a text edit rebuilds only the
piece it lands in. The clips between pieces are listed in `project.toml`.

**Diagram cues** ask for an animated board. The prose is normalised (lowercase,
whitespace collapsed) and matched to a registered implementation. An unmatched
cue is a hard error — never a silent skip — and `typein check` lists every
missing one. `{{3: ...}}` sets a minimum of 3 beats for that cue; the default
is 2.

Changing the wording of a diagram cue means updating its `@cue(...)` decorator
in the project's scene module (or in `typein/diagrams.py` for the built-ins).

## Chapters and the description

`chapters.txt`, next to the script:

```
# <line number in script.txt> <chapter title>
1 The question
6 A second angle
39 What changes
```

The number is the 1-based line of the script that **starts** the chapter. Line 1
is forced to `0:00`. `description.txt` holds the prose; the literal `{CHAPTERS}`
is replaced by the measured timestamp block.

YouTube ignores the whole chapter list if there are fewer than 3 chapters, if
the first is not `0:00`, or if any chapter is shorter than 10 seconds.
`python -m typein chapters` warns about all three.

## Before you render

```bash
python -m typein check projects/my-essay
```

Expect `scaled 0`, `rows max` ≤ 4, and the number of highlighted screens you
intended. For a cue project, expect `0 missing`. Everything else is a text edit,
not a render.
