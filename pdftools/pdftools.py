import os
from tempfile import NamedTemporaryFile
from shutil import move
from pypdf import PdfReader, PdfWriter
from pdftools.parseutil import parse_rangearg, limit


# Map friendly style names to pypdf PageLabelStyle codes
LABEL_STYLES = {
    "decimal": "/D",
    "roman": "/r",
    "roman-lower": "/r",
    "ROMAN": "/R",
    "roman-upper": "/R",
    "letters": "/a",
    "letters-lower": "/a",
    "LETTERS": "/A",
    "letters-upper": "/A",
}


def overwrite_dlg(filename):
    ans = input("Overwrite file '%s'? Yes/No [Y/n]: " % filename).lower()
    if ans in ["y", ""]:
        return True

    return False


def _write_tempfile(writer):
    """Write ``writer`` to a new temporary file and return its path.

    Call this while the source readers' input files are still open: pypdf
    resolves page objects lazily at write() time, so writing after the inputs
    close raises "seek of closed file" on the pypdf versions this package
    supports.
    """
    tempfile = NamedTemporaryFile(delete=False)
    writer.write(tempfile)
    tempfile.close()
    return tempfile.name


def _move_into_place(tmp_path, target):
    """Move a finished temp file onto ``target``, replacing it if present.

    Call this only after every input file has been closed. Moving onto a file
    that aliases a still-open input would truncate a file the reader depends on
    (and fails outright on Windows, where a rename onto an open file is
    rejected). Removing the target first keeps the move working across
    platforms and filesystems.
    """
    if os.path.isfile(target):
        os.remove(target)
    move(tmp_path, target)


def pdf_merge(inputs: list[str], output: str, delete: bool = False):
    """
    Merge multiple Pdf input files in one output file.
    :param inputs: input files
    :param output: output file
    :param delete: delete input files after completion if true

    """
    writer = PdfWriter()
    if os.path.isfile(output) and not overwrite_dlg(output):
        return

    # Read all inputs and write the result to a temp file before touching the
    # output, so a missing input does not destroy an existing output and the
    # output may safely be one of the inputs (merge -o a.pdf a.pdf b.pdf). The
    # temp file is written while the inputs are open (pypdf reads lazily) and
    # moved into place only after they close.
    infiles = []
    tmp = None
    try:
        for filename in inputs:
            f = open(filename, "rb")
            infiles.append(f)
            reader = PdfReader(f)
            for page in reader.pages:
                writer.add_page(page)
        tmp = _write_tempfile(writer)
    except FileNotFoundError as e:
        print(e.strerror + ": " + e.filename)
        return
    finally:
        for f in infiles:
            f.close()

    _move_into_place(tmp, output)

    if delete:
        # Never delete an input that is the output we just wrote.
        for filename in inputs:
            if not os.path.samefile(filename, output):
                os.remove(filename)


def pdf_rotate(
    input: str,
    degrees: int = 90,
    counter_clockwise: bool = False,
    pages: list[str] = None,
    output: str = None,
    force: bool = False,
):
    """
    Rotate the given Pdf files clockwise or counter clockwise.
    :param inputs: pdf files
    :param degrees: number of degrees to rotate the page(s)
    :param counter_clockwise: rotate counter clockwise if true else clockwise
    :param pages: list of page numbers to rotate, if None all pages will be
        rotated
    :param force: skip overwrite prompts if true
    :raises ValueError: if degrees is not a multiple of 90
    """
    # pypdf's page.rotate() only accepts multiples of 90; validate here so
    # a bad value fails cleanly before any file is opened or written.
    if degrees % 90 != 0:
        raise ValueError("degrees must be a multiple of 90")

    # Confirm an explicit-output overwrite up front. The in-place case is
    # confirmed after the input is read, below.
    if output is not None and os.path.isfile(output):
        if not (force or overwrite_dlg(output)):
            return

    # Determine the target now; the file itself is written via a temp file and
    # moved into place after the input closes, so the target may safely alias
    # the input (e.g. rotate -o src.pdf src.pdf).
    target = output if output is not None else input

    with open(input, "rb") as infile:
        reader = PdfReader(infile)
        writer = PdfWriter()

        # get pages from source depending on pages parameter
        if pages:
            pages = parse_rangearg(pages, len(reader.pages))

        # rotate pages and add to writer
        for i, page in enumerate(reader.pages):
            writer.add_page(page)
            if pages is None or i in pages:
                if counter_clockwise:
                    writer.pages[i].rotate(-degrees)
                else:
                    writer.pages[i].rotate(degrees)

        # Confirm the in-place overwrite while the input is still open so a
        # declined prompt leaves it untouched.
        if output is None and not (force or overwrite_dlg(input)):
            return

        # Write while the reader's file is still open (pypdf reads lazily).
        tmp = _write_tempfile(writer)

    _move_into_place(tmp, target)


