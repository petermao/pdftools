import os.path as path
import argparse
import re
from . import __version__

# Options that take a variable number of values (e.g. --pages, --sequence)
# greedily consume any following positional arguments. When such an option is
# given before a positional like `src`/`dest`, use `--` to end the option's
# value list. Shown as the epilog on every affected sub-command.
SEPARATOR_EPILOG = (
    "note: options that take a list of values (e.g. -p/--pages) will consume "
    "any file names that follow them. If you place such an option before a "
    "positional argument like `src` or `dest`, separate them with `--`, "
    "for example: pdftools add -p 1-3 -- dest.pdf src.pdf"
)


def main():
    PARSER = argparse.ArgumentParser(
        description="Python-based command line tool for manipulating PDFs. It is based on the pypdf package.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    # global options
    PARSER.add_argument(
        "-V", "--version", action="store_true", help="Print version number and exit"
    )

    SUBPARSERS = PARSER.add_subparsers(
        title="Sub-commands", dest="command", metavar="<command>"
    )

    # Add
    # --------------------------------------------
    parser_add = SUBPARSERS.add_parser(
        "add",
        help="Add pages from a source file to a destination PDF file",
        description="Add pages from source to dest. If dest doesn't exist, creates it. "
                    "If -i not specified, appends to end. If -o not specified, overwrites dest.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        epilog=SEPARATOR_EPILOG,
    )
    parser_add.add_argument("src", type=str, help="Source PDF file")
    parser_add.add_argument("dest", type=str, help="Destination PDF file (created if it doesn't exist)")
    parser_add.add_argument(
        "-p",
        "--pages",
        nargs="+",
        help="Pages from source to add. Examples: 5; 1-9; 1-; -9 (default: all pages)",
    )
    parser_add.add_argument(
        "-i",
        "--index",
        type=int,
        default=None,
        help="1-indexed position in dest to insert pages (default: end)",
    )
    parser_add.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Output file (default: overwrite dest in-place)",
    )
    parser_add.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="Skip all overwrite prompts",
    )

    # Merge
    # --------------------------------------------
    parser_merge = SUBPARSERS.add_parser(
        "merge",
        help="Merge the pages of multiple input files into one output file",
        description="Merge the pages of multiple input files into one output file",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser_merge.add_argument(
        "src", type=str, default=None, nargs="+", help="List of input source files"
    )
    parser_merge.add_argument(
        "-d", "--delete", action="store_true", help="Delete source files after merge",
    )
    parser_merge.add_argument(
        "-o", "--output", type=str, default="merged.pdf", help="Output filename",
    )

    # Remove
    # --------------------------------------------
    parser_remove = SUBPARSERS.add_parser(
        "remove",
        help="Remove pages from a PDF file",
        description="Remove pages from a PDF file",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser_remove.add_argument("src", type=str, default=None, help="PDF source file")
    parser_remove.add_argument(
        "-f", "--force",
        action="store_true",
        help='Caution!! Answers "Yes" to all overwrite queries.')
    parser_remove.add_argument(
        "pages",
        nargs="+",
        help="List of pages to remove from file. Examples: 5; 1-9; 1-; -9",
    )
    parser_remove.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Name of the output file. If None, the `src` file will be overwritten",
    )

    # Rotate
    # --------------------------------------------
    parser_rotate = SUBPARSERS.add_parser(
        "rotate",
        help="Rotate the pages of a PDF file by a set number of degrees",
        description="Rotate the pages of a PDF file by a set number of degrees",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        epilog=SEPARATOR_EPILOG,
    )
    parser_rotate.add_argument("src", type=str, default=None, help="Source file")
    parser_rotate.add_argument(
        "-f", "--force",
        action="store_true",
        help='Caution!! Answers "Yes" to all overwrite queries.')
    parser_rotate.add_argument(
        "-d",
        "--degrees",
        choices=(90, 180, 270),
        default=90,
        type=int,
        help="Specify degrees value to rotate page(s)"
    )
    parser_rotate.add_argument(
        "-c",
        "--counter-clockwise",
        action="store_true",
        dest="counter_clockwise",
        help="Rotate pages counter-clockwise instead of clockwise, by default",
    )
    parser_rotate.add_argument(
        "-p",
        "--pages",
        nargs="+",
        default=None,
        help="List of page numbers which will be rotated. If None, all pages will be rotated. Examples: 5; 1-9; 1-; -9",
    )
    parser_rotate.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Output filename. If None, the source file will be overwritten",
    )

    # Rotate
    # --------------------------------------------
    parser_crop = SUBPARSERS.add_parser(
        "crop",
        help="Crop the pages of a PDF file by pixels wrt mediabox",
        description="Crop the pages of a PDF file by pixels wrt mediabox",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        epilog=SEPARATOR_EPILOG,
    )
    parser_crop.add_argument("src", type=str, default=None, help="Source file")
    parser_crop.add_argument(
        "-l", "--left",
        default=0, type=int,
        help="Pixels to crop inside the left edge of the mediabox (default 0).")
    parser_crop.add_argument(
        "-b", "--bottom",
        default=0, type=int,
        help="Pixels to crop inside the bottom edge of the mediabox (default 0).")
    parser_crop.add_argument(
        "-r", "--right",
        default=0, type=int,
        help="Pixels to crop inside the right edge of the mediabox (default 0).")
    parser_crop.add_argument(
        "-t", "--top",
        default=0, type=int,
        help="Pixels to crop inside the top edge of the mediabox (default 0).")
    parser_crop.add_argument(
        "-f", "--force",
        action="store_true",
        help='Caution!! Answers "Yes" to all overwrite queries.')
    parser_crop.add_argument(
        "-p",
        "--pages",
        nargs="+",
        default=None,
        help="List of page numbers which will be cropped. If None, all pages will be cropped. Examples: 5; 1-9; 1-; -9",
    )
    parser_crop.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Output filename. If None, the source file will be overwritten",
    )

    # Label
    # --------------------------------------------
    parser_label = SUBPARSERS.add_parser(
        "label",
        help="Set page labels (numbering style) for a PDF file",
        description="Set page labels for a range of pages. Page labels control the "
                    "human-facing page identifiers shown in PDF viewers. The label "
                    "range starts at --start-page and continues to the end. Run "
                    "multiple times to create different sections (roman front matter, "
                    "decimal body, etc.); earlier ranges are preserved.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser_label.add_argument("src", type=str, help="Source PDF file")
    parser_label.add_argument(
        "-s",
        "--start-page",
        type=int,
        default=1,
        help="First page of the labeled section (1-indexed)",
    )
    parser_label.add_argument(
        "--style",
        type=str,
        choices=["decimal", "roman", "roman-lower", "ROMAN", "roman-upper",
                 "letters", "letters-lower", "LETTERS", "letters-upper"],
        default=None,
        help="Numbering style for page labels",
    )
    parser_label.add_argument(
        "--prefix",
        type=str,
        default=None,
        help="String prefix for labels (e.g., 'A-' or 'Chapter ')",
    )
    parser_label.add_argument(
        "-n",
        "--number",
        type=int,
        default=1,
        help="Numeric value of the first label in the range",
    )
    parser_label.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Output filename. If None, the source file will be overwritten",
    )
    parser_label.add_argument(
        "-f",
        "--force",
        action="store_true",
        help='Caution!! Answers "Yes" to all overwrite queries.',
    )

    # Split
    # --------------------------------------------
    parser_split = SUBPARSERS.add_parser(
        "split",
        help="Split a PDF file into multiple documents",
        description="Split a PDF file into multiple documents",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        epilog=SEPARATOR_EPILOG,
    )
    parser_split.add_argument(
        "src", type=str, default=None, help="Source file to be split",
    )
    parser_split.add_argument(
        "-s",
        "--stepsize",
        dest="stepsize",
        type=int,
        default=1,
        help="How many pages are packed in each output file",
    )
    parser_split.add_argument(
        "-q",
        "--sequence",
        dest="sequence",
        nargs="+",
        help="Sequence of numbers describing how many pages to put in each outputfile",
    )
    parser_split.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Output filenames. If None, will append page numbers to the input file name.",
    )

    # Zip
    # --------------------------------------------
    parser_zip = SUBPARSERS.add_parser(
        "zip",
        help="Python-like zipping (interleaving) the pages of two documents in one output file",
        description="Python-like zipping (interleaving) the pages of two documents in one output file",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser_zip.add_argument("src1", type=str, help="First source file")
    parser_zip.add_argument("src2", type=str, help="Second source file")
    parser_zip.add_argument(
        "output", type=str, help="Name of the output file",
    )
    # delete
    parser_zip.add_argument(
        "-d", "--delete", action="store_true", help="Delete source files after merge"
    )
    # reverse
    parser_zip.add_argument(
        "-r",
        "--reverse",
        action="store_true",
        help="Reverse the page order of second input file",
    )

    # parse arguments from command line
    ARGS = PARSER.parse_args()

    # validate command line arguments for the give sub-command
    # import packages after parsing to speed up command line responsiveness
    if ARGS.version:
        print("pdftools v{}".format(__version__))
        return

    if ARGS.command == "add":
        from pdftools.pdftools import pdf_add

        pdf_add(ARGS.src, ARGS.dest, ARGS.pages, ARGS.index, ARGS.output, ARGS.force)
    elif ARGS.command == "merge":
        from pdftools.pdftools import pdf_merge

        pdf_merge(ARGS.src, ARGS.output, ARGS.delete)
    elif ARGS.command == "remove":
        from pdftools.pdftools import pdf_remove

        pdf_remove(ARGS.src, ARGS.pages, ARGS.output, ARGS.force)
    elif ARGS.command == "rotate":
        from pdftools.pdftools import pdf_rotate

        pdf_rotate(ARGS.src, ARGS.degrees, ARGS.counter_clockwise, ARGS.pages, ARGS.output, ARGS.force)
    elif ARGS.command == "crop":
        from pdftools.pdftools import pdf_crop

        pdf_crop(ARGS.src, ARGS.left, ARGS.bottom, ARGS.right, ARGS.top, ARGS.pages, ARGS.output, ARGS.force)
    elif ARGS.command == "label":
        from pdftools.pdftools import pdf_label

        pdf_label(ARGS.src, ARGS.start_page, ARGS.style, ARGS.prefix, ARGS.number, ARGS.output, ARGS.force)
    elif ARGS.command == "split":
        from pdftools.pdftools import pdf_split

        pdf_split(ARGS.src, ARGS.output, ARGS.stepsize, ARGS.sequence)
    elif ARGS.command == "zip":
        from pdftools.pdftools import pdf_zip

        pdf_zip(ARGS.src1, ARGS.src2, ARGS.output, ARGS.delete, ARGS.reverse)
