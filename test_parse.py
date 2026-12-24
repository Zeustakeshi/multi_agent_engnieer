import backend.agents.parse_utils as p

# Trace what happens with the truncated input
text = '{ "pages": [ { "name": "Home", "route": "/", "components": [ "Header", "HeroBanner" ] }, { "name": "Shop", "route": "/shop", "components": [ "Header", "CategorySidebar", "ProductGrid", "FiltersPanel", "SortDropdown", "Pagination", "Foot'

print(f"Text length: {len(text)}")
print(f"Text ends: {repr(text[-50:])}")
print()

# What _extract_json_object does
result = p._extract_json_object(text)
print(f"_extract_json_object: {result}")

# Now trace the character-by-character scanner manually
work = text
i = 0
depth = 0
in_str = False
esc = False
recording_key = False
key_buf = ""
events = []

while i < len(work):
    ch = work[i]
    prev_in_str = in_str
    prev_depth = depth

    if esc:
        esc = False
        if recording_key and depth == 0:
            key_buf += '\\' + ch
        i += 1
        continue

    if ch == '\\':
        esc = True
        i += 1
        continue

    if ch == '"':
        if not in_str:
            in_str = True
            if depth == 0 and not recording_key:
                recording_key = True
                key_buf = ""
        else:
            in_str = False
        i += 1
        continue

    if in_str:
        if recording_key and depth == 0:
            key_buf += ch
        i += 1
        continue

    # Outside string
    if ch == '{' or ch == '[':
        depth += 1
        if depth == 1:
            events.append(f"pos {i}: depth={depth}, {repr(ch)}")
        i += 1
        continue

    if ch == '}' or ch == ']':
        if depth == 1:
            events.append(f"pos {i}: depth={depth} -> {repr(ch)} (WILL EXIT)")
        depth -= 1
        i += 1
        continue

    i += 1

print()
print("Key events:")
for e in events:
    print(" ", e)

print()
print(f"Final: depth={depth}, in_str={in_str}")