def pdf_crop(
    input: str,
    left: int=0, bottom: int=0, right: int=0, top: int=0,
    pages: list[str] = None,
    output: str = None,
    force: bool = False,
):
    """
    Crop pages from the PDF (default, all pages)

    :param input: pdf file
    :param left, bottom, right, top: # pixels to crop inside mediabox (default 0)
    :param pages: list of page numbers to crop, if None all pages will be
        cropped
    :param force: skip overwrite prompts if true
    :raises ValueError: if crop values are negative or too large
    """
    # Validate crop values are non-negative
    if left < 0 or bottom < 0 or right < 0 or top < 0:
        raise ValueError("Crop values must be non-negative")

    # Check if input file exists
    if not os.path.isfile(input):
        print(f"Error: Input file '{input}' does not exist.")
        return

    # Confirm an explicit-output overwrite up front. The in-place case is
    # confirmed after the input is read, below.
    if output is not None and os.path.isfile(output):
        if not (force or overwrite_dlg(output)):
            return

    # Determine the target now; the file itself is written via a temp file and
    # moved into place after the input closes, so the target may safely alias
    # the input (e.g. crop -o src.pdf src.pdf).
    target = output if output is not None else input

    with open(input, "rb") as infile:
        reader = PdfReader(infile)
        writer = PdfWriter()

        # get pages from source depending on pages parameter
        if pages:
            pages = parse_rangearg(pages, len(reader.pages))

        # crop pages and add to writer
        for i, page in enumerate(reader.pages):
            writer.add_page(page)
            if pages is None or i in pages:
                this = writer.pages[i]

                # Validate that crop doesn't exceed page dimensions
                page_width = this.mediabox.width
                page_height = this.mediabox.height

                if left + right >= page_width:
                    raise ValueError(
                        f"Crop values too large: left ({left}) + right ({right}) "
                        f">= page width ({page_width})"
                    )
                if bottom + top >= page_height:
                    raise ValueError(
                        f"Crop values too large: bottom ({bottom}) + top ({top}) "
                        f">= page height ({page_height})"
                    )

                this.cropbox.left   = this.mediabox.left   + left
                this.cropbox.bottom = this.mediabox.bottom + bottom
                this.cropbox.right  = this.mediabox.right  - right
                this.cropbox.top    = this.mediabox.top    - top

        # Confirm the in-place overwrite while the input is still open so a
        # declined prompt leaves it untouched.
        if output is None and not (force or overwrite_dlg(input)):
            return

        # Write while the reader's file is still open (pypdf reads lazily).
        tmp = _write_tempfile(writer)

    _move_into_place(tmp, target)


def pdf_label(
    input: str,
    start_page: int = 1,
    style: str = None,
    prefix: str = None,
    start: int = 1,
    output: str = None,
    force: bool = False,
):
    """
    Set page labels for a range of pages in a PDF file.

    Page labels are the human-facing page identifiers shown in PDF viewers
    (e.g., i, ii, iii for front matter, then 1, 2, 3 for body content).
    The labeled range starts at start_page and continues to the end of the
    document. To create multiple sections, run the command multiple times;
    earlier label ranges are preserved.

    :param input: pdf file
    :param start_page: 1-indexed first page of the labeled section (default: 1)
    :param style: numbering style - one of: decimal, roman, ROMAN, letters, LETTERS
    :param prefix: string prefix for labels (e.g., "A-")
    :param start: numeric value of the first label in the range (default: 1)
    :param output: output file (default: overwrite input in-place)
    :param force: skip overwrite prompts if true
    :raises ValueError: if both style and prefix are None, or if style is invalid
    """
    # Validate that at least style or prefix is provided
    if style is None and prefix is None:
        raise ValueError("At least one of 'style' or 'prefix' must be provided")

    # Map friendly style name to pypdf code
    style_code = None
    if style is not None:
        if style not in LABEL_STYLES:
            raise ValueError(
                f"Invalid style '{style}'. Must be one of: {', '.join(LABEL_STYLES.keys())}"
            )
        style_code = LABEL_STYLES[style]

    # Check if input file exists
    if not os.path.isfile(input):
        print(f"Error: Input file '{input}' does not exist.")
        return

    # Confirm an explicit-output overwrite up front. The in-place case is
    # confirmed after the input is read, below.
    if output is not None and os.path.isfile(output):
        if not (force or overwrite_dlg(output)):
            return

    # Determine the target now; the file itself is written via a temp file and
    # moved into place after the input is consumed by clone_from.
    target = output if output is not None else input

    # clone_from reads eagerly, so no open handle to manage
    reader_len = len(PdfReader(input).pages)
    writer = PdfWriter(clone_from=input)

    # Convert 1-indexed start_page to 0-indexed, clamped to valid range
    from_idx = limit(start_page - 1, 0, reader_len - 1)

    # Set the label range from start_page to end of document
    writer.set_page_label(
        from_idx, reader_len - 1, style=style_code, prefix=prefix, start=start
    )

    # Confirm the in-place overwrite after reading input
    if output is None and not (force or overwrite_dlg(input)):
        return

    # Write to temp file then move into place
    tmp = _write_tempfile(writer)
    _move_into_place(tmp, target)


