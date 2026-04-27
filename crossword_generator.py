#!/usr/bin/env python3
"""Crossword puzzle generator with Quizlet import and PDF export."""

from __future__ import annotations

import argparse
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


@dataclass
class Entry:
    answer: str
    clue: str


@dataclass
class PlacedWord:
    answer: str
    clue: str
    row: int
    col: int
    direction: str  # "across" or "down"
    number: int = 0


class CrosswordBoard:
    def __init__(self, size: int = 17) -> None:
        self.size = size
        self.grid: List[List[str]] = [[" " for _ in range(size)] for _ in range(size)]
        self.placements: List[PlacedWord] = []

    @staticmethod
    def normalize_answer(text: str) -> str:
        cleaned = re.sub(r"[^A-Za-z0-9 ]", "", text).strip().upper()
        cleaned = cleaned.replace(" ", "")
        return cleaned

    def can_place(self, word: str, row: int, col: int, direction: str) -> bool:
        if direction == "across":
            if col < 0 or col + len(word) > self.size:
                return False
            if col > 0 and self.grid[row][col - 1] != " ":
                return False
            if col + len(word) < self.size and self.grid[row][col + len(word)] != " ":
                return False

            overlap_count = 0
            for i, char in enumerate(word):
                r, c = row, col + i
                cell = self.grid[r][c]
                if cell not in (" ", char):
                    return False
                if cell == char:
                    overlap_count += 1
                if cell == " ":
                    if r > 0 and self.grid[r - 1][c] != " ":
                        return False
                    if r + 1 < self.size and self.grid[r + 1][c] != " ":
                        return False
            if self.placements and overlap_count == 0:
                return False
            return True

        if direction == "down":
            if row < 0 or row + len(word) > self.size:
                return False
            if row > 0 and self.grid[row - 1][col] != " ":
                return False
            if row + len(word) < self.size and self.grid[row + len(word)][col] != " ":
                return False

            overlap_count = 0
            for i, char in enumerate(word):
                r, c = row + i, col
                cell = self.grid[r][c]
                if cell not in (" ", char):
                    return False
                if cell == char:
                    overlap_count += 1
                if cell == " ":
                    if c > 0 and self.grid[r][c - 1] != " ":
                        return False
                    if c + 1 < self.size and self.grid[r][c + 1] != " ":
                        return False
            if self.placements and overlap_count == 0:
                return False
            return True

        return False

    def place(self, entry: Entry, row: int, col: int, direction: str) -> None:
        for i, char in enumerate(entry.answer):
            r = row + (i if direction == "down" else 0)
            c = col + (i if direction == "across" else 0)
            self.grid[r][c] = char
        self.placements.append(
            PlacedWord(
                answer=entry.answer,
                clue=entry.clue,
                row=row,
                col=col,
                direction=direction,
            )
        )

    def _build_intersections(self, entry: Entry) -> List[Tuple[int, int, str]]:
        options: List[Tuple[int, int, str]] = []
        for index, char in enumerate(entry.answer):
            for r in range(self.size):
                for c in range(self.size):
                    if self.grid[r][c] != char:
                        continue
                    row = r
                    col = c - index
                    if self.can_place(entry.answer, row, col, "across"):
                        options.append((row, col, "across"))
                    row = r - index
                    col = c
                    if self.can_place(entry.answer, row, col, "down"):
                        options.append((row, col, "down"))
        return options

    def add_word(self, entry: Entry) -> bool:
        if not self.placements:
            if len(entry.answer) > self.size:
                return False
            start_col = (self.size - len(entry.answer)) // 2
            start_row = self.size // 2
            self.place(entry, start_row, start_col, "across")
            return True

        choices = self._build_intersections(entry)
        random.shuffle(choices)
        for row, col, direction in choices:
            if self.can_place(entry.answer, row, col, direction):
                self.place(entry, row, col, direction)
                return True
        return False

    def trim(self, margin: int = 1) -> None:
        used = [(r, c) for r in range(self.size) for c in range(self.size) if self.grid[r][c] != " "]
        if not used:
            return
        min_r = max(min(r for r, _ in used) - margin, 0)
        max_r = min(max(r for r, _ in used) + margin, self.size - 1)
        min_c = max(min(c for _, c in used) - margin, 0)
        max_c = min(max(c for _, c in used) + margin, self.size - 1)

        new_grid = [row[min_c : max_c + 1] for row in self.grid[min_r : max_r + 1]]
        for placed in self.placements:
            placed.row -= min_r
            placed.col -= min_c
        self.grid = new_grid
        self.size = len(new_grid)

    def number_clues(self) -> Tuple[List[PlacedWord], List[PlacedWord], Dict[Tuple[int, int], int]]:
        numbering: Dict[Tuple[int, int], int] = {}
        next_num = 1

        positions = sorted({(p.row, p.col) for p in self.placements})
        for pos in positions:
            numbering[pos] = next_num
            next_num += 1

        across: List[PlacedWord] = []
        down: List[PlacedWord] = []
        for p in self.placements:
            p.number = numbering[(p.row, p.col)]
            if p.direction == "across":
                across.append(p)
            else:
                down.append(p)

        across.sort(key=lambda x: (x.number, x.row, x.col))
        down.sort(key=lambda x: (x.number, x.row, x.col))
        return across, down, numbering


