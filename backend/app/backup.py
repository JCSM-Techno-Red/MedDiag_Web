# -*- coding: utf-8 -*-
"""Backup automático do banco de dados (diário, semanal ou manual).

Funciona com os dois bancos suportados pela aplicação:
  - SQLite (padrão em desenvolvimento): usa a API de backup online do
    módulo sqlite3 da stdlib (sqlite3.Connection.backup), que é segura
    mesmo com a aplicação rodando e escrevendo no banco ao mesmo tempo.
  - PostgreSQL (produção): usa `pg_dump` via subprocess, gerando um dump
    SQL completo.

Em ambos os casos, o resultado é comprimido com gzip, nomeado com data e
hora, verificado (integridade), registrado no banco (RegistroBackup) e
logado. Backups antigos são apagados automaticamente respeitando a
retenção configurada por tipo.

IMPORTANTE — por que isso NÃO é um endpoint HTTP: backup/restauração
operam sobre o banco de dados INTEIRO (todos os usuários e pacientes),
não sobre os dados de um usuário autenticado específico. Esta aplicação
não tem um papel de "administrador" — expor isso via API permitiria que
qualquer profissional autenticado disparasse backups do banco inteiro ou
visse caminhos de arquivo do servidor. Por isso, backup e restauração são
operações de INFRAESTRUTURA, acionadas via linha de comando
(scripts/run_backup.py) ou pelo agendador interno opcional
(app/scheduler.py) — nunca pela API pública.
"""
import gzip
import logging
import shutil
import sqlite3
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app import models
from app.config import (
    DATABASE_URL, BACKUP_DIR,
    BACKUP_RETENCAO_DIARIO, BACKUP_RETENCAO_SEMANAL, BACKUP_RETENCAO_MANUAL,
)
from app.database import SessionLocal
from app.models import agora

logger = logging.getLogger("meddiag.backup")

TIPOS_VALIDOS = ("diario", "semanal", "manual")


@dataclass
class ResultadoBackup:
    sucesso: bool
    caminho: Optional[Path]
    tamanho_bytes: Optional[int]
    integridade_verificada: bool
    mensagem: str
    duracao_ms: int


def _dialeto() -> str:
    """Retorna 'sqlite' ou 'postgresql' a partir de DATABASE_URL."""
    return urlparse(DATABASE_URL).scheme.split("+")[0]


def _caminho_arquivo_sqlite() -> Path:
    """Extrai o caminho do arquivo .db a partir de uma URL sqlite:///caminho."""
    # sqlite:///caminho/relativo/ou/absoluto -> pega tudo após "sqlite:///"
    caminho_str = DATABASE_URL.replace("sqlite:///", "", 1)
    return Path(caminho_str).resolve()


def _nome_base(tipo: str) -> str:
    timestamp = agora().strftime("%Y%m%d_%H%M%S")
    # Sufixo curto e único: dois backups do mesmo tipo podem ocorrer
    # dentro do mesmo segundo (ex: testes automatizados, ou um retry
    # rápido) — sem isso, o segundo sobrescreveria o arquivo do primeiro
    # silenciosamente, e a limpeza de retenção acabaria apagando o
    # arquivo "mais recente" por engano (dois registros apontando para o
    # mesmo caminho físico).
    sufixo_unico = uuid.uuid4().hex[:6]
    return f"meddiag_backup_{tipo}_{timestamp}_{sufixo_unico}"


