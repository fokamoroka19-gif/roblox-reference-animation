"""Compare embedded Roblox XML sources and optional StringValues with local originals."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("place", type=Path)
    parser.add_argument("sources", nargs="*", metavar="Name=path")
    parser.add_argument("--data", type=Path)
    args = parser.parse_args()
    expected = {}
    for pair in args.sources:
        name, sep, path = pair.partition("=")
        if not sep or not name or not path or ("Source", name) in expected:
            parser.error("Expected unique Name=path pairs")
        expected["Source", name] = Path(path).read_text(encoding="utf-8-sig")
    if args.data:
        values = json.loads(args.data.read_text(encoding="utf-8-sig"))
        if not isinstance(values, dict) or not all(isinstance(v, str) for v in values.values()):
            parser.error("Expected JSON object with string values")
        expected.update({("Value", k): v for k, v in values.items()})
    if not expected:
        parser.error("Supply sources or --data")
    found = {key: [] for key in expected}
    for item in ET.parse(args.place).iter("Item"):
        cls = item.get("class")
        if cls not in {"ModuleScript", "LocalScript", "Script", "StringValue"}:
            continue
        props = item.find("Properties")
        if props is None:
            continue
        field = "Value" if cls == "StringValue" else "Source"
        key = (field, props.findtext("*[@name='Name']"))
        if key in found:
            found[key].append(props.findtext(f"*[@name='{field}']"))
    failures = []
    for key, value in expected.items():
        matches = found[key]
        if len(matches) != 1:
            failures.append(f"{key}: expected one occurrence, found {len(matches)}")
        elif matches[0] != value:
            failures.append(f"{key}: content mismatch")
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"Matched {len(expected)} embedded entries")

if __name__ == "__main__":
    main()
