"""Shared JSON parsing utilities for agent nodes.

Handles LLM responses that may be truncated mid-output.
"""

import json
import re
from typing import Any


def extract_files_from_partial(text: str) -> dict | None:
    """Extract complete key-value pairs from a potentially truncated JSON string.

    Handles responses where LLM is cut off mid-string-value or mid-object.
    Strategy: find the outer {"files": {}} boundaries, extract complete
    "filename": "content" pairs by scanning for complete string values only.
    """
    # First try bracket matching to find a complete outer object
    depth, in_str, esc, open_braces, end = 0, False, False, [], -1
    for i, ch in enumerate(text):
        if esc:
            esc = False
            continue
        if ch == "\\" and in_str:
            esc = True
            continue
        if ch == '"' and not esc:
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch in "{[":
            depth += 1
            open_braces.append(ch)
        elif ch in "}]":
            if open_braces:
                open_braces.pop()
            depth -= 1
            if depth == 0:
                end = i + 1
                break

    if end > 0:
        try:
            return json.loads(text[:end])
        except json.JSONDecodeError:
            pass

    # Locate {"files": { ... }} structure
    m_outer = re.search(r'"files"\s*:\s*\{', text)
    if not m_outer:
        return None

    files_obj = text[m_outer.end() - 1:]
    brace_depth = 0
    in_str, esc = False, False

    for i, ch in enumerate(files_obj):
        if esc:
            esc = False
            continue
        if ch == "\\" and in_str:
            esc = True
            continue
        if ch == '"' and not esc:
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == "{":
            brace_depth += 1
        elif ch == "}":
            if brace_depth == 0:
                files_obj = files_obj[:i]
                break
            brace_depth -= 1

    files = {}
    pos = 0
    while pos < len(files_obj):
        km = re.search(r'"([^"\\]*(?:\\.[^"\\]*)*)"\s*:', files_obj[pos:])
        if not km:
            break
        key = km.group(1).replace('\\"', '"').replace("\\\\", "\\")
        pos += km.end()
        if pos >= len(files_obj) or files_obj[pos] != ":":
            break
        pos += 1
        while pos < len(files_obj) and files_obj[pos] in " \t\n\r":
            pos += 1
        if pos >= len(files_obj):
            break
        if files_obj[pos] != '"':
            break
        pos += 1
        value_chars = []
        in_str_val, esc_val = False, True
        complete = False
        for j in range(pos, len(files_obj)):
            ch = files_obj[j]
            if esc_val:
                if ch == '"':
                    value_chars.append('"')
                    esc_val = False
                    in_str_val = True
                elif ch == "\\":
                    esc_val = False
                else:
                    value_chars.append("\\")
                    value_chars.append(ch)
                    esc_val = False
            else:
                if ch == '"':
                    complete = True
                    pos = j + 1
                    break
                elif ch == "\\":
                    esc_val = True
                else:
                    value_chars.append(ch)
        if complete:
            files[key] = "".join(value_chars)

    return files if files else None


def _extract_json_object(text: str) -> tuple[dict, int] | None:
    """Extract a single complete JSON object from text using bracket matching.

    Returns (parsed_object, end_position) or None.
    """
    start = -1
    for i, ch in enumerate(text):
        if ch == '{':
            start = i
            break
    if start == -1:
        return None

    depth = 0
    in_str, esc = False, False
    end = -1
    for i in range(start, len(text)):
        ch = text[i]
        if esc:
            esc = False
            continue
        if ch == '\\' and in_str:
            esc = True
            continue
        if ch == '"' and not esc:
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                end = i + 1
                break

    if end == -1:
        return None

    obj_str = text[start:end]
    try:
        return json.loads(obj_str), end
    except json.JSONDecodeError:
        return None


