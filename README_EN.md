# 27-Card Trick Explorer

[Italiano](README.md) · **English** · [Guide and Help](https://maberlanda.github.io/27-card-trick-explorer/)

[Download version 4.1.9 for Windows x64](https://github.com/maberlanda/27-card-trick-explorer/releases/download/v4.1.9/27-card-trick-explorer-4.1.9.zip) ·
[Release and Python packages](https://github.com/maberlanda/27-card-trick-explorer/releases/tag/v4.1.9) ·
[Release notes](docs/release/NOTE_VERSIONE_4.1.9.md#english) ·
[SHA-256 checksums](https://github.com/maberlanda/27-card-trick-explorer/releases/download/v4.1.9/SHA256SUMS.txt)

Extract the entire ZIP and run `Gioco27/Gioco27.exe`. Python is included.

**Switch to English.** The application starts in Italian by default. Open
**⚙ Impostazioni** (Settings), find **Lingua** (Language), select **English**,
click **Salva** (Save) and restart the application.

**[New in 4.1.9](docs/release/NOTE_VERSIONE_4.1.9.md#english)** — An oversized
session can no longer overwrite the previous file. You can recover larger files
saved by earlier versions. Practice asks you to choose the moves without giving
away the answer. Text is easier to read, and `avvia.bat` offers to install
missing libraries. The Windows package includes licences and a component inventory.

**[Since 4.1.8](docs/release/NOTE_VERSIONE_4.1.8.md)** — The log records
unexpected errors. The booklet export uses corrected names and formulae.
Sessions restore the current transformation and the active Explorer subtab.
Decomposition checks run in the background.

**Since 4.1.7** — Open **Cycles → Fibres → Matrices** and select **Start with #91**.
Follow card 11 to position 7 and watch the middle digit of the other eight cards.
In seven steps you reconstruct the board and compare counts and sums.
The [illustrated handout on arrangement 175](https://github.com/maberlanda/27-card-trick-explorer/blob/v4.1.9/docs/matematica/tabellone-fibre-kronecker.pdf)
provides a second example in Italian.

## Explore the trick

This teaching and research application simulates the physical trick card by
card. Explore the mathematics behind it, including base 3, Kronecker products
and the MSC shuffle. You can check the results and reproduce experiments.
The interface and built-in Guide are available in Italian and English.

> Open **Start here → First experiment · Think of a card**. Pick a card in
> your mind. How many possibilities remain after each answer? You can start
> without preparing a deck or specifying a transformation.
>
> At the **Intermediate** level or above, open **Cycles → Prefixes**.
> Follow card 1 after each pickup and predict its next position. Change
> the second move and compare the four decks. What stays the same?
> Select **Try it** to check your prediction for the second pickup.
> To study independent choices of P and J, calculate in **Preview**, then
> choose **General model → Use stages**. **Comparison** displays each step
> alongside the corresponding step of an equivalent game without reversals.
> In **Filter summary**, explore up to 5,159,780,352 combinations by number,
> or choose a resulting transformation T and open the first example.
>
> Open **Cycles → Cosets of H in Γ** to compare the three cosets of 216
> transformations each. **Group H** shows the subgroup’s Cayley graph.
> Choose **Expand** and use **F11** for full screen. Press **F1** in a
> diagram to learn the symbols and try an example.
> In **Cycles → Fibres → Fibre board**, choose a digit and follow the nine
> cards before and after the transformation. In **Calculate F(i,t)**,
> choose a digit and its fixed value. Select any of the nine cells to see
> how the position is derived. In the advanced tabs, **Try it** offers
> exercises with a hint and a worked solution.

**Web documentation** · [How-to](https://maberlanda.github.io/27-card-trick-explorer/en/howto.html)
· [Help](https://maberlanda.github.io/27-card-trick-explorer/en/help.html)
· [Guida](https://maberlanda.github.io/27-card-trick-explorer/it/howto.html)
· [Aiuto](https://maberlanda.github.io/27-card-trick-explorer/it/help.html)

## Terminology and conventions

* **H** is the group of 216 separable transformations in Table 216.
  The book calls it Gaia. H ≅ S₃³.
* **Γ** is the extended group of 648 elements, Γ = ⟨H, MSC⟩ = H ⊔ H∘MSC ⊔ H∘MSC².
  It includes complete and intermediate transformations.
* **S₂₇** is the ambient group of all permutations of the 27 positions.
* The game has **1,728 Procedures** (6³ shuffles × 2³ reversal choices).
  Several Procedures produce the same transformation, so they share a row
  in Table 216. See DP11 below.
* In the code, `kronecker.appartiene_a_H` tests membership in H (216)
  and `kronecker.appartiene_a_Gamma` in Γ (648). The legacy name
  `appartiene_a_G` remains an alias for `appartiene_a_H`. Through RC2,
  `appartiene_a_H` referred to Γ.
* The interface numbers phases 1–3. The mathematical model numbers stages
  h = 0, 1, 2, so phase k corresponds to h = k − 1. Positions run from 0 to 26.
  Only the protocol verification numbers the cards from 1 to 27.
* `gioco27/riferimenti.py` centralises the numbering of results from the book.

## Main features

* **Four levels** — Basic, Intermediate, Advanced and Laboratory. Each level
  includes the preceding ones. Changing levels leaves computations unchanged.
* **Simulator and Practice** — Walk through the trick, use the full-screen
  performer view, practise the magician’s moves for a score, or see the
  actual consequences of mistakes. Explore physical errors and recovery,
  or play as a spectator whose card is unknown to the magician.
* **Table 216 and ternary board** — Examine rows, digits, card movements
  and the relationship between Procedures and transformations.
* **Explorer** — Evaluate symbolic expressions, examine canonical forms
  and decompositions, recognise permutations and investigate properties
  in a specified domain (H, Γ or S₂₇).
* **Experiments (Session)** — A JSON document stores inputs for Explorer,
  Simulator and Practice, Table 216, Recognition, Laboratory and sequences,
  together with notes and undo/redo history. Open recomputes results and
  accepts only VERIFIED files. New and Open leave Analysis and Distribution
  intact, as they are independent of the file. Copy any unrecorded Shuffle
  formulae and export Preview if the current T comes from another view.
  An invalid formula retains its diagnostic and invalidates only Explorer’s T.
  Schema 1 infers the source from history, which can be ambiguous. Schema 2
  explicitly stores the source, the factors calculated in Preview or the
  absence of T. It requires version 4.1.8 or later. Version 4.1.7 reports
  UNSUPPORTED_SCHEMA.
  The normal file limit is **5 MiB**. A larger session leaves the previous
  file intact. You can save a copy without history that retains the current
  state and notes. With confirmation you can recover documents of up to
  **32 MiB** from older versions without changing the original. Expressions
  are limited to 4,096 characters.
* **Command line** — Run `validate`, `replay`, `recognize`, `property`,
  `sequence`, `export`, `compare` and `selftest` without a GUI. Use
  `--recover` with commands that read oversized documents. Exit code 8
  (INTERNAL_ERROR) identifies a program fault. Code 3 (CORRUPT) indicates
  invalid input or a damaged document.
* **Exports** — CSV, Matrix PDF, Detailed configuration PDF, Excel,
  LaTeX, SVG, HTML (protocol), TXT and JSON.

The Generate menu offers **Matrix PDF** (three stages side by side, matrices,
summary of T, axes, map and cycles) and **Detailed configuration PDF** (cards
and matrices). Both use a zero-based D# in the filtered set, sorted in the
same order as the list of arrangements. The running number starts at 1.
The core aliases P[...] and R[m] appear only in the classic game.
The order of T is the least common multiple of its cycle lengths.

## Requirements

The Windows package includes Python and all libraries. It has been tested
on 64-bit Windows 11. To run from source you need the following components.

* **Python 3.10 or later.** The test suite runs on Ubuntu with Python
  3.10–3.14 and on Windows with Python 3.12, the series used in the ZIP.
* **numpy** is the only required Python package.
* **tkinter / Tk** is required for the graphical interface. It comes with
  Python (the “tcl/tk” option on python.org) or your operating system
  (on Ubuntu, `sudo apt install python3-tk`). Use the system installer
  for Tk. The command line also works without Tk.
* Optional export libraries include `reportlab` for PDF, `openpyxl` for
  Excel, and `pypdf` and `pikepdf` for merging PDFs and removing duplicates.
  The application starts without them. An export that needs a missing
  library tells you which one to install.

Windows 10, macOS and other Linux distributions may work but have not been tested.

Check the environment from the project directory.

    python controlla_requisiti.py          # runtime
    python controlla_requisiti.py --dev    # include tests and build tools

## Installation

For the full desktop environment, run the following in the project directory.

    python -m pip install -r requirements.txt

Alternatively, choose one of these package installations.

    python -m pip install .              # basic installation with numpy
    python -m pip install ".[export]"    # include export libraries

`pyproject.toml` defines the dependencies. `requirements.txt` installs the
runtime and export libraries. `requirements-dev.txt` adds test and build
tools. `requirements-pacchetto.txt` pins versions and checksums for building
the distribution.

## Starting the program

    python gioco27.py          # GUI from source, or use python -m gioco27
    avvia.bat                  # Windows launcher, also works by double-clicking
    gioco27                    # GUI after package installation
    gioco27-cli --help         # command line after package installation
    python -m gioco27 --help   # command line from source
    python -m gioco27 --version

On Windows, `avvia.bat` tries `py -3` first, then `python`. Before starting
the program it checks the installed libraries against `requirements.txt`
offline. If a required library is missing or too old, it asks whether to
install the requirements in the same interpreter. The Italian prompt uses
**S** for yes and **N** for no. Installation requires your consent and an
Internet connection. Missing optional libraries alone only trigger a warning.

## Command line

Commands run without opening windows. Use `--json` for machine-readable
output or `--lang en` for English text. For example, to list all properties
from the project directory, run the following.

    python -m gioco27 property --all --lang en

| Exit code | Meaning |
|---|---|
| 0 | Success. For a document, verification passed. |
| 1 | The integrity check found an error. |
| 2 | Invalid command syntax. |
| 3 | Invalid data or document. |
| 4 | The document can be read but differs from the recomputed result. |
| 5 | Mathematical conventions differ. |
| 6 | Unsupported format version. |
| 7 | Cannot write the file. |
| 8 | Internal program error. See the log for details. |

When followed by a command, `avvia.bat` returns the same exit code.

Redirected output uses UTF-8 without a BOM on all systems unless
`PYTHONIOENCODING` specifies another encoding. Interactive output uses the
console encoding. Characters unavailable in the selected encoding appear
as escape sequences such as `\u0393`, without changing the exit code.

Windows PowerShell 5.1 reads and rewrites output redirected with `>`.
To preserve accents and Greek letters, first run
`[Console]::OutputEncoding = [Text.Encoding]::UTF8` or use Command Prompt.

`Gioco27.exe` accepts the same commands but has no console. Redirect its
output to read it.

## Integrity check

    python -m gioco27 --selftest       # or gioco27-cli selftest --json

This compares a card-by-card physical simulation with the matrix model for
all 1,728 Procedures. It also checks reference rows #100 and #82, the table
statistics from the book (App. B.9, §§7.1.5–7.1.6), reconstruction from the
axes and the solution of the trick for all 729 card/target pairs.
In the GUI, choose **Program diagnostics**. The checks also run under
`python -O` because they do not depend on `assert`.

## External mathematical sources

The [27-Card Tensor Structure article](https://github.com/maberlanda/27-card-tensor-structure)
and the reference book develop the mathematics. Their PDFs
(`LIBRO_MAIN.pdf` and `Articolo.pdf`) are external sources under DP12.
They are outside version control and excluded from the source distribution,
wheel and executable. The program runs without them. If you place them in
the program directory, an experiment can record their SHA-256 checksums
as provenance.

The software distinguishes two sources. “App. D” refers to the article
as included in the book, whose numbering matches the current article.
Where the program cites “Articolo” with different numbers, for instance in
the observation on compatibility of sums alone, it refers to the original
10 September 2026 version (commit `8a2e41a` in the article repository,
never formally published and without a DOI). See `gioco27/riferimenti.py`
for the numbering and correspondences.

## Product decisions in 4.0

* **DP11** — Table 216 lists **216 transformations**. The 1,728 Procedures
  describe ways of playing the game. There is no “Table 1728” in version 4.0.
* **DP12** — The source PDFs remain external and untracked, as described above.

## Building from source

    python -m pip install -r requirements-dev.txt  # tests and build tools
    python -m pytest --capture=sys                 # GUI tests require a display
    python -m build                                # sdist and wheel in dist/
    pyinstaller gioco27.spec                       # executable in dist/Gioco27/

The versioned PyInstaller recipe `gioco27.spec` includes the DejaVu fonts
with their licence and the program licence. It excludes the external source
PDFs. Build the Windows executable on Windows.

Release packages are built and tested using `tools/pacchetto.py`, which
pins versions, collects component licences and computes checksums.
See [Packaging and publication](docs/PACCHETTI.md) (in Italian).

The executable smoke test opens a window, exports PDF and Excel files,
uses multiple processes, saves a session and reopens it. It requires
a desktop and the export dependencies.

    .\dist\Gioco27\Gioco27.exe --smoke-gui

## Export limits

With all filters set to `*`, there are 1,728³ = 5,159,780,352 combinations.
An export exceeding its limit stops before generation and explains how
to narrow the filters.

| Format | Limit |
|---|---:|
| CSV | 20,000,000 rows |
| Matrix PDF | 19,230 pages (about 1 GB of memory and 131 MB on disk) |
| Detailed configuration PDF | 200,000 combinations |

For a Matrix PDF of more than 500 pages, the program estimates file size and
memory use before it starts. CSV and standard/extended PDF exports stream
combinations and limit the number of blocks being processed in parallel.
The detailed PDF retains combinations and global annotations for sorting
and listing transposes. PDF library data structures can grow with the page
count, so total memory use can increase as the export proceeds.

Cancellation is **cooperative**. The program checks for cancellation while
generating data, waiting for results and before publishing the file. There
is no guaranteed response time because a block already in progress may
finish first. If cancellation is detected before publication, the previous
file remains intact and the temporary file is removed.

## Logs and data

Settings and logs are stored in `~/.gioco27/` as `config.json` and
`gioco27.log`. Since 4.1.8, the program removes old cache files on startup
from `~/.gioco27/cache/` when their names consist of `dec_`, 16 lowercase
hexadecimal digits and the extension `.json` or `.pkl`.

## Known limitations

* Some internal identifiers retain the historical name G for the group
  of 216 transformations (the `appartiene_a_G` alias) or the technical name
  `classe_estesa` for Γ. The latter is also a JSON experiment key retained
  for compatibility. User-facing text and exports use H and Γ.
* The Windows executable is distributed through GitHub Releases. It is
  unsigned, so Windows may display a warning on first launch.

## Structural visualisations

Version 4.1.0 introduced a shared graphics model and two views. Calculate
a transformation in Preview or Explorer, then open **Cycles → Positions**
for the orbit diagram or **Cycles → Fibres** for fibre transport, sums and
reconstruction of the local factors. Both views provide text alternatives
and SVG export. In Cycles you can also explore the Cayley graph of H, the
cosets of H in Γ and three ways to view prefixes.
See the [4.x roadmap](docs/release/ROADMAP_4.x.md) (in Italian).

## Documentation

The complete Guide is built in. The [documentation index](docs/README.md)
lists project audits, decisions, completed work and release notes.
See the [4.1.9 release notes in English](docs/release/NOTE_VERSIONE_4.1.9.md#english)
and [CONTRIBUTORS.md](CONTRIBUTORS.md) for authorship and project support.

## Licence

Copyright © 2026 Maurizio Berlanda.

The software is distributed under the GNU General Public License v3.0
(SPDX `GPL-3.0-only`). See [LICENSE](LICENSE). The DejaVu fonts included in
`gioco27/assets/` have a [separate licence](gioco27/assets/LICENSE-DejaVu.txt).
The Windows package also includes Python and other components. The
`LICENZE/` directory in the ZIP lists their licences, versions and sources.
