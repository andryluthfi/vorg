# Naming Standard & Strict Guard

The organizer produces a **strict, predictable** layout. A file is moved into the
clean library **only** if its computed path matches the standard exactly; otherwise
it is redirected to `_Unknown` (with `skip_reason = "bad-format"`) so the library
never gets polluted.

## Output format

### Movie
```
Movie/{Title} ({Year})/{Title} ({Year}).ext
Movie/{Title} ({Year})/{Title} ({Year}).{lang}.srt      # subtitles
```
Example: `Movie/Avatar (2009)/Avatar (2009).mkv`

### TV Show
```
TV Show/{Show}/Season {N}/{Show} - S{NN}E{NN} - {Episode Title}.ext
```
- Season/episode numbers are zero-padded to 2 digits (`S01E03`).
- Multi-episode files use `S04E01-E02`.
- If the episode title is missing or `Unknown`, it is **dropped**:
  `The Mentalist - S01E03.mkv`.

Example: `TV Show/The Mentalist/Season 1/The Mentalist - S01E03 - Terminator.mkv`

### Anime
Same as TV Show, under the `Anime/` root:
```
Anime/{Show}/Season {N}/{Show} - S{NN}E{NN} - {Episode Title}.ext
```

### JAV
```
JAV/{Artist} - {Code} - {Title}/{Artist} - {Code} - {Title}.ext
JAV/{Artist} - {Code} - {Title}/{Artist} - {Code} - {Title}.jpg   # cover
```
Titles are capped to keep the full path under the Windows 260-character limit.

## The strict guard

Implemented by `MediaOrganizer._dest_matches_standard()` and enforced via
`_guarded_dest()`. For a computed destination to be accepted it must:

1. **Live under the correct root** for its media type (`movies`, `tv_shows`,
   `anime`, `jav`). A TV file whose path resolves under the Movie root is rejected.
2. **Have the correct folder depth**:
   - Movie → `{Title (Year)}/{file}` (2 levels).
   - TV / Anime → `{Show}/Season {N}/{file}` (3 levels), and the middle folder must
     match `Season \d+`.
3. **Have a correctly formatted filename**:
   - Movie → filename starts with the `{Title} ({Year})` folder name.
   - TV / Anime → filename matches `{Show} - S\d\dE\d\d...`.

If any check fails, the move into the clean library is refused and the file goes to
`_Unknown` instead. This is what guarantees the library stays "perfectly clean".

## Examples

| Path | Result |
|------|--------|
| `TV Show/The Mentalist/Season 1/The Mentalist - S01E03 - Terminator.mkv` | ✅ accepted |
| `TV Show/The Mentalist/The Mentalist - S01E03.mkv` | ❌ no `Season` folder |
| `TV Show/The Mentalist/Season 1/The Mentalist - Season 1 Episode 3 - X.mkv` | ❌ old format |
| `Movie/Avatar/Avatar.mkv` | ❌ folder missing `(Year)` |
| `Movie/Avatar (2009)/random.mkv` | ❌ filename ≠ folder |

These exact cases are locked down by the regression tests in `tests/`.
