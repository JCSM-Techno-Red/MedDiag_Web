# -*- coding: utf-8 -*-
"""Testes do sistema de auditoria de acesso a pacientes."""
from app import models
from app.security import hash_senha


def _criar_usuario_autenticado(client, db_session, email="auditor@example.com", senha="SenhaForte123"):
    usuario = models.Usuario(
        nome="Dra. Auditora", email=email,
        senha_hash=hash_senha(senha), email_verificado=True,
    )
    db_session.add(usuario)
    db_session.commit()
    db_session.refresh(usuario)

    resp = client.post("/auth/login", data={"username": email, "password": senha})
    token = resp.json()["access_token"]
    return usuario, {"Authorization": f"Bearer {token}"}


def _criar_paciente(client, headers, nome="Paciente Auditado"):
    resp = client.post("/pacientes", json={"nome": nome}, headers=headers)
    return resp.json()


def test_visualizar_paciente_gera_registro_de_auditoria(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="visualiza@example.com")
    paciente = _criar_paciente(client, headers)

    client.get(f"/pacientes/{paciente['id']}", headers=headers)

    registros = db_session.query(models.RegistroAuditoria).filter(
        models.RegistroAuditoria.paciente_id == paciente["id"],
        models.RegistroAuditoria.acao == "visualizar",
    ).all()
    assert len(registros) == 1
    assert registros[0].sucesso is True
    assert registros[0].paciente_nome == "Paciente Auditado"
    assert registros[0].ip is not None
    assert registros[0].endpoint == f"/pacientes/{paciente['id']}"
    assert registros[0].metodo_http == "GET"


def test_criar_editar_excluir_geram_registros_distintos(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="crud@example.com")
    paciente = _criar_paciente(client, headers, nome="Paciente CRUD")

    client.put(f"/pacientes/{paciente['id']}", json={"nome": "Paciente CRUD Editado"}, headers=headers)
    client.delete(f"/pacientes/{paciente['id']}", headers=headers)

    registros = (
        db_session.query(models.RegistroAuditoria)
        .filter(models.RegistroAuditoria.paciente_id == paciente["id"])
        .order_by(models.RegistroAuditoria.criado_em.asc())
        .all()
    )
    acoes = [r.acao for r in registros]
    assert acoes == ["criar", "editar", "excluir"]
    assert all(r.sucesso for r in registros)


def test_auditoria_sobrevive_apos_exclusao_do_paciente(client, db_session):
    """O registro de auditoria da exclusão precisa continuar legível
    (com o nome do paciente) mesmo depois que o paciente não existe mais
    no banco — por isso paciente_id NÃO tem ForeignKey."""
    _, headers = _criar_usuario_autenticado(client, db_session, email="sobrevive@example.com")
    paciente = _criar_paciente(client, headers, nome="Paciente Que Será Excluído")

    client.delete(f"/pacientes/{paciente['id']}", headers=headers)

    # Confirma que o paciente de fato não existe mais.
    ainda_existe = db_session.query(models.Paciente).filter(models.Paciente.id == paciente["id"]).first()
    assert ainda_existe is None

    registro_exclusao = (
        db_session.query(models.RegistroAuditoria)
        .filter(models.RegistroAuditoria.paciente_id == paciente["id"], models.RegistroAuditoria.acao == "excluir")
        .first()
    )
    assert registro_exclusao is not None
    assert registro_exclusao.paciente_nome == "Paciente Que Será Excluído"
    assert registro_exclusao.sucesso is True


def test_tentativa_de_acesso_a_paciente_de_outro_usuario_e_registrada_como_nao_autorizada(client, db_session):
    """Ponto central da feature: tentar acessar um paciente de OUTRO
    usuário deve gerar um registro de auditoria com sucesso=False,
    mesmo que a API responda só com um 404 genérico (para não revelar a
    existência do registro a quem não tem permissão)."""
    _, headers_dono = _criar_usuario_autenticado(client, db_session, email="dono@example.com")
    paciente_do_dono = _criar_paciente(client, headers_dono, nome="Paciente Do Dono")

    _, headers_intruso = _criar_usuario_autenticado(client, db_session, email="intruso@example.com")
    resp = client.get(f"/pacientes/{paciente_do_dono['id']}", headers=headers_intruso)
    assert resp.status_code == 404  # não revela que o paciente existe

    registro = (
        db_session.query(models.RegistroAuditoria)
        .filter(
            models.RegistroAuditoria.paciente_id == paciente_do_dono["id"],
            models.RegistroAuditoria.sucesso.is_(False),
        )
        .first()
    )
    assert registro is not None
    assert registro.acao == "visualizar"
    assert "não autorizada" in registro.detalhe.lower() or "não pertencente" in registro.detalhe.lower()
    # O registro fica associado ao INTRUSO (quem tentou), não ao dono.
    intruso = db_session.query(models.Usuario).filter(models.Usuario.email == "intruso@example.com").first()
    assert registro.usuario_id == intruso.id


