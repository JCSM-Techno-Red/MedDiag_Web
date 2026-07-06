# -*- coding: utf-8 -*-
"""Testes de criptografia em repouso dos campos sensíveis do paciente."""
import sqlite3

from app import models
from app.crypto import criptografar, descriptografar, esta_criptografado, criptografar_se_necessario
from app.security import hash_senha
from tests.conftest import TEST_DB_PATH


def _criar_usuario_autenticado(client, db_session, email="medico-cripto@example.com", senha="SenhaForte123"):
    usuario = models.Usuario(
        nome="Dra. Cripto", email=email,
        senha_hash=hash_senha(senha), email_verificado=True,
    )
    db_session.add(usuario)
    db_session.commit()
    db_session.refresh(usuario)

    resp = client.post("/auth/login", data={"username": email, "password": senha})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return usuario, {"Authorization": f"Bearer {token}"}


def _ler_coluna_bruta_do_banco(tabela: str, coluna: str, paciente_id: str):
    """Lê o valor diretamente do arquivo SQLite, sem passar pelo
    SQLAlchemy/ORM — para provar o que está REALMENTE gravado em disco."""
    con = sqlite3.connect(TEST_DB_PATH)
    try:
        cur = con.cursor()
        cur.execute(f"SELECT {coluna} FROM {tabela} WHERE id = ?", (paciente_id,))
        row = cur.fetchone()
        return row[0] if row else None
    finally:
        con.close()


# --- Testes unitários da camada de criptografia (app.crypto) ---

def test_criptografar_e_descriptografar_ida_e_volta():
    original = "123.456.789-00"
    cifrado = criptografar(original)
    assert cifrado != original
    assert descriptografar(cifrado) == original


def test_mesmo_valor_gera_cifrados_diferentes_a_cada_vez():
    """Fernet usa IV aleatório — não é determinístico. Importante: prova
    por que a busca por CPF não pode mais usar ILIKE no banco."""
    a = criptografar("12345678900")
    b = criptografar("12345678900")
    assert a != b
    assert descriptografar(a) == descriptografar(b) == "12345678900"


def test_esta_criptografado_reconhece_token_valido_e_texto_puro():
    assert esta_criptografado(criptografar("qualquer coisa")) is True
    assert esta_criptografado("texto puro nao criptografado") is False


def test_criptografar_se_necessario_e_idempotente():
    original = "dado sensivel"
    primeira_passada = criptografar_se_necessario(original)
    segunda_passada = criptografar_se_necessario(primeira_passada)
    assert primeira_passada == segunda_passada  # não recriptografa o que já é cifrado
    assert descriptografar(segunda_passada) == original


def test_valores_none_e_vazio_nao_sao_afetados():
    assert criptografar_se_necessario(None) is None
    assert criptografar_se_necessario("") == ""


def test_descriptografar_valor_invalido_nao_quebra_e_retorna_bruto():
    """Graceful degradation: dado legado em texto puro (ou corrompido)
    não derruba a aplicação ao ser lido."""
    assert descriptografar("isso-nao-e-um-token-fernet-valido") == "isso-nao-e-um-token-fernet-valido"


# --- Testes de ponta a ponta via API (prova que o dado no DISCO está cifrado) ---

def test_cpf_e_gravado_cifrado_no_banco_mas_lido_em_claro_pela_api(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="e2e-cpf@example.com")

    resp = client.post("/pacientes", json={
        "nome": "Paciente Sigiloso",
        "cpf": "98765432100",
        "telefone": "11988887777",
        "observacoes": "Histórico de hipertensão.",
    }, headers=headers)
    assert resp.status_code == 201
    paciente_id = resp.json()["id"]

    # A API deve devolver o dado em claro normalmente.
    assert resp.json()["cpf"] == "98765432100"
    assert resp.json()["observacoes"] == "Histórico de hipertensão."

    # Mas o que está GRAVADO NO DISCO precisa estar cifrado.
    cpf_bruto = _ler_coluna_bruta_do_banco("pacientes", "cpf", paciente_id)
    obs_bruta = _ler_coluna_bruta_do_banco("pacientes", "observacoes", paciente_id)
    assert cpf_bruto != "98765432100"
    assert obs_bruta != "Histórico de hipertensão."
    assert esta_criptografado(cpf_bruto)
    assert esta_criptografado(obs_bruta)


