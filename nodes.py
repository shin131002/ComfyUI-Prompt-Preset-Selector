"""
Prompt Preset Selector Node for ComfyUI (Enhanced Version)
Allows selection of text presets from external .txt and .yaml files with:
- Sequential and random selection modes
- Keyword filtering with AND/OR/phrase search
- Preset list display for easy reference
- Absolute path support
- Wildcard expansion support
- Image selection support
"""

import os
import random
import re
from pathlib import Path
import torch
import numpy as np
from PIL import Image

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False
    print("[Prompt Preset Selector] Warning: PyYAML not installed. YAML support disabled.")
    print("  Install with: pip install pyyaml --break-system-packages")


# Text files are read as utf-8-sig: identical to utf-8 for files without a
# BOM, and strips the BOM that some Windows editors add, which otherwise
# sticks to the first line (a "# comment" there stopped being a comment).
TEXT_ENCODING = 'utf-8-sig'

# Only these files hold YAML structure ({__key__|__key__} keys, [image]
# folders). A .txt preset used to be parsed as YAML too, which printed a
# parse error on every run when a line started with "{" (e.g. "{red|blue}").
YAML_SUFFIXES = ('.yaml', '.yml')

# Image node syntax: a YAML key "heroes[hero_poses]" links its presets to
# the images/hero_poses folder. The part in brackets is not part of the
# key's name, so {__heroes__} must still find it.
IMAGE_FOLDER_SUFFIX = re.compile(r'^(.+?)\[(.+?)\]$')


def yaml_key_name(key):
    """YAML key without its [image_folder] suffix: "heroes[poses]" -> "heroes"."""
    key = str(key)
    match = IMAGE_FOLDER_SUFFIX.match(key)
    return match.group(1).strip() if match else key


# __name__ file wildcards. \w is Unicode-aware, so Japanese names work;
# "/" (or "\\") selects a subfolder: __portrait/lighting__.
# Non-greedy so that __a____b__ is read as two wildcards, not one.
FILE_WILDCARD_PATTERN = re.compile(r'__([\w\-./\\]+?)__')


# Priority options for plain __name__ wildcards whose name exists both as
# a .txt file and as a YAML key. Selectable per node through the
# wildcard_priority widget; "file_first" is the default so existing
# file-based setups keep their behaviour.
WILDCARD_PRIORITIES = ("file_first", "yaml_first")


def find_impact_wildcard_dir(base_dir):
    """
    Locate ComfyUI-Impact-Pack/wildcards next to this node's folder.

    The folder name depends on how Impact Pack was installed: a git clone
    gives "ComfyUI-Impact-Pack", the ComfyUI Registry / Manager can give
    "comfyui-impact-pack". Matching it case-insensitively keeps Linux and
    macOS working (Windows already ignored case).
    """
    custom_nodes = Path(base_dir).resolve().parent
    exact = custom_nodes / "ComfyUI-Impact-Pack" / "wildcards"
    if exact.is_dir():
        return exact
    try:
        for d in sorted(custom_nodes.iterdir()):
            if d.is_dir() and d.name.lower() == "comfyui-impact-pack" and (d / "wildcards").is_dir():
                return d / "wildcards"
    except OSError:
        pass
    return None


