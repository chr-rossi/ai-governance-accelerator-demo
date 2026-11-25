"""Generate data/molecules.csv: the synthetic demonstration dataset (see docs/DATA_CARD.md).

The target is a deterministic function of simple structural counts plus seeded noise:
it lets the pipeline be exercised end to end without redistributing third-party data.
"""
import csv
import random
from pathlib import Path

FRAGMENTS = ["C", "CC", "CCC", "O", "N", "c1ccccc1", "C(=O)O", "Cl", "F", "C#N", "OC", "S"]


def target(smiles: str) -> float:
    carbons = smiles.count("C") + smiles.count("c")
    polar = smiles.count("O") + smiles.count("N")
    halogens = smiles.count("Cl") + smiles.count("F")
    return round(1.5 - 0.45 * carbons + 0.6 * polar - 0.5 * halogens, 3)


def main() -> None:
    rng = random.Random(42)
    rows, seen = [], set()
    while len(rows) < 120:
        smiles = "".join(rng.choice(FRAGMENTS) for _ in range(rng.randint(1, 4)))
        if smiles in seen:
            continue
        seen.add(smiles)
        y = max(-15.0, min(5.0, target(smiles) + rng.gauss(0, 0.2)))
        rows.append({"smiles": smiles, "target": round(y, 3), "source": "synthetic-v1"})
    out = Path("data/molecules.csv")
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["smiles", "target", "source"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
