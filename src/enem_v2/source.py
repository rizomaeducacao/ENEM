"""Download oficial e seleção explícita dos CSVs, sem descompactar a base inteira.

Nenhum identificador de participante é solicitado ao leitor dos resultados.
Os arquivos PARTICIPANTES de 2024+ não são unidos aos RESULTADOS.
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import logging
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Callable

from . import AREAS, INEP_PAGE

log = logging.getLogger(__name__)
BASE = "https://download.inep.gov.br/microdados"
RESULT_COLUMNS = {
    f"{prefix}_{area}"
    for area in AREAS
    for prefix in ("CO_PROVA", "TP_PRESENCA", "NU_NOTA", "TX_RESPOSTAS", "TX_GABARITO")
}
ITEM_COLUMNS = {"CO_POSICAO", "SG_AREA", "CO_ITEM", "TX_GABARITO", "CO_PROVA"}
OPTIONAL_RESULT_COLUMNS = {"TP_LINGUA", "NU_ANO"}


def official_urls(year: int) -> tuple[str, ...]:
    if not 2009 <= year <= 2025:
        raise ValueError("Edições com TRI: 2009 a 2025. Atualize o manifesto de fontes para novas edições.")
    return (
        f"{BASE}/microdados_enem_{year}.zip",
        f"{BASE}/microdados_enem{year}.zip",
    )


def sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download_official(year: int, directory: Path) -> tuple[Path, dict]:
    """Baixa somente de domínios oficiais conhecidos, com retries e arquivo parcial."""
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"microdados_enem_{year}.zip"
    part = target.with_suffix(".zip.part")
    errors = []
    for url in official_urls(year):
        for attempt in range(3):
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": "ENEM-open-data/2.0 (educational research)"}
                )
                log.info("Baixando %s (tentativa %d)", url, attempt + 1)
                with urllib.request.urlopen(req, timeout=180) as response:
                    final_url = response.geturl()
                    if not final_url.startswith("https://"):
                        raise ValueError(f"Redirecionamento não HTTPS: {final_url}")
                    n = 0
                    expected = response.headers.get("Content-Length")
                    digest = hashlib.sha256()
                    with part.open("wb") as out:
                        while block := response.read(4 * 1024 * 1024):
                            out.write(block)
                            digest.update(block)
                            n += len(block)
                            if n // (128 * 1024 * 1024) != (n - len(block)) // (128 * 1024 * 1024):
                                log.info("Download: %.0f MiB", n / (1024 * 1024))
                    if expected and n != int(expected):
                        raise IOError(f"Download incompleto: {n} != {expected} bytes")
                    if not zipfile.is_zipfile(part):
                        raise ValueError("A resposta não é um ZIP válido")
                    part.replace(target)
                    return target, {
                        "tipo": "inep_download_integral",
                        "pagina": INEP_PAGE,
                        "url": url,
                        "url_final": final_url,
                        "sha256_zip": digest.hexdigest(),
                        "bytes_zip": n,
                    }
            except urllib.error.HTTPError as exc:
                errors.append(f"{url}: HTTP {exc.code}")
                if exc.code in (400, 403, 404, 410):
                    # URLs antigas podem ter outra grafia. Não contornar bloqueios.
                    break
                log.warning("Falha HTTP nesta tentativa: %s", exc.code)
            except (OSError, ValueError, urllib.error.URLError) as exc:
                errors.append(f"{url}: {type(exc).__name__}: {exc}")
                log.warning("Falha nesta tentativa: %s", exc)
            finally:
                part.unlink(missing_ok=True)
            if attempt < 2:
                time.sleep((attempt + 1) * 5)
    raise RuntimeError("Não foi possível baixar o pacote INEP. " + " | ".join(errors))


def normalize_header(value: str) -> str:
    return value.strip().lstrip("\ufeff").upper()


@dataclass(frozen=True)
class CSVInput:
    name: str
    opener: Callable[[], BinaryIO]
    size: int
    crc32: str | None = None

    def header(self) -> tuple[str, dict[str, str]]:
        # Os nomes das variáveis são ASCII; aceitar BOM e Latin-1.
        with self.opener() as f:
            first = f.readline(1024 * 1024)
        line = first.decode("utf-8-sig", errors="replace").rstrip("\r\n")
        if not line:
            raise ValueError(f"CSV vazio: {self.name}")
        options = []
        for sep in (";", ",", "\t"):
            names = next(csv.reader([line], delimiter=sep))
            mapping = {normalize_header(x): x.lstrip("\ufeff") for x in names}
            options.append((len(mapping), sep, mapping))
        _, sep, mapping = max(options, key=lambda x: x[0])
        return sep, mapping

    def results_encoding(self) -> str:
        with self.opener() as f:
            prefix = f.read(3)
        return "utf-8-sig" if prefix == b"\xef\xbb\xbf" else "latin-1"

    def provenance(self) -> dict:
        return {"arquivo": self.name, "bytes_descompactados": self.size, "crc32": self.crc32}

    def read_small_text(self) -> str:
        # Apenas para ITENS_PROVA (pequeno), nunca para RESULTADOS.
        if self.size > 64 * 1024 * 1024:
            raise ValueError(f"Arquivo de itens inesperadamente grande: {self.name}")
        with self.opener() as f:
            data = f.read()
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                pass
        raise UnicodeError(f"Codificação desconhecida: {self.name}")


def file_input(path: Path) -> CSVInput:
    return CSVInput(path.name, lambda: path.open("rb"), path.stat().st_size)


def item_input_from_path(path: Path) -> CSVInput:
    src = file_input(path)
    if not ITEM_COLUMNS.issubset(src.header()[1]):
        raise ValueError(f"Colunas obrigatórias de ITENS_PROVA ausentes: {path.name}")
    return src


def result_input_from_path(path: Path) -> CSVInput:
    src = file_input(path)
    missing = RESULT_COLUMNS - src.header()[1].keys()
    if missing:
        raise ValueError(f"Arquivo de resultados sem colunas: {sorted(missing)}")
    return src


def _choose(candidates: list[CSVInput], required: set[str], label: str, year: int) -> CSVInput:
    valid = []
    for src in candidates:
        # Examinar cabeçalho, não os dados. Ignora tabelas de participantes por nome.
        name = PurePosixPath(src.name).name.upper()
        if label == "resultados" and ("PARTICIPANTES" in name or "ITENS_PROVA" in name):
            continue
        try:
            _, cols = src.header()
        except (ValueError, UnicodeError, csv.Error):
            continue
        if required.issubset(cols):
            valid.append(src)
    if not valid:
        raise ValueError(f"Não encontrado CSV de {label} com colunas requeridas. "
                         f"CSVs no pacote: {[x.name for x in candidates]}")
    if len(valid) == 1:
        return valid[0]
    names = {f"ITENS_PROVA_{year}.CSV"} if label == "itens" else {
        f"RESULTADOS_{year}.CSV", f"MICRODADOS_ENEM_{year}.CSV",
    }
    preferred = [x for x in valid if PurePosixPath(x.name).name.upper() in names]
    if len(preferred) == 1:
        return preferred[0]
    raise ValueError(f"Múltiplos CSVs válidos para {label}, requer seleção explícita: "
                     f"{[x.name for x in valid]}")


@contextlib.contextmanager
def archive_inputs(archive: Path, year: int):
    """Lê os dois membros certos do ZIP; não usa extractall."""
    with zipfile.ZipFile(archive) as z:
        candidates = [
            CSVInput(info.filename, lambda info=info: z.open(info),
                     info.file_size, f"{info.CRC:08x}")
            for info in z.infolist()
            if not info.is_dir() and info.filename.lower().endswith(".csv")
            and (PurePosixPath(info.filename).name.upper().startswith(
                ("ITENS", "MICRODADOS", "RESULTADOS", "ENEM", "DADOS", "PARTICIPANTES"))
                 or "/dados/" in ("/" + info.filename.lower()))
        ]
        items = _choose(candidates, ITEM_COLUMNS, "itens", year)
        results = _choose(candidates, RESULT_COLUMNS, "resultados", year)
        yield items, results
