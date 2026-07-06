# -*- coding: utf-8 -*-
"""Testes do fluxo completo de recuperação de senha por e-mail."""
from datetime import timedelta, timezone

from app import models
from app.security import gerar_token_seguro, hash_token, hash_senha
from app.models import agora


def _como_utc_aware(dt):
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _criar_usuario(db_session, email="paciente.zero@example.com", senha="SenhaAntiga123"):
    usuario = models.Usuario(
        nome="Usuário Teste",
        email=email,
        senha_hash=hash_senha(senha),
        # Estes testes cobrem o fluxo de RESET DE SENHA, não o de
        # confirmação de e-mail (testado separadamente em
        # test_email_verification.py) — por isso já nasce verificado.
        email_verificado=True,
    )
    db_session.add(usuario)
    db_session.commit()
    db_session.refresh(usuario)
    return usuario


def test_esqueci_senha_usuario_existente_retorna_mensagem_generica(client, db_session):
    _criar_usuario(db_session, email="existe@example.com")
    resp = client.post("/auth/esqueci-senha", json={"email": "existe@example.com"})
    assert resp.status_code == 200
    assert "cadastrado" in resp.json()["mensagem"].lower()


def test_esqueci_senha_usuario_inexistente_retorna_mesma_mensagem(client, db_session):
    """Proteção contra enumeração de usuários: a resposta deve ser
    idêntica, exista ou não o e-mail na base."""
    resp_existente = client.post("/auth/esqueci-senha", json={"email": "existe2@example.com"})
    resp_inexistente = client.post("/auth/esqueci-senha", json={"email": "nao-existe-999@example.com"})
    assert resp_existente.status_code == resp_inexistente.status_code == 200
    assert resp_existente.json() == resp_inexistente.json()


def test_esqueci_senha_gera_token_no_banco(client, db_session):
    usuario = _criar_usuario(db_session, email="gera-token@example.com")
    client.post("/auth/esqueci-senha", json={"email": usuario.email})
    tokens = (
        db_session.query(models.PasswordResetToken)
        .filter(models.PasswordResetToken.usuario_id == usuario.id)
        .all()
    )
    assert len(tokens) == 1
    assert tokens[0].usado_em is None
    assert _como_utc_aware(tokens[0].expira_em) > agora()


def test_redefinir_senha_com_token_valido_funciona_e_permite_novo_login(client, db_session):
    usuario = _criar_usuario(db_session, email="fluxo-completo@example.com", senha="SenhaAntiga123")
    token_bruto = gerar_token_seguro()
    db_session.add(models.PasswordResetToken(
        usuario_id=usuario.id,
        token_hash=hash_token(token_bruto),
        expira_em=agora() + timedelta(minutes=30),
    ))
    db_session.commit()

    resp = client.post("/auth/redefinir-senha", json={"token": token_bruto, "nova_senha": "SenhaNova456"})
    assert resp.status_code == 200

    login = client.post("/auth/login", data={"username": usuario.email, "password": "SenhaNova456"})
    assert login.status_code == 200

    login_senha_antiga = client.post("/auth/login", data={"username": usuario.email, "password": "SenhaAntiga123"})
    assert login_senha_antiga.status_code == 401


def test_token_de_reset_nao_pode_ser_reutilizado(client, db_session):
    usuario = _criar_usuario(db_session, email="uso-unico@example.com")
    token_bruto = gerar_token_seguro()
    db_session.add(models.PasswordResetToken(
        usuario_id=usuario.id,
        token_hash=hash_token(token_bruto),
        expira_em=agora() + timedelta(minutes=30),
    ))
    db_session.commit()

    primeira = client.post("/auth/redefinir-senha", json={"token": token_bruto, "nova_senha": "PrimeiraNova1"})
    assert primeira.status_code == 200

    segunda = client.post("/auth/redefinir-senha", json={"token": token_bruto, "nova_senha": "SegundaNova2"})
    assert segunda.status_code == 400


def test_token_de_reset_expirado_e_rejeitado(client, db_session):
    usuario = _criar_usuario(db_session, email="expirado@example.com")
    token_bruto = gerar_token_seguro()
    db_session.add(models.PasswordResetToken(
        usuario_id=usuario.id,
        token_hash=hash_token(token_bruto),
        expira_em=agora() - timedelta(minutes=1),  # já expirado
    ))
    db_session.commit()

    resp = client.post("/auth/redefinir-senha", json={"token": token_bruto, "nova_senha": "QualquerSenha1"})
    assert resp.status_code == 400
    assert "expirado" in resp.json()["detail"].lower() or "inválido" in resp.json()["detail"].lower()


def test_token_inexistente_e_rejeitado(client, db_session):
    resp = client.post("/auth/redefinir-senha", json={"token": "token-que-nunca-existiu-123456", "nova_senha": "QualquerSenha1"})
    assert resp.status_code == 400


def test_redefinir_senha_invalida_tokens_antigos_pendentes(client, db_session):
    """Ao trocar a senha com sucesso, qualquer OUTRO token pendente do
    mesmo usuário deve deixar de funcionar."""
    usuario = _criar_usuario(db_session, email="multi-token@example.com")
    token_1 = gerar_token_seguro()
    token_2 = gerar_token_seguro()
    db_session.add(models.PasswordResetToken(
        usuario_id=usuario.id, token_hash=hash_token(token_1),
        expira_em=agora() + timedelta(minutes=30),
    ))
    db_session.add(models.PasswordResetToken(
        usuario_id=usuario.id, token_hash=hash_token(token_2),
        expira_em=agora() + timedelta(minutes=30),
    ))
    db_session.commit()

    resp1 = client.post("/auth/redefinir-senha", json={"token": token_1, "nova_senha": "SenhaUmNova1"})
    assert resp1.status_code == 200

    # token_2 nunca foi usado diretamente, mas deve ter sido invalidado.
    resp2 = client.post("/auth/redefinir-senha", json={"token": token_2, "nova_senha": "SenhaDoisNova2"})
    assert resp2.status_code == 400


def test_nova_senha_curta_e_rejeitada_pela_validacao(client, db_session):
    usuario = _criar_usuario(db_session, email="senha-curta@example.com")
    token_bruto = gerar_token_seguro()
    db_session.add(models.PasswordResetToken(
        usuario_id=usuario.id, token_hash=hash_token(token_bruto),
        expira_em=agora() + timedelta(minutes=30),
    ))
    db_session.commit()

    resp = client.post("/auth/redefinir-senha", json={"token": token_bruto, "nova_senha": "abc"})
    assert resp.status_code == 422  # validação do Pydantic (min_length=6)