def _compactar_e_remover_original(caminho_origem: Path) -> Path:
    """Compacta um arquivo com gzip e remove o original não compactado."""
    caminho_gz = caminho_origem.with_suffix(caminho_origem.suffix + ".gz")
    with open(caminho_origem, "rb") as f_in, gzip.open(caminho_gz, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    caminho_origem.unlink()
    return caminho_gz


def _backup_sqlite(destino_dir: Path, tipo: str) -> Path:
    """Gera um backup consistente do SQLite usando a Online Backup API
    (sqlite3.Connection.backup) — segura mesmo com o banco em uso."""
    origem = _caminho_arquivo_sqlite()
    if not origem.exists():
        raise FileNotFoundError(f"Arquivo do banco SQLite não encontrado: {origem}")

    nome_sem_ext = _nome_base(tipo)
    caminho_tmp = destino_dir / f"{nome_sem_ext}.sqlite"

    con_origem = sqlite3.connect(str(origem))
    con_destino = sqlite3.connect(str(caminho_tmp))
    try:
        con_origem.backup(con_destino)
    finally:
        con_destino.close()
        con_origem.close()

    return _compactar_e_remover_original(caminho_tmp)


def _backup_postgres(destino_dir: Path, tipo: str) -> Path:
    """Gera um dump SQL completo via `pg_dump`, exigindo o binário
    disponível no PATH do servidor (padrão em qualquer instalação
    PostgreSQL com client tools)."""
    nome_sem_ext = _nome_base(tipo)
    caminho_tmp = destino_dir / f"{nome_sem_ext}.sql"

    try:
        with open(caminho_tmp, "wb") as f_out:
            resultado = subprocess.run(
                ["pg_dump", DATABASE_URL],
                stdout=f_out, stderr=subprocess.PIPE, timeout=600,
            )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "pg_dump não encontrado no PATH do servidor. Instale os "
            "client tools do PostgreSQL para habilitar backups."
        ) from exc

    if resultado.returncode != 0:
        caminho_tmp.unlink(missing_ok=True)
        raise RuntimeError(f"pg_dump falhou: {resultado.stderr.decode(errors='replace')}")

    return _compactar_e_remover_original(caminho_tmp)


def _verificar_integridade(caminho_gz: Path) -> bool:
    """Verifica se o arquivo .gz não está corrompido e, no caso de
    SQLite, roda PRAGMA integrity_check no conteúdo descompactado."""
    try:
        with gzip.open(caminho_gz, "rb") as f:
            conteudo = f.read()
    except (gzip.BadGzipFile, OSError, EOFError) as exc:
        logger.error("Backup corrompido (gzip inválido): %s — %s", caminho_gz, exc)
        return False

    if len(conteudo) == 0:
        logger.error("Backup vazio: %s", caminho_gz)
        return False

    if _dialeto() == "sqlite":
        caminho_tmp = caminho_gz.with_suffix("")  # remove só o .gz
        caminho_tmp.write_bytes(conteudo)
        try:
            con = sqlite3.connect(str(caminho_tmp))
            resultado = con.execute("PRAGMA integrity_check").fetchone()
            con.close()
            if resultado[0] != "ok":
                logger.error("PRAGMA integrity_check falhou para %s: %s", caminho_gz, resultado[0])
                return False
        finally:
            caminho_tmp.unlink(missing_ok=True)
    else:
        # Para dumps SQL do Postgres, uma verificação leve: o cabeçalho
        # padrão do pg_dump precisa estar presente.
        if b"PostgreSQL database dump" not in conteudo[:2000]:
            logger.error("Dump do Postgres não parece válido (cabeçalho ausente): %s", caminho_gz)
            return False

    return True


def _limpar_backups_antigos(db: Session, tipo: str) -> int:
    """Mantém apenas os N backups mais recentes do tipo informado
    (N = retenção configurada), apagando o arquivo físico e o registro
    dos mais antigos além do limite."""
    retencao = {
        "diario": BACKUP_RETENCAO_DIARIO,
        "semanal": BACKUP_RETENCAO_SEMANAL,
        "manual": BACKUP_RETENCAO_MANUAL,
    }[tipo]

    registros = (
        db.query(models.RegistroBackup)
        .filter(models.RegistroBackup.tipo == tipo, models.RegistroBackup.sucesso.is_(True))
        .order_by(models.RegistroBackup.criado_em.desc())
        .all()
    )

    excedentes = registros[retencao:]
    for registro in excedentes:
        caminho = Path(registro.caminho)
        if caminho.exists():
            caminho.unlink()
        db.delete(registro)

    if excedentes:
        db.commit()
    return len(excedentes)


