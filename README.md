# ComfyUI Prompt Preset Selector

[English](README.md) | [日本語](README_ja.md)

A flexible ComfyUI node for selecting text presets from external files with advanced filtering capabilities. Perfect for managing camera angles, clothing descriptions, lighting setups, character databases, or any text-based presets.

![Prompt Preset Selector Workflow sample](./images/sample_workflow.webp)
![Prompt Preset Selector with Wildcard Workflow sample](./images/sample_workflow_wc.webp)
![Prompt Preset Selector (Multi-File, Wildcard)](./images/multi-file.webp)
![Prompt Preset Selector (Folder, Wildcard)](./images/folder.webp)

## 🆕 New in v1.5.0

### `__name__` Wildcards Can Now Reference YAML Keys

A plain `__name__` wildcard used to look up **only** a `.txt` file. It now also looks up a **YAML key** of the same name in the selected preset file (for the Multi-File and Folder nodes, in their merged YAML data) — the way ComfyUI-Impact-Pack wildcards work. Preset files written in Impact Pack style, whose entries reference each other with plain `__key__`, now expand as written:

```yaml
poses:
  - __standing__
standing:
  - standing, arms at sides
  - standing, hand on hip
```

**This is a behaviour change.** Before v1.5.0, a `__name__` with no matching `.txt` file stayed in the output as literal text. Now, if the selected YAML has a key with that name, the key's content is used instead. If you relied on passing `__name__` through to a later node (such as Impact Pack's own wildcard processing), check your workflows.

### New Widget: `wildcard_priority`

When a name exists **both** as a `.txt` file and as a YAML key, the new `wildcard_priority` widget on every wildcard-capable node decides which one wins:

- `file_first` (default): the `.txt` file wins; the YAML key is used when there is no file
- `yaml_first`: the YAML key wins; the file is used when there is no key

The setting is per node, so it is saved with each workflow. When both sources exist, a warning naming the file and the winning source is printed to the console (once per name and setting).

### Path-Style Key Resolution

Path-style names such as `__hair/color__` and `{__hair/color__}` now walk the YAML nesting segment by segment, so they always resolve within the branch you named. If the path cannot be resolved, the wildcard stays as literal text with a warning, instead of silently returning a same-named key from a different branch.

### Compatibility

- `wildcard_priority` is an optional widget placed after the v1.4.0 common widgets, so **saved workflows keep their widget values exactly as before**; the new widget simply takes its default (`file_first`). API-format prompts written before v1.5.0 also work unchanged.
- YAML files are re-read when they change (checked by modification time and size), so editing a preset YAML now also refreshes key lookups without restarting ComfyUI.

## 🆕 New in v1.4.0

### Keyword Output

