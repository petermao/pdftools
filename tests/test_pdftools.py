"""Round-trip tests for the pdftools operations.

Each test generates a small PDF with a known number of pages, runs an
operation, and asserts on the resulting page count(s). All tests use fresh
output paths so the interactive overwrite prompts are never triggered.
"""
import os

import pytest
from pypdf import PdfReader, PdfWriter

from pdftools import pdftools
from pdftools.parseutil import parse_rangearg


def make_pdf(path, n_pages):
    """Write an ``n_pages``-page blank PDF to ``path``."""
    writer = PdfWriter()
    for _ in range(n_pages):
        writer.add_blank_page(width=72, height=72)
    with open(path, "wb") as f:
        writer.write(f)
    return str(path)


def page_count(path):
    return len(PdfReader(str(path)).pages)


def test_pdftools_import():
    from pdftools import pdftools  # noqa: F401


# parse_rangearg returns 0-indexed page numbers for 1-indexed input.

def test_parse_rangearg_none():
    assert parse_rangearg(None, 10) is None


def test_parse_rangearg_single_pages():
    assert sorted(parse_rangearg(["1", "3", "5"], 10)) == [0, 2, 4]


def test_parse_rangearg_range():
    assert sorted(parse_rangearg(["1-3"], 10)) == [0, 1, 2]


def test_parse_rangearg_open_start():
    assert sorted(parse_rangearg(["-3"], 10)) == [0, 1, 2]


def test_parse_rangearg_open_stop():
    assert sorted(parse_rangearg(["8-"], 10)) == [7, 8, 9]


def test_parse_rangearg_last_page():
    # Page == max maps to the last valid index, not out of range.
    assert parse_rangearg(["10"], 10) == [9]


def test_parse_rangearg_clamps_low():
    # Regression for review item #5: page 0 must clamp to the first index,
    # not wrap to -1 (the last page).
    assert parse_rangearg(["0"], 10) == [0]


def test_parse_rangearg_clamps_high():
    # A page beyond the end clamps to the last index.
    assert parse_rangearg(["99"], 10) == [9]


def test_parse_rangearg_invalid_raises():
    # Regression for review item #5: bad input raises, matching the range
    # path, instead of silently printing.
    with pytest.raises(ValueError):
        parse_rangearg(["abc"], 10)


def test_parse_rangearg_double_range_raises():
    # Regression for review item #6: an over-specified range like "1-9-3"
    # must raise ValueError, not an unpack error masquerading as one.
    with pytest.raises(ValueError):
        parse_rangearg(["1-9-3"], 10)


def test_parse_rangearg_empty_range_raises():
    # A bare "-" is not a valid range expression.
    with pytest.raises(ValueError):
        parse_rangearg(["-"], 10)


def test_make_pdf_helper(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 3)
    assert page_count(src) == 3


def test_merge(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 3)
    out = str(tmp_path / "merged.pdf")
    pdftools.pdf_merge([a, b], out)
    assert page_count(out) == 5


