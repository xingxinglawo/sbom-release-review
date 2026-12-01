"""Review changes in a local CycloneDX JSON inventory against a demo policy."""
from collections import deque
from datetime import date
from pathlib import Path
import argparse
import json


def component_identity(purl):
    base, sep, version = purl.partition("?")[0].partition("#")[0].rpartition("@")
    if not sep or not base.startswith("pkg:") or not version:
        raise ValueError("Each component requires a versioned package URL")
    return base


def read_bom(document):
    if document["bomFormat"] != "CycloneDX":
        raise ValueError("Expected a CycloneDX JSON document")
    root = document["metadata"]["component"]["bom-ref"]
    components = {}
    exact = set()
    for item in document["components"]:
        ref = item["bom-ref"]
        purl = item["purl"]
        component_identity(purl)
        if ref in components or ref == root or purl in exact:
            raise ValueError(f"Duplicate component reference or package URL: {ref}")
        exact.add(purl)
        licenses = sorted({choice.get("license", {}).get("id") or "@needs-review"
                           for choice in item.get("licenses", [])})
        components[ref] = {"purl":purl, "licenses":licenses, "scope":item.get("scope","required")}

    graph = {}
    known = components.keys() | {root}
    for edge in document.get("dependencies", []):
        ref = edge["ref"]
        if ref in graph or ref not in known or not set(edge.get("dependsOn", [])) <= known:
            raise ValueError(f"Unrecognized or duplicate dependency reference: {ref}")
        graph[ref] = set(edge.get("dependsOn", []))

    direct = graph.get(root, set()) - {root}
    seen = {root} | direct
    queue = deque(direct)
    while queue:
        for target in graph.get(queue.popleft(), set()) - seen:
            seen.add(target)
            queue.append(target)
    return {item["purl"]: {**item, "relationship": (
                "direct" if ref in direct else "transitive" if ref in seen else "unlinked")}
            for ref, item in components.items()}


def changes(before, after):
    def families(components):
        result = {}
        for key in components:
            result.setdefault(component_identity(key), []).append(key)
        return {family: sorted(keys) for family, keys in result.items()}

    old, new = families(before), families(after)
    result = {"added": [], "removed": [], "version_changes": [], "metadata_changes": []}
    result["added"] = sorted(new.keys() - old.keys())
    result["removed"] = sorted(old.keys() - new.keys())
    for family in sorted(old.keys() & new.keys()):
        if old[family] != new[family]:
            result["version_changes"].append({"package":family,"before":old[family],"after":new[family]})
    for exact in sorted(before.keys() & after.keys()):
        fields = [key for key in ("licenses","scope","relationship") if before[exact][key] != after[exact][key]]
        if fields:
            result["metadata_changes"].append({"purl":exact,"fields":fields})
    return result


def assess(baseline, candidate, policy, today):
    before, after = read_bom(baseline), read_bom(candidate)
    allowed, denied = set(policy["allowed"]), set(policy["blocked"])
    if allowed & denied:
        raise ValueError("A license cannot be both allowed and blocked")
    exceptions = {}
    for item in policy.get("exceptions", []):
        key = (item["purl"],item["license"])
        if key in exceptions or not item["ticket"].strip():
            raise ValueError("Every exception must have one unique key and one ticket")
        exceptions[key] = (item["ticket"], date.fromisoformat(item["expires_on"]))

    findings = []
    audited = []
    for exact, entry in sorted(after.items()):
        audited.append(entry)
        item_licenses = entry["licenses"] or ["@needs-review"]
        for license_value in item_licenses:
            if license_value in allowed:
                continue
            severity = "BLOCK" if license_value in denied else "REVIEW"
            row = {"purl":exact,"relationship":entry["relationship"],
                   "check":"license", "license":license_value, "decision":severity}
            exception = exceptions.get((exact, license_value))
            if exception and license_value != "@needs-review":
                ticket, expires = exception
                row.update(ticket=ticket, expires_on=expires.isoformat(), exception_expired=today >= expires)
                if today < expires:
                    row["decision"] = "WAIVED"
            findings.append(row)
        if entry["relationship"] == "unlinked":
            findings.append({"purl":exact,"relationship":"unlinked","check":"relationship","decision":"REVIEW"})

    buckets = {state:sum(item["decision"] == state for item in findings) for state in ("BLOCK","REVIEW","WAIVED")}
    decision = "BLOCK" if buckets["BLOCK"] else "REVIEW" if buckets["REVIEW"] else "PASS"
    return {"decision":decision,"as_of":today.isoformat(),"counts":buckets,
            "changes":changes(before,after), "components":audited,"findings":findings}


def read(filename):
    return json.loads(Path(filename).read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before","after","policy","as-of"):
        parser.add_argument(f"--{name}",required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--enforce",action="store_true")
    args = parser.parse_args()
    try:
        report=assess(read(args.before),read(args.after),read(args.policy),date.fromisoformat(args.as_of))
        args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as error:
        parser.exit(1,f"INVALID: {error}\n")
    print(report["decision"],report["counts"])
    if args.enforce and report["decision"] != "PASS":
        parser.exit(2)


if __name__ == "__main__":
    main()