def parse_quizlet_file(path: Path, min_len: int = 3, max_len: int = 15) -> List[Entry]:
    entries: List[Entry] = []
    seen: set[str] = set()

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if "\t" in line:
            term, definition = line.split("\t", 1)
        elif "," in line:
            term, definition = line.split(",", 1)
        else:
            continue

        answer = CrosswordBoard.normalize_answer(term)
        if not (min_len <= len(answer) <= max_len):
            continue
        if answer in seen:
            continue

        seen.add(answer)
        entries.append(Entry(answer=answer, clue=definition.strip() or term.strip()))

    entries.sort(key=lambda e: len(e.answer), reverse=True)
    return entries


def generate_board(entries: Sequence[Entry], size: int, seed: Optional[int] = None) -> CrosswordBoard:
    if seed is not None:
        random.seed(seed)

    board = CrosswordBoard(size=size)
    for entry in entries:
        board.add_word(entry)
    board.trim(margin=1)
    return board


def _draw_grid(
    c: canvas.Canvas,
    board: CrosswordBoard,
    numbering: Dict[Tuple[int, int], int],
    show_answers: bool,
    x_origin: float,
    y_origin: float,
    width: float,
) -> float:
    rows = board.size
    cell = width / rows

    for r in range(rows):
        for col in range(rows):
            x = x_origin + col * cell
            y = y_origin - r * cell
            filled = board.grid[r][col] != " "
            c.setStrokeColor(colors.black)
            c.rect(x, y - cell, cell, cell, stroke=1, fill=0)
            if not filled:
                c.setFillColor(colors.black)
                c.rect(x + 0.6, y - cell + 0.6, cell - 1.2, cell - 1.2, stroke=0, fill=1)
                continue

            c.setFillColor(colors.black)
            key = (r, col)
            if key in numbering:
                c.setFont("Helvetica", max(6, cell * 0.2))
                c.drawString(x + 1.5, y - (cell * 0.35), str(numbering[key]))

            if show_answers:
                c.setFont("Helvetica-Bold", max(8, cell * 0.45))
                c.drawCentredString(x + cell / 2, y - cell * 0.72, board.grid[r][col])

    return y_origin - rows * cell


def _draw_clues(
    c: canvas.Canvas,
    across: Sequence[PlacedWord],
    down: Sequence[PlacedWord],
    x: float,
    y: float,
    width: float,
) -> None:
    styles = getSampleStyleSheet()
    body = styles["BodyText"]
    body.fontName = "Helvetica"
    body.fontSize = 10
    body.leading = 12

    def draw_section(title: str, clues: Sequence[PlacedWord], y_pos: float) -> float:
        c.setFont("Helvetica-Bold", 12)
        c.drawString(x, y_pos, title)
        y_pos -= 16

        for clue in clues:
            text = f"{clue.number}. {clue.clue}"
            para = Paragraph(text, body)
            _, h = para.wrap(width, 120)
            para.drawOn(c, x, y_pos - h)
            y_pos -= h + 3
            if y_pos < 60:
                c.showPage()
                y_pos = letter[1] - 60
        return y_pos

    y = draw_section("Across", across, y)
    y -= 12
    draw_section("Down", down, y)


def export_pdfs(board: CrosswordBoard, puzzle_pdf: Path, answer_pdf: Path, title: str) -> None:
    across, down, numbering = board.number_clues()

    for out_path, show_answers, label in [
        (puzzle_pdf, False, "Puzzle"),
        (answer_pdf, True, "Answer Sheet"),
    ]:
        c = canvas.Canvas(str(out_path), pagesize=letter)
        w, h = letter

        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, h - 50, f"{title} — {label}")

        grid_top = h - 85
        grid_bottom = _draw_grid(
            c,
            board,
            numbering,
            show_answers=show_answers,
            x_origin=50,
            y_origin=grid_top,
            width=4.7 * inch,
        )

        _draw_clues(
            c,
            across,
            down,
            x=4.9 * inch,
            y=grid_top,
            width=2.8 * inch,
        )

        c.setFont("Helvetica", 9)
        c.drawString(50, max(30, grid_bottom - 20), "Generated by crossword_generator.py")
        c.save()


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a crossword from a Quizlet export file and create both puzzle and answer PDFs."
        )
    )
    parser.add_argument(
        "quizlet_file",
        type=Path,
        help="Path to Quizlet export text (term TAB definition per line). CSV with term,definition is also supported.",
    )
    parser.add_argument("--title", default="Quizlet Crossword", help="Title used in PDF headers.")
    parser.add_argument("--size", type=int, default=21, help="Maximum board size before trimming.")
    parser.add_argument("--seed", type=int, default=None, help="Optional random seed for deterministic layouts.")
    parser.add_argument("--puzzle-pdf", type=Path, default=Path("crossword_puzzle.pdf"))
    parser.add_argument("--answer-pdf", type=Path, default=Path("crossword_answers.pdf"))
    args = parser.parse_args()

    entries = parse_quizlet_file(args.quizlet_file)
    if len(entries) < 3:
        raise SystemExit("Need at least 3 valid Quizlet terms (3-15 letters) to build a crossword.")

    board = generate_board(entries, size=args.size, seed=args.seed)
    if not board.placements:
        raise SystemExit("No words could be placed on the board with the current input.")

    export_pdfs(board, args.puzzle_pdf, args.answer_pdf, args.title)
    print(f"Placed {len(board.placements)} words.")
    print(f"Puzzle PDF:  {args.puzzle_pdf.resolve()}")
    print(f"Answer PDF:  {args.answer_pdf.resolve()}")


if __name__ == "__main__":
    main()
