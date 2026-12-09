# Credits and third-party licences

## Music

The example projects were cut to these tracks. **The audio files are not in
this repository**; the `project.toml` of each project names the file it expects
in `media/audios/`.

- **"Investigations"** — Kevin MacLeod (incompetech.com), licensed under
  Creative Commons: By Attribution 4.0.
  <http://creativecommons.org/licenses/by/4.0/>
  Used by `legal-semantics` and `demo2` (the same bed, 95 BPM).
- **"RetroFuture-Clean"** — via chosic.com. Used by `faith-in-a-box` at its
  native tempo (91 BPM beat / 182 BPM pulse). Check the track's own licence
  before redistributing it.

Attribution belongs in the video description; `projects/legal-semantics/description.txt`
keeps the required credit in its template.

## Fonts

| font | licence | file |
|---|---|---|
| Press Start 2P | SIL Open Font License 1.1 | `fonts/PressStart2P-OFL.txt` |
| Pixelify Sans | SIL Open Font License 1.1 | `fonts/PixelifySans-OFL.txt` |
| DejaVu Sans Mono | Bitstream Vera / public-domain additions | `fonts/DejaVu-license.txt` |

## Vendored libraries (`vendor/`)

Bundled unmodified so the engine runs without network access. All are MIT or
BSD licensed; the licence text ships next to each package.

| package | version | licence |
|---|---|---|
| asciimatics | 1.15.0 | Apache 2.0 |
| pyfiglet | 1.0.4 | MIT |
| wcwidth | 0.9.6 | MIT |
| terminaltexteffects | 0.15.0 | MIT |

Manim Community, NumPy, Pillow and ffmpeg are installed separately (see
`requirements.txt`) and keep their own licences.

## Videos

The example videos are the copyright of their author and are linked, not
redistributed, by this repository.