def test_nome_nao_e_criptografado_no_banco(client, db_session):
    """'nome' é usado em busca/ordenação SQL — deliberadamente NÃO
    criptografado (ver comentário em app/crypto.py)."""
    _, headers = _criar_usuario_autenticado(client, db_session, email="e2e-nome@example.com")
    resp = client.post("/pacientes", json={"nome": "Fulano de Tal Visivel"}, headers=headers)
    paciente_id = resp.json()["id"]

    nome_bruto = _ler_coluna_bruta_do_banco("pacientes", "nome", paciente_id)
    assert nome_bruto == "Fulano de Tal Visivel"


def test_busca_por_cpf_ainda_funciona_apos_criptografia(client, db_session):
    """A busca por CPF migrou de ILIKE no banco para filtro em Python
    (necessário porque Fernet não é determinístico) — precisa continuar
    funcionando do ponto de vista do usuário da API."""
    _, headers = _criar_usuario_autenticado(client, db_session, email="e2e-busca-cpf@example.com")
    client.post("/pacientes", json={"nome": "Ana", "cpf": "11122233344"}, headers=headers)
    client.post("/pacientes", json={"nome": "Bruno", "cpf": "55566677788"}, headers=headers)

    resp = client.get("/pacientes", params={"busca": "111222"}, headers=headers)
    assert resp.status_code == 200
    nomes = [p["nome"] for p in resp.json()]
    assert nomes == ["Ana"]


def test_busca_por_nome_ainda_funciona_apos_criptografia(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="e2e-busca-nome@example.com")
    client.post("/pacientes", json={"nome": "Carlos Criptografado"}, headers=headers)
    client.post("/pacientes", json={"nome": "Daniela Segura"}, headers=headers)

    resp = client.get("/pacientes", params={"busca": "criptografado"}, headers=headers)
    assert resp.status_code == 200
    nomes = [p["nome"] for p in resp.json()]
    assert nomes == ["Carlos Criptografado"]


def test_atualizar_paciente_recriptografa_novo_valor(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="e2e-update@example.com")
    resp = client.post("/pacientes", json={"nome": "Paciente Update", "cpf": "00011122233"}, headers=headers)
    paciente_id = resp.json()["id"]
    cpf_bruto_v1 = _ler_coluna_bruta_do_banco("pacientes", "cpf", paciente_id)

    resp2 = client.put(f"/pacientes/{paciente_id}", json={"cpf": "99988877766"}, headers=headers)
    assert resp2.status_code == 200
    assert resp2.json()["cpf"] == "99988877766"

    cpf_bruto_v2 = _ler_coluna_bruta_do_banco("pacientes", "cpf", paciente_id)
    assert cpf_bruto_v2 != cpf_bruto_v1
    assert esta_criptografado(cpf_bruto_v2)


def test_exportar_pdf_funciona_com_campos_criptografados(client, db_session):
    """Prova que o PDF (que lê paciente.cpf, .telefone etc. diretamente)
    continua funcionando — a descriptografia é transparente via ORM."""
    _, headers = _criar_usuario_autenticado(client, db_session, email="e2e-pdf@example.com")
    resp = client.post("/pacientes", json={
        "nome": "Paciente PDF", "cpf": "12312312312",
        "endereco": "Rua das Flores", "numero": "123",
    }, headers=headers)
    paciente_id = resp.json()["id"]

    pdf_resp = client.get(f"/pacientes/{paciente_id}/pdf", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert len(pdf_resp.content) > 0


def test_leitura_de_dado_legado_em_texto_puro_nao_quebra_a_api(client, db_session):
    """Simula um paciente cujo CPF foi gravado ANTES desta feature
    (texto puro direto no banco, contornando a ORM) e confirma que a API
    ainda consegue ler o registro sem erro 500 — graceful degradation."""
    usuario, headers = _criar_usuario_autenticado(client, db_session, email="e2e-legado@example.com")

    paciente = models.Paciente(usuario_id=usuario.id, nome="Paciente Legado Cripto")
    db_session.add(paciente)
    db_session.commit()
    db_session.refresh(paciente)

    # Grava texto puro direto via SQL cru, simulando dado pré-feature-4.
    con = sqlite3.connect(TEST_DB_PATH)
    con.execute("UPDATE pacientes SET cpf = ? WHERE id = ?", ("77788899900", paciente.id))
    con.commit()
    con.close()

    resp = client.get(f"/pacientes/{paciente.id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["cpf"] == "77788899900"  # lido como está, sem erro