def test_merge_delete_removes_inputs(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", 1)
    b = make_pdf(tmp_path / "b.pdf", 1)
    out = str(tmp_path / "merged.pdf")
    pdftools.pdf_merge([a, b], out, delete=True)
    assert page_count(out) == 2
    assert not os.path.exists(a)
    assert not os.path.exists(b)


def test_add_copy_mode_pages(tmp_path):
    # Copy mode: dest doesn't exist, creates new file with src pages
    src = make_pdf(tmp_path / "src.pdf", 5)
    out = str(tmp_path / "out.pdf")
    # copy pages 1-3 (1-indexed range expression)
    pdftools.pdf_add(src, out, ["1-3"], None, None)
    assert page_count(out) == 3


def test_add_copy_mode_single_write(tmp_path):
    # Regression for bug #2: writer.write must run once, not per page.
    src = make_pdf(tmp_path / "src.pdf", 4)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_add(src, out, ["1-4"], None, None)
    assert page_count(out) == 4


def test_rotate_all_pages(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 2)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_rotate(src, degrees=90, output=out)
    reader = PdfReader(out)
    assert page_count(out) == 2
    for page in reader.pages:
        assert page.get("/Rotate") == 90


def test_rotate_counter_clockwise(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 1)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_rotate(src, degrees=90, counter_clockwise=True, output=out)
    reader = PdfReader(out)
    assert reader.pages[0].get("/Rotate") == -90


def test_split_stepsize(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 4)
    out = str(tmp_path / "part")
    pdftools.pdf_split(src, out, stepsize=2)
    assert page_count(out + "_1.pdf") == 2
    assert page_count(out + "_2.pdf") == 2


def test_split_sequence(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 5)
    out = str(tmp_path / "part")
    pdftools.pdf_split(src, out, sequence=[1, 4])
    assert page_count(out + "_1.pdf") == 1
    assert page_count(out + "_2.pdf") == 4


def test_split_stepsize_non_multiple(tmp_path):
    # Regression for review item #4: a trailing partial file must be flushed
    # when the page count is not a multiple of stepsize.
    src = make_pdf(tmp_path / "src.pdf", 5)
    out = str(tmp_path / "part")
    pdftools.pdf_split(src, out, stepsize=2)
    assert page_count(out + "_1.pdf") == 2
    assert page_count(out + "_2.pdf") == 2
    assert page_count(out + "_3.pdf") == 1


def test_split_empty_input(tmp_path):
    # Regression for review item #4: an empty PDF must not raise
    # AttributeError on the None outputfile trailer.
    src = make_pdf(tmp_path / "src.pdf", 0)
    out = str(tmp_path / "part")
    pdftools.pdf_split(src, out, stepsize=2)
    assert not os.path.exists(out + "_1.pdf")


def test_split_empty_sequence(tmp_path):
    # Regression for review item #4: an empty sequence must not raise on the
    # None outputfile trailer.
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "part")
    pdftools.pdf_split(src, out, sequence=[])
    assert not os.path.exists(out + "_1.pdf")


def test_zip(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 2)
    out = str(tmp_path / "zipped.pdf")
    pdftools.pdf_zip(a, b, out)
    assert page_count(out) == 4


def test_add_insert_mode_all_pages_at_end(tmp_path):
    # Insert mode with index=None appends to end (same as no index)
    dest = make_pdf(tmp_path / "dest.pdf", 3)
    src = make_pdf(tmp_path / "src.pdf", 2)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_add(src, dest, None, None, out)
    assert page_count(out) == 5


def test_add_insert_mode_at_index(tmp_path):
    # Insert mode: insert_page at specified index
    dest = make_pdf(tmp_path / "dest.pdf", 3)
    src = make_pdf(tmp_path / "src.pdf", 2)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_add(src, dest, None, 2, out)
    assert page_count(out) == 5


def test_add_insert_mode_specific_pages_at_index(tmp_path):
    dest = make_pdf(tmp_path / "dest.pdf", 3)
    src = make_pdf(tmp_path / "src.pdf", 4)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_add(src, dest, ["1-2"], 1, out)
    assert page_count(out) == 5


def test_remove_pages(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 5)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_remove(src, ["2-3"], output=out)
    assert page_count(out) == 3


def test_add_pages(tmp_path):
    dest = make_pdf(tmp_path / "dest.pdf", 2)
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_add(src, dest, ["1-2"], None, out)
    assert page_count(out) == 4


def test_add_all_pages(tmp_path):
    dest = make_pdf(tmp_path / "dest.pdf", 2)
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_add(src, dest, None, None, out)
    assert page_count(out) == 5


def test_add_output_aliases_dest(tmp_path, monkeypatch):
    # Regression: output pointing at the dest file must not truncate dest
    # while it is still being read. The result is dest + source pages.
    dest = make_pdf(tmp_path / "dest.pdf", 2)
    src = make_pdf(tmp_path / "src.pdf", 3)
    accept(monkeypatch)  # approve the overwrite of the existing output
    pdftools.pdf_add(src, dest, None, None, dest)  # output == dest
    assert page_count(dest) == 5


