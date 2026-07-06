# -*- coding: utf-8 -*-
"""Testes do fluxo completo de confirmação obrigatória de e-mail."""
from datetime import timedelta, timezone

from app import models
from app.security import gerar_token_seguro, hash_token, hash_senha
from app.models import agora


def _como_utc_aware(dt):
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _criar_usuario_nao_verificado(db_session, email="pendente@example.com", senha="Senha123456"):
    usuario = models.Usuario(
        nome="Usuário Pendente",
        email=email,
        senha_hash=hash_senha(senha),
        email_verificado=False,
    )
    db_session.add(usuario)
    db_session.commit()
    db_session.refresh(usuario)
    return usuario


def test_registrar_cria_conta_nao_verificada_e_nao_retorna_token(client):
    resp = client.post("/auth/registrar", json={
        "nome": "Dr Novo", "email": "novo.medico@example.com", "senha": "SenhaForte123",
    })
    assert resp.status_code == 201
    corpo = resp.json()
    assert "access_token" not in corpo
    assert corpo["usuario"]["email_verificado"] is False


def test_registrar_gera_token_de_confirmacao_no_banco(client, db_session):
    client.post("/auth/registrar", json={
        "nome": "Dr Token", "email": "dr.token@example.com", "senha": "SenhaForte123",
    })
    usuario = db_session.query(models.Usuario).filter(models.Usuario.email == "dr.token@example.com").first()
    tokens = (
        db_session.query(models.EmailVerificationToken)
        .filter(models.EmailVerificationToken.usuario_id == usuario.id)
        .all()
    )
    assert len(tokens) == 1
    assert tokens[0].usado_em is None


def test_login_bloqueado_sem_confirmar_email(client, db_session):
    _criar_usuario_nao_verificado(db_session, email="sem-confirmar@example.com", senha="Senha123456")
    resp = client.post("/auth/login", data={"username": "sem-confirmar@example.com", "password": "Senha123456"})
    assert resp.status_code == 403
    assert "confirmad" in resp.json()["detail"].lower()


def test_confirmar_email_com_token_valido_libera_login(client, db_session):
    usuario = _criar_usuario_nao_verificado(db_session, email="confirmar-ok@example.com", senha="Senha123456")
    token_bruto = gerar_token_seguro()
    db_session.add(models.EmailVerificationToken(
        usuario_id=usuario.id,
        token_hash=hash_token(token_bruto),
        expira_em=agora() + timedelta(hours=24),
    ))
    db_session.commit()

    confirmar = client.post("/auth/confirmar-email", json={"token": token_bruto})
    assert confirmar.status_code == 200

    login = client.post("/auth/login", data={"username": usuario.email, "password": "Senha123456"})
    assert login.status_code == 200
    assert login.json()["usuario"]["email_verificado"] is True


def test_confirmar_email_com_token_ja_usado_e_rejeitado(client, db_session):
    usuario = _criar_usuario_nao_verificado(db_session, email="token-usado@example.com")
    token_bruto = gerar_token_seguro()
    db_session.add(models.EmailVerificationToken(
        usuario_id=usuario.id, token_hash=hash_token(token_bruto),
        expira_em=agora() + timedelta(hours=24),
    ))
    db_session.commit()

    primeira = client.post("/auth/confirmar-email", json={"token": token_bruto})
    assert primeira.status_code == 200
    segunda = client.post("/auth/confirmar-email", json={"token": token_bruto})
    assert segunda.status_code == 400


def test_confirmar_email_com_token_expirado_e_rejeitado(client, db_session):
    usuario = _criar_usuario_nao_verificado(db_session, email="token-expirado@example.com")
    token_bruto = gerar_token_seguro()
    db_session.add(models.EmailVerificationToken(
        usuario_id=usuario.id, token_hash=hash_token(token_bruto),
        expira_em=agora() - timedelta(minutes=1),
    ))
    db_session.commit()

    resp = client.post("/auth/confirmar-email", json={"token": token_bruto})
    assert resp.status_code == 400


def test_reenviar_confirmacao_retorna_mensagem_generica_para_email_inexistente(client):
    resp = client.post("/auth/reenviar-confirmacao", json={"email": "nao-existe-xyz@example.com"})
    assert resp.status_code == 200
    assert "cadastrado" in resp.json()["mensagem"].lower()


def test_reenviar_confirmacao_gera_novo_token_para_usuario_pendente(client, db_session):
    usuario = _criar_usuario_nao_verificado(db_session, email="reenviar@example.com")
    resp = client.post("/auth/reenviar-confirmacao", json={"email": usuario.email})
    assert resp.status_code == 200

    tokens = (
        db_session.query(models.EmailVerificationToken)
        .filter(models.EmailVerificationToken.usuario_id == usuario.id)
        .all()
    )
    assert len(tokens) == 1


def test_reenviar_confirmacao_respeita_cooldown(client, db_session):
    """Duas chamadas seguidas ao reenvio não devem gerar dois tokens
    (proteção contra abuso do endpoint)."""
    usuario = _criar_usuario_nao_verificado(db_session, email="cooldown@example.com")
    client.post("/auth/reenviar-confirmacao", json={"email": usuario.email})
    client.post("/auth/reenviar-confirmacao", json={"email": usuario.email})

    tokens = (
        db_session.query(models.EmailVerificationToken)
        .filter(models.EmailVerificationToken.usuario_id == usuario.id)
        .all()
    )
    assert len(tokens) == 1  # o segundo reenvio foi bloqueado pelo cooldown


def test_reenviar_confirmacao_nao_afeta_usuario_ja_verificado(client, db_session):
    usuario = models.Usuario(
        nome="Já Verificado", email="ja-verificado@example.com",
        senha_hash=hash_senha("Senha123456"), email_verificado=True,
    )
    db_session.add(usuario)
    db_session.commit()

    resp = client.post("/auth/reenviar-confirmacao", json={"email": usuario.email})
    assert resp.status_code == 200

    tokens = (
        db_session.query(models.EmailVerificationToken)
        .filter(models.EmailVerificationToken.usuario_id == usuario.id)
        .all()
    )
    assert len(tokens) == 0  # nada é gerado para quem já está verificado


def test_confirmar_email_invalida_outros_tokens_pendentes(client, db_session):
    usuario = _criar_usuario_nao_verificado(db_session, email="multi-confirma@example.com")
    token_1 = gerar_token_seguro()
    token_2 = gerar_token_seguro()
    db_session.add(models.EmailVerificationToken(
        usuario_id=usuario.id, token_hash=hash_token(token_1),
        expira_em=agora() + timedelta(hours=24),
    ))
    db_session.add(models.EmailVerificationToken(
        usuario_id=usuario.id, token_hash=hash_token(token_2),
        expira_em=agora() + timedelta(hours=24),
    ))
    db_session.commit()

    resp1 = client.post("/auth/confirmar-email", json={"token": token_1})
    assert resp1.status_code == 200

    resp2 = client.post("/auth/confirmar-email", json={"token": token_2})
    assert resp2.status_code == 400
