# -*- coding: utf-8 -*-
"""Testes do sistema de backup automático (SQLite, usado em desenvolvimento
e nesta suíte de testes).
"""
import gzip
import shutil
import sqlite3
from pathlib import Path

import pytest

from app import models
from app.backup import criar_backup, restaurar_backup, _verificar_integridade
from app.security import hash_senha
from tests.conftest import TEST_DB_PATH


@pytest.fixture()
def diretorio_backup(tmp_path, monkeypatch):
    """Redireciona BACKUP_DIR para uma pasta temporária isolada por
    teste, e ajusta o módulo app.backup para enxergar essa mudança
    (BACKUP_DIR já foi importado por valor no módulo, então precisamos
    fazer monkeypatch diretamente no atributo do módulo)."""
    import app.backup as backup_module
    destino = tmp_path / "backups"
    monkeypatch.setattr(backup_module, "BACKUP_DIR", str(destino))
    return destino


def test_criar_backup_manual_gera_arquivo_gz_valido(db_session, diretorio_backup):
    resultado = criar_backup("manual", db=db_session)

    assert resultado.sucesso is True
    assert resultado.integridade_verificada is True
    assert resultado.caminho.exists()
    assert resultado.caminho.name.startswith("meddiag_backup_manual_")
    assert resultado.caminho.suffixes[-2:] == [".sqlite", ".gz"]
    assert resultado.tamanho_bytes > 0


def test_backup_registra_metadados_no_banco(db_session, diretorio_backup):
    criar_backup("manual", db=db_session)

    registro = (
        db_session.query(models.RegistroBackup)
        .filter(models.RegistroBackup.tipo == "manual")
        .order_by(models.RegistroBackup.criado_em.desc())
        .first()
    )
    assert registro is not None
    assert registro.sucesso is True
    assert registro.integridade_verificada is True
    assert registro.tamanho_bytes > 0
    assert registro.duracao_ms >= 0


def test_tipo_invalido_levanta_erro(db_session, diretorio_backup):
    with pytest.raises(ValueError):
        criar_backup("tipo-que-nao-existe", db=db_session)


def test_arquivo_de_backup_contem_dados_reais_do_banco(db_session, diretorio_backup):
    """Prova de ponta a ponta: cria um usuário, faz backup, descompacta o
    backup manualmente e confirma que o usuário está lá dentro."""
    usuario = models.Usuario(
        nome="Paciente Zero do Backup", email="backup-conteudo@example.com",
        senha_hash=hash_senha("Senha123456"), email_verificado=True,
    )
    db_session.add(usuario)
    db_session.commit()

    resultado = criar_backup("manual", db=db_session)
    assert resultado.sucesso is True

    caminho_extraido = diretorio_backup / "extraido_para_teste.sqlite"
    with gzip.open(resultado.caminho, "rb") as f_in, open(caminho_extraido, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)

    con = sqlite3.connect(str(caminho_extraido))
    linha = con.execute(
        "SELECT nome FROM usuarios WHERE email = ?", ("backup-conteudo@example.com",)
    ).fetchone()
    con.close()
    assert linha is not None
    assert linha[0] == "Paciente Zero do Backup"


def test_verificar_integridade_detecta_arquivo_corrompido(diretorio_backup):
    diretorio_backup.mkdir(parents=True, exist_ok=True)
    caminho_corrompido = diretorio_backup / "corrompido.sqlite.gz"
    caminho_corrompido.write_bytes(b"isto definitivamente nao e um gzip valido")

    assert _verificar_integridade(caminho_corrompido) is False


def test_limpeza_de_retencao_mantem_apenas_os_mais_recentes(db_session, diretorio_backup, monkeypatch):
    import app.backup as backup_module
    monkeypatch.setattr(backup_module, "BACKUP_RETENCAO_MANUAL", 2)

    resultados = [criar_backup("manual", db=db_session) for _ in range(4)]
    assert all(r.sucesso for r in resultados)

    registros_restantes = (
        db_session.query(models.RegistroBackup)
        .filter(models.RegistroBackup.tipo == "manual")
        .all()
    )
    assert len(registros_restantes) == 2  # respeitou a retenção configurada (2)

    # Os 2 backups mais ANTIGOS devem ter sido apagados do disco também.
    caminhos_restantes = {Path(r.caminho) for r in registros_restantes}
    for resultado_antigo in resultados[:2]:
        assert resultado_antigo.caminho not in caminhos_restantes
        assert not resultado_antigo.caminho.exists()
    for resultado_recente in resultados[2:]:
        assert resultado_recente.caminho.exists()


def test_restaurar_backup_recupera_dados_perdidos(db_session, diretorio_backup):
    """Round-trip completo: cria dado, faz backup, APAGA o dado (simulando
    perda/erro), restaura o backup, confirma que o dado voltou."""
    usuario = models.Usuario(
        nome="Sera Perdido E Recuperado", email="restaurar@example.com",
        senha_hash=hash_senha("Senha123456"), email_verificado=True,
    )
    db_session.add(usuario)
    db_session.commit()
    usuario_id = usuario.id

    resultado = criar_backup("manual", db=db_session)
    assert resultado.sucesso is True

    # Simula perda de dados: apaga o usuário do banco "ao vivo".
    db_session.delete(usuario)
    db_session.commit()
    assert db_session.query(models.Usuario).filter(models.Usuario.id == usuario_id).first() is None

    # A restauração sobrescreve o ARQUIVO físico do banco — a sessão do
    # SQLAlchemy em memória (db_session) não sabe disso, então abrimos
    # uma conexão sqlite3 crua para verificar o resultado real no disco.
    restaurar_backup(str(resultado.caminho))

    con = sqlite3.connect(str(TEST_DB_PATH))
    linha = con.execute("SELECT nome FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    con.close()
    assert linha is not None
    assert linha[0] == "Sera Perdido E Recuperado"


def test_restaurar_cria_copia_de_seguranca_do_banco_atual(db_session, diretorio_backup):
    resultado = criar_backup("manual", db=db_session)
    caminho_copia_seguranca = TEST_DB_PATH.with_suffix(TEST_DB_PATH.suffix + ".antes_da_restauracao")
    caminho_copia_seguranca.unlink(missing_ok=True)

    restaurar_backup(str(resultado.caminho))

    assert caminho_copia_seguranca.exists()
    caminho_copia_seguranca.unlink()  # limpeza


def test_restaurar_backup_com_arquivo_corrompido_e_abortada(diretorio_backup):
    diretorio_backup.mkdir(parents=True, exist_ok=True)
    caminho_corrompido = diretorio_backup / "corrompido.sqlite.gz"
    caminho_corrompido.write_bytes(b"lixo, nao e um backup valido")

    with pytest.raises(RuntimeError, match="integridade"):
        restaurar_backup(str(caminho_corrompido))


def test_restaurar_backup_inexistente_levanta_erro(diretorio_backup):
    with pytest.raises(FileNotFoundError):
        restaurar_backup(str(diretorio_backup / "nao-existe.sqlite.gz"))