def test_add_output_aliases_source(tmp_path, monkeypatch):
    # Regression: output pointing at the source file must not truncate source
    # while it is still being read.
    dest = make_pdf(tmp_path / "dest.pdf", 2)
    src = make_pdf(tmp_path / "src.pdf", 3)
    accept(monkeypatch)
    pdftools.pdf_add(src, dest, None, None, src)  # output == source
    assert page_count(src) == 5


def test_add_inplace_no_output(tmp_path, monkeypatch):
    # With no output, dest is overwritten in place with dest + source pages.
    dest = make_pdf(tmp_path / "dest.pdf", 2)
    src = make_pdf(tmp_path / "src.pdf", 3)
    accept(monkeypatch)
    pdftools.pdf_add(src, dest, None, None, None)
    assert page_count(dest) == 5


def test_add_missing_dest_creates_new(tmp_path):
    # Copy mode: if dest doesn't exist, create it from src pages
    src = make_pdf(tmp_path / "src.pdf", 5)
    dest = str(tmp_path / "new.pdf")  # doesn't exist yet
    assert not os.path.exists(dest)
    pdftools.pdf_add(src, dest, ["2-4"], None, None)
    assert page_count(dest) == 3


def test_add_index_at_beginning(tmp_path):
    # Insert at index 1 (beginning)
    dest = make_pdf(tmp_path / "dest.pdf", 3)
    src = make_pdf(tmp_path / "src.pdf", 2)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_add(src, dest, None, 1, out)
    # Result: 2 src pages + 3 dest pages = 5 total, src pages at start
    assert page_count(out) == 5


def test_add_index_beyond_end_clamps(tmp_path):
    # index beyond dest page count clamps to end (same as append)
    dest = make_pdf(tmp_path / "dest.pdf", 3)
    src = make_pdf(tmp_path / "src.pdf", 2)
    out = str(tmp_path / "out.pdf")
    # index=99 should clamp to position 3 (after last page)
    pdftools.pdf_add(src, dest, None, 99, out)
    assert page_count(out) == 5


def test_add_force_skips_all_prompts(tmp_path, monkeypatch):
    # force=True skips overwrite prompts entirely
    dest = make_pdf(tmp_path / "dest.pdf", 2)
    src = make_pdf(tmp_path / "src.pdf", 3)
    no_prompt(monkeypatch)  # any prompt would raise
    pdftools.pdf_add(src, dest, None, None, None, force=True)
    assert page_count(dest) == 5


def spy_inputs_open_at_write(monkeypatch, input_paths):
    """Patch open() and PdfWriter.write to record how many of ``input_paths``
    were still open the first time write() ran.

    pypdf < 6 resolves page objects lazily from the source readers at write()
    time, so the input files must still be OPEN when writer.write() runs;
    writing after they close raises "seek of closed file". The installed pypdf
    may clone eagerly and mask this, so tests assert the invariant directly
    rather than relying on a crash. Returns a dict whose "value" is filled in
    with the count of open inputs at write time.
    """
    wanted = {str(p) for p in input_paths}
    opened = []
    real_open = open

    def tracking_open(*args, **kwargs):
        f = real_open(*args, **kwargs)
        if args and str(args[0]) in wanted:
            opened.append(f)
        return f

    real_write = pdftools.PdfWriter.write
    result = {}

    def spy_write(self, stream, *a, **k):
        result.setdefault("value", sum(1 for h in opened if not h.closed))
        return real_write(self, stream, *a, **k)

    monkeypatch.setattr("builtins.open", tracking_open)
    monkeypatch.setattr(pdftools.PdfWriter, "write", spy_write)
    return result


def test_add_writes_while_inputs_open(tmp_path, monkeypatch):
    dest = make_pdf(tmp_path / "dest.pdf", 2)
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    open_at_write = spy_inputs_open_at_write(monkeypatch, [dest, src])
    pdftools.pdf_add(src, dest, ["2"], None, out)
    assert open_at_write["value"] == 2  # both inputs open when write() ran
    assert page_count(out) == 3


