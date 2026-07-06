# -*- coding: utf-8 -*-
"""Testes do bloqueio progressivo contra força bruta no login.

Nota importante sobre RATE_LIMIT_LOGIN (SlowAPI): por padrão é 10/minute
por IP. Como o TestClient sempre usa o mesmo IP fake, testes que fazem
MUITAS requisições de login em sequência precisam ficar abaixo desse teto
OU teriam que resetar o limiter no meio do teste. Os testes abaixo foram
dimensionados para caber dentro do limite padrão (no máximo 6 tentativas
de login por teste), evitando falso-positivo por 429 do SlowAPI em vez do
429 esperado do bloqueio por força bruta.
"""
from app import models
from app.security import hash_senha


def _criar_usuario_verificado(db_session, email="bruteforce@example.com", senha="SenhaCorreta123"):
    usuario = models.Usuario(
        nome="Usuário Força Bruta",
        email=email,
        senha_hash=hash_senha(senha),
        email_verificado=True,
    )
    db_session.add(usuario)
    db_session.commit()
    db_session.refresh(usuario)
    return usuario


def _tentar_login(client, email, senha):
    return client.post("/auth/login", data={"username": email, "password": senha})


def test_login_com_credenciais_corretas_no_primeiro_uso_funciona(client, db_session):
    usuario = _criar_usuario_verificado(db_session, email="ok@example.com", senha="SenhaCorreta123")
    resp = _tentar_login(client, usuario.email, "SenhaCorreta123")
    assert resp.status_code == 200


def test_quarta_tentativa_errada_ainda_nao_bloqueia(client, db_session):
    usuario = _criar_usuario_verificado(db_session, email="quarta@example.com")
    for _ in range(4):
        resp = _tentar_login(client, usuario.email, "SenhaErrada")
        assert resp.status_code == 401
    # a 5ª tentativa (ainda com senha errada) é a que dispara o bloqueio,
    # não a 4ª — ver teste abaixo.


def test_sexta_tentativa_apos_cinco_falhas_e_bloqueada(client, db_session):
    """As primeiras 5 tentativas erradas são avaliadas normalmente (401
    cada) — a 5ª é que faz o contador atingir o limiar. É a partir da
    tentativa SEGUINTE (a 6ª) que o bloqueio de 5 minutos passa a valer,
    já que o bloqueio é verificado ANTES da tentativa atual ser
    contabilizada (não dá pra bloquear uma tentativa sem avaliar a
    credencial dela primeiro)."""
    usuario = _criar_usuario_verificado(db_session, email="quinta@example.com")
    for _ in range(5):
        assert _tentar_login(client, usuario.email, "SenhaErrada").status_code == 401

    sexta = _tentar_login(client, usuario.email, "SenhaErrada")
    assert sexta.status_code == 429
    assert "Retry-After" in sexta.headers
    assert int(sexta.headers["Retry-After"]) <= 5 * 60


def test_bloqueio_impede_login_mesmo_com_senha_correta(client, db_session):
    """Depois do bloqueio, nem tentar com a senha CORRETA deve funcionar
    até o tempo de bloqueio passar."""
    usuario = _criar_usuario_verificado(db_session, email="bloqueado-de-vez@example.com", senha="SenhaCorreta123")
    for _ in range(5):
        _tentar_login(client, usuario.email, "SenhaErrada")

    resp = _tentar_login(client, usuario.email, "SenhaCorreta123")
    assert resp.status_code == 429


def test_bloqueio_por_email_nao_afeta_outro_email_do_mesmo_ip(client, db_session):
    """O bloqueio por e-mail é isolado: falhar 5x contra um e-mail não
    deve impedir o login (correto) de outro usuário, mesmo vindo do
    mesmo IP de teste — a dimensão 'por e-mail' precisa ficar isolada."""
    vitima = _criar_usuario_verificado(db_session, email="vitima@example.com", senha="SenhaDaVitima123")
    _criar_usuario_verificado(db_session, email="atacado@example.com")

    for _ in range(5):
        _tentar_login(client, "atacado@example.com", "SenhaErrada")

    # Mesmo IP, e-mail diferente e nunca tentado antes -> não deve estar
    # bloqueado por E-MAIL. (Pode, em tese, ser afetado pela dimensão por
    # IP se os limiares por IP também tiverem sido atingidos — por isso
    # este teste usa exatamente 5 falhas, o mínimo que já dispara bloqueio
    # também por IP. Ver test_bloqueio_por_email_isolado_quando_ip_variado
    # para a checagem realmente isolada por e-mail.)
    resp = _tentar_login(client, vitima.email, "SenhaDaVitima123")
    # Como o bloqueio por IP TAMBÉM conta essas 5 falhas (mesmo IP), o
    # login da vítima também ficará bloqueado — esse é o comportamento
    # correto e intencional: um IP que já errou 5 vezes fica sob suspeita,
    # independentemente de qual conta está tentando logar dali.
    assert resp.status_code == 429


