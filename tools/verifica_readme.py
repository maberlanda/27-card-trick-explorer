"""Confronta i due README e le note con il tag stabile fornito da GitHub."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/maberlanda/27-card-trick-explorer"


def controlla(tag, radice=ROOT):
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise ValueError(f"Tag stabile inatteso: {tag!r}")
    versione = tag[1:]
    note = f"docs/release/NOTE_VERSIONE_{versione}.md"
    release = f"{REPO}/releases/tag/{tag}"
    download = f"{REPO}/releases/download/{tag}"
    zip_url = f"{download}/27-card-trick-explorer-{versione}.zip"
    errori = []
    for nome, altra_lingua, ancora in (("README.md", "README_EN.md", ""),
                                       ("README_EN.md", "README.md", "#english")):
        testo = (radice / nome).read_text(encoding="utf-8")
        # Solo i collegamenti di apertura, senza vincoli sulle citazioni storiche.
        apertura = testo.split("\n\n", 3)[:3]
        link = re.findall(r"\[([^\]]+)\]\(([^)]+)\)", "\n".join(apertura))
        destinazioni = [url for _, url in link]
        for url in (altra_lingua, release, note + ancora, f"{download}/SHA256SUMS.txt"):
            if url not in destinazioni:
                errori.append(f"{nome}: manca {url}")
        zip_link = [(titolo, url) for titolo, url in link if url.endswith(".zip")]
        if (len(zip_link) != 1 or zip_link[0][1] != zip_url
                or re.findall(r"\d+\.\d+\.\d+", zip_link[0][0]) != [versione]):
            errori.append(f"{nome}: controllare testo e indirizzo del download {zip_url}")
        if re.search(rf"\b{re.escape(versione)}\s+(?:in preparazione|in preparation)", testo, re.I):
            errori.append(f"{nome}: {tag} risulta ancora in preparazione")

    testo = (radice / note).read_text(encoding="utf-8")
    it, separatore, en = testo.partition("\n# English\n")
    if not separatore or any(f"]({release})" not in parte for parte in (it, en)):
        errori.append(f"{note}: verificare i link alla release in entrambe le lingue")
    if re.search(r"versione in preparazione|version in preparation", testo, re.I):
        errori.append(f"{note}: stato di preparazione dopo la pubblicazione")
    if errori:
        raise ValueError("\n".join(errori))


if __name__ == "__main__":
    controlla(sys.argv[1])
    print(f"README e note coerenti con {sys.argv[1]}")