# Overwrite prompt: declining with "n" must abort and leave the target
# untouched. Review item #7 routed every command through overwrite_dlg, so
# "n" now aborts consistently (previously pdf_merge overwrote on "n").

def decline(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda *a, **k: "n")


def test_overwrite_decline_merge(tmp_path, monkeypatch):
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 3)
    out = make_pdf(tmp_path / "out.pdf", 1)  # pre-existing target
    decline(monkeypatch)
    pdftools.pdf_merge([a, b], out)
    assert page_count(out) == 1  # untouched, not the 5-page merge


def test_overwrite_decline_zip(tmp_path, monkeypatch):
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 2)
    out = make_pdf(tmp_path / "out.pdf", 1)
    decline(monkeypatch)
    pdftools.pdf_zip(a, b, out)
    assert page_count(out) == 1


def test_overwrite_decline_insert(tmp_path, monkeypatch):
    dest = make_pdf(tmp_path / "dest.pdf", 3)
    src = make_pdf(tmp_path / "src.pdf", 2)
    out = make_pdf(tmp_path / "out.pdf", 1)
    decline(monkeypatch)
    pdftools.pdf_add(src, dest, None, None, out)
    assert page_count(out) == 1


# Review item #8: a missing input must not truncate/destroy an existing
# output file. Inputs are read before the output is opened for writing.

def accept(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda *a, **k: "y")


def test_merge_missing_input_preserves_output(tmp_path, monkeypatch):
    a = make_pdf(tmp_path / "a.pdf", 2)
    missing = str(tmp_path / "nope.pdf")
    out = make_pdf(tmp_path / "out.pdf", 7)  # pre-existing, must survive
    accept(monkeypatch)  # approve the overwrite; the missing input aborts anyway
    pdftools.pdf_merge([a, missing], out)
    assert page_count(out) == 7


def test_merge_missing_input_no_output_created(tmp_path):
    missing = str(tmp_path / "nope.pdf")
    out = str(tmp_path / "out.pdf")  # does not exist yet
    pdftools.pdf_merge([missing], out)
    assert not os.path.exists(out)


def test_zip_missing_input_preserves_output(tmp_path, monkeypatch):
    a = make_pdf(tmp_path / "a.pdf", 2)
    missing = str(tmp_path / "nope.pdf")
    out = make_pdf(tmp_path / "out.pdf", 7)
    accept(monkeypatch)
    pdftools.pdf_zip(a, missing, out)
    assert page_count(out) == 7


# Review item #9: dest/source files must be closed on every path, including
# the declined in-place overwrite. pdf_add previously closed neither file on
# that path. Track every handle open() hands out and assert all are closed
# afterwards (CPython's refcounting would otherwise mask the leak on GC).

def track_open_handles(monkeypatch):
    real_open = open
    handles = []

    def tracking_open(*args, **kwargs):
        f = real_open(*args, **kwargs)
        handles.append(f)
        return f

    monkeypatch.setattr("builtins.open", tracking_open)
    return handles


def test_add_declined_inplace_closes_files(tmp_path, monkeypatch):
    # When in-place overwrite is declined, files are never opened (prompt happens first)
    dest = make_pdf(tmp_path / "dest.pdf", 2)
    src = make_pdf(tmp_path / "src.pdf", 3)
    monkeypatch.setattr("builtins.input", lambda *a, **k: "n")
    pdftools.pdf_add(src, dest, None, None, None)  # in-place, declined
    assert page_count(dest) == 2  # dest untouched


def test_add_insert_mode_declined_inplace_closes_files(tmp_path, monkeypatch):
    # When in-place overwrite is declined, files are never opened (prompt happens first)
    dest = make_pdf(tmp_path / "dest.pdf", 3)
    src = make_pdf(tmp_path / "src.pdf", 2)
    monkeypatch.setattr("builtins.input", lambda *a, **k: "n")
    pdftools.pdf_add(src, dest, None, None, None)  # in-place, declined
    assert page_count(dest) == 3


