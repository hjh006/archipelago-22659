"""Independent specification. No imports from candidate or benchmark code."""


def evaluate(active, query):
    """Enumerate raw rows by endpoint predicates; never consult an index."""
    lo, hi, left, right = query
    required, possibilities = set(), []
    for sid, a, b, version, rows in active.values():
        # The first admissible integer in this shard can witness intersection.
        key = max(a, lo if left else lo + 1)
        if key < b and (key < hi or (right and key == hi)):
            required.add(sid)
        for key, value in rows:
            if key < lo or (not left and key == lo):
                continue
            if key > hi or (not right and key == hi):
                continue
            possibilities.append((key, version, sid, value))
    visible = {}
    for key, _, _, value in sorted(possibilities):
        if value is None:
            visible.pop(key, None)
        else:
            visible[key] = value
    return sorted(visible.items()), required


def replace(active, removals, additions):
    """Validate a copy before committing an entire synthetic transaction."""
    updated = dict(active)
    for name in removals:
        if name not in updated:
            return False
        del updated[name]
    for item in additions:
        name, lo, hi, _, rows = item
        if not name or name in updated or hi <= lo:
            return False
        keys = [key for key, _ in rows]
        if len(set(keys)) != len(keys) or any(key < lo or key >= hi for key in keys):
            return False
        updated[name] = item
    active.clear()
    active.update(updated)
    return True
