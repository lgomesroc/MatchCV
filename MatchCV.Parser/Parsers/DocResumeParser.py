import os
import subprocess
import tempfile
from pathlib import Path
from typing import BinaryIO

from MatchCV.Domain.Enums.FileType import FileType
from MatchCV.Parser.Exceptions.ParserException import ParserException
from MatchCV.Parser.Interfaces.IResumeParser import IResumeParser
from MatchCV.Parser.Models.ParsedResume import ParsedResume
from MatchCV.Parser.Validation.ResumeFileValidator import (
    ResumeFileValidator,
)


class DocResumeParser(IResumeParser):
    """Extrai texto de documentos DOC legados usando o Antiword."""

    OLE_SIGNATURE = bytes.fromhex("D0CF11E0A1B11AE1")
    ANTIWORD_TIMEOUT_SECONDS = 15

    def parse(
        self,
        file_stream: BinaryIO,
        file_name: str,
        file_size_bytes: int,
    ) -> ParsedResume:
        ResumeFileValidator.validate(
            file_name=file_name,
            file_size_bytes=file_size_bytes,
        )

        try:
            file_stream.seek(0)
            file_bytes = file_stream.read()
        except Exception as exception:
            raise ParserException(
                "Não foi possível ler o arquivo DOC."
            ) from exception

        if not file_bytes.startswith(self.OLE_SIGNATURE):
            raise ParserException(
                "O arquivo não possui uma estrutura válida de documento DOC legado."
            )

        try:
            with tempfile.TemporaryDirectory(prefix="matchcv-doc-") as temp_dir:
                doc_path = Path(temp_dir) / "resume.doc"
                doc_path.write_bytes(file_bytes)

                environment = os.environ.copy()
                environment["LANG"] = "C.UTF-8"
                environment["LC_ALL"] = "C.UTF-8"

                result = subprocess.run(
                    ["antiword", str(doc_path)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=self.ANTIWORD_TIMEOUT_SECONDS,
                    check=False,
                    env=environment,
                )
        except FileNotFoundError as exception:
            raise ParserException(
                "O processamento de arquivos DOC não está disponível no servidor."
            ) from exception
        except subprocess.TimeoutExpired as exception:
            raise ParserException(
                "O processamento do arquivo DOC excedeu o tempo limite."
            ) from exception
        except OSError as exception:
            raise ParserException(
                "Não foi possível processar o arquivo DOC."
            ) from exception

        if result.returncode != 0:
            raise ParserException(
                "Não foi possível interpretar o documento DOC. "
                "Verifique se o arquivo não está corrompido."
            )

        extracted_text = result.stdout.strip()
        page_count = max(1, result.stdout.count("\f") + 1)

        return ParsedResume(
            file_name=file_name,
            file_type=FileType.DOC,
            file_size_bytes=file_size_bytes,
            page_count=page_count,
            extracted_text=extracted_text,
            is_text_extractable=bool(extracted_text),
            is_single_column=None,
            has_images=False,
            is_password_protected=False,
        )