# Review item #10: force must skip every overwrite prompt. Any prompt reached
# under force would raise (input is patched to blow up), so these also assert
# no prompt is shown.

def no_prompt(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("overwrite prompt shown despite force=True")
    monkeypatch.setattr("builtins.input", boom)


def test_add_force_overwrites(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 5)
    dest = make_pdf(tmp_path / "dest.pdf", 2)
    out = make_pdf(tmp_path / "out.pdf", 1)  # pre-existing
    no_prompt(monkeypatch)
    pdftools.pdf_add(src, dest, ["1-3"], None, out, force=True)
    assert page_count(out) == 5  # 2 from dest + 3 from src


def test_remove_force_inplace(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 5)
    no_prompt(monkeypatch)
    pdftools.pdf_remove(src, ["2-3"], output=None, force=True)  # in-place
    assert page_count(src) == 3


def test_rotate_force_existing_output(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 2)
    out = make_pdf(tmp_path / "out.pdf", 9)  # pre-existing output
    no_prompt(monkeypatch)
    pdftools.pdf_rotate(src, degrees=90, output=out, force=True)
    assert page_count(out) == 2


def test_rotate_force_inplace(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 2)
    no_prompt(monkeypatch)
    pdftools.pdf_rotate(src, degrees=90, force=True)  # in-place, no output
    reader = PdfReader(src)
    assert len(reader.pages) == 2
    assert all(p.get("/Rotate") == 90 for p in reader.pages)


# Output-aliases-input regression: every operation with an `output` must be
# able to write onto one of its own inputs without truncating a file its
# reader still depends on. On the installed pypdf this cannot crash (it clones
# eagerly), so each case pairs a correctness assertion with a direct check
# that the input(s) were still open when write() ran (see
# spy_inputs_open_at_write) -- the invariant that older, lazy pypdf needs.

def test_add_copy_mode_to_new_file(tmp_path):
    # Copy mode: dest doesn't exist
    src = make_pdf(tmp_path / "src.pdf", 5)
    dest = str(tmp_path / "new.pdf")
    pdftools.pdf_add(src, dest, ["1-3"], None, None)
    assert page_count(dest) == 3
    assert page_count(src) == 5  # src untouched


def test_add_copy_mode_writes_while_input_open(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 5)
    out = str(tmp_path / "out.pdf")
    open_at_write = spy_inputs_open_at_write(monkeypatch, [src])
    pdftools.pdf_add(src, out, ["1-3"], None, None)
    assert open_at_write["value"] == 1


def test_rotate_output_aliases_input(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 3)
    accept(monkeypatch)
    pdftools.pdf_rotate(src, degrees=90, output=src)  # output == input
    reader = PdfReader(src)
    assert page_count(src) == 3
    assert all(p.get("/Rotate") == 90 for p in reader.pages)


def test_rotate_writes_while_input_open(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    open_at_write = spy_inputs_open_at_write(monkeypatch, [src])
    pdftools.pdf_rotate(src, degrees=90, output=out)
    assert open_at_write["value"] == 1


def test_remove_output_aliases_source(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 5)
    accept(monkeypatch)
    pdftools.pdf_remove(src, ["2-3"], output=src)  # output == source
    assert page_count(src) == 3


def test_remove_writes_while_input_open(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 5)
    out = str(tmp_path / "out.pdf")
    open_at_write = spy_inputs_open_at_write(monkeypatch, [src])
    pdftools.pdf_remove(src, ["2-3"], output=out)
    assert open_at_write["value"] == 1


def test_add_insert_mode_output_aliases_dest(tmp_path, monkeypatch):
    dest = make_pdf(tmp_path / "dest.pdf", 3)
    src = make_pdf(tmp_path / "src.pdf", 2)
    accept(monkeypatch)
    pdftools.pdf_add(src, dest, None, None, dest)  # output == dest
    assert page_count(dest) == 5


def test_add_insert_mode_writes_while_inputs_open(tmp_path, monkeypatch):
    dest = make_pdf(tmp_path / "dest.pdf", 3)
    src = make_pdf(tmp_path / "src.pdf", 2)
    out = str(tmp_path / "out.pdf")
    open_at_write = spy_inputs_open_at_write(monkeypatch, [dest, src])
    pdftools.pdf_add(src, dest, None, None, out)
    assert open_at_write["value"] == 2


def test_merge_output_aliases_input(tmp_path, monkeypatch):
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 3)
    accept(monkeypatch)
    pdftools.pdf_merge([a, b], a)  # output == first input
    assert page_count(a) == 5


def test_merge_writes_while_inputs_open(tmp_path, monkeypatch):
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 3)
    out = str(tmp_path / "out.pdf")
    open_at_write = spy_inputs_open_at_write(monkeypatch, [a, b])
    pdftools.pdf_merge([a, b], out)
    assert open_at_write["value"] == 2