def pdf_split(
    input: str, output: str, stepsize: int = 1, sequence: list[int] = None
):
    """
    Split the input file in multiple output files
    :param input: name of the input file
    :param output: name of the output files
    :param stepsize: how many pages per file, only if sequence is None
    :param sequence: list with number of pages per file

    """
    output = output or os.path.splitext(input)[0]
    if not os.path.isfile(input):
        print("Error. The file '%s' does not exist." % input)
        return

    with open(input, "rb") as inputfile:
        reader = PdfReader(inputfile)
        pagenr = 0
        outputfile = None
        if sequence is None:
            for i, page in enumerate(reader.pages):
                if not i % stepsize:
                    pagenr += 1
                    outputfile = open(output + "_%i.pdf" % pagenr, "wb")
                    writer = PdfWriter()
                writer.add_page(page)
                if not (i + 1) % stepsize:
                    writer.write(outputfile)
                    outputfile.close()
        else:
            sequence = map(int, sequence)
            iter_pages = iter(reader.pages)
            for filenr, pagecount in enumerate(sequence):
                with open(
                    output + "_%i.pdf" % (filenr + 1), "wb"
                ) as outputfile:
                    writer = PdfWriter()
                    for i in range(pagecount):
                        try:
                            page = next(iter_pages)
                            writer.add_page(page)
                        except StopIteration:
                            writer.write(outputfile)
                            return

                    writer.write(outputfile)

        # Flush the final file if the page count was not a multiple of
        # stepsize (its last chunk was opened but never written/closed).
        # outputfile is None for an empty input or an empty sequence.
        if outputfile is not None and not outputfile.closed:
            writer.write(outputfile)
            outputfile.close()


def pdf_zip(
    input1: str,
    input2: str,
    output: str,
    delete: bool = False,
    reverse: bool = False,
):
    """
    Zip pages of input1 and input2 in one output file. Useful for putting
    even and odd pages together in one document.
    :param input1: first input file
    :param input2: second input file
    :param output: output file
    :param delete: if true the input files will be deleted after zipping

    """
    if os.path.isfile(output) and not overwrite_dlg(output):
        return

    # Read both inputs and write the result to a temp file before touching the
    # output, so a missing input does not destroy an existing output and the
    # output may safely be one of the inputs (zip a.pdf b.pdf a.pdf). The temp
    # file is written while the inputs are open (pypdf reads lazily) and moved
    # into place only after they close.
    infiles = []
    tmp = None
    try:
        f1 = open(input1, "rb")
        infiles.append(f1)
        f2 = open(input2, "rb")
        infiles.append(f2)
        r1, r2 = PdfReader(f1), PdfReader(f2)
        writer = PdfWriter()
        pages1 = [page for page in r1.pages]
        pages2 = [page for page in r2.pages]
        if not reverse:
            for p1, p2 in zip(pages1, pages2):
                writer.add_page(p1)
                writer.add_page(p2)
        else:
            for p1, p2 in zip(pages1, reversed(pages2)):
                writer.add_page(p1)
                writer.add_page(p2)
        tmp = _write_tempfile(writer)
    except FileNotFoundError as e:
        print(e.strerror + ": " + e.filename)
        return
    finally:
        for f in infiles:
            f.close()

    _move_into_place(tmp, output)

    if delete:
        # Never delete an input that is the output we just wrote.
        for filename in (input1, input2):
            if not os.path.samefile(filename, output):
                os.remove(filename)


