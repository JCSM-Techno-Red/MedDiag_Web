# -*- coding: utf-8 -*-
"""Registro de auditoria de acesso a dados de pacientes.

Chamado explicitamente pelos routers (não é um middleware genérico) para
que cada chamada carregue exatamente a informação de negócio relevante
(qual paciente, qual ação, se teve sucesso e por quê) — mais simples de
ler e de testar do que "adivinhar" isso a partir da URL/método HTTP.
"""
from typing import Optional

from fastapi import Request
from sqlalchemy.orm import Session

from app import models


# Ações padronizadas — usadas tanto ao registrar quanto ao filtrar no
# endpoint de consulta (GET /auditoria).
class AcaoAuditoria:
    LISTAR = "listar"
    VISUALIZAR = "visualizar"
    CRIAR = "criar"
    EDITAR = "editar"
    EXCLUIR = "excluir"
    ALTERAR_STATUS = "alterar_status"
    EXPORTAR_PDF = "exportar_pdf"
    EXECUTAR_DIAGNOSTICO = "executar_diagnostico"
    VISUALIZAR_DIAGNOSTICO = "visualizar_diagnostico"
    BAIXAR_MAPA_CORPORAL = "baixar_mapa_corporal"
    EXPORTAR_PDF_DIAGNOSTICO = "exportar_pdf_diagnostico"


def registrar_auditoria(
    db: Session,
    *,
    usuario: Optional[models.Usuario],
    request: Request,
    acao: str,
    sucesso: bool,
    paciente_id: Optional[str] = None,
    paciente_nome: Optional[str] = None,
    detalhe: Optional[str] = None,
) -> None:
    """Persiste um registro de auditoria. Nunca lança exceção para quem
    chamou (uma falha ao AUDITAR não deve impedir ou mascarar o resultado
    da operação de negócio em si) — em caso de erro inesperado, apenas
    faz rollback da própria escrita de auditoria e segue.
    """
    try:
        db.add(models.RegistroAuditoria(
            usuario_id=usuario.id if usuario else None,
            paciente_id=paciente_id,
            paciente_nome=paciente_nome,
            acao=acao,
            endpoint=request.url.path,
            metodo_http=request.method,
            ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            sucesso=sucesso,
            detalhe=detalhe,
        ))
        db.commit()
    except Exception:  # noqa: BLE001 — auditoria não pode derrubar a request
        db.rollback()