class PromptPresetSelector:
    """
    Enhanced preset selector with keyword filtering and multiple selection modes
    """
    
    # Class variable to store continuation state across executions
    _continue_state = {}
    
    def __init__(self):
        self.preset_dir = Path(__file__).parent / "presets"
        self.preset_dir.mkdir(exist_ok=True)
    
    @classmethod
    def INPUT_TYPES(cls):
        instance = cls()
        preset_files = instance.get_preset_files()
        
        if not preset_files:
            preset_files = ["(No preset files found)"]
        
        return {
            "required": {
                "preset_file": (preset_files,),
                "absolute_path": ("STRING", {"default": "", "multiline": False, "placeholder": "Optional: /absolute/path/to/file.txt or .yaml"}),
                "keyword": ("STRING", {"default": "", "multiline": False}),
                "keyword_mode": (["OFF", "AND", "OR"], {"default": "OFF"}),
                "selection_mode": (["Manual", "Sequential", "Sequential (continue)", "Random"], {"default": "Manual"}),
                "preset_index": ("INT", {"default": 0, "min": 0, "max": 9999, "step": 1}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
            }
        }
    
    # keyword (v1.4.0) is appended last: saved workflows link outputs by slot index
    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("text", "preset_list", "selected_info", "keyword")
    FUNCTION = "select_preset"
    CATEGORY = "text"
    OUTPUT_NODE = False
    
    @classmethod
    def IS_CHANGED(cls, preset_file, absolute_path, keyword, keyword_mode, selection_mode, preset_index, seed):
        return f"{preset_file}_{absolute_path}_{keyword}_{keyword_mode}_{selection_mode}_{preset_index}_{seed}"
    
    @staticmethod
    def _dropdown_sort_key(rel_path):
        """
        Sort key for the preset dropdown.

        Groups top-level files first, then each subfolder's files together,
        and ignores case so that "Zebra.txt" doesn't jump above "apple.txt".
        Plain sorted() uses code points, which scatters uppercase, underscore
        and non-ASCII names and makes long lists hard to scan.
        """
        parts = rel_path.split('/')
        folder = '/'.join(parts[:-1]).lower()
        return (folder, parts[-1].lower())

    def _scan_preset_dir(self, directory):
        """
        Recursively collect .txt/.yaml/.yml files under a directory,
        returned as paths relative to it (POSIX separators).

        Files directly inside the directory keep their bare file name, so
        preset_file values saved in existing workflows still resolve.
        """
        found = []
        if not directory or not directory.exists():
            return found
        for pattern in ["*.txt", "*.yaml", "*.yml"]:
            for f in directory.rglob(pattern):
                try:
                    found.append(f.relative_to(directory).as_posix())
                except ValueError:
                    found.append(f.name)
        return found

    def get_preset_files(self):
        """Get list of .txt, .yaml, .yml files from both presets and wildcards directories"""
        try:
            files = []
            
            # 1. Get files from presets directory (including subfolders)
            files.extend(self._scan_preset_dir(self.preset_dir))
            
            # 2. Get files from Impact Pack wildcards directory (if exists)
            wildcard_dir = self._get_wildcard_dir()
            for wf in self._scan_preset_dir(wildcard_dir):
                # Add files that don't already exist in presets (avoid duplicates)
                if wf not in files:
                    files.append(wf)
            
            return sorted(files, key=self._dropdown_sort_key) if files else []
        except Exception as e:
            print(f"[Prompt Preset Selector] Error reading preset directories: {e}")
            return []
    
    def _get_wildcard_dir(self):
        """Get the wildcard directory path (for Impact Pack compatibility)"""
        try:
            return find_impact_wildcard_dir(Path(__file__).parent)
        except Exception:
            return None
    
    def load_preset_lines(self, preset_file):
        """
        Load lines from preset file, filtering out comments and empty lines
        Supports .txt, .yaml, .yml files
        
        Searches in:
        1. Absolute path (if provided)
        2. presets directory
        3. wildcards directory (Impact Pack compatibility)
        
        Returns list of strings
        - For .txt files: plain text lines
        - For .yaml files: may include "key1:key2: text" format for nested dicts
        
        Args:
            preset_file: Either a filename (str) or Path object
        """
        try:
            # Handle both relative (from presets dir) and absolute paths
            if isinstance(preset_file, str):
                if os.path.isabs(preset_file):
                    file_path = Path(preset_file)
                else:
                    # Try presets directory first
                    file_path = self.preset_dir / preset_file
                    
                    # If not found, try wildcards directory
                    if not file_path.exists():
                        wildcard_dir = self._get_wildcard_dir()
                        if wildcard_dir:
                            wildcard_path = wildcard_dir / preset_file
                            if wildcard_path.exists():
                                file_path = wildcard_path
            else:
                file_path = preset_file
            
            if not file_path.exists():
                print(f"[Prompt Preset Selector] Warning: Preset file not found: {file_path}")
                return []
            
            suffix = file_path.suffix.lower()
            
            # Handle YAML files
            if suffix in ['.yaml', '.yml']:
                if not YAML_AVAILABLE:
                    print(f"[Prompt Preset Selector] Error: PyYAML not installed. Cannot load {file_path.name}")
                    return []
                
                return self.load_yaml_presets(file_path)
            
            # Handle TXT files
            elif suffix == '.txt':
                with open(file_path, 'r', encoding=TEXT_ENCODING) as f:
                    lines = []
                    for line in f:
                        stripped = line.strip()
                        if stripped and not stripped.startswith('#'):
                            lines.append(stripped)
                    return lines
            
            else:
                print(f"[Prompt Preset Selector] Warning: Unsupported file format: {suffix}")
                return []
                
        except Exception as e:
            print(f"[Prompt Preset Selector] Error loading preset file {preset_file}: {e}")
            return []
    
    def load_yaml_presets(self, file_path):
        """
        Load presets from YAML file, supporting multiple formats:
        - Format A: List under 'presets' key
        - Format B: Flat list at root
        - Format C: Nested dictionary structure (keys prepended to text)
        
        Returns list of strings (for dict format, includes "key1:key2: text" format)
        """
        try:
            with open(file_path, 'r', encoding=TEXT_ENCODING) as f:
                data = yaml.safe_load(f)
            
            if data is None:
                return []
            
            # Format A: {'presets': [...]}
            if isinstance(data, dict) and 'presets' in data:
                presets = data['presets']
                if isinstance(presets, list):
                    return [str(item) for item in presets if item]
            
            # Format B: Direct list [...]
            if isinstance(data, list):
                return [str(item) for item in data if item]
            
            # Format C: Nested dictionary structure
            if isinstance(data, dict):
                return self.flatten_yaml_dict(data)
            
            return []
            
        except Exception as e:
            print(f"[Prompt Preset Selector] Error parsing YAML: {e}")
            return []
    
    def flatten_yaml_dict(self, data, parent_keys=[]):
        """
        Recursively flatten nested dictionary into list of preset strings with key prefix
        Format: "key1:key2:key3: preset_text"
        
        Example:
            {'camera_angles': {'close_up': ['front view', 'back view']}}
            -> ['camera_angles:close_up: front view', 
                'camera_angles:close_up: back view']
        """
        lines = []
        
        if isinstance(data, dict):
            for key, value in data.items():
                current_keys = parent_keys + [key]
                
                if isinstance(value, list):
                    # List of presets - prepend key hierarchy
                    key_prefix = ":".join(current_keys) + ": "
                    for item in value:
                        if item:
                            lines.append(key_prefix + str(item))
                elif isinstance(value, dict):
                    # Nested dict, recurse with accumulated keys
                    lines.extend(self.flatten_yaml_dict(value, current_keys))
                elif isinstance(value, str):
                    # Single string value
                    key_prefix = ":".join(current_keys) + ": "
                    lines.append(key_prefix + value)
        
        return lines
    
    def parse_keywords(self, keyword_string):
        """
        Parse keyword string into phrases and individual keywords, including exclusions
        Examples:
          'front, "low-angle shot"' -> (['front', 'low-angle shot'], [])
          'front -wide -medium' -> (['front'], ['wide', 'medium'])
          '"front view" -"medium shot"' -> (['front view'], ['medium shot'])
        
        Returns: (include_keywords, exclude_keywords)
        """
        if not keyword_string.strip():
            return ([], [])
        
        include_keywords = []
        exclude_keywords = []
        
        # Match quoted phrases or individual words, with optional minus prefix
        pattern = r'(-?)"([^"]+)"|(-?)([^,\s]+)'
        matches = re.findall(pattern, keyword_string)
        
        for minus1, phrase, minus2, word in matches:
            is_exclude = (minus1 == '-' or minus2 == '-')
            
            if phrase:  # Quoted phrase
                keyword = phrase
            elif word:  # Individual word
                keyword = word
            else:
                continue
            
            if is_exclude:
                exclude_keywords.append(keyword)
            else:
                include_keywords.append(keyword)
        
        return (include_keywords, exclude_keywords)
    
    def filter_by_keywords(self, lines, include_keywords, exclude_keywords, mode):
        """
        Filter lines based on include/exclude keywords and mode (AND/OR)
        
        Process:
        1. Filter by include keywords (if any) using AND/OR mode
        2. Remove lines matching any exclude keyword (always applied)
        
        Returns:
            List of tuples: [(original_index, line_text), ...]
        """
        if not include_keywords and not exclude_keywords:
            return [(i, line) for i, line in enumerate(lines)]
        
        # Step 1: Apply inclusion filter
        if include_keywords and mode != "OFF":
            filtered = []
            for i, line in enumerate(lines):
                line_lower = line.lower()
                keyword_matches = [kw.lower() in line_lower for kw in include_keywords]
                
                if mode == "AND":
                    if all(keyword_matches):
                        filtered.append((i, line))
                elif mode == "OR":
                    if any(keyword_matches):
                        filtered.append((i, line))
        else:
            # No include keywords or mode is OFF, start with all lines
            filtered = [(i, line) for i, line in enumerate(lines)]
        
        # Step 2: Apply exclusion filter (always applied if exclusions exist)
        if exclude_keywords:
            result = []
            for i, line in filtered:
                line_lower = line.lower()
                # Exclude if line contains ANY of the exclude keywords
                has_exclude = any(kw.lower() in line_lower for kw in exclude_keywords)
                if not has_exclude:
                    result.append((i, line))
            return result
        
        return filtered
    
    def build_keyword_text(self, selected_line, include_keywords, mode):
        """
        Text for the `keyword` output: the include keywords the selected
        preset actually matched, joined with "_" (exclude keywords never
        appear). Matching uses the same line the filter saw, YAML key
        hierarchy / file prefix included.
        
          AND: all include keywords          front close-up -> front_close-up
          OR:  only the ones that hit        front back     -> front or back
          OFF: always empty
        
        Spaces, commas and colons inside a keyword also become "_" and are
        trimmed from the ends, so the text is safe in a file name:
          "front view" -> front_view,  camera_angles:close_up: -> camera_angles_close_up
        Case is kept as typed; duplicates are dropped.
        """
        if mode == "OFF" or not include_keywords or not selected_line:
            return ""
        line_lower = selected_line.lower()
        hits, seen = [], set()
        for kw in include_keywords:
            key = kw.lower()
            if key in seen:
                continue
            seen.add(key)
            if key in line_lower:
                label = re.sub(r'[\s,:]+', '_', kw).strip('_')
                if label:
                    hits.append(label)
        return "_".join(hits)
    
    def generate_preset_list(self, lines):
        """Generate numbered list of all presets"""
        if not lines:
            return "(No presets available)"
        
        result = []
        for i, line in enumerate(lines):
            result.append(f"{i}: {line}")
        return "\n".join(result)
    
    def strip_key_hierarchy(self, text):
        """
        Remove YAML key hierarchy prefix from preset text
        Examples:
          "camera_angles:close_up: front view" -> "front view"
          "lighting: golden hour" -> "golden hour"
          "no keys here" -> "no keys here"
        """
        # Find the last occurrence of ": " which separates keys from content
        # Keys are in format "key1:key2:key3: content"
        parts = text.split(': ', 1)
        if len(parts) == 2:
            # Check if the first part looks like key hierarchy (contains : or is single word)
            key_part = parts[0]
            if ':' in key_part or (key_part and not ' ' in key_part):
                # This looks like "key:" or "key1:key2:", return the content part
                return parts[1]
        
        # No key hierarchy found, return as-is
        return text
    
    def select_preset(self, preset_file, absolute_path, keyword, keyword_mode, selection_mode, preset_index, seed):
        """Main selection logic with support for absolute paths"""
        
        # Determine which file to use: absolute_path takes priority
        if absolute_path and absolute_path.strip():
            # Use absolute path
            file_to_load = absolute_path.strip()
            file_identifier = file_to_load  # For state key
            
            # Validate file exists
            if not os.path.exists(file_to_load):
                error_msg = f"Absolute path not found: {file_to_load}"
                print(f"[Prompt Preset Selector] Error: {error_msg}")
                return ("", "", error_msg, "")
            
            # Validate file extension
            if not file_to_load.lower().endswith(('.txt', '.yaml', '.yml')):
                error_msg = f"Unsupported file type. Use .txt, .yaml, or .yml: {file_to_load}"
                print(f"[Prompt Preset Selector] Error: {error_msg}")
                return ("", "", error_msg, "")
        else:
            # Use preset_file from dropdown
            if preset_file == "(No preset files found)":
                print("[Prompt Preset Selector] Warning: No preset files available")
                return ("", "(No preset files found)", "", "")
            
            file_to_load = preset_file
            file_identifier = preset_file
        
        # Load all presets (unfiltered)
        all_lines = self.load_preset_lines(file_to_load)
        if not all_lines:
            print(f"[Prompt Preset Selector] Warning: Preset file '{file_identifier}' is empty or failed to load")
            return ("", "(File is empty or failed to load)", "", "")
        
        # Generate full preset list (for reference)
        preset_list = self.generate_preset_list(all_lines)
        
        # Parse and apply keyword filtering
        include_keywords, exclude_keywords = self.parse_keywords(keyword)
        filtered_items = self.filter_by_keywords(all_lines, include_keywords, exclude_keywords, keyword_mode)
        
        # Check if filtering resulted in empty list
        if not filtered_items:
            warning = f"No presets match keywords: {keyword}"
            print(f"[Prompt Preset Selector] Warning: {warning}")
            return ("", preset_list, warning, "")
        
        # State key for Sequential (continue) mode
        state_key = f"{file_identifier}_{keyword}_{keyword_mode}"
        
        # Selection based on mode
        selected_text = ""
        selected_index = 0  # Index in filtered list
        original_index = 0  # Index in original list
        
        if selection_mode == "Manual":
            # Use preset_index directly on filtered list
            selected_index = preset_index % len(filtered_items)
            original_index, selected_text = filtered_items[selected_index]
            print(f"[Prompt Preset Selector] Manual: index={preset_index} -> {selected_text}")
        
        elif selection_mode == "Sequential":
            # Start from preset_index each time
            selected_index = preset_index % len(filtered_items)
            original_index, selected_text = filtered_items[selected_index]
            print(f"[Prompt Preset Selector] Sequential (from {preset_index}): index={selected_index} -> {selected_text}")
        
        elif selection_mode == "Sequential (continue)":
            # Continue from last position, or start from preset_index
            if state_key not in self._continue_state:
                self._continue_state[state_key] = preset_index % len(filtered_items)
            
            selected_index = self._continue_state[state_key]
            original_index, selected_text = filtered_items[selected_index]
            
            # Advance to next position for next execution
            self._continue_state[state_key] = (selected_index + 1) % len(filtered_items)
            print(f"[Prompt Preset Selector] Sequential (continue): index={selected_index} -> {selected_text}")
        
        elif selection_mode == "Random":
            # Random selection with seed
            random.seed(seed)
            selected_index = random.randint(0, len(filtered_items) - 1)
            original_index, selected_text = filtered_items[selected_index]
            print(f"[Prompt Preset Selector] Random (seed={seed}): index={selected_index} -> {selected_text}")
        
        # Info output shows selection details with ORIGINAL index
        info = f"Selected: {original_index}: {selected_text}\nMode: {selection_mode}\nFiltered: {len(filtered_items)}/{len(all_lines)} presets"
        
        # Strip key hierarchy from text output (for actual prompt use)
        # Keep full text with keys in preset_list and info (for reference)
        # Only YAML lines carry a key hierarchy. A .txt line such as
        # "style: watercolor" is preset text and is output as written
        # (it used to lose its "style: ").
        if Path(file_to_load).suffix.lower() in YAML_SUFFIXES:
            output_text = self.strip_key_hierarchy(selected_text)
        else:
            output_text = selected_text
        keyword_text = self.build_keyword_text(selected_text, include_keywords, keyword_mode)
        
        return (output_text, preset_list, info, keyword_text)


class PromptPresetSelectorWithWildcard(PromptPresetSelector):
    """
    Enhanced preset selector with wildcard expansion support
    Supports {A|B|C} syntax and __filename__ file references
    Also supports Impact Pack style {__key__|__key__} YAML key selection
    """
    
    # Default wildcard directory (shared with ComfyUI-Impact-Pack)
    DEFAULT_WILDCARD_DIR = "../ComfyUI-Impact-Pack/wildcards"
    
    # Class variable to track wildcard state for sequential mode
    _wildcard_state = {}

    # __name__ collisions already reported to the console, keyed by
    # (name, file path, priority, YAML source). Class-level so a
    # collision is announced once per process instead of on every run.
    _collision_warned_keys = set()

    def __init__(self):
        super().__init__()
        # Set up wildcard directory
        self.wildcard_dir = self._get_wildcard_dir()
        # Cache for YAML structure (for key-based wildcards)
        self._yaml_structure_cache = {}
        # Failed YAML loads, path -> (mtime_ns, size) stamp, so a
        # broken file is not re-read (and re-reported) for every
        # __name__ in one run
        self._yaml_load_failed = {}
    
    def _get_wildcard_dir(self):
        """Get the wildcard directory path"""
        base_dir = Path(__file__).parent
        wildcard_path = base_dir / self.DEFAULT_WILDCARD_DIR
        
        # Normalize path
        try:
            found = find_impact_wildcard_dir(base_dir)
            if found:
                return found
            else:
                print(f"[Wildcard Preset Selector] Warning: Wildcard directory not found: {wildcard_path.resolve()}")
                return None
        except Exception as e:
            print(f"[Wildcard Preset Selector] Error resolving wildcard path: {e}")
            return None
    
    def load_yaml_structure(self, file_path):
        """
        Load YAML file and preserve its structure for key-based wildcards
        Caches the structure for reuse
        """
        file_path_str = str(file_path)

        if not YAML_AVAILABLE or Path(file_path).suffix.lower() not in YAML_SUFFIXES:
            return None

        # Both caches are keyed by the file's (mtime_ns, size) stamp,
        # so editing the file invalidates success and failure alike.
        try:
            st = Path(file_path).stat()
            stamp = (st.st_mtime_ns, st.st_size)
        except OSError:
            stamp = None

        cached = self._yaml_structure_cache.get(file_path_str)
        if cached is not None and stamp is not None and cached[0] == stamp:
            return cached[1]

        if stamp is not None and self._yaml_load_failed.get(file_path_str) == stamp:
            # Already failed for this exact file version; stay quiet
            return None

        try:
            with open(file_path, 'r', encoding=TEXT_ENCODING) as f:
                data = yaml.safe_load(f)

            if data is None:
                self._yaml_load_failed[file_path_str] = stamp
                return None

            # Cache the structure together with its stamp
            self._yaml_structure_cache[file_path_str] = (stamp, data)
            self._yaml_load_failed.pop(file_path_str, None)
            return data

        except Exception as e:
            print(f"[Wildcard Preset Selector] Error loading YAML structure: {e}")
            self._yaml_load_failed[file_path_str] = stamp
            return None
    
    def get_yaml_key_content(self, yaml_data, key):
        """
        Get content from a YAML key - FIXED to handle nested structures
        Returns a list of items under that key, searching recursively
        """
        if not yaml_data or not isinstance(yaml_data, dict):
            return []
        
        # First try to find the key at this level: the exact key, then a
        # key that only differs by an [image_folder] suffix
        # ({__heroes__} -> "heroes[hero_poses]:")
        if key in yaml_data:
            return self._extract_content_from_value(yaml_data[key])
        for k, v in yaml_data.items():
            if yaml_key_name(k) == key:
                return self._extract_content_from_value(v)
        
        # If not found at this level, search recursively
        for k, v in yaml_data.items():
            if isinstance(v, dict):
                result = self.get_yaml_key_content(v, key)
                if result:
                    return result
        
        return []
    
    def _extract_content_from_value(self, content):
        """
        Extract content from a YAML value (list, dict, or string)
        Returns a flat list of strings
        """
        if isinstance(content, list):
            # Simple list - return as is
            return [str(item) for item in content if item]
        
        if isinstance(content, dict):
            # Dict - flatten all values recursively
            result = []
            for sub_key, sub_value in content.items():
                result.extend(self._extract_content_from_value(sub_value))
            return result
        
        # Single value
        return [str(content)] if content else []
    
    @classmethod
    def INPUT_TYPES(cls):
        instance = cls()
        preset_files = instance.get_preset_files()
        
        if not preset_files:
            preset_files = ["(No preset files found)"]
        
        return {
            "required": {
                "preset_file": (preset_files,),
                "absolute_path": ("STRING", {"default": "", "multiline": False, "placeholder": "Optional: /absolute/path/to/file.txt or .yaml"}),
                "keyword": ("STRING", {"default": "", "multiline": False}),
                "keyword_mode": (["OFF", "AND", "OR"], {"default": "OFF"}),
                "selection_mode": (["Manual", "Sequential", "Sequential (continue)", "Random"], {"default": "Manual"}),
                "preset_index": ("INT", {"default": 0, "min": 0, "max": 9999, "step": 1}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
                "enable_wildcard": ("BOOLEAN", {"default": True}),
            },
            # Optional on purpose: a required widget would be ordered
            # before the decorator's optional common options and shift
            # the positional widget values of saved workflows.
            "optional": {
                "wildcard_priority": (list(WILDCARD_PRIORITIES), {"default": "file_first"}),
            }
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("text", "preset_list", "selected_info", "keyword")
    FUNCTION = "select_preset_with_wildcard"
    CATEGORY = "text"
    
    @classmethod
    def IS_CHANGED(cls, preset_file, absolute_path, keyword, keyword_mode, selection_mode, preset_index, seed, enable_wildcard, wildcard_priority="file_first"):
        return f"{preset_file}_{absolute_path}_{keyword}_{keyword_mode}_{selection_mode}_{preset_index}_{seed}_{enable_wildcard}_{wildcard_priority}"
    
    def expand_wildcards(self, text, seed, selection_mode, state_key="", current_file=None, wildcard_priority="file_first"):
        """
        Expand wildcard syntax in text - FIXED to recursively expand
        - {A|B|C} -> choice from A, B, C (random or sequential)
        - __name__ -> line from wildcards/name.txt, falling back to a YAML
          key of the same name (Impact Pack style); wildcard_priority
          decides which source wins when both exist
        - {__key__|__key__} -> content from YAML keys in current file (Impact Pack style)
        - Supports nesting: {A|{B|C}}
        
        selection_mode determines behavior:
        - Sequential / Sequential (continue): cycle through options in order
        - Random / Manual: random selection based on seed
        """
        if not text:
            return text
        
        # Determine if we should use sequential selection
        is_sequential = selection_mode in ["Sequential", "Sequential (continue)"]
        
        if is_sequential:
            # For sequential mode, use state_key to track position
            if not hasattr(self, '_wildcard_state'):
                self._wildcard_state = {}
        else:
            # For random/manual mode, use seed
            random.seed(seed)
        
        # FIXED: Recursively expand wildcards until no more wildcards remain
        max_depth = 10  # Prevent infinite loops
        depth = 0

        while depth < max_depth:
            original_text = text
            
            # First, expand YAML key-based wildcards {__key__|__key__}
            text = self._expand_yaml_key_wildcards(text, is_sequential, state_key, current_file)
            
            # Process plain __name__ wildcards (file, with YAML key fallback)
            text = self._expand_plain_wildcards(text, is_sequential, state_key, current_file, wildcard_priority)
            
            # Process {A|B|C} wildcards with nesting support
            text = self._expand_choice_wildcards(text, is_sequential, state_key)
            
            # If nothing changed, we're done
            if text == original_text:
                break
            
            depth += 1
        
        if depth >= max_depth:
            print(f"[Wildcard Preset Selector] Warning: Maximum recursion depth reached")
        
        return text
    
    def _wildcard_yaml_data(self, current_file):
        """
        YAML structure used for key lookups (braced {__key__} wildcards
        and the YAML side of plain __name__ resolution).

        The base implementation loads the currently selected file.
        Multi-File / Folder nodes override this to return their merged
        YAML data instead.
        """
        if not current_file:
            return None
        return self.load_yaml_structure(current_file)

    def _expand_yaml_key_wildcards(self, text, is_sequential, state_key, current_file):
        """
        Expand Impact Pack style {__key__|__key__} wildcards
        Selects content from YAML keys in the current file
        """
        # Load YAML structure
        yaml_data = self._wildcard_yaml_data(current_file)
        if not yaml_data:
            return text
        
        # Pattern: {__key1__|__key2__|...}
        # Match {...} containing __key__ patterns
        pattern = r'\{(__[^}]+__(?:\|__[^}]+__)*)\}'
        
        def replace_yaml_key(match):
            keys_str = match.group(1)
            # Extract individual __key__ patterns
            # Support all characters except __, |, {, }
            keys = re.findall(r'__(.+?)__', keys_str)
            
            if not keys:
                return match.group(0)
            
            # Collect all possible choices from all keys. A path-style
            # key resolves by walking the YAML nesting first, exactly
            # like a plain __name__ wildcard, so both forms agree.
            all_choices = []
            for key in keys:
                key_content = []
                if '/' in key:
                    key_content = self._get_yaml_key_content_by_path(yaml_data, key) or []
                if not key_content:
                    key_content = self.get_yaml_key_content(yaml_data, key)
                all_choices.extend(key_content)
            
            if not all_choices:
                print(f"[Wildcard Preset Selector] Warning: No content found for YAML keys: {keys}")
                return match.group(0)
            
            # Select based on mode
            if is_sequential:
                # Sequential: cycle through all choices
                wc_state_key = f"{state_key}_yamlkey_{keys_str}"
                if wc_state_key not in self._wildcard_state:
                    self._wildcard_state[wc_state_key] = 0
                
                index = self._wildcard_state[wc_state_key] % len(all_choices)
                selected = all_choices[index]
                
                # Advance position
                self._wildcard_state[wc_state_key] = (index + 1) % len(all_choices)
                return selected
            else:
                # Random selection
                return random.choice(all_choices)
        
        return re.sub(pattern, replace_yaml_key, text)
    
    def _get_yaml_key_content_by_path(self, yaml_data, name):
        """
        Content for a path-style name such as "hair/color": walk the
        YAML nesting one segment at a time (each segment may match a
        key exactly or by its yaml_key_name form) and return the
        content under the final segment.

        The walk is tried from the top level first. When the first
        segment is not a top-level key (e.g. everything sits under
        one package key), every key with that name, in depth-first
        order, is tried as the anchor, and the first anchor from
        which the remaining segments fully resolve wins; the walk
        never continues into an unrelated branch.

        Returns the content list (possibly empty, when the path
        resolves to an empty value), or None when the path does not
        resolve at all.
        """
        segments = name.split('/')

        def resolve(container, segment):
            if not isinstance(container, dict):
                return None, False
            if segment in container:
                return container[segment], True
            for k, v in container.items():
                if yaml_key_name(k) == segment:
                    return v, True
            return None, False

        def walk(container, segs):
            current = container
            for seg in segs:
                current, found = resolve(current, seg)
                if not found:
                    return None
            return self._extract_content_from_value(current)

        def anchors(container, segment):
            if isinstance(container, dict):
                for k, v in container.items():
                    if k == segment or yaml_key_name(k) == segment:
                        yield v
                for v in container.values():
                    yield from anchors(v, segment)

        result = walk(yaml_data, segments)
        if result is not None:
            return result
        for anchor in anchors(yaml_data, segments[0]):
            result = walk(anchor, segments[1:])
            if result is not None:
                return result
        return None

    def _expand_plain_wildcards(self, text, is_sequential, state_key, current_file, wildcard_priority):
        """
        Expand plain __name__ wildcards.

        A name is looked up both as a .txt file (presets directory, then
        the Impact Pack wildcards directory) and as a key in the YAML
        data for the current context (the selected file, or the merged
        data in Multi-File / Folder nodes). wildcard_priority decides
        which source wins when the name exists in both; a collision is
        reported once per name, file and priority per process. When
        neither source has the name, the wildcard is left as-is with a
        warning.
        """
        def pick(choices, state_suffix):
            if is_sequential:
                wc_state_key = f"{state_key}_{state_suffix}"
                if wc_state_key not in self._wildcard_state:
                    self._wildcard_state[wc_state_key] = 0
                index = self._wildcard_state[wc_state_key] % len(choices)
                self._wildcard_state[wc_state_key] = (index + 1) % len(choices)
                return choices[index]
            return random.choice(choices)

        def replace_plain_wildcard(match):
            name = match.group(1).replace('\\', '/').strip('/')

            # File side
            filepath = self._resolve_wildcard_file(name)
            file_choices = None
            if filepath:
                try:
                    with open(filepath, 'r', encoding=TEXT_ENCODING) as f:
                        # strip before the # test, as load_preset_lines does, so an
                        # indented "  # comment" is still a comment
                        lines = [line.strip() for line in f
                                 if line.strip() and not line.strip().startswith('#')]
                    if lines:
                        file_choices = lines
                    else:
                        print(f"[Wildcard Preset Selector] Warning: Wildcard file is empty: {filepath}")
                except Exception as e:
                    print(f"[Wildcard Preset Selector] Error reading wildcard file {filepath}: {e}")

            # YAML side: a path-style name is resolved by walking the
            # YAML nesting segment by segment, so __hair/color__ cannot
            # pick up an unrelated branch's "color" key. When the path
            # does not resolve, only a literal key with that full name
            # is tried; the last segment is NOT searched on its own,
            # because that could silently return another branch's value
            # (the caller then reports the name as not found instead).
            yaml_choices = []
            yaml_data = self._wildcard_yaml_data(current_file)
            if yaml_data:
                if '/' in name:
                    by_path = self._get_yaml_key_content_by_path(yaml_data, name)
                    if by_path is not None:
                        yaml_choices = by_path
                    else:
                        yaml_choices = self.get_yaml_key_content(yaml_data, name)
                else:
                    yaml_choices = self.get_yaml_key_content(yaml_data, name)

            collision_key = (name, str(filepath), wildcard_priority, str(current_file))
            if file_choices and yaml_choices and collision_key not in self._collision_warned_keys:
                self._collision_warned_keys.add(collision_key)
                winner = "file" if wildcard_priority != "yaml_first" else "YAML key"
                print(f"[Wildcard Preset Selector] Warning: __{name}__ exists as both "
                      f"a file ({filepath}) and a YAML key; using {winner} "
                      f"(wildcard_priority={wildcard_priority})")

            order = ("yaml", "file") if wildcard_priority == "yaml_first" else ("file", "yaml")
            for source in order:
                if source == "file" and file_choices:
                    return pick(file_choices, f"file_{name}")
                if source == "yaml" and yaml_choices:
                    return pick(yaml_choices, f"plainyaml_{name}")

            print(f"[Wildcard Preset Selector] Warning: Wildcard not found: __{name}__ (no {name}.txt, no YAML key)")
            return match.group(0)

        return FILE_WILDCARD_PATTERN.sub(replace_plain_wildcard, text)

    def _resolve_wildcard_file(self, filename):
        """
        Path of the .txt file for __filename__, or None.
        Searches presets first, then the Impact Pack wildcards folder.
        filename may contain subfolders ("portrait/lighting"); ".." and
        drive letters are refused so a wildcard can't point outside those
        two folders. Symlinked subfolders inside them still work.
        """
        parts = filename.split('/')
        if not filename or any(p in ('', '.', '..') for p in parts) or ':' in parts[0]:
            return None
        
        for base in (self.preset_dir, self.wildcard_dir):
            if not base:
                continue
            candidate = base / f"{filename}.txt"
            try:
                if candidate.is_file():
                    return candidate
            except OSError:
                continue
        return None
    
    def _expand_choice_wildcards(self, text, is_sequential, state_key):
        """Expand {A|B|C} wildcards with nesting support"""
        max_iterations = 100  # Prevent infinite loops
        iteration = 0
        choice_counter = 0  # Track which choice wildcard we're processing
        
        while '{' in text and '|' in text and iteration < max_iterations:
            # Find innermost {...} block
            # Pattern: find {...} that doesn't contain another {
            pattern = r'\{([^{}]+)\}'
            match = re.search(pattern, text)
            
            if not match:
                break
            
            content = match.group(1)
            
            # Split by | and choose
            if '|' in content:
                choices = [c.strip() for c in content.split('|')]
                
                if is_sequential:
                    # Sequential: cycle through choices
                    wc_state_key = f"{state_key}_choice_{choice_counter}"
                    if wc_state_key not in self._wildcard_state:
                        self._wildcard_state[wc_state_key] = 0
                    
                    index = self._wildcard_state[wc_state_key] % len(choices)
                    selected = choices[index]
                    
                    # Advance position for next execution
                    self._wildcard_state[wc_state_key] = (index + 1) % len(choices)
                else:
                    # Random selection
                    selected = random.choice(choices)
                
                text = text[:match.start()] + selected + text[match.end():]
                choice_counter += 1
            else:
                # No | found, just remove braces
                text = text[:match.start()] + content + text[match.end():]
            
            iteration += 1
        
        if iteration >= max_iterations:
            print(f"[Wildcard Preset Selector] Warning: Max iterations reached in wildcard expansion")
        
        return text
    
    def select_preset_with_wildcard(self, preset_file, absolute_path, keyword, keyword_mode, selection_mode, preset_index, seed, enable_wildcard, wildcard_priority="file_first"):
        """Main selection logic with wildcard expansion support"""
        
        # First, use parent class to select preset
        text, preset_list, info, keyword_text = self.select_preset(
            preset_file, absolute_path, keyword, keyword_mode, 
            selection_mode, preset_index, seed
        )
        
        # Determine which file is being used (for YAML key wildcards)
        if absolute_path and absolute_path.strip():
            current_file = Path(absolute_path.strip())
        else:
            # Need to find the actual file location (presets or wildcards)
            if preset_file != "(No preset files found)":
                # Try presets directory first
                preset_path = self.preset_dir / preset_file
                if preset_path.exists():
                    current_file = preset_path
                else:
                    # Try wildcards directory
                    wildcard_dir = self._get_wildcard_dir()
                    if wildcard_dir:
                        wildcard_path = wildcard_dir / preset_file
                        if wildcard_path.exists():
                            current_file = wildcard_path
                        else:
                            current_file = None
                    else:
                        current_file = None
            else:
                current_file = None
        
        # Then expand wildcards if enabled
        if enable_wildcard and text and current_file:
            original_text = text
            
            # Create state key for sequential wildcard tracking
            file_identifier = str(current_file)
            state_key = f"{file_identifier}_{keyword}_{keyword_mode}_wildcard"
            
            # Expand wildcards with mode awareness and current file context
            text = self.expand_wildcards(text, seed, selection_mode, state_key, current_file, wildcard_priority)
            
            # Update info if wildcards were expanded
            if text != original_text:
                mode_info = "sequential" if selection_mode in ["Sequential", "Sequential (continue)"] else "random"
                info += f"\n[Wildcards expanded: {mode_info}]"
        
        return (text, preset_list, info, keyword_text)


class PromptPresetSelectorWithImage(PromptPresetSelectorWithWildcard):
    """
    Enhanced preset selector with image selection support
    Images are linked to YAML keys using [folder] syntax: "key_name[image_folder]"
    """

    # Set to True to print verbose tracing of image folder lookup and YAML
    # key traversal to the ComfyUI console. Off by default.
    DEBUG = False
    
    def __init__(self):
        super().__init__()
        self.images_dir = self.preset_dir / "images"
        self.images_dir.mkdir(exist_ok=True)
    
    @classmethod
    def INPUT_TYPES(cls):
        instance = cls()
        preset_files = instance.get_preset_files()
        
        if not preset_files:
            preset_files = ["(No preset files found)"]
        
        return {
            "required": {
                "preset_file": (preset_files,),
                "absolute_path": ("STRING", {"default": "", "multiline": False, "placeholder": "Optional: /absolute/path/to/file.yaml"}),
                "keyword": ("STRING", {"default": "", "multiline": False}),
                "keyword_mode": (["OFF", "AND", "OR"], {"default": "OFF"}),
                "selection_mode": (["Manual", "Sequential", "Sequential (continue)", "Random"], {"default": "Manual"}),
                "preset_index": ("INT", {"default": 0, "min": 0, "max": 9999, "step": 1}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
                "enable_wildcard": ("BOOLEAN", {"default": True}),
                # Image selection parameter
                "image_index": ("INT", {"default": 0, "min": 0, "max": 9999, "step": 1}),
            },
            "optional": {
                "wildcard_priority": (list(WILDCARD_PRIORITIES), {"default": "file_first"}),
            }
        }
    
    RETURN_TYPES = ("STRING", "IMAGE", "STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("text", "image", "image_path", "preset_list", "selected_info", "keyword")
    FUNCTION = "select_preset_with_image"
    CATEGORY = "promptPresetSelector"
    
    @classmethod
    def IS_CHANGED(cls, preset_file, absolute_path, keyword, keyword_mode, selection_mode, 
                   preset_index, seed, enable_wildcard, image_index, wildcard_priority="file_first"):
        """Determines if the node output should be recalculated."""
        return f"{preset_file}_{absolute_path}_{keyword}_{keyword_mode}_{selection_mode}_{preset_index}_{seed}_{enable_wildcard}_{image_index}_{wildcard_priority}"
    
    def parse_image_folder_from_key(self, key_text):
        """
        Extract image folder name from key text
        Format: "key_name[folder_name]"
        Returns: (clean_key, folder_name or None)
        
        Examples:
        "heroes[hero_poses]" -> ("heroes", "hero_poses")
        "villains" -> ("villains", None)
        """
        pattern = r'^(.+?)\[(.+?)\]$'
        match = re.match(pattern, key_text)
        
        if match:
            clean_key = match.group(1).strip()
            folder_name = match.group(2).strip()
            return (clean_key, folder_name)
        else:
            return (key_text, None)
    
    def get_image_files(self, folder_name):
        """
        Get list of image files from specified folder
        Returns: list of Path objects, or empty list if folder doesn't exist
        """
        if not folder_name:
            return []
        
        folder_path = self.images_dir / folder_name
        
        if not folder_path.exists():
            print(f"[Prompt Preset Selector] Warning: Image folder not found: {folder_path}")
            return []
        
        # Supported image formats (case-insensitive on Windows, matches both on Linux/Mac)
        image_extensions = ['*.png', '*.jpg', '*.jpeg', '*.webp', '*.PNG', '*.JPG', '*.JPEG', '*.WEBP']
        
        image_files = set()  # Use set to avoid duplicates
        for pattern in image_extensions:
            image_files.update(folder_path.glob(pattern))
        
        if not image_files:
            print(f"[Prompt Preset Selector] Warning: No images found in folder: {folder_path}")
            return []
        
        sorted_files = sorted(image_files)
        
        if self.DEBUG: print(f"[DEBUG FILES] Folder: {folder_name}, Total files: {len(sorted_files)}")
        if self.DEBUG: print(f"[DEBUG FILES] File list: {[f.name for f in sorted_files]}")
        
        return sorted_files
    
    def select_image(self, image_files, image_index):
        """
        Select an image from the list using image_index
        Returns: selected image Path or None
        """
        if not image_files:
            return None
        
        # Use modulo to wrap around
        index = image_index % len(image_files)
        
        if self.DEBUG: print(f"[DEBUG IMAGE SELECT] image_index={image_index}, total_files={len(image_files)}, calculated_index={index}")
        if self.DEBUG: print(f"[DEBUG IMAGE SELECT] Selected: {image_files[index].name}")
        
        return image_files[index]
    
    def load_image_as_tensor(self, image_path):
        """
        Load image file and convert to ComfyUI tensor format
        Returns: torch.Tensor in shape (1, H, W, 3) with values 0-1
        """
        try:
            img = Image.open(image_path).convert('RGB')
            img_array = np.array(img).astype(np.float32) / 255.0
            img_tensor = torch.from_numpy(img_array)[None,]  # Add batch dimension
            return img_tensor
        except Exception as e:
            print(f"[Prompt Preset Selector] Error loading image {image_path}: {e}")
            return self.create_black_image()
    
    def create_black_image(self):
        """
        Create a 1x1 black image tensor
        Returns: torch.Tensor in shape (1, 1, 1, 3)
        """
        return torch.zeros((1, 1, 1, 3), dtype=torch.float32)
    
    def load_preset_lines_with_image_info(self, preset_file):
        """
        Load preset lines and extract image folder information
        Returns: list of tuples (line_text, image_folder)
        
        Example:
        Input YAML:
            heroes[hero_poses]:
              - superman, cape
        
        Returns:
            [("heroes: superman, cape", "hero_poses")]
        """
        # First, get regular preset lines
        lines = self.load_preset_lines(preset_file)
        
        if self.DEBUG: print(f"[DEBUG] Total lines loaded: {len(lines)}")
        if lines:
            if self.DEBUG: print(f"[DEBUG] First 3 lines: {lines[:3]}")
        
        # Then, extract image folder info from lines
        lines_with_images = []
        
        for line in lines:
            # Check if line contains key hierarchy (from nested YAML)
            # Format: "key1:key2: text" or "key1:key2[folder]: text"
            if ':' in line:
                parts = line.split(':', 2)
                
                image_folder = None
                clean_parts = []
                
                # Check each part for [folder] syntax
                for i, part in enumerate(parts[:-1]):  # Don't check the last part (actual text)
                    part = part.strip()
                    clean_key, folder = self.parse_image_folder_from_key(part)
                    clean_parts.append(clean_key)
                    
                    # Use the first folder found
                    if folder and not image_folder:
                        image_folder = folder
                        if self.DEBUG: print(f"[DEBUG] Found image folder '{folder}' in key '{part}'")
                
                # Reconstruct line with clean keys
                if len(parts) == 2:
                    clean_line = f"{':'.join(clean_parts)}: {parts[-1]}"
                else:
                    clean_line = f"{':'.join(clean_parts)}: {parts[-1]}"
                
                lines_with_images.append((clean_line, image_folder))
                if self.DEBUG: print(f"[DEBUG] Processed: '{line}' -> clean_line='{clean_line}', folder='{image_folder}'")
            else:
                lines_with_images.append((line, None))
        
        if self.DEBUG: print(f"[DEBUG] Lines with image info: {len(lines_with_images)}")
        if lines_with_images:
            if self.DEBUG: print(f"[DEBUG] First line with image: {lines_with_images[0]}")
        
        return lines_with_images
    
    def get_image_folder_from_yaml_keys(self, file_path, selected_line):
        """
        Extract image folder from YAML keys by reading the original YAML structure
        
        Args:
            file_path: Path to YAML file
            selected_line: Selected preset line (e.g., "sfw:test: red dress")
        
        Returns:
            Image folder name or None
        """
        if not YAML_AVAILABLE:
            if self.DEBUG: print("[DEBUG YAML] PyYAML not available")
            return None
        
        if Path(file_path).suffix.lower() not in YAML_SUFFIXES:
            if self.DEBUG: print("[DEBUG YAML] Not a YAML file, no image folder")
            return None
        
        if self.DEBUG: print(f"[DEBUG YAML] Processing line: '{selected_line}'")
        
        try:
            with open(file_path, 'r', encoding=TEXT_ENCODING) as f:
                yaml_data = yaml.safe_load(f)
            
            if self.DEBUG: print(f"[DEBUG YAML] YAML data keys: {list(yaml_data.keys()) if isinstance(yaml_data, dict) else 'not a dict'}")
            
            if not isinstance(yaml_data, dict):
                if self.DEBUG: print("[DEBUG YAML] YAML data is not a dict")
                return None
            
            # Extract key path from selected line
            # Format: "key1:key2: content"
            if ':' not in selected_line:
                if self.DEBUG: print("[DEBUG YAML] No ':' in selected line")
                return None
            
            parts = selected_line.split(': ')
            if self.DEBUG: print(f"[DEBUG YAML] Split parts: {parts}")
            
            if len(parts) < 2:
                if self.DEBUG: print("[DEBUG YAML] Less than 2 parts")
                return None
            
            # Get the key hierarchy (everything before the last ": ")
            # Join all parts except the last one (which is the content)
            key_parts = parts[:-1]
            key_path = ':'.join(key_parts)
            if self.DEBUG: print(f"[DEBUG YAML] Key path: '{key_path}'")
            
            keys = key_path.split(':')
            if self.DEBUG: print(f"[DEBUG YAML] Keys to traverse: {keys}")
            
            # Navigate through YAML structure
            current = yaml_data
            for i, key in enumerate(keys):
                if self.DEBUG: print(f"[DEBUG YAML] Level {i}: Looking for key '{key}' in {list(current.keys()) if isinstance(current, dict) else 'not a dict'}")
                
                if not isinstance(current, dict):
                    if self.DEBUG: print(f"[DEBUG YAML] Current level is not a dict")
                    return None
                
                # Try to find matching key (with or without [folder])
                matching_key = None
                for yaml_key in current.keys():
                    clean_key, folder = self.parse_image_folder_from_key(str(yaml_key))
                    if self.DEBUG: print(f"[DEBUG YAML]   Checking yaml_key='{yaml_key}' -> clean_key='{clean_key}', folder='{folder}'")
                    if clean_key == key:
                        matching_key = yaml_key
                        if self.DEBUG: print(f"[DEBUG YAML]   MATCH! Using key '{yaml_key}'")
                        break
                
                if matching_key is None:
                    if self.DEBUG: print(f"[DEBUG YAML] No matching key found for '{key}'")
                    return None
                
                # Check if this key has [folder] syntax
                _, image_folder = self.parse_image_folder_from_key(str(matching_key))
                if image_folder:
                    if self.DEBUG: print(f"[DEBUG YAML] Found image folder: '{image_folder}'")
                    return image_folder
                
                # Move to next level
                current = current[matching_key]
                if self.DEBUG: print(f"[DEBUG YAML] Moving to next level, type: {type(current)}")
            
            if self.DEBUG: print("[DEBUG YAML] Traversed all keys, no folder found")
            return None
            
        except Exception as e:
            print(f"[Prompt Preset Selector] Error reading YAML for image folder: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def select_preset_with_image(self, preset_file, absolute_path, keyword, keyword_mode, 
                                 selection_mode, preset_index, seed, enable_wildcard, image_index, wildcard_priority="file_first"):
        """
        Main selection logic with image support
        Returns: (text, image, image_path, preset_list, selected_info, keyword)
        """
        
        # Determine file path
        if absolute_path and absolute_path.strip():
            file_to_load = absolute_path.strip()
        else:
            file_to_load = preset_file
        
        # Convert to full path if not absolute
        if not os.path.isabs(file_to_load):
            # Try presets directory first
            file_path_obj = self.preset_dir / file_to_load
            if file_path_obj.exists():
                file_to_load_full = str(file_path_obj)
            else:
                # Try wildcards directory
                wildcard_dir = self._get_wildcard_dir()
                if wildcard_dir:
                    wildcard_path = wildcard_dir / file_to_load
                    if wildcard_path.exists():
                        file_to_load_full = str(wildcard_path)
                    else:
                        file_to_load_full = str(file_path_obj)  # Use presets path even if not exists
                else:
                    file_to_load_full = str(file_path_obj)
        else:
            file_to_load_full = file_to_load
        
        # Get filtered lines (before wildcard expansion), filtered exactly like
        # select_preset so the image follows the same line as `text`:
        # - exclusions apply in OFF mode too (they used to be skipped here, so
        #   `-wide` with OFF picked the image of a different line)
        # - filter_by_keywords returns (index, line) tuples; keep only the line
        #   (the tuple used to reach the YAML lookup, so no image was ever found
        #   while a keyword filter was active)
        all_raw_lines = self.load_preset_lines(file_to_load)
        include_keywords, exclude_keywords = self.parse_keywords(keyword)
        filtered_lines_raw = [line for _, line in self.filter_by_keywords(
            all_raw_lines, include_keywords, exclude_keywords, keyword_mode)]
        
        # Determine selected index (replicate parent class logic)
        if not filtered_lines_raw:
            selected_raw_index = 0
            selected_raw_line = ""
        elif selection_mode == "Manual":
            selected_raw_index = preset_index % len(filtered_lines_raw)
            selected_raw_line = filtered_lines_raw[selected_raw_index]
        elif selection_mode == "Sequential":
            selected_raw_index = preset_index % len(filtered_lines_raw)
            selected_raw_line = filtered_lines_raw[selected_raw_index]
        elif selection_mode == "Sequential (continue)":
            state_key = f"{file_to_load}_{keyword}_{keyword_mode}"
            if state_key not in self._continue_state:
                self._continue_state[state_key] = preset_index
            selected_raw_index = self._continue_state[state_key] % len(filtered_lines_raw)
            selected_raw_line = filtered_lines_raw[selected_raw_index]
        elif selection_mode == "Random":
            random.seed(seed)
            selected_raw_index = random.randint(0, len(filtered_lines_raw) - 1)
            selected_raw_line = filtered_lines_raw[selected_raw_index]
        else:
            selected_raw_index = 0
            selected_raw_line = filtered_lines_raw[0] if filtered_lines_raw else ""
        
        # Extract image folder from YAML keys
        # First, clean the selected line by removing [folder] from keys
        if ':' in selected_raw_line:
            line_parts = selected_raw_line.split(': ')
            if len(line_parts) >= 2:
                # Clean each key part
                key_parts = line_parts[:-1]  # All parts except the content
                cleaned_key_parts = []
                for part in key_parts:
                    key_components = part.split(':')
                    cleaned_components = []
                    for component in key_components:
                        clean_comp, _ = self.parse_image_folder_from_key(component.strip())
                        cleaned_components.append(clean_comp)
                    cleaned_key_parts.append(':'.join(cleaned_components))
                
                # Reconstruct cleaned line
                cleaned_line = ':'.join(cleaned_key_parts) + ': ' + line_parts[-1]
            else:
                cleaned_line = selected_raw_line
        else:
            cleaned_line = selected_raw_line
        
        if self.DEBUG: print(f"[DEBUG] Original raw line: '{selected_raw_line}'")
        if self.DEBUG: print(f"[DEBUG] Cleaned line for YAML search: '{cleaned_line}'")
        
        selected_image_folder = self.get_image_folder_from_yaml_keys(file_to_load_full, cleaned_line)
        
        if self.DEBUG: print(f"[DEBUG] Image folder from YAML keys: {selected_image_folder}")
        
        # Now get the expanded text from parent class
        text, preset_list, info, keyword_text = self.select_preset_with_wildcard(
            preset_file, absolute_path, keyword, keyword_mode,
            selection_mode, preset_index, seed, enable_wildcard,
            wildcard_priority=wildcard_priority
        )
        
        if self.DEBUG: print(f"[DEBUG] Selected image folder: {selected_image_folder}")
        
        # Select image
        if selected_image_folder:
            image_files = self.get_image_files(selected_image_folder)
            
            if image_files:
                selected_image_path = self.select_image(image_files, image_index)
                image_number = (image_index % len(image_files)) + 1
                
                image_tensor = self.load_image_as_tensor(selected_image_path)
                image_path_str = str(selected_image_path)
                
                image_info = f"\nSelected Image: {selected_image_path.name} ({image_number}/{len(image_files)})"
                image_info += f" [index={image_index}]"
                info += image_info
            else:
                image_tensor = self.create_black_image()
                image_path_str = "No image"
                info += f"\nSelected Image: None (folder '{selected_image_folder}' is empty)"
        else:
            image_tensor = self.create_black_image()
            image_path_str = "No image"
            info += "\nSelected Image: None (no image folder specified)"
        
        return (text, image_tensor, image_path_str, preset_list, info, keyword_text)


# Register the node
NODE_CLASS_MAPPINGS = {
    "PromptPresetSelector": PromptPresetSelector,
    "PromptPresetSelectorWithWildcard": PromptPresetSelectorWithWildcard,
    "PromptPresetSelectorWithImage": PromptPresetSelectorWithImage
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PromptPresetSelector": "Prompt Preset Selector",
    "PromptPresetSelectorWithWildcard": "Prompt Preset Selector (Wildcard)",
    "PromptPresetSelectorWithImage": "Prompt Preset Selector (Image)"
}
