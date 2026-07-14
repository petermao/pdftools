import os
from tempfile import NamedTemporaryFile
from shutil import move
from pypdf import PdfReader, PdfWriter
from pdftools.parseutil import parse_rangearg, limit


def overwrite_dlg(filename):
    ans = input("Overwrite file '%s'? Yes/No [Y/n]: " % filename).lower()
    if ans in ["y", ""]:
        return True

    return False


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

    # Read all inputs before opening (truncating) the output file, so a
    # missing input does not destroy an existing output.
    infiles = []
    try:
        for filename in inputs:
            f = open(filename, "rb")
            infiles.append(f)
            reader = PdfReader(f)
            for page in reader.pages:
                writer.add_page(page)
        with open(output, "wb") as outputfile:
            writer.write(outputfile)
    except FileNotFoundError as e:
        print(e.strerror + ": " + e.filename)
        return
    finally:
        for f in infiles:
            f.close()

    if delete:
        for filename in inputs:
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

    infile = open(input, "rb")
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

    # Open output file or temporary file for writing
    if output is None:
        outfile = NamedTemporaryFile(delete=False)
    else:
        if force or not os.path.isfile(output) or overwrite_dlg(output):
            outfile = open(output, "wb")
        else:
            return

    # Write to file
    writer.write(outfile)
    infile.close()
    outfile.close()

    # If no output defined move temporary file to input
    if output is None:
        if force or overwrite_dlg(input):
            os.remove(input)
            move(outfile.name, input)
        else:
            os.remove(outfile.name)


def pdf_copy(input: str, output: str, pages: list[int], force=False):
    """
    Copy pages from the input file in a new output file.
    :param input: name of the input pdf file
    :param output: name of the output pdf file
    :param pages: list containing the page numbers to copy in the new file

    """
    if not os.path.isfile(input):
        print("Error. The file '%s' does not exist." % input)
        return

    if os.path.isfile(output) and not force and not overwrite_dlg(output):
        return

    # Read the input and build the output in memory before opening
    # (truncating) the output file, so a bad page argument does not
    # destroy an existing output.
    with open(input, "rb") as inputfile:
        reader = PdfReader(inputfile)
        writer = PdfWriter()
        if pages is None:
            pages = range(len(reader.pages))
        else:
            pages = parse_rangearg(pages, len(reader.pages))
        for pagenr in sorted(pages):
            page = reader.pages[pagenr]
            writer.add_page(page)
        with open(output, "wb") as outputfile:
            writer.write(outputfile)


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
    revert: bool = False,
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

    # Read both inputs before opening (truncating) the output file, so a
    # missing input does not destroy an existing output.
    infiles = []
    try:
        f1 = open(input1, "rb")
        infiles.append(f1)
        f2 = open(input2, "rb")
        infiles.append(f2)
        r1, r2 = PdfReader(f1), PdfReader(f2)
        writer = PdfWriter()
        pages1 = [page for page in r1.pages]
        pages2 = [page for page in r2.pages]
        if not revert:
            for p1, p2 in zip(pages1, pages2):
                writer.add_page(p1)
                writer.add_page(p2)
        else:
            for p1, p2 in zip(pages1, reversed(pages2)):
                writer.add_page(p1)
                writer.add_page(p2)
        with open(output, "wb") as outputfile:
            writer.write(outputfile)
    except FileNotFoundError as e:
        print(e.strerror + ": " + e.filename)
        return
    finally:
        for f in infiles:
            f.close()

    if delete:
        os.remove(input1)
        os.remove(input2)


def pdf_insert(
    dest: str,
    source: str,
    pages: list[str] = None,
    index: int = None,
    output: str = None,
):
    """
    Insert pages from one file into another.
    :param dest: Destination file
    :param source: Source file
    :param pages: list of page numbers to insert
    :param index: index in destination file where to insert the pages
    :param output: output file

    """
    if output is not None and os.path.isfile(output) and not overwrite_dlg(output):
        return

    writer = PdfWriter()
    with open(dest, "rb") as destfile, open(source, "rb") as srcfile:
        # read pages from destination file
        destreader = PdfReader(destfile)
        for page in destreader.pages:
            writer.add_page(page)

        # read pages from source file
        srcreader = PdfReader(srcfile)

        # if no page numbers are given insert all pages
        if index is not None:
            index = limit(index - 1, 0, len(destreader.pages))
        if pages is None:
            for i, page in enumerate(srcreader.pages):
                if index is None:
                    writer.add_page(page)
                else:
                    writer.insert_page(page, index + i)
        else:
            pages = parse_rangearg(pages, len(srcreader.pages))
            for i, pagenr in enumerate(pages):
                page = srcreader.pages[pagenr]
                if index is None:
                    writer.add_page(page)
                else:
                    writer.insert_page(page, index + i)

        if output is None:
            # Write into Temporary File first and then overwrite dest file
            if overwrite_dlg(dest):
                tempfile = NamedTemporaryFile(delete=False)
                writer.write(tempfile)
                tempfile.close()
                move(tempfile.name, dest)
        else:
            with open(output, "wb") as outfile:
                writer.write(outfile)


def pdf_remove(source: str, pages: list[str], output: str = None, force=False):
    """
    Remove pages from a PDF source file.
    :param source: pdf source file
    :param pages: list of page numbers or range expressions
    :param output: pdf output file

    """
    if output is not None and os.path.isfile(output):
        if overwrite_dlg(output) is False:
            return

    writer = PdfWriter()
    srcfile = open(source, "rb")
    srcreader = PdfReader(srcfile)

    # Add pages, leave out removed pages
    pages = parse_rangearg(pages, len(srcreader.pages))
    for pagenr, page in enumerate(srcreader.pages):
        if pagenr not in pages:
            writer.add_page(page)

    # Open output file or temporary file for writing
    if output is None:
        outfile = NamedTemporaryFile(delete=False)
    else:
        outfile = open(output, "wb")

    # Write file and close
    writer.write(outfile)
    srcfile.close()
    outfile.close()

    # Move temporary file to source
    if output is None:
        if force or overwrite_dlg(source):
            os.remove(source)
            move(outfile.name, source)
        else:
            os.remove(outfile.name)


def pdf_add(dest: str, source: str, pages: list[str], output: str):
    """
    Add pages from a source pdf file to an output file. If the output
    file does not exist a new file will be created.
    :param source: source pdf file
    :param dest: destination pdf file
    :param pages: list of page numbers or range expressions
    :param output: output pdf file

    """
    if output is not None and os.path.isfile(output):
        if not overwrite_dlg(output):
            return

    writer = PdfWriter()

    with open(dest, "rb") as destfile, open(source, "rb") as srcfile:
        # read pages from destination file
        destreader = PdfReader(destfile)
        for page in destreader.pages:
            writer.add_page(page)

        # read pages from source file
        srcreader = PdfReader(srcfile)

        # if no page numbers are given add all pages from source
        if pages is None:
            for i, page in enumerate(srcreader.pages):
                writer.add_page(page)
        else:
            pages = parse_rangearg(pages, len(srcreader.pages))
            for pagenr in pages:
                page = srcreader.pages[pagenr]
                writer.add_page(page)

        if output is None:
            # Write into Temporary File first and then overwrite dest file
            if overwrite_dlg(dest):
                tempfile = NamedTemporaryFile(delete=False)
                writer.write(tempfile)
                tempfile.close()
                move(tempfile.name, dest)
        else:
            with open(output, "wb") as outfile:
                writer.write(outfile)
