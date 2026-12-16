"""Join property evidence by survey way, with a street/address cross-check for camera fits."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "assets/isla_vista/district_evidence.json"

def attach_evidence(wings):
    data = json.loads(ARCHIVE.read_text(encoding="utf8"))
    coverage = {entry["way"]:entry for entry in data["coverage"]}
    fits = {row["photo"].split("-")[0]:row for row in data["cameras"]}
    seen = set()
    for wing in wings:
        way = wing["way"]
        record = coverage.get(way)
        if way in seen:
            raise ValueError(f"Repeated survey way {way}")
        seen.add(way)
        if not record:
            wing.update(reference="survey only", rooms="inferred")
            continue
        expected = wing["address"] + {"EN":"ElNido","DP":"DelPlaya","ST":"SabadoTarde","EE":"ElEmbarcadero"}[wing["key"]]
        wing["reference"] = record["coverage"]
        wing["evidenceWay"] = way
        wing.pop("cameraStudy", None)
        if record["coverage"] == "Camera study":
            if expected != record["street"].replace(" ","") or expected not in fits:
                raise ValueError(f"Mismatched camera for {way}")
            wing["cameraStudy"] = fits[expected]["photo"]
        wing["rooms"] = "inferred"

if __name__ == "__main__":
    path = ARCHIVE.with_name("del_playa_east.json")
    data = json.loads(path.read_text(encoding="utf8"))
    attach_evidence(data["wings"])
    path.write_text(json.dumps(data,indent=1),encoding="utf8")
    print(len(data["wings"]), "wings,",sum("cameraStudy" in item for item in data["wings"]), "linked camera studies")