def _extract_object_partial(text: str, json_key: str) -> dict | None:
    """Extract complete key-value pairs from a potentially truncated JSON object.

    Uses a character-by-character state machine to track depth and string context
    so it correctly identifies top-level vs nested structures even when JSON is
    truncated mid-output.
    """
    # Find the target object
    if json_key:
        search_key = f'"{json_key}"'
        idx = text.find(search_key)
        if idx == -1:
            return None
        colon_idx = text.find(":", idx)
        if colon_idx == -1:
            return None
        brace_start = text.find("{", colon_idx)
        if brace_start == -1:
            return None
        work_text = text[brace_start:]
    else:
        work_text = text

    # Try direct parse first
    result = _extract_json_object(work_text)
    if result is not None:
        obj, _ = result
        return obj

    # Truncated — scan character by character, track depth as a running counter
    result: dict[str, Any] = {}
    i = 0
    n = len(work_text)
    depth = 0          # top-level = 0
    in_str = False
    esc = False
    recording_key = False
    key_buf = ""

    while i < n:
        ch = work_text[i]

        if esc:
            esc = False
            if recording_key and depth == 0:
                # Unescape into key buffer
                if ch == 'n':
                    key_buf += '\n'
                elif ch == 't':
                    key_buf += '\t'
                elif ch == 'r':
                    key_buf += '\r'
                elif ch == '\\':
                    key_buf += '\\'
                elif ch == '"':
                    key_buf += '"'
                else:
                    key_buf += '\\' + ch
            i += 1
            continue

        if ch == '\\':
            esc = True
            i += 1
            continue

        if ch == '"':
            if not in_str:
                # Entering a string
                in_str = True
                if depth == 0 and not recording_key:
                    # Top-level key starts here — collect chars
                    recording_key = True
                    key_buf = ""
            else:
                # Exiting a string
                in_str = False
                if recording_key and depth == 0:
                    # Top-level key ends here — store it and switch to value mode
                    recording_key = False
                    # key_buf holds the key name, next char should be :
                    pass
            i += 1
            continue

        if in_str:
            if recording_key and depth == 0:
                key_buf += ch
            i += 1
            continue

        # Outside a string
        if ch == '{' or ch == '[':
            depth += 1
            i += 1
            continue

        if ch == '}' or ch == ']':
            depth -= 1
            i += 1
            continue

        if recording_key and depth == 0:
            # We're collecting a top-level key
            if ch == ':':
                # Key is complete, now recording_key = False means "looking for :"
                # Actually, once we see :, the key is done, next string IS the value
                recording_key = False
                # But we need to skip to the value. key_buf has the key name.
                # Find next non-whitespace char to determine value type
                j = i + 1
                while j < n and work_text[j] in ' \t\n\r':
                    j += 1
                if j < n:
                    val_ch = work_text[j]
                    val_text = None

                    if val_ch == '"':
                        # String value — find closing " at top level
                        j += 1
                        while j < n:
                            vc = work_text[j]
                            if vc == '\\':
                                j += 2
                                continue
                            if vc == '"':
                                val_text = work_text[i:j+1]
                                break
                            j += 1
                        if val_text:
                            try:
                                result[key_buf] = json.loads(val_text)
                            except json.JSONDecodeError:
                                pass
                            i = j + 1
                            # Skip whitespace and optional comma
                            while i < n and work_text[i] in ' \t\n\r':
                                i += 1
                            if i < n and work_text[i] == ',':
                                i += 1
                            continue

                    elif val_ch == '{':
                        obj2, end2 = _extract_json_object(work_text[j:])
                        if obj2:
                            result[key_buf] = obj2
                            i = j + end2
                            while i < n and work_text[i] in ' \t\n\r':
                                i += 1
                            if i < n and work_text[i] == ',':
                                i += 1
                            continue

                    elif val_ch == '[':
                        # Array — scan for top-level items
                        bracket_depth = 0
                        in_str_ary = False
                        esc_ary = False
                        arr_end = -1
                        items: list[Any] = []
                        item_start = -1
                        for k, ach in enumerate(work_text[j:], start=j):
                            if esc_ary:
                                esc_ary = False
                                continue
                            if ach == '\\' and in_str_ary:
                                esc_ary = True
                                continue
                            if ach == '"':
                                in_str_ary = not in_str_ary
                            if in_str_ary:
                                continue
                            if ach == '[':
                                if bracket_depth == 0:
                                    item_start = k + 1
                                bracket_depth += 1
                            elif ach == ']':
                                bracket_depth -= 1
                                if bracket_depth == 0:
                                    if item_start != -1 and k > item_start:
                                        item_str = work_text[item_start:k]
                                        try:
                                            items.append(json.loads(item_str))
                                        except json.JSONDecodeError:
                                            item_obj, _ = _extract_json_object(item_str) or (None, -1)
                                            if item_obj:
                                                items.append(item_obj)
                                    arr_end = k + 1
                                    break
                            elif ach == ',' and bracket_depth == 1:
                                if item_start != -1 and k > item_start:
                                    item_str = work_text[item_start:k]
                                    try:
                                        items.append(json.loads(item_str))
                                    except json.JSONDecodeError:
                                        item_obj, _ = _extract_json_object(item_str) or (None, -1)
                                        if item_obj:
                                            items.append(item_obj)
                                item_start = k + 1
                        if items:
                            result[key_buf] = items
                        i = j + arr_end if arr_end != -1 else n
                        while i < n and work_text[i] in ' \t\n\r':
                            i += 1
                        if i < n and work_text[i] == ',':
                            i += 1
                        continue

                    elif val_ch in 'tfn':
                        for kw in ("true", "false", "null"):
                            if work_text[j:].startswith(kw):
                                result[key_buf] = {"true": True, "false": False, "null": None}[kw]
                                i = j + len(kw)
                                while i < n and work_text[i] in ' \t\n\r':
                                    i += 1
                                if i < n and work_text[i] == ',':
                                    i += 1
                                break

                    elif val_ch.isdigit() or val_ch == '-':
                        num_end = j
                        while num_end < n and work_text[num_end] in '0123456789.eE+-':
                            num_end += 1
                        try:
                            result[key_buf] = json.loads(work_text[j:num_end])
                        except json.JSONDecodeError:
                            pass
                        i = num_end
                        while i < n and work_text[i] in ' \t\n\r':
                            i += 1
                        if i < n and work_text[i] == ',':
                            i += 1
                        continue

                    else:
                        i = j + 1
                        continue
                else:
                    i += 1
                    continue
            else:
                i += 1
                continue
        else:
            i += 1

    return result if result else None


def parse_llm_response(result: str, json_key: str = "files") -> dict | None:
    """Try multiple strategies to parse LLM JSON response.

    1. Direct JSON parse
    2. Fenced ```json block (complete)
    3. Fenced ```json block (truncated) → partial extraction
    4. Raw text → partial extraction with json_key
    5. Raw text → partial extraction at root level (unwrapped object)
    """
    # 1. Direct parse
    try:
        return json.loads(result)
    except json.JSONDecodeError:
        pass

    # 2. Fenced block (complete)
    m = re.search(r"```json\s*(.*?)\s*```", result, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass

    # 3. Fenced block (truncated)
    m = re.search(r"```json\s*(.*)", result, re.DOTALL)
    if m:
        inner = m.group(1)
        try:
            return json.loads(inner)
        except json.JSONDecodeError:
            pass
        partial = _extract_object_partial(inner, json_key)
        if partial:
            return partial
        root = _extract_object_partial(inner, "")
        if root:
            return root

    # 4. Partial extraction with json_key
    partial = _extract_object_partial(result, json_key)
    if partial:
        return partial

    # 5. Root-level partial (LLM returned unwrapped object like {"pages":[...]})
    root = _extract_object_partial(result, "")
    if root:
        return root

    return None