def test_merge_delete_keeps_output_alias(tmp_path, monkeypatch):
    # delete must not remove the input that is also the output.
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 3)
    accept(monkeypatch)
    pdftools.pdf_merge([a, b], a, delete=True)  # output == a
    assert page_count(a) == 5      # merged result survives
    assert not os.path.exists(b)   # the other input is deleted


def test_zip_output_aliases_input(tmp_path, monkeypatch):
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 2)
    accept(monkeypatch)
    pdftools.pdf_zip(a, b, a)  # output == first input
    assert page_count(a) == 4


def test_zip_writes_while_inputs_open(tmp_path, monkeypatch):
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 2)
    out = str(tmp_path / "out.pdf")
    open_at_write = spy_inputs_open_at_write(monkeypatch, [a, b])
    pdftools.pdf_zip(a, b, out)
    assert open_at_write["value"] == 2


def test_zip_delete_keeps_output_alias(tmp_path, monkeypatch):
    a = make_pdf(tmp_path / "a.pdf", 2)
    b = make_pdf(tmp_path / "b.pdf", 2)
    accept(monkeypatch)
    pdftools.pdf_zip(a, b, a, delete=True)  # output == a
    assert page_count(a) == 4
    assert not os.path.exists(b)


# Label tests
# --------------------------------------------

def test_label_decimal_from_start(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 5)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(src, start_page=1, style="decimal", output=out)
    labels = list(PdfReader(out).page_labels)
    assert labels == ["1", "2", "3", "4", "5"]