def pdf_remove(source: str, pages: list[str], output: str = None, force=False):
    """
    Remove pages from a PDF source file.
    :param source: pdf source file
    :param pages: list of page numbers or range expressions
    :param output: pdf output file

    """
    # Confirm an explicit-output overwrite up front. The in-place case is
    # confirmed after the source is read, below.
    if output is not None and os.path.isfile(output):
        if not (force or overwrite_dlg(output)):
            return

    target = output if output is not None else source

    with open(source, "rb") as srcfile:
        srcreader = PdfReader(srcfile)
        writer = PdfWriter()

        # Add pages, leave out removed pages
        pages = parse_rangearg(pages, len(srcreader.pages))
        for pagenr, page in enumerate(srcreader.pages):
            if pagenr not in pages:
                writer.add_page(page)

        # Confirm the in-place overwrite while the source is still open so a
        # declined prompt leaves it untouched.
        if output is None and not (force or overwrite_dlg(source)):
            return

        # Write while the reader's file is still open (pypdf reads lazily).
        tmp = _write_tempfile(writer)

    _move_into_place(tmp, target)


def pdf_add(
    source: str,
    dest: str,
    pages: list[str] = None,
    index: int = None,
    output: str = None,
    force: bool = False,
):
    """
    Add pages from source PDF to destination PDF.

    If dest doesn't exist, it will be created (copy mode). Pages from source
    can be inserted at any position or appended to the end. The result is
    written to `output` if specified, otherwise dest is overwritten in-place.

    :param source: Source PDF file
    :param dest: Destination PDF file (created if it doesn't exist)
    :param pages: Page numbers or range expressions from source (default: all pages)
    :param index: 1-indexed position in dest to insert pages (default: end/append)
    :param output: Output file (default: overwrite dest in-place)
    :param force: Skip all overwrite confirmation prompts
    """
    # Check if source exists
    if not os.path.isfile(source):
        print(f"Error: Source file '{source}' does not exist.")
        return

    dest_exists = os.path.isfile(dest)
    target = output if output is not None else dest

    # Confirm overwrite if target exists (unless force)
    if not force and os.path.isfile(target):
        if not overwrite_dlg(target):
            return

    writer = PdfWriter()

    # Write to a temporary file, never straight to the target. Two hazards make
    # this necessary, and the temp file avoids both:
    #   * pypdf resolves page objects lazily from the source readers at
    #     write() time, so the input files must still be open while we write.
    #   * opening the target for writing truncates it, which would destroy a
    #     source/dest file the readers still depend on when `output` aliases
    #     one of them (e.g. add src.pdf src.pdf -o src.pdf).

    # Open both source and dest (if it exists) and keep them open during write
    files_to_open = [source]
    if dest_exists:
        files_to_open.append(dest)

    # Open all input files
    opened_files = [open(f, "rb") for f in files_to_open]
    try:
        srcfile = opened_files[0]
        srcreader = PdfReader(srcfile)

        # If dest exists, read it as the base
        if dest_exists:
            destfile = opened_files[1]
            destreader = PdfReader(destfile)
            # Add all pages from dest first
            for page in destreader.pages:
                writer.add_page(page)
            dest_page_count = len(destreader.pages)
        else:
            dest_page_count = 0

        # Parse which pages to take from source
        if pages is None:
            src_pages = range(len(srcreader.pages))
        else:
            src_pages = parse_rangearg(pages, len(srcreader.pages))

        # Determine insert position
        if index is None:
            # Append at end
            insert_pos = None
        else:
            # Clamp index to valid range: 1 to (dest_page_count + 1)
            # index=1 means "insert at beginning", index=N+1 means "append at end"
            insert_pos = limit(index - 1, 0, dest_page_count)

        # Add/insert pages from source
        if insert_pos is None:
            # Append mode: just add to end
            for pagenr in src_pages:
                writer.add_page(srcreader.pages[pagenr])
        else:
            # Insert mode: use insert_page at specified position
            for i, pagenr in enumerate(src_pages):
                writer.insert_page(srcreader.pages[pagenr], insert_pos + i)

        # Write while the readers' files are still open (pypdf reads lazily)
        tmp = _write_tempfile(writer)
    finally:
        # Close all opened files
        for f in opened_files:
            f.close()

    # Inputs are now closed; moving onto the target is safe
    _move_into_place(tmp, target)
