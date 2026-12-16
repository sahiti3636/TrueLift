"""Download the public megastudy files into data/raw/ and verify them.

Data and code come from OSF; the supplement comes from the publisher (Springer Nature).

Run: python -m src.data.download
Files that already exist with the right checksum are skipped.
"""

import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
OSF = "https://osf.io/download/{}/?view_only=8bb9282111c24f81a19c2237e7d7eba3"  # link from the paper
SUPPLEMENT = (
    "https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-021-04128-4/"
    "MediaObjects/41586_2021_4128_MOESM1_ESM.pdf"
)

# local name: (OSF file id or full URL, sha256). OSF hashes are those reported by its API.
FILES = {
    "Paper_Supplement.pdf": (SUPPLEMENT, "41b268324f23e5c1e72529bbd5aae2a4d5783c35ea4e65e86d28d99668acda17"),
    "Data_April21.zip": ("9s6mc", "67f949313924cc868733680e3f5ce5d94c1527d92bbc1c7722114c97317d73b2"),
    "Code_April21.zip": ("k7rmb", "e0384a8167ae57ce1632e510eec7fda736223c3de2e2feb90e356ab4d6c6cb51"),
    "Supplement_Code_April21.zip": ("2g5az", "b344aa21cd1e3bb4403bc7cc5f8eed89f43f0d46ede6aaa6e0713975ea8199d9"),
    "Simulation_April21.zip": ("akcpv", "ceddf0ad9be241aec9171289f3321ea458b67b41198bcaab8b543944b5569fec"),
    "Megastudy_Texts_Emails.zip": ("mzacy", "6648de7bde941e78da79d5ad22751a0e24abd5c5baea35f5ab3d47cb28c5482a"),
    "Registration_Screenshots.pdf": ("n5dtx", "77e31c0ccd3eec48dc25bb97c19c9a5b4e949777a16a5d6337098643a9827d51"),
    "Prediction_Accuracy_Stimuli.pdf": ("kyt7d", "d203f22b0be7295fee18ad8a6a73cd0feea6464da999d93b926f88ed8e2939ae"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(name: str, source: str, expected: str) -> Path:
    path = RAW / name
    if path.exists() and sha256(path) == expected:
        print(f"ok (cached)  {name}")
        return path
    part = path.with_name(path.name + ".part")
    url = source if source.startswith("https://") else OSF.format(source)
    with urllib.request.urlopen(url) as response, part.open("wb") as out:
        shutil.copyfileobj(response, out)
    actual = sha256(part)
    if actual != expected:
        part.unlink()
        raise RuntimeError(f"{name}: checksum mismatch (got {actual}, expected {expected})")
    part.rename(path)
    print(f"downloaded   {name}")
    return path


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, (source, expected) in FILES.items():
        path = fetch(name, source, expected)
        if path.suffix == ".zip":
            target = RAW / path.stem
            if not target.exists():
                with zipfile.ZipFile(path) as z:
                    z.extractall(target)  # zipfile strips absolute and ".." paths


if __name__ == "__main__":
    main()