def test_tentativa_de_editar_paciente_inexistente_e_registrada(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="edita-inexistente@example.com")
    resp = client.put("/pacientes/id-que-nao-existe", json={"nome": "Não importa"}, headers=headers)
    assert resp.status_code == 404

    registro = (
        db_session.query(models.RegistroAuditoria)
        .filter(models.RegistroAuditoria.paciente_id == "id-que-nao-existe")
        .first()
    )
    assert registro is not None
    assert registro.sucesso is False
    assert registro.acao == "editar"


def test_exportar_pdf_e_auditado(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="pdf-auditoria@example.com")
    paciente = _criar_paciente(client, headers, nome="Paciente PDF Auditado")

    resp = client.get(f"/pacientes/{paciente['id']}/pdf", headers=headers)
    assert resp.status_code == 200

    registro = (
        db_session.query(models.RegistroAuditoria)
        .filter(models.RegistroAuditoria.paciente_id == paciente["id"], models.RegistroAuditoria.acao == "exportar_pdf")
        .first()
    )
    assert registro is not None
    assert registro.sucesso is True


def test_listar_pacientes_gera_registro_de_listar(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="listar-auditoria@example.com")
    _criar_paciente(client, headers, nome="Paciente A")
    _criar_paciente(client, headers, nome="Paciente B")

    client.get("/pacientes", headers=headers)

    registro = (
        db_session.query(models.RegistroAuditoria)
        .filter(models.RegistroAuditoria.acao == "listar")
        .order_by(models.RegistroAuditoria.criado_em.desc())
        .first()
    )
    assert registro is not None
    assert registro.paciente_id is None  # ação sobre a lista, não sobre 1 paciente
    assert "2 paciente" in registro.detalhe


def test_endpoint_de_consulta_de_auditoria_filtra_por_paciente(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="consulta-auditoria@example.com")
    paciente_1 = _criar_paciente(client, headers, nome="Paciente Um")
    paciente_2 = _criar_paciente(client, headers, nome="Paciente Dois")
    client.get(f"/pacientes/{paciente_1['id']}", headers=headers)
    client.get(f"/pacientes/{paciente_2['id']}", headers=headers)

    resp = client.get("/auditoria", params={"paciente_id": paciente_1["id"]}, headers=headers)
    assert resp.status_code == 200
    corpo = resp.json()
    assert len(corpo) >= 1
    assert all(r["paciente_id"] == paciente_1["id"] for r in corpo)


def test_endpoint_de_consulta_de_auditoria_filtra_por_acao_e_sucesso(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="consulta-acao@example.com")
    paciente = _criar_paciente(client, headers, nome="Paciente Filtro")
    client.get(f"/pacientes/{paciente['id']}", headers=headers)  # sucesso
    client.get("/pacientes/id-invalido-qualquer", headers=headers)  # falha

    resp_sucesso = client.get("/auditoria", params={"acao": "visualizar", "sucesso": "true"}, headers=headers)
    assert all(r["sucesso"] is True for r in resp_sucesso.json())

    resp_falha = client.get("/auditoria", params={"sucesso": "false"}, headers=headers)
    assert len(resp_falha.json()) >= 1
    assert all(r["sucesso"] is False for r in resp_falha.json())


def test_usuario_nao_ve_auditoria_de_outro_usuario(client, db_session):
    """Isolamento: um usuário nunca deve ver a auditoria de outro,
    mesmo passando um paciente_id de outro dono (sem correspondência
    porque o filtro por usuario_id vem primeiro)."""
    _, headers_a = _criar_usuario_autenticado(client, db_session, email="isolamento-a@example.com")
    paciente_a = _criar_paciente(client, headers_a, nome="Paciente Isolado A")
    client.get(f"/pacientes/{paciente_a['id']}", headers=headers_a)

    _, headers_b = _criar_usuario_autenticado(client, db_session, email="isolamento-b@example.com")
    resp = client.get("/auditoria", params={"paciente_id": paciente_a["id"]}, headers=headers_b)
    assert resp.status_code == 200
    assert resp.json() == []  # B não vê nada da auditoria de A


def test_atalho_de_auditoria_por_paciente(client, db_session):
    _, headers = _criar_usuario_autenticado(client, db_session, email="atalho-auditoria@example.com")
    paciente = _criar_paciente(client, headers, nome="Paciente Atalho")
    client.get(f"/pacientes/{paciente['id']}", headers=headers)

    resp = client.get(f"/auditoria/pacientes/{paciente['id']}", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) >= 2  # criar + visualizar
