from io import BytesIO
from unittest.mock import Mock

import pytest

from MatchCV.Domain.Exceptions.DomainException import DomainException
from MatchCV.Parser.Exceptions.ParserException import ParserException
from MatchCV.Infrastructure.Services.ResumeParserAdapter import (
    ResumeParserAdapter,
)


def test_translates_parser_exception_to_domain_exception():
    parser_service = Mock()
    parser_service.parse.side_effect = ParserException(
        "Não foi possível interpretar o documento DOC."
    )
    adapter = ResumeParserAdapter(parser_service=parser_service)

    with pytest.raises(
        DomainException,
        match="Não foi possível interpretar o documento DOC",
    ):
        adapter.parse(
            file_stream=BytesIO(b"arquivo"),
            file_name="curriculo.doc",
            file_size_bytes=7,
        )
