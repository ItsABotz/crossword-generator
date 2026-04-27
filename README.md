# Crossword Puzzle Generator (Quizlet → PDF)

This project provides a command-line crossword generator that:

1. Imports Quizlet-style term/definition sets.
2. Builds a crossword-style grid by intersecting words.
3. Exports **two downloadable PDFs**:
   - A puzzle sheet (blank cells for answers)
   - An answer sheet (filled letters)

## Input format

Export or create a text file where each line is either:

- `term<TAB>definition` (Quizlet export style), or
- `term,definition` (simple CSV style)

Example (`examples/biology_quizlet.txt`):

```txt
Mitochondria	Cell organelle where respiration happens
Photosynthesis	Process plants use to convert light into energy
Chloroplast	Organelle that contains chlorophyll
Osmosis	Movement of water across a semipermeable membrane
Diffusion	Movement from high concentration to low concentration
Enzyme	Biological catalyst
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
python crossword_generator.py examples/biology_quizlet.txt \
  --title "Biology Review" \
  --puzzle-pdf biology_puzzle.pdf \
  --answer-pdf biology_answers.pdf \
  --seed 42
```

After running, you will have:

- `biology_puzzle.pdf`
- `biology_answers.pdf`

## Notes

- Terms are normalized to alphanumeric uppercase words for crossword placement.
- Valid answer length is 3–15 characters.
- Longest words are placed first to improve crossing success.
