"""
test_writeoff_text.py

Write-off status from listing text (problem_detector.detect_writeoff_from_text →
keyword_detector.detect_writeoff). Substring matching excluded 262 of 424 listings
as write-offs on 14 Dec 2026: "not cat N or S" → cat_n, "cat and" → cat_a,
"misfire" → fire, "Not a write off" → cat_n, "flood light" → flood.

A missed write-off surfaces a car we must never show, so negation only counts when
it sits right before the category ("No MOT, Cat S" and "no keys cat n" stay flagged).

Run from the repo root:
    python -m pytest tests/unit/test_writeoff_text.py -v
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.problem_detector import detect_writeoff_from_text


def _wo(description, title="Ford Focus 1.6 2012"):
    return detect_writeoff_from_text(title, description).value


@pytest.mark.parametrize("description", [
    "HPI clear, not cat N or S",
    "Never been cat a,b,c or d",
    "engine misfire on cylinder 2",
    "fires up first time",
    "comes with cat and dog guard",
    "No accidents. Not a write off",
    "not recorded as an insurance write-off",
    "never been an insurance write off",
    "has no history of being a write off",
    "not been written off",
    "flood light upgrade",
    "not been in a flood, no water damage",
    "no structural damage",
    "Catalytic converter replaced, a good runner",
    "replaced cat a month ago",
    "HPI clear, no cat",
    "Mercedes C class AMG line",
    "salvage yard nearby",
    "is not a cat s",
    "non cat",
    "",
])
def test_clean_text_is_clean(description):
    assert _wo(description) == "clean"


@pytest.mark.parametrize("description,category", [
    ("Cat A - salvage only", "cat_a"),
    ("Category B", "cat_b"),
    ("Cat S recorded, light damage repaired", "cat_s"),
    ("CAT C repaired", "cat_s"),              # old Cat C → cat_s
    ("Cat D on hpi", "cat_n"),                # old Cat D → cat_n
    ("previously Cat N, repaired professionally", "cat_n"),
    ("cat-n", "cat_n"),
    ("insurance write off", "cat_n"),
    ("Not cat S but it is Cat N", "cat_n"),   # 'but' ends the negation
    ("No MOT, Cat S", "cat_s"),               # the negation belongs to the MOT
    ("no reserve, cat n recorded", "cat_n"),
    ("spares or repair no keys cat n", "cat_n"),
    ("no service history cat s", "cat_s"),
    ("Cat N - no damage visible", "cat_n"),
    ("car was in a flood", "flood"),
    ("Burnt out shell", "fire"),
    ("engine fire, front end burnt", "fire"),
    ("bent chassis", "cat_s"),
])
def test_stated_write_off_is_found(description, category):
    assert _wo(description) == category


def test_title_counts_too():
    assert _wo("", title="BMW 320d 2015 Cat N") == "cat_n"


def test_most_severe_wins():
    assert _wo("Cat N, flood damaged") == "flood"
    assert _wo("Cat S. Also previously cat N") == "cat_s"
