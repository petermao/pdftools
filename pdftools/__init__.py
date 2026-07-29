"""
pdftools Package.

:author: Stefan Lehmann <stlm@posteo.de>
:license: MIT, see license file or https://opensource.org/licenses/MIT

:created on 2018-04-14 20:35:21
:last modified by:   Peter Mao
:last modified time: 2026-07-27

"""
__version__ = "2.1.0"


from .pdftools import (
    pdf_merge,
    pdf_rotate,
    pdf_crop,
    pdf_label,
    pdf_split,
    pdf_zip,
    pdf_remove,
    pdf_add,
)