Every node now has a **`keyword` output**: the keywords the selected preset actually matched, joined with `_`. AND mode gives all keywords (`front close-up` → `front_close-up`), OR mode gives the ones that matched (`front back` → `front` or `back`), and OFF mode gives an empty string. See [Keyword Output](#keyword-output-v140) for details.

`keyword` is added as the last output, so **existing workflow connections keep working**. The preset that gets selected is the same as before.

### Additional Text & Strength

Every node now has three extra widgets at the bottom: an ON/OFF switch, an **additional text** field appended to the preset, and a **strength** value that wraps the whole output as `(text:strength)`. See [Additional Text & Strength](#additional-text--strength-v140).

```
preset:           masterpiece, 1girl
additional_text:  smile (ON)
strength:         1.5
text output:      (masterpiece, 1girl, smile:1.5)
```

Wildcards (`__filename__`, `{A|B}`, `{__key__|__key__}`) can be used in the additional text as well.

The defaults (OFF / empty / 1.0) leave the output unchanged, so existing workflows behave exactly as before.

### Wildcard Fixes

`__filename__` wildcards that were silently left unexpanded now work:

- **Subfolders**: `__portrait/lighting__` (as documented in v1.3.0, but it didn't actually expand). `\` also works as a separator
- **Non-ASCII names**: `__髪型__` and other Japanese / Unicode file names
- **Impact Pack folder name**: the wildcards folder is found even when Impact Pack is installed as `comfyui-impact-pack` (lowercase, as the Registry / Manager may name it). Previously this broke on Linux / macOS
- **UTF-8 with BOM**: a `# comment` on the first line is now ignored (in preset files as well as wildcard files)
- **Indented comments**: `  # comment` in a wildcard file is treated as a comment, as it already was in preset files
- **Adjacent wildcards**: `__a____b__` is read as two wildcards

`__../xxx__` style names that point outside `presets` / `wildcards` are refused. Ordinary wildcards expand exactly as before.

## New in v1.3.0 — Subfolder Support

**The preset dropdown now reads subfolders.** Until v1.2.0 only files sitting directly inside the `presets` and `wildcards` folders appeared in the list. You can now organise presets into folders and pick them from the same dropdown:

```
presets/
├── camera_angles.txt          → "camera_angles.txt"
├── portrait/
│   ├── lighting.txt           → "portrait/lighting.txt"
│   └── expressions.yaml       → "portrait/expressions.yaml"
└── landscape/
    └── weather.txt            → "landscape/weather.txt"
```

The dropdown is also **sorted case-insensitively** now, with top-level files first and each subfolder grouped together. Previously the list was ordered by character code, which scattered uppercase, underscore and non-ASCII names in places that made them easy to miss.

**Existing workflows are unaffected.** Files directly inside `presets` are still listed and saved under their bare file name, exactly as before. Subfolders are opt-in — nothing changes until you create one.

If your `presets` or `wildcards` folder already contained subfolders, those files will now appear in the dropdown for the first time, so the list may be longer than you remember.

## Features

- 📁 **External File Management**: Store presets in `.txt`, `.yaml`, or `.yml` files
- 🌐 **Absolute Path Support**: Use files from anywhere on your system
- 📝 **Multiple YAML Formats**: Supports list, nested dict, and flat formats
- 🔍 **Advanced Keyword Filtering**: Include/exclude keywords with phrase support
- 🏷️ **Keyword Output**: Outputs the keywords the selected preset matched, in a form you can use directly in a file name
- 🎲 **Multiple Selection Modes**: Manual, Sequential, Sequential (continue), Random
- 🎰 **Wildcard Expansion**: Supports `{A|B|C}`, `__filename__`, and `{__key__|__key__}` syntax
- 🔀 **YAML Key Fallback**: Plain `__name__` wildcards can also reference YAML keys (Impact Pack style), with a per-node priority setting (v1.5.0)
- ➕ **Additional Text & Strength**: Append extra text and apply a weight to the whole output without editing the preset file
- 🔄 **ComfyUI-Impact-Pack Integration**: Compatible with wildcards folder
- 📝 **Easy Editing**: Edit presets with any text editor - no need to touch Python code
- 🗂️ **Multiple Preset Files**: Organize presets by category
- 🗃️ **Subfolder Support**: Group presets into folders and select them from the dropdown
- 🔀 **Multi-File Search**: Search across up to 3 files at once, each with its own on/off toggle
- 📂 **Folder Search**: Recursively search every preset file under a folder, with exclude patterns
- 💬 **Comment Support**: Add comments and empty lines in preset files for organization
- 🔄 **Dynamic Loading**: No ComfyUI restart needed when editing preset files

## Node Types

This extension provides four nodes:

### Prompt Preset Selector
Basic preset selection functionality. Use when wildcard expansion is not needed.

### Prompt Preset Selector (Wildcard)
Enhanced version with wildcard expansion support:
- `{A|B|C}` - Select one option from choices
- `__filename__` - Load a line from a file in the wildcards folder
- `{__key__|__key__}` - Select content from YAML keys (Impact Pack format)

### Prompt Preset Selector (Multi-File, Wildcard)
Searches up to 3 preset files at the same time, so you don't have to merge files with different formats by hand. Each file slot has its own on/off toggle, dropdown, and absolute path field. Full wildcard support.

### Prompt Preset Selector (Folder, Wildcard)
Recursively searches every `.txt` / `.yaml` / `.yml` file under a given folder, with optional exclude patterns. Full wildcard support.

## Installation

1. Navigate to your ComfyUI custom nodes directory:
```bash
cd ComfyUI/custom_nodes
```

2. Clone this repository:
```bash
git clone https://github.com/shin131002/ComfyUI-Prompt-Preset-Selector.git
```

3. (Optional) Install PyYAML if not already installed (for YAML support):
```bash
pip install pyyaml
```

Note: PyYAML is usually already installed in most environments. The node will display a warning if YAML files cannot be loaded.

4. Restart ComfyUI

## Usage

### Basic Usage

1. Add **"Prompt Preset Selector"** or **"Prompt Preset Selector (Wildcard)"** node to your workflow
2. **Option A**: Select a preset file from the dropdown (e.g., `camera_angles.txt`)
   **Option B**: Enter an absolute path in the `absolute_path` field (e.g., `/home/user/my_presets/styles.yaml`)
3. Choose an execution mode
4. Connect the `text` output to your prompt node

**Note**: If `absolute_path` is provided, it takes priority over the `preset_file` dropdown.

### File Locations

Preset files are loaded from the following locations (in priority order):

1. **Absolute path** - When specified in the `absolute_path` field
2. **presets folder** - `ComfyUI/custom_nodes/ComfyUI-Prompt-Preset-Selector/presets/`
3. **wildcards folder** - `ComfyUI/custom_nodes/ComfyUI-Impact-Pack/wildcards/` (when Impact Pack is installed)

The dropdown displays files from both the presets and wildcards folders (duplicates are excluded).

#### Subfolders

Both folders are scanned recursively. Files inside a subfolder appear in the dropdown as a path relative to that folder:

```
presets/portrait/lighting.txt   → shown as "portrait/lighting.txt"
presets/camera_angles.txt       → shown as "camera_angles.txt"
```

Entries are listed with top-level files first, then each subfolder's files grouped together, sorted without regard to case.

To reference a file inside a subfolder with `__filename__` wildcard syntax, include the folder in the name:

```
__portrait/lighting__
```

Adding a file does not require restarting ComfyUI — use **Refresh Node Definitions** (or press `R`) and the dropdown will be rebuilt.

### Using Absolute Paths

You can use preset files from anywhere on your system:

```
/home/user/presets/camera_angles.txt
/mnt/shared/prompts/styles.yaml
C:\Users\YourName\Documents\presets\lighting.yml  (Windows)
```

Supported file types: `.txt`, `.yaml`, `.yml`

### Multi-File and Folder Search

When presets are spread across several files with different formats, merging them into one file by hand is tedious. The Multi-File and Folder nodes search across multiple files at once instead.

Both nodes prefix every line with the file it came from, so the normal keyword search can narrow results down to a single file.

#### Prompt Preset Selector (Multi-File, Wildcard)

Three independent file slots. Each slot has:

| Field | Description |
|-------|-------------|
| `enabled{n}` | Turn the slot on/off without clearing its settings |
| `preset_file{n}` | Dropdown, same as the basic node |
| `absolute_path{n}` | Absolute path (takes priority over that slot's dropdown) |

Lines are prefixed with the file name:

```
colors.txt: red
colors.txt: blue
camera_angles.yaml: camera_angles:close_up: front view, low-angle shot
```

Narrow to one file by searching its prefix:

```
Keyword: colors.txt:
```

Presets are numbered in slot order (slot 1, then 2, then 3), and within each file in its original order. Disabling a slot removes its lines from the list entirely, which shifts the indices of later slots.

#### Prompt Preset Selector (Folder, Wildcard)

Loads every `.txt` / `.yaml` / `.yml` file under `folder_path`, including subfolders.

| Field | Description |
|-------|-------------|
| `folder_path` | Absolute path to the folder to search |
| `exclude_pattern` | Optional glob patterns, comma-separated |

Lines are prefixed with the path relative to `folder_path`, so identically named files in different subfolders don't collide:

```
colors.txt: red
sub/colors.txt: crimson
```

Files are loaded in alphabetical order of their relative path, so `preset_index` stays stable between runs.

##### exclude_pattern Syntax

**Basic rules**

- Separate multiple patterns with a **comma or a newline**. Surrounding whitespace is trimmed.
- Each pattern is matched using Python's `fnmatch`.
- Every pattern is tested against **both** the path relative to `folder_path` **and** the bare file name. A match on either one excludes the file.
- Matching is a **full match, not a substring match**. `backup` on its own matches nothing — write `*backup*`.
- Leaving the field empty excludes nothing.

**Supported wildcards**

| Symbol | Meaning |
|--------|---------|
| `*` | Zero or more characters (**including `/`**) |
| `?` | Exactly one character |
| `[abc]` | Any one character inside the brackets |
| `[!abc]` | Any one character *not* inside the brackets |

**Examples**

Given this folder:

```
a.txt
b_backup.txt
notes.yaml
tmp_draft.txt
sub/a.txt
sub/deep/c.txt
Backup/old.txt
```

| Pattern | Files excluded |
|---------|----------------|
| `sub/*` | `sub/a.txt`, `sub/deep/c.txt` (the whole subtree) |
| `sub` | Nothing — a bare folder name never matches |
| `*_backup*` | `b_backup.txt` |
| `tmp_*, *_backup*` | `tmp_draft.txt`, `b_backup.txt` |
| `*.yaml` | `notes.yaml` |
| `sub/a.txt` | `sub/a.txt` only |
| `*/deep/*` | `sub/deep/c.txt` |
| `?.txt` | `a.txt`, `sub/a.txt`, `sub/deep/c.txt` |

**⚠️ Three things to watch for**

**1. `*` crosses `/`.**
`*.txt` excludes `sub/deep/c.txt` as well as the top-level files — unlike a normal shell glob, where `*` stops at a directory separator. There is currently no way to exclude only the `.txt` files sitting directly inside `folder_path`.

**2. File names are matched too, so same-named files are caught together.**
`a.txt` also excludes `sub/a.txt`. Excluding *only* the top-level `a.txt` is not possible, because its relative path and its file name are the same string. To target just the one in the subfolder, write the full relative path: `sub/a.txt`.

**3. Case sensitivity follows the operating system.**
`fnmatch` respects platform conventions, so `backup/*` does **not** match `Backup/old.txt` on Linux/macOS, but **does** on Windows. Worth remembering if you share a workflow across a dual-boot setup.

**Common patterns**

```
*_backup*, *_bak*   → Backup files
tmp_*, *_wip*       → Drafts and work in progress
_archive/*          → An entire archive folder
*.yml               → A single extension, at every level
```

#### Cross-File YAML Key References

In both nodes, `{__key__|__key__}` searches keys across **all** loaded files, so keys defined in separate YAML files can reference each other:

```yaml
# heroes.yaml
heroes:
  - superman, red cape, blue suit

# sidekicks.yaml
sidekicks:
  - robin, red vest, yellow cape

# characters.yaml
characters:
  all:
    - {__heroes__|__sidekicks__}
```

Selecting `all` picks from either file. If the same top-level key exists in more than one file, the file loaded later wins.

#### When Nothing is Selected

If no source is active (all slots disabled, folder empty or missing, or no preset matches the keyword), the node outputs an empty string and the workflow continues normally. It does not raise an error or halt the queue. The reason is shown in `selected_info`.

### Wildcard Features (Wildcard Node Only)

#### enable_wildcard Parameter
- `true` (default): Expand wildcard syntax
- `false`: Output wildcard syntax as plain text

Generally, keeping it at `true` is recommended. If there's no wildcard syntax, it will output text normally.

#### Supported Wildcard Syntax

##### 1. Choice Expansion: `{A|B|C}`
```
{red|blue|green} dress
→ "red dress", "blue dress", or "green dress"
```

Supports nesting:
```
{red|{dark|light} blue} dress
→ "red dress", "dark blue dress", or "light blue dress"
```

##### 2. File Reference: `__filename__`
References content from `presets/colors.txt` or `wildcards/colors.txt`:
```
__colors__ dress
→ Expands to a random line from colors.txt
```

File search order:
1. `presets/colors.txt`
2. `wildcards/colors.txt` (if not found in presets)

If no matching `.txt` file exists, the name is then looked up as a **YAML key** in the selected preset file (the merged YAML data for the Multi-File and Folder nodes), Impact Pack style. A path-style name (`__hair/color__`) walks the YAML nesting segment by segment. When a name exists both as a file and as a YAML key, the node's `wildcard_priority` widget decides which wins (default: `file_first`). See [New in v1.5.0](#-new-in-v150).

Name rules:
- Write the name without `.txt`. The file lookup uses `.txt` files; the fallback lookup uses YAML keys
- Files in a subfolder: include the folder, `__portrait/lighting__` (`\` also works)
- Letters, digits, `_`, `-`, `.` and non-ASCII characters (e.g. Japanese) can be used. Spaces and other symbols cannot
- Names are case-sensitive on Linux / macOS
- `..` and drive letters are not allowed; wildcards only read from `presets` and `wildcards`
- Files must be UTF-8 (with or without BOM). Lines starting with `#` (leading spaces allowed) are comments

##### 3. YAML Key Selection: `{__key1__|__key2__}`
Select content from keys within a YAML file (Impact Pack format):

```yaml
characters:
  heroes:
    - superman, cape, blue suit
    - batman, dark costume, mask
  villains:
    - joker, purple suit, green hair
    - riddler, question mark, green suit
```

Usage example:
```
{__heroes__|__villains__}
→ Selects one item from either heroes or villains keys
```

Keys can also be written as paths: `{__characters/heroes__}` walks the nesting (`characters` → `heroes`) segment by segment. The plain form `__characters/heroes__` resolves the same way.

**Important**: This syntax references keys within the selected preset file.

#### Selection Mode and Wildcard Expansion

| selection_mode | Preset Selection | Wildcard Expansion |
|---|---|---|
| Manual | Uses preset_index | Random (seed-based) |
| Random | Random (seed-based) | Random (seed-based) |
| Sequential | Sequential from preset_index | Sequential |
| Sequential (continue) | Continues from last position | Sequential |

**Sequential expansion**: Uses wildcard options in order (next option on next execution)
**Random expansion**: Selects based on seed each time

### YAML File Formats

This node supports three YAML formats:

#### Format A: Presets List
```yaml
presets:
  - front view, low-angle shot, close-up
  - back view, low-angle shot, close-up
  - side view, eye-level shot, medium shot
```

#### Format B: Flat List
```yaml
- front view, low-angle shot, close-up
- back view, low-angle shot, close-up
- side view, eye-level shot, medium shot
```

#### Format C: Nested Dictionary
```yaml
camera_angles:
  close_up:
    - front view, low-angle shot, close-up
    - back view, low-angle shot, close-up
  wide_shot:
    - front view, high-angle shot, wide shot
    - back view, high-angle shot, wide shot

lighting:
  natural:
    - golden hour lighting, warm tones
    - overcast daylight, diffused light
  studio:
    - three-point lighting, neutral balance
```

**Important**: In Format C, key hierarchy is prepended to each preset:
- Becomes: `camera_angles:close_up: front view, low-angle shot, close-up`
- This allows searching by keys: `camera_angles:` or `close_up:` or `"camera angles":"close up"`
- Keys with spaces must use quotes in YAML: `"camera angles":`

All formats are automatically flattened into a single list of presets.

### Execution Modes

**Manual**
- Uses `preset_index` directly
- Good for testing specific presets

**Sequential**
- Starts from `preset_index`, increments each execution
- Resets to `preset_index` when workflow is reloaded

**Sequential (continue)**
- Continues from last position across executions
- Persists state until workflow is reloaded
- Useful for generating batches

**Random**
- Selects random preset based on `seed`
- Same seed = same result (reproducible)

### Keyword Filtering

Filter presets using powerful keyword search:

#### Basic Modes
- **OFF**: No filtering (use all presets)
- **AND**: Match ALL keywords
- **OR**: Match ANY keyword

#### Syntax

**Simple Keywords**:
```
front                → Lines containing "front"
front close-up       → AND: both "front" AND "close-up"
front, back          → OR: "front" OR "back"
```

**Phrase Search** (use double quotes):
```
"low-angle shot"     → Match exact phrase
front "eye-level"    → Combine phrase and word
```

**YAML Key Hierarchy Search**:

When using nested YAML dictionaries, keys are prepended to preset text:
```yaml
camera_angles:
  close_up:
    - front view, low-angle shot, close-up
```
Becomes: `camera_angles:close_up: front view, low-angle shot, close-up`

Search by keys:
```
camera_angles:              → All presets under camera_angles
close_up:                   → All presets with close_up key (any level)
camera_angles:close_up:     → Exact path (requires space as separator in AND mode)
"camera angles":            → Keys with spaces (use quotes)
"camera angles" "close up"  → Both keys present (AND mode)
```

**⚠️ Excluding Wildcard Choice Lines**:

When using nested YAML structures, wildcard choice lines (`{__key1__|__key2__}`) may match keyword searches:

```yaml
characters:
  all:
    - {__heroes__|__villains__}
  heroes:
    - superman, cape, blue suit
  villains:
    - joker, purple suit
```

Searching for "heroes" will also include the `all` line (because "heroes" appears in the wildcard).

**Solution**: Include the colon `:` in your search
```
Keyword: heroes:
```

This searches as a key hierarchy, excluding wildcard choice lines:
- ❌ `all: {...}` → No match (not in "heroes:" format)
- ✅ `heroes: superman, cape...` → Match

**Alternative**:
```
Keyword: heroes -all
```
Use exclusion keywords to explicitly exclude `all`.

**Exclusion** (use minus prefix):
```
front -wide          → Include "front", exclude "wide"
front -wide -medium  → Multiple exclusions
-wide -back          → Only exclusions (remove from all)
"front view" -"wide shot" → Phrase with exclusion
camera_angles: -wide_shot:  → Key filter + key exclusion
```

#### Filtering Rules
- Keywords are **case-insensitive**
- Exclusions use **OR logic** (exclude if ANY match)
- Exclusions apply **AFTER** inclusion filtering
- **Order doesn't matter**: `front -wide` = `-wide front`
- Delimiters: comma `,` or space
- **YAML dict keys are searchable**: Use `:` suffix for key matching (e.g., `close_up:`)
- **Spaces in keys**: Use double quotes (e.g., `"camera angles":`)

#### Examples

| Keyword | Mode | Result |
|---------|------|--------|
| `front close-up -wide` | AND | Has both "front" AND "close-up", but NOT "wide" |
| `front back -medium` | OR | Has "front" OR "back", but NOT "medium" |
| `"front view" -"wide shot"` | AND | Has phrase "front view", but NOT phrase "wide shot" |
| `-wide` | OFF | All lines except those with "wide" |
| `camera_angles:` | AND | All presets under camera_angles key (YAML) |
| `"close up":` | AND | All presets with "close up" key (YAML, spaces in key) |
| `lighting: -dramatic:` | AND | lighting key presets, excluding dramatic key |
| `heroes:` | AND | Only heroes key (excludes wildcard choice `{__heroes__|...}`) |

#### Keyword Output (v1.4.0)

Outputs the keywords the selected preset actually matched, joined with `_` (all nodes, last output).

| Keyword | Mode | Selected line | `keyword` output |
|---------|------|--------|--------|
| `front close-up` | AND | `front view, close-up` | `front_close-up` |
| `front back` | OR | `front view, close-up` | `front` |
| `front back` | OR | `back view, wide shot` | `back` |
| `"front view" close-up` | AND | `front view, close-up` | `front_view_close-up` |
| `front -wide` | AND | `front view, close-up` | `front` |
| `camera_angles:close_up:` | AND | `camera_angles:close_up: front view` | `camera_angles_close_up` |
| `front` | OFF | (any) | (empty) |

- Spaces inside a phrase also become `_`
- Exclude keywords (`-wide` etc.) are never output
- `:` in YAML key searches becomes `_`, and a trailing `:` is dropped (so the text works in a file name)
- In OR mode, if the selected line contains several of the keywords, all of them are joined in input order (e.g. `front_back`)
- Keywords are output with the case you typed (matching itself ignores case)
- In the Multi-File and Folder nodes, the file name at the start of each line (`angles.txt: ` etc.) is matched too
- Empty when `keyword_mode` is OFF, when there are no include keywords, or when no preset matched

### Additional Text & Strength (v1.4.0)

Three widgets at the bottom of every node:

| Parameter | Type | Description |
|-----------|------|-------------|
| `enable_additional_text` | Boolean | ON/OFF switch for `additional_text` (default: OFF) |
| `additional_text` | String (multiline) | Appended to the preset as `preset, additional_text` when ON |
| `strength` | Float | Wraps the whole output as `(text:strength)`. Default 1.0 = no change (range 0–10) |

Processing order: preset selection → wildcard expansion → additional text (with its own wildcards expanded) → strength.

**additional_text rules**
- Lines starting with `#` (leading spaces allowed) are comments and are ignored. A `#` in the middle of a line is kept as text
- Empty lines are ignored; the remaining lines are joined with `, `
- A trailing comma on the preset or on a line is removed first, so you never get `,,`
- If every line is a comment, nothing is appended
- Turning the switch OFF keeps the text in the field, so you can toggle it per run

**Wildcards in additional_text**
- `__filename__`, `{A|B|C}` and `{__key__|__key__}` are expanded with the same rules as the preset, following `enable_wildcard` and `selection_mode`
- Random picks use a seed derived from `seed`: reproducible with the same seed, but independent of the preset's own wildcards (so `{red|blue}` in both places doesn't always pick the same option)
- In Sequential modes the additional text's wildcards cycle on each run
- `{__key__|__key__}` looks up keys in the selected YAML preset file (Multi-File / Folder nodes: all loaded files)
- Comment lines are removed before expansion, so a commented-out wildcard has no effect
- The basic "Prompt Preset Selector" node does not expand wildcards, here or in presets

```
# memo: seasonal extras
smile,
  # blue sky   ← ignored
cherry blossoms
```
→ `masterpiece, 1girl, smile, cherry blossoms`

**strength rules**
- 1.0 leaves the output unchanged
- In ComfyUI's prompt syntax nested weights multiply, so weights already in the preset are scaled: `(red:1.2), dress` with strength 1.5 → red 1.8, dress 1.5
- Not applied when the output is empty

`selected_info` shows `[Additional text appended]` / `[Wildcards expanded in additional text]` / `[Strength: 1.5]` when they were applied. The `keyword` output is not affected.

### Creating Custom Presets

#### Text Files (.txt)

1. Navigate to the `presets` folder in this node's directory
2. Create a new `.txt` file (e.g., `my_presets.txt`)
3. Add your presets, one per line:

```txt
# This is a comment - it will be ignored

front view, low-angle shot, close-up
side view, eye-level shot, medium shot
back view, high-angle shot, wide shot

# Another section
overhead view, bird's-eye view, establishing shot
```

#### YAML Files (.yaml / .yml)

Create structured preset files with YAML:

```yaml
# Nested dictionary format
camera_angles:
  close_up:
    - front view, low-angle shot, close-up
    - side view, low-angle shot, close-up
  
  medium_shot:
    - front view, eye-level shot, medium shot
    - side view, eye-level shot, medium shot
```

Or use simple list format:

```yaml
presets:
  - front view, low-angle shot, close-up
  - side view, eye-level shot, medium shot
```

4. Refresh ComfyUI or restart
5. Your new preset file will appear in the dropdown

## Preset File Formats

### Text Files (.txt)
- **One preset per line**
- **Lines starting with `#` are comments** (ignored)
- **Empty lines are ignored**
- **UTF-8 encoding** supported (for international characters)

### YAML Files (.yaml, .yml)
- **Three supported formats**: presets list, flat list, nested dictionary
- **All formats are flattened** into a single preset list
- **Comments supported** using `#`
- **UTF-8 encoding** supported

## Node Parameters

### Prompt Preset Selector (Basic)

| Parameter | Type | Description |
|-----------|------|-------------|
| `preset_file` | Dropdown | Select which file to use from presets or wildcards directory |
| `absolute_path` | String | Optional: Absolute path to preset file (overrides preset_file) |
| `keyword` | String | Keywords for filtering (supports phrases and exclusions) |
| `keyword_mode` | Dropdown | Filter mode: OFF, AND, OR |
| `selection_mode` | Dropdown | How to select presets: Manual, Sequential, Sequential (continue), Random |
| `preset_index` | Integer | Starting index (0-based) for Manual/Sequential modes |
| `seed` | Integer | Random seed for reproducible random selection |

### Prompt Preset Selector (Wildcard)

All parameters from the basic version, plus:

| Parameter | Type | Description |
|-----------|------|-------------|
| `enable_wildcard` | Boolean | Enable/disable wildcard expansion (default: true) |
| `wildcard_priority` | Dropdown | For `__name__` existing as both a `.txt` file and a YAML key: `file_first` (default) or `yaml_first` (v1.5.0) |

### Prompt Preset Selector (Multi-File, Wildcard)

| Parameter | Type | Description |
|-----------|------|-------------|
| `enabled1` / `enabled2` / `enabled3` | Boolean | Turn each file slot on/off (default: true) |
| `preset_file1` / `preset_file2` / `preset_file3` | Dropdown | Select a file for each slot |
| `absolute_path1` / `absolute_path2` / `absolute_path3` | String | Optional: absolute path for each slot (overrides that slot's dropdown) |
| `keyword` | String | Keywords for filtering (applied to the combined list) |
| `keyword_mode` | Dropdown | Filter mode: OFF, AND, OR |
| `selection_mode` | Dropdown | Manual, Sequential, Sequential (continue), Random |
| `preset_index` | Integer | Starting index (0-based) in the combined list |
| `seed` | Integer | Random seed for reproducible random selection |
| `enable_wildcard` | Boolean | Enable/disable wildcard expansion (default: true) |
| `wildcard_priority` | Dropdown | For `__name__` existing as both a `.txt` file and a YAML key: `file_first` (default) or `yaml_first` (v1.5.0) |

### Prompt Preset Selector (Folder, Wildcard)

| Parameter | Type | Description |
|-----------|------|-------------|
| `folder_path` | String | Absolute path to the folder to search (subfolders included) |
| `exclude_pattern` | String | Optional: comma-separated glob patterns to skip (e.g. `*_backup*, tmp_*`) |
| `keyword` | String | Keywords for filtering (applied to the combined list) |
| `keyword_mode` | Dropdown | Filter mode: OFF, AND, OR |
| `selection_mode` | Dropdown | Manual, Sequential, Sequential (continue), Random |
| `preset_index` | Integer | Starting index (0-based) in the combined list |
| `seed` | Integer | Random seed for reproducible random selection |
| `enable_wildcard` | Boolean | Enable/disable wildcard expansion (default: true) |
| `wildcard_priority` | Dropdown | For `__name__` existing as both a `.txt` file and a YAML key: `file_first` (default) or `yaml_first` (v1.5.0) |

### Common Parameters (all nodes, v1.4.0)

| Parameter | Type | Description |
|-----------|------|-------------|
| `enable_additional_text` | Boolean | ON/OFF switch for `additional_text` (default: OFF) |
| `additional_text` | String | Appended to the output when ON. Lines starting with `#` are comments. Wildcards are expanded |
| `strength` | Float | Wraps the whole output as `(text:strength)`. Default 1.0 = no change |

See [Additional Text & Strength](#additional-text--strength-v140).

## Node Outputs

| Output | Type | Description |
|--------|------|-------------|
| `text` | STRING | The selected preset text (wildcards expanded, then additional text and strength applied) |
| `preset_list` | STRING | Numbered list of all available presets (for reference) |
| `selected_info` | STRING | Details about selection (index, mode, filter stats, wildcard expansion info) |
| `keyword` | STRING | The keywords the selected preset actually matched, joined with `_` (v1.4.0). See [Keyword Output](#keyword-output-v140) |

## Example Use Cases

### Wildcard Usage Examples

#### Dynamic Character Selection
```yaml
characters:
  all_characters:
    - {__heroes__|__villains__|__sidekicks__}
  heroes:
    - superman, red cape, blue suit
    - batman, dark costume, utility belt
  villains:
    - joker, purple suit, green hair
  sidekicks:
    - robin, red vest, yellow cape
```

Selecting `all_characters` will randomly choose from 3 categories, then select a character from that category.

#### Color and Style Combinations
Create `colors.txt` in the presets folder:
```txt
red
blue
green
yellow
```

Preset:
```
__colors__ {dress|suit|jacket}
→ "red dress", "blue suit", "green jacket", etc.
```

### Prompt Library Management

Save and reuse prompts from your successful generations with date-tagged keys:

```yaml
portraits:
  "girl_soft_lighting_20250115": masterpiece, best quality, 1girl, soft lighting, gentle smile, pastel colors, bokeh background, natural pose, detailed eyes, flowing hair
  "boy_dramatic_20250116": high contrast, 1boy, dramatic lighting, intense gaze, dark background, cinematic composition, sharp focus
  "fantasy_elf_20250117": fantasy art, elf girl, pointed ears, ethereal beauty, magic glow, forest background, detailed costume

landscapes:
  "sunset_beach_20250114": beautiful sunset, golden hour, ocean waves, dramatic sky, vibrant colors, peaceful atmosphere, photorealistic
  "cyberpunk_city_20250115": cyberpunk cityscape, neon lights, rain reflections, futuristic architecture, night scene, highly detailed

experimental:
  "abstract_colors_20250113": abstract art, vibrant colors, flowing shapes, dreamlike, artistic composition
```

**Usage examples**:
- `"girl_soft_lighting_20250115":` → Recall specific prompt in full
- `portraits:` + Sequential → Try portrait prompts one by one
- `portraits:` + Random → Randomly select from past portrait works
- `lighting -dramatic` → Prompts containing "lighting" but not "dramatic"

**Benefits**:
- ✅ Record successful prompts with dates
- ✅ Easily generate variations with the same settings
- ✅ Review what worked well later
- ✅ Share good prompts with your team

Systematically manage your past successes and streamline your creative workflow!

### Camera Angle Variations
Generate systematic camera angle variations with filtering:
```
Keyword: "close-up" -back
Mode: Sequential
→ Cycles through all close-up shots except back views
```

### Anime Character Database
Organize character prompts by series:
```yaml
anime:
  shonen:
    - luffy, straw hat, scar under eye, determined expression
    - naruto, blonde hair, whisker marks, orange jacket
    - goku, spiky black hair, orange gi, martial arts pose
  seinen:
    - spike spiegel, green hair, brown suit, cigarette
    - guts, black armor, huge sword, intense gaze
  slice_of_life:
    - yui hirasawa, brown hair, school uniform, guitar
```

**Search examples**:
- `anime:` → All anime characters
- `shonen:` → Only shonen characters
- `shonen: -naruto` → Shonen characters except Naruto
- `blonde -naruto` → Blonde characters excluding Naruto
- `"slice_of_life":` → Slice of life characters only

This is perfect for managing large character databases where you want to randomly select from specific categories!

### YAML-based Style Library
Organize complex style hierarchies:
```yaml
styles:
  anime:
    - vibrant colors, bold outlines, expressive eyes
    - pastel tones, soft shading, cute aesthetic
  
  realistic:
    - photographic quality, detailed textures
    - high dynamic range, natural lighting
  
  artistic:
    - watercolor effect, soft edges, dreamy atmosphere
    - oil painting style, thick brushstrokes, rich colors
```

### Absolute Path for Shared Presets
Use team-shared preset files:
```
absolute_path: /mnt/shared/company_presets/brand_styles.yaml
keyword: professional
→ Access centralized preset library
```

### LoRA Combinations
```txt
<lora:style1:0.8>, anime style, vibrant colors
<lora:style2:1.0>, realistic, detailed
<lora:style3:0.9>, watercolor, soft edges
```

**Note**: This node outputs LoRA syntax as plain text. To actually load and apply LoRAs, connect the output to a LoRA-compatible node that can parse the `<lora:name:weight>` syntax. The node itself does not process LoRA syntax—it simply provides the text for downstream nodes to handle.

## Tips

### Using preset_list Output
Connect `preset_list` to a display node to see all available presets with their indices. Useful for:
- Checking which presets match your keywords
- Finding the right `preset_index` value
- Verifying filter results

### Using selected_info Output
Shows execution details like:
```
Selected: 5: front view, eye-level shot, close-up
Mode: Sequential (continue)
Filtered: 24/96 presets
[Wildcards expanded: sequential]
```

### Batch Generation
Use Sequential (continue) mode with keyword filtering:
1. Set keyword filter (e.g., `"close-up" -back`)
2. Choose Sequential (continue) mode
3. Queue multiple generations
→ Each generation uses the next matching preset

### Reproducible Results
For random selection:
1. Use Random mode
2. Note the seed value when you get good results
3. Use the same seed to reproduce exactly

### Wildcard Tips
- Keep `enable_wildcard=true` recommended (no effect if no wildcard syntax exists)
- Sequential mode expands wildcards sequentially too
- `{__key__|__key__}` references keys within the same YAML file (in the Multi-File and Folder nodes, it searches across all loaded files)
- `__filename__` searches both presets and wildcards folders
- Wildcards work in the additional text too — handy for keeping the preset fixed and randomising only what you add

### Multi-File and Folder Tips
- Use the `enabled{n}` toggles to A/B test file combinations without retyping paths
- Search a prefix (`colors.txt:`, `sub/`) to scope results to one file or subfolder
- Keep `exclude_pattern` in mind when a folder holds backups, drafts, or notes you don't want in the pool
- Because indices are assigned after filtering, changing which files are active shifts `preset_index` results — use keyword scoping if you need stable indices

## Troubleshooting

**Q: Empty dropdown for presets?**
A: This node uses an integer `preset_index` instead of a text dropdown. Use the `preset_list` output to see available presets.

**Q: Keywords not working?**
A: Make sure `keyword_mode` is set to AND or OR, not OFF. Check that keywords match actual text in your preset file.

**Q: Sequential (continue) mode not continuing?**
A: This mode resets when you reload the workflow. State persists only during active workflow execution.

**Q: Exclusions not working?**
A: Make sure you're using the minus prefix: `-wide` not `- wide`. No space after the minus.

**Q: YAML file not loading?**
A: Ensure PyYAML is installed: `pip install pyyaml`. Check that your YAML syntax is valid. The node supports three formats (see YAML File Formats section).

**Q: Absolute path not working?**
A: 
- Check the file exists at the specified path
- Use forward slashes `/` even on Windows (or escaped backslashes `\\`)
- Ensure file has supported extension: `.txt`, `.yaml`, or `.yml`
- Verify you have read permissions for the file

**Q: Wildcards not expanding?**
A: 
- Check that `enable_wildcard` is set to `true`
- Make sure you're using a wildcard-capable node (the basic "Prompt Preset Selector" does not expand wildcards)
- For `__filename__`, verify the file exists in presets or wildcards folder
- For `{__key__|__key__}`, verify the keys exist in the selected YAML file
- Check the ComfyUI console: `Wildcard file not found` or `Error reading wildcard file` means the file was not found or could not be read; no message at all means the name itself was not recognised (spaces or unsupported symbols)
- For a file in a subfolder, include the folder: `__portrait/lighting__`
- Save the file as UTF-8. Shift-JIS (CP932) or UTF-16 files cannot be read
- The name is case-sensitive on Linux / macOS: `__Colors__` does not find `colors.txt`
- Only `.txt` files are used for `__filename__`; a `.yaml` with the same name is not
- Files next to a preset loaded via `absolute_path` are not searched; put wildcard files in `presets` or `wildcards`

**Q: The additional text or strength isn't applied?**
A: Check that `enable_additional_text` is ON and that the field has at least one line not starting with `#`. Strength is only applied when it isn't 1.0 and the output isn't empty. `selected_info` shows what was applied.

**Q: Wildcard choice lines included in filter results?**
A: Include the colon `:` in your keyword search. For example, searching for `heroes` will also match `{__heroes__|...}`, but searching for `heroes:` will only match actual key hierarchies and exclude wildcard choice lines.

**Q: A newly added preset file isn't in the dropdown?**
A: The list is rebuilt whenever ComfyUI fetches node definitions, so a restart isn't needed — use **Refresh Node Definitions** (or press `R`). If it still doesn't appear, check that the extension is `.txt`, `.yaml` or `.yml`, and remember the list is sorted with top-level files first and subfolders grouped after them, so a file in a subfolder won't sit next to the others.

**Q: Nothing generated / empty prompt from the Multi-File or Folder node?**
A: Check `selected_info`. These nodes intentionally output an empty string (rather than erroring) when no source is active, so the workflow keeps running. Common causes: all `enabled{n}` toggles are off, `folder_path` doesn't exist, `exclude_pattern` matched everything, or the keyword filtered out all presets.

**Q: Folder node not finding files in subfolders?**
A: Subfolders are searched recursively by default. Verify the files use a supported extension (`.txt`, `.yaml`, `.yml`) and that `exclude_pattern` isn't matching them — patterns are tested against both the relative path and the file name.

**Q: preset_index points to a different preset than before?**
A: Indices are assigned to the combined, filtered list. Enabling/disabling a slot, adding a file to the folder, or changing the keyword all shift the numbering. Scope with a keyword prefix (e.g. `colors.txt:`) for more stable results.

**Q: Two files have the same name in the Folder node?**
A: Prefixes use the path relative to `folder_path`, so `colors.txt` and `sub/colors.txt` stay distinct. In the Multi-File node prefixes are file names only, so same-named files in different folders will share a prefix.

**Q: YAML nested dict returns wrong order?**
A: Python dictionaries maintain insertion order (Python 3.7+), but the flattening process extracts all values. The order depends on YAML structure traversal.

## Disclaimer and Support Policy

### Disclaimer

- This node is provided **without technical support**
- No warranty for functionality
- No guarantee of compatibility with future ComfyUI updates
- Bug reports and feature requests may not be addressed
- Use at your own risk

### Support Status

- ❌ No individual support via issues or email
- ❌ No guarantee of bug fixes or feature additions
- ✅ Code is open source - feel free to fork and modify
- ✅ Community discussions welcome (no promise of response)

### Reporting Issues

While support is not guaranteed, you may:
1. Check existing issues in the repository
2. Review this README and troubleshooting section
3. Open an issue (may not be addressed)
4. Fork and fix it yourself

## License

MIT License - feel free to use, modify, and distribute as needed.