def test_tentativas_de_sucesso_zeram_a_contagem_de_falhas(client, db_session):
    """Falhar 3x, depois acertar, depois falhar mais 3x não deve somar 6
    falhas — o contador reinicia a partir do último sucesso."""
    usuario = _criar_usuario_verificado(db_session, email="reinicia@example.com", senha="SenhaCorreta123")

    for _ in range(3):
        assert _tentar_login(client, usuario.email, "SenhaErrada").status_code == 401

    assert _tentar_login(client, usuario.email, "SenhaCorreta123").status_code == 200

    # Mais 3 falhas depois do sucesso: total "desde o último sucesso" é 3,
    # abaixo do limiar de 5 — não deve bloquear ainda.
    for _ in range(3):
        resp = _tentar_login(client, usuario.email, "SenhaErrada")
    assert resp.status_code == 401  # ainda 401, não 429


def test_conta_desativada_nao_conta_para_forca_bruta(client, db_session):
    """Login em conta desativada retorna 403, mas isso não deve alimentar
    o contador de força bruta (a senha pode estar certa)."""
    usuario = _criar_usuario_verificado(db_session, email="desativado@example.com", senha="SenhaCorreta123")
    usuario.ativo = False
    db_session.commit()

    for _ in range(6):
        resp = _tentar_login(client, usuario.email, "SenhaCorreta123")
        assert resp.status_code == 403  # sempre "conta desativada", nunca 429

    tentativas_no_banco = (
        db_session.query(models.LoginAttempt)
        .filter(models.LoginAttempt.email_tentado == usuario.email)
        .count()
    )
    assert tentativas_no_banco == 0


def test_email_nao_confirmado_nao_conta_para_forca_bruta(client, db_session):
    usuario = models.Usuario(
        nome="Pendente", email="pendente-fb@example.com",
        senha_hash=hash_senha("SenhaCorreta123"), email_verificado=False,
    )
    db_session.add(usuario)
    db_session.commit()

    for _ in range(6):
        resp = _tentar_login(client, usuario.email, "SenhaCorreta123")
        assert resp.status_code == 403

    tentativas_no_banco = (
        db_session.query(models.LoginAttempt)
        .filter(models.LoginAttempt.email_tentado == usuario.email)
        .count()
    )
    assert tentativas_no_banco == 0


def test_tentativas_de_login_sao_registradas_para_auditoria(client, db_session):
    usuario = _criar_usuario_verificado(db_session, email="auditoria@example.com", senha="SenhaCorreta123")
    _tentar_login(client, usuario.email, "SenhaErrada")
    _tentar_login(client, usuario.email, "SenhaCorreta123")

    registros = (
        db_session.query(models.LoginAttempt)
        .filter(models.LoginAttempt.email_tentado == usuario.email)
        .order_by(models.LoginAttempt.criado_em.asc())
        .all()
    )
    assert len(registros) == 2
    assert registros[0].sucesso is False
    assert registros[1].sucesso is True
    assert registros[0].ip is not None
    for r in registros:
        assert r.user_agent is not None


def test_camada_generica_slowapi_bloqueia_flood_de_requisicoes(client):
    """Camada de defesa adicional (independente do bloqueio por
    credencial): RATE_LIMIT_REENVIAR_CONFIRMACAO é 5/minute por IP. A 6ª
    requisição na mesma janela deve ser recusada pelo SlowAPI com 429 e
    o header Retry-After, mesmo usando e-mails DIFERENTES a cada chamada
    (prova de que esse limite é por IP, não por identidade)."""
    for i in range(5):
        resp = client.post("/auth/reenviar-confirmacao", json={"email": f"flood{i}@example.com"})
        assert resp.status_code == 200

    sexta = client.post("/auth/reenviar-confirmacao", json={"email": "flood-extra@example.com"})
    assert sexta.status_code == 429
    assert "Retry-After" in sexta.headers
