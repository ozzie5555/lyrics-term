"""Parser tests. These must all pass before any UI work matters."""

from __future__ import annotations

import pytest

from lirik.errors import ParseError
from lirik.lrc import parse, to_lrc


def test_plain_lyrics_get_sequential_times():
    lyr = parse("baris satu\nbaris dua\nbaris tiga")
    assert not lyr.synced
    assert [l.time for l in lyr.lines] == [0.0, 1.0, 2.0]
    assert lyr.lines[1].text == "baris dua"


def test_synced_basic():
    lyr = parse("[00:12.50]halo dunia\n[00:15.00]baris dua")
    assert lyr.synced
    assert lyr.lines[0].time == pytest.approx(12.5)
    assert lyr.lines[1].time == pytest.approx(15.0)
    assert lyr.lines[0].text == "halo dunia"


def test_centiseconds_and_milliseconds():
    assert parse("[00:01.5]a").lines[0].time == pytest.approx(1.5)
    assert parse("[00:01.05]a").lines[0].time == pytest.approx(1.05)
    assert parse("[00:01.500]a").lines[0].time == pytest.approx(1.5)


def test_colon_fraction_variant():
    assert parse("[00:01:50]a").lines[0].time == pytest.approx(1.5)


def test_minutes_over_ten():
    assert parse("[12:34.00]a").lines[0].time == pytest.approx(754.0)


def test_multi_timestamp_repeats_line():
    lyr = parse("[00:10.00][00:20.00]chorus")
    assert len(lyr.lines) == 2
    assert lyr.lines[0].text == lyr.lines[1].text == "chorus"
    assert [l.time for l in lyr.lines] == pytest.approx([10.0, 20.0])


def test_offset_tag_shifts_times():
    lyr = parse("[offset:+500]\n[00:10.00]a")
    assert lyr.lines[0].time == pytest.approx(9.5)


def test_negative_offset_tag():
    lyr = parse("[offset:-500]\n[00:10.00]a")
    assert lyr.lines[0].time == pytest.approx(10.5)


def test_metadata_tags_are_not_lyrics():
    lyr = parse("[ar:Artis]\n[ti:Judul]\n[al:Album]\n[00:01.00]isi")
    assert len(lyr.lines) == 1
    assert lyr.lines[0].text == "isi"


def test_enhanced_word_timing_is_stripped():
    lyr = parse("[00:05.00]<00:05.00>Ha<00:05.50>lo")
    assert lyr.lines[0].text == "Halo"


def test_unsorted_input_is_sorted():
    lyr = parse("[00:30.00]akhir\n[00:10.00]awal")
    assert [l.text for l in lyr.lines] == ["awal", "akhir"]


def test_duplicate_lines_collapsed():
    lyr = parse("[00:10.00]a\n[00:10.00]a")
    assert len(lyr.lines) == 1


def test_empty_input_raises():
    with pytest.raises(ParseError):
        parse("   \n\n  ")


def test_garbage_lines_do_not_crash():
    lyr = parse("[bad]not a stamp\n[00:01.00]ok")
    assert lyr.synced
    assert lyr.lines[-1].text == "ok"


def test_plain_text_property():
    lyr = parse("[00:01.00]a\n[00:02.00]b")
    assert lyr.plain_text == "a\nb"


def test_roundtrip_to_lrc():
    lyr = parse("[00:12.50]halo\n[01:01.25]dunia")
    again = parse(to_lrc(lyr))
    assert [round(l.time, 2) for l in again.lines] == pytest.approx([12.5, 61.25])
    assert [l.text for l in again.lines] == ["halo", "dunia"]


def test_last_time():
    lyr = parse("[00:01.00]a\n[00:42.00]b")
    assert lyr.last_time == pytest.approx(42.0)


def test_blank_lyric_line_preserved_in_timing():
    lyr = parse("[00:01.00]isi\n[00:05.00]\n[00:09.00]lagi")
    assert len(lyr.lines) == 3
    assert lyr.lines[1].is_blank