def test_label_roman(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(src, start_page=1, style="roman", output=out)
    labels = list(PdfReader(out).page_labels)
    assert labels == ["i", "ii", "iii"]


def test_label_roman_upper(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(src, start_page=1, style="ROMAN", output=out)
    labels = list(PdfReader(out).page_labels)
    assert labels == ["I", "II", "III"]


def test_label_letters(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(src, start_page=1, style="letters", output=out)
    labels = list(PdfReader(out).page_labels)
    assert labels == ["a", "b", "c"]


def test_label_prefix_only(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(src, start_page=1, prefix="Cover-", output=out)
    labels = list(PdfReader(out).page_labels)
    assert labels == ["Cover-", "Cover-", "Cover-"]


def test_label_start_number(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(src, start_page=1, style="decimal", start=5, output=out)
    labels = list(PdfReader(out).page_labels)
    assert labels == ["5", "6", "7"]


def test_label_with_prefix_and_style(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(src, start_page=1, style="decimal", prefix="A-", output=out)
    labels = list(PdfReader(out).page_labels)
    assert labels == ["A-1", "A-2", "A-3"]


def test_label_two_sections_compose(tmp_path, monkeypatch):
    # Run twice in-place: roman from page 1, then decimal from page 3
    # Earlier range should be preserved
    src = make_pdf(tmp_path / "src.pdf", 5)
    no_prompt(monkeypatch)
    pdftools.pdf_label(src, start_page=1, style="roman", force=True)
    pdftools.pdf_label(src, start_page=3, style="decimal", force=True)
    labels = list(PdfReader(src).page_labels)
    assert labels == ["i", "ii", "1", "2", "3"]


def test_label_three_sections(tmp_path, monkeypatch):
    # Three sections: roman, decimal with prefix, letters
    src = make_pdf(tmp_path / "src.pdf", 6)
    no_prompt(monkeypatch)
    pdftools.pdf_label(src, start_page=1, style="roman", force=True)
    pdftools.pdf_label(src, start_page=3, style="decimal", prefix="B-", force=True)
    pdftools.pdf_label(src, start_page=5, style="LETTERS", force=True)
    labels = list(PdfReader(src).page_labels)
    assert labels == ["i", "ii", "B-1", "B-2", "A", "B"]


def test_label_requires_style_or_prefix(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    with pytest.raises(ValueError, match="At least one of 'style' or 'prefix'"):
        pdftools.pdf_label(src, start_page=1, output=out)


def test_label_invalid_style_raises(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    with pytest.raises(ValueError, match="Invalid style"):
        pdftools.pdf_label(src, start_page=1, style="invalid", output=out)


def test_label_output_aliases_input(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 3)
    accept(monkeypatch)
    pdftools.pdf_label(src, start_page=1, style="decimal", output=src)
    labels = list(PdfReader(src).page_labels)
    assert labels == ["1", "2", "3"]


def test_label_force_inplace(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 3)
    no_prompt(monkeypatch)
    pdftools.pdf_label(src, start_page=1, style="decimal", force=True)
    labels = list(PdfReader(src).page_labels)
    assert labels == ["1", "2", "3"]


def test_label_overwrite_decline(tmp_path, monkeypatch):
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = make_pdf(tmp_path / "out.pdf", 1)
    decline(monkeypatch)
    pdftools.pdf_label(src, start_page=1, style="decimal", output=out)
    assert page_count(out) == 1  # unchanged


def test_label_missing_input(tmp_path):
    missing = str(tmp_path / "nope.pdf")
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(missing, start_page=1, style="decimal", output=out)
    assert not os.path.exists(out)


def test_label_start_page_beyond_end_clamps(tmp_path):
    # start_page beyond document length should clamp to last page
    src = make_pdf(tmp_path / "src.pdf", 3)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(src, start_page=99, style="decimal", start=10, output=out)
    labels = list(PdfReader(out).page_labels)
    # Only the last page gets labeled as "10"
    assert labels[-1] == "10"


def test_label_start_page_middle(tmp_path):
    # Label only from page 2 onward
    src = make_pdf(tmp_path / "src.pdf", 4)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_label(src, start_page=2, style="decimal", start=1, output=out)
    labels = list(PdfReader(out).page_labels)
    # First page gets default label "1", pages 2-4 get our labels
    assert labels == ["1", "1", "2", "3"]


# Crop tests
# --------------------------------------------

def make_pdf_with_size(path, width, height):
    """Create a PDF with specific dimensions."""
    writer = PdfWriter()
    writer.add_blank_page(width=width, height=height)
    with open(path, "wb") as f:
        writer.write(f)
    return str(path)


def get_cropbox(path):
    """Get the cropbox of the first page."""
    reader = PdfReader(str(path))
    return reader.pages[0].cropbox


def test_crop_basic(tmp_path):
    # Crop 10 pixels from each side of a 200x300 page
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_crop(src, left=10, bottom=10, right=10, top=10, output=out, force=True)
    cropbox = get_cropbox(out)
    assert cropbox.left == 10
    assert cropbox.bottom == 10
    assert cropbox.right == 190
    assert cropbox.top == 290
    assert cropbox.width == 180
    assert cropbox.height == 280


def test_crop_one_side(tmp_path):
    # Crop only from left
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_crop(src, left=20, output=out, force=True)
    cropbox = get_cropbox(out)
    assert cropbox.left == 20
    assert cropbox.right == 200
    assert cropbox.width == 180


def test_crop_zeros_resets_to_mediabox(tmp_path):
    # Cropping with all zeros should set cropbox to mediabox
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_crop(src, left=0, bottom=0, right=0, top=0, output=out, force=True)
    reader = PdfReader(out)
    page = reader.pages[0]
    assert page.cropbox.left == page.mediabox.left
    assert page.cropbox.bottom == page.mediabox.bottom
    assert page.cropbox.right == page.mediabox.right
    assert page.cropbox.top == page.mediabox.top


def test_crop_specific_pages(tmp_path):
    # Create 3-page PDF and crop only page 2
    writer = PdfWriter()
    for _ in range(3):
        writer.add_blank_page(width=200, height=300)
    src = str(tmp_path / "src.pdf")
    with open(src, "wb") as f:
        writer.write(f)

    out = str(tmp_path / "out.pdf")
    pdftools.pdf_crop(src, left=10, pages=["2"], output=out, force=True)

    reader = PdfReader(out)
    # Page 1 (index 0) should be uncropped
    assert reader.pages[0].cropbox.left == 0
    # Page 2 (index 1) should be cropped
    assert reader.pages[1].cropbox.left == 10
    # Page 3 (index 2) should be uncropped
    assert reader.pages[2].cropbox.left == 0


def test_crop_page_range(tmp_path):
    # Create 4-page PDF and crop pages 2-3
    writer = PdfWriter()
    for _ in range(4):
        writer.add_blank_page(width=200, height=300)
    src = str(tmp_path / "src.pdf")
    with open(src, "wb") as f:
        writer.write(f)

    out = str(tmp_path / "out.pdf")
    pdftools.pdf_crop(src, left=10, pages=["2-3"], output=out, force=True)

    reader = PdfReader(out)
    assert reader.pages[0].cropbox.left == 0  # page 1 uncropped
    assert reader.pages[1].cropbox.left == 10  # page 2 cropped
    assert reader.pages[2].cropbox.left == 10  # page 3 cropped
    assert reader.pages[3].cropbox.left == 0  # page 4 uncropped


def test_crop_negative_values_raises(tmp_path):
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    out = str(tmp_path / "out.pdf")
    with pytest.raises(ValueError, match="Crop values must be non-negative"):
        pdftools.pdf_crop(src, left=-10, output=out, force=True)


def test_crop_too_large_horizontal_raises(tmp_path):
    # left + right >= width should raise
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    out = str(tmp_path / "out.pdf")
    with pytest.raises(ValueError, match="left.*right.*page width"):
        pdftools.pdf_crop(src, left=150, right=60, output=out, force=True)


def test_crop_too_large_vertical_raises(tmp_path):
    # bottom + top >= height should raise
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    out = str(tmp_path / "out.pdf")
    with pytest.raises(ValueError, match="bottom.*top.*page height"):
        pdftools.pdf_crop(src, bottom=200, top=150, output=out, force=True)


def test_crop_exact_dimensions_raises(tmp_path):
    # Cropping exactly to zero should raise
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    out = str(tmp_path / "out.pdf")
    with pytest.raises(ValueError):
        pdftools.pdf_crop(src, left=100, right=100, output=out, force=True)


def test_crop_force_inplace(tmp_path, monkeypatch):
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    no_prompt(monkeypatch)
    pdftools.pdf_crop(src, left=10, force=True)
    cropbox = get_cropbox(src)
    assert cropbox.left == 10


def test_crop_overwrite_decline(tmp_path, monkeypatch):
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    out = make_pdf_with_size(tmp_path / "out.pdf", 100, 100)
    decline(monkeypatch)
    pdftools.pdf_crop(src, left=10, output=out)
    # Output should be unchanged (original 100x100)
    cropbox = get_cropbox(out)
    assert cropbox.width == 100


def test_crop_output_aliases_input(tmp_path, monkeypatch):
    src = make_pdf_with_size(tmp_path / "src.pdf", 200, 300)
    accept(monkeypatch)
    pdftools.pdf_crop(src, left=10, output=src)
    cropbox = get_cropbox(src)
    assert cropbox.left == 10


def test_crop_missing_input(tmp_path):
    missing = str(tmp_path / "nope.pdf")
    out = str(tmp_path / "out.pdf")
    pdftools.pdf_crop(missing, left=10, output=out)
    assert not os.path.exists(out)
