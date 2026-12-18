from io import BytesIO
import subprocess
from unittest.mock import patch

import pytest

from MatchCV.Domain.Enums.FileType import FileType
from MatchCV.Parser.Exceptions.ParserException import ParserException
from MatchCV.Parser.Parsers.DocResumeParser import DocResumeParser


DOC_SIGNATURE = bytes.fromhex("D0CF11E0A1B11AE1")
VALID_TEXT = (
    "Experiência profissional em desenvolvimento de sistemas, "
    "construção de APIs REST e integração com bancos de dados."
)


class TestDocResumeParser:
    def setup_method(self):
        self.parser = DocResumeParser()

    @patch("MatchCV.Parser.Parsers.DocResumeParser.subprocess.run")
    def test_extracts_text_from_legacy_doc(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["antiword"],
            returncode=0,
            stdout=VALID_TEXT,
            stderr="",
        )

        content = DOC_SIGNATURE + b"conteudo binario DOC"
        result = self.parser.parse(
            file_stream=BytesIO(content),
            file_name="curriculo.doc",
            file_size_bytes=len(content),
        )

        assert result.file_name == "curriculo.doc"
        assert result.file_type == FileType.DOC
        assert result.extracted_text == VALID_TEXT
        assert result.is_text_extractable is True
        assert result.is_password_protected is False
        run.assert_called_once()

    @patch("MatchCV.Parser.Parsers.DocResumeParser.subprocess.run")
    def test_counts_explicit_page_breaks(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["antiword"],
            returncode=0,
            stdout=f"{VALID_TEXT}\f{VALID_TEXT}",
            stderr="",
        )

        content = DOC_SIGNATURE + b"conteudo binario DOC"
        result = self.parser.parse(
            file_stream=BytesIO(content),
            file_name="curriculo.doc",
            file_size_bytes=len(content),
        )

        assert result.page_count == 2

    def test_rejects_content_without_legacy_doc_signature(self):
        with pytest.raises(
            ParserException,
            match="estrutura válida de documento DOC",
        ):
            self.parser.parse(
                file_stream=BytesIO(b"legacy doc content"),
                file_name="curriculo.doc",
                file_size_bytes=18,
            )

    @patch(
        "MatchCV.Parser.Parsers.DocResumeParser.subprocess.run",
        side_effect=FileNotFoundError,
    )
    def test_returns_controlled_error_when_antiword_is_missing(self, run):
        content = DOC_SIGNATURE + b"conteudo binario DOC"

        with pytest.raises(
            ParserException,
            match="não está disponível no servidor",
        ):
            self.parser.parse(
                file_stream=BytesIO(content),
                file_name="curriculo.doc",
                file_size_bytes=len(content),
            )

    @patch(
        "MatchCV.Parser.Parsers.DocResumeParser.subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd="antiword", timeout=15),
    )
    def test_returns_controlled_error_when_processing_times_out(self, run):
        content = DOC_SIGNATURE + b"conteudo binario DOC"

        with pytest.raises(
            ParserException,
            match="excedeu o tempo limite",
        ):
            self.parser.parse(
                file_stream=BytesIO(content),
                file_name="curriculo.doc",
                file_size_bytes=len(content),
            )

    @patch("MatchCV.Parser.Parsers.DocResumeParser.subprocess.run")
    def test_rejects_doc_that_antiword_cannot_read(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["antiword"],
            returncode=1,
            stdout="",
            stderr="invalid document",
        )
        content = DOC_SIGNATURE + b"conteudo binario DOC"

        with pytest.raises(
            ParserException,
            match="Não foi possível interpretar o documento DOC",
        ):
            self.parser.parse(
                file_stream=BytesIO(content),
                file_name="curriculo.doc",
                file_size_bytes=len(content),
            )

    def test_rejects_unsupported_extension(self):
        with pytest.raises(
            ParserException,
            match="Formato de currículo não suportado",
        ):
            self.parser.parse(
                file_stream=BytesIO(b"content"),
                file_name="curriculo.txt",
                file_size_bytes=7,
            )

    def test_rejects_empty_file_before_processing(self):
        with pytest.raises(
            ParserException,
            match="tamanho maior que zero",
        ):
            self.parser.parse(
                file_stream=BytesIO(b""),
                file_name="curriculo.doc",
                file_size_bytes=0,
            )

    def test_rejects_file_larger_than_one_mb(self):
        content = DOC_SIGNATURE + b"x" * 1_048_576

        with pytest.raises(
            ParserException,
            match="ultrapassar 1 MB",
        ):
            self.parser.parse(
                file_stream=BytesIO(content),
                file_name="curriculo.doc",
                file_size_bytes=len(content),
            )