def criar_backup(tipo: str, db: Optional[Session] = None) -> ResultadoBackup:
    """Executa um backup completo: gera, compacta, verifica integridade,
    registra no banco, loga, e limpa backups antigos do mesmo tipo.

    `db` é opcional para permitir uso fora de uma requisição HTTP (ex:
    scheduler ou script de linha de comando), abrindo sua própria sessão
    quando não fornecida.
    """
    if tipo not in TIPOS_VALIDOS:
        raise ValueError(f"Tipo de backup inválido: {tipo!r}. Use um de {TIPOS_VALIDOS}.")

    sessao_propria = db is None
    if sessao_propria:
        db = SessionLocal()

    inicio = time.monotonic()
    destino_dir = Path(BACKUP_DIR)
    destino_dir.mkdir(parents=True, exist_ok=True)

    caminho_final: Optional[Path] = None
    sucesso = False
    integridade_ok = False
    mensagem = ""

    try:
        if _dialeto() == "sqlite":
            caminho_final = _backup_sqlite(destino_dir, tipo)
        else:
            caminho_final = _backup_postgres(destino_dir, tipo)

        integridade_ok = _verificar_integridade(caminho_final)
        if not integridade_ok:
            raise RuntimeError("Falha na verificação de integridade do backup gerado.")

        sucesso = True
        mensagem = "Backup concluído com sucesso."
        logger.info("Backup '%s' concluído: %s", tipo, caminho_final)

    except Exception as exc:  # noqa: BLE001 — qualquer falha vira um registro, não um crash
        mensagem = f"Falha ao gerar backup: {exc}"
        logger.error(mensagem)

    duracao_ms = int((time.monotonic() - inicio) * 1000)
    tamanho_bytes = caminho_final.stat().st_size if (caminho_final and caminho_final.exists()) else None

    try:
        db.add(models.RegistroBackup(
            tipo=tipo,
            nome_arquivo=caminho_final.name if caminho_final else "(nenhum)",
            caminho=str(caminho_final) if caminho_final else "",
            tamanho_bytes=tamanho_bytes,
            sucesso=sucesso,
            integridade_verificada=integridade_ok,
            mensagem=mensagem,
            duracao_ms=duracao_ms,
        ))
        db.commit()

        if sucesso:
            removidos = _limpar_backups_antigos(db, tipo)
            if removidos:
                logger.info("Limpeza de retenção: %d backup(s) '%s' antigo(s) removido(s).", removidos, tipo)
    finally:
        if sessao_propria:
            db.close()

    return ResultadoBackup(
        sucesso=sucesso, caminho=caminho_final, tamanho_bytes=tamanho_bytes,
        integridade_verificada=integridade_ok, mensagem=mensagem, duracao_ms=duracao_ms,
    )


def restaurar_backup(caminho_gz: str) -> None:
    """Restaura o banco a partir de um arquivo de backup .gz.

    ATENÇÃO: operação destrutiva — substitui o banco de dados ATUAL pelo
    conteúdo do backup. Antes de sobrescrever, cria uma cópia de
    segurança do banco atual (sufixo .antes_da_restauracao) para permitir
    reverter manualmente se algo der errado. Só deve ser executada via
    linha de comando (scripts/run_backup.py --restaurar), com a
    aplicação PARADA — nunca exposta via API.
    """
    caminho_gz_path = Path(caminho_gz)
    if not caminho_gz_path.exists():
        raise FileNotFoundError(f"Arquivo de backup não encontrado: {caminho_gz}")

    if not _verificar_integridade(caminho_gz_path):
        raise RuntimeError("Backup falhou na verificação de integridade — restauração abortada.")

    if _dialeto() == "sqlite":
        destino = _caminho_arquivo_sqlite()
        if destino.exists():
            copia_seguranca = destino.with_suffix(destino.suffix + ".antes_da_restauracao")
            shutil.copy2(destino, copia_seguranca)
            logger.info("Cópia de segurança do banco atual criada em: %s", copia_seguranca)

        with gzip.open(caminho_gz_path, "rb") as f_in, open(destino, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        logger.info("Banco SQLite restaurado a partir de: %s", caminho_gz)
    else:
        with gzip.open(caminho_gz_path, "rb") as f_in:
            resultado = subprocess.run(
                ["psql", DATABASE_URL], stdin=f_in, stderr=subprocess.PIPE, timeout=1800,
            )
        if resultado.returncode != 0:
            raise RuntimeError(f"psql falhou ao restaurar: {resultado.stderr.decode(errors='replace')}")
        logger.info("Banco PostgreSQL restaurado a partir de: %s", caminho_gz)
