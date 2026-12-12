"""Look up style choices and validate Hermes-authored story-specific proposals."""
import argparse
import json
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


DB = read(Path(__file__).resolve().parents[1] / "data/styles.json")
AXES = "ABCDEFGHIJKL"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decode(raw, partial=False):
    """Parse one selection per axis. M is a mixed medium on axis B."""
    require(isinstance(raw, str), "codes must be a space-separated string")
    result = {}
    for code in raw.split():
        axis = "B" if code.startswith("M") else code[0]
        require(axis in DB and code in DB[axis]["options"], f"unknown code: {code}")
        require(axis not in result, f"duplicate choice for {axis}")
        result[axis] = code
    if not partial:
        require(set(result) == set(AXES), f"missing axes: {sorted(set(AXES) - result.keys())}")
    return result


def nonempty(obj, field):
    require(isinstance(obj, dict) and isinstance(obj.get(field), str)
            and obj[field].strip(), f"missing {field}")


def validate(plan):
    nonempty(plan, "scene")
    options = plan.get("options")
    require(isinstance(options, list) and 3 <= len(options) <= 5, "expected 3 to 5 proposals")
    fixed = decode(plan.get("fixed", ""), partial=True)
    rows = []
    for option in options:
        for key in ("name", "reason", "codes"):
            nonempty(option, key)
        row = decode(option["codes"])
        require(fixed.items() <= row.items(), f"{option['name']}: fixed choice changed")
        for other in rows:
            differences = sum(row[a] != other[a] for a in AXES[:10])
            free = len(set(AXES[:10]) - fixed.keys())
            require(differences >= max(1, min(2, free)), "proposals too similar")
        rows.append(row)
    return rows


def proposal(rows, number):
    require(number.isdigit() and 1 <= int(number) <= len(rows), f"invalid option: {number}")
    return rows[int(number) - 1]


def select(rows, base, changes):
    """Take an option number or a prior selection and change only named axes."""
    if base.isdigit():
        selected = proposal(rows, base).copy()
    else:
        saved = read(base)
        nonempty(saved, "codes")
        selected = decode(saved["codes"])
    seen = set()
    for change in changes:
        axis, sep, value = change.partition("=")
        require(sep and axis in DB and axis not in seen, f"invalid or repeated edit: {change}")
        seen.add(axis)
        if value.startswith("@"):
            value = proposal(rows, value[1:])[axis]
        require(value in DB[axis]["options"], f"wrong choice for {axis}: {value}")
        selected[axis] = value
    return {
        "codes": " ".join(selected[a] for a in AXES),
        "elements": {
            a: dict(element=DB[a]["label"], code=selected[a],
                    name=DB[a]["options"][selected[a]][0],
                    prompt=DB[a]["options"][selected[a]][1])
            for a in AXES
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    ls = commands.add_parser("list", help="show the catalog or a single element")
    ls.add_argument("axis", nargs="?", choices=list(AXES))
    check = commands.add_parser("check", help="validate 3–5 manuscript-based proposals")
    check.add_argument("plan")
    pick = commands.add_parser("select", help="resolve and optionally edit a proposal")
    pick.add_argument("plan")
    pick.add_argument("base", help="1-based option number or existing selection JSON path")
    pick.add_argument("changes", nargs="*", help="C=@1 J=J03 B=M02")
    pick.add_argument("-o", "--output", help="new selection JSON, refuses to overwrite")
    args = parser.parse_args()
    try:
        if args.command == "list":
            for axis in ([args.axis] if args.axis else AXES):
                group = DB[axis]
                print(axis, group["label"])
                for code, (name, prompt) in group["options"].items():
                    print(code, name, prompt, sep=" | ")
            return
        plan = read(args.plan)
        rows = validate(plan)
        if args.command == "check":
            for i, (option, row) in enumerate(zip(plan["options"], rows), 1):
                print(i, option["name"], option["reason"])
                print(" · ".join(DB[a]["options"][row[a]][0] for a in AXES))
            return
        result = select(rows, args.base, args.changes)
        output = json.dumps(result, ensure_ascii=False, indent=2)
        if args.output:
            with Path(args.output).open("x", encoding="utf-8") as stream:
                stream.write(output + "\n")
        print(output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
