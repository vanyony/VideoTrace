"""Static edit decisions for ordinary 1x footage. No scene code runs in this module."""
import ast
import math

from .job import FPS, MARGIN, SIZE, check, number


def signature(code):
    """Ignore formatting/comment-only suggestions, without importing the program."""
    try:
        return ast.dump(ast.parse(code))
    except (SyntaxError, ValueError, RecursionError):
        return code


def rect(box, width, height):
    l, t, r, b = box
    check(all(type(x) is int for x in box) and 0 <= l < r <= width and 0 <= t < b <= height,
          f"Rectangle {box} outside {width} x {height}")
    return list(box)


def normalize(cuts, job, info):
    count, low, high = job["inserts"]
    check(isinstance(cuts, list) and len(cuts) == count, f"Expected exactly {count} cuts")
    ranges, used = [], set()
    for item in cuts:
        start, end, source, place, crop = item
        check(all(number(x) for x in (start, end, source)) and 0 <= start < end <= job["duration"],
              "Invalid output interval")
        if job.get("cue_windows"):
            left, right = job["cue_windows"][len(ranges)]
            check(left <= start < end <= right, f"Clip {len(ranges)+1} must fit [{left}, {right}]")
        first, stop = (math.ceil(t*FPS-1e-8) for t in (start, end))
        index = round((source-info["start"])*FPS)
        length = stop-first
        check(length >= 2 and (not ranges or first > ranges[-1]["stop"]),
              "Use distinct moving shots separated by at least one output frame")
        check(source >= info["start"] and 0 <= index <= info["frames"]-length,
              "Clip extends beyond the supplied source window")
        keys = range(index, index+length)
        check(used.isdisjoint(keys), "Do not reuse the same source frames")
        used.update(keys)
        ranges.append(dict(first=first, stop=stop, index=index,
                           place=rect(place, SIZE[0], SIZE[1]-MARGIN),
                           crop=None if crop is None else rect(crop, info["width"], info["height"])))
    check(low <= len(used)/FPS <= high,
          f"Inserted {len(used)/FPS:.3f}s, expected {low} to {high}s total")
    return ranges


def from_code(code, job, info):
    if not info or job.get("composition") != "timeline":
        return None
    assignments = [n for n in ast.parse(code).body if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "CUTS" for t in n.targets)]
    check(len(assignments) == 1, "Need exactly one literal CUTS assignment")
    return normalize(ast.literal_eval(assignments[0].value), job, info)
