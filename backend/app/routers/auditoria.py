# -*- coding: utf-8 -*-
"""Consulta à trilha de auditoria de acesso a pacientes.

Escopo de segurança: assim como todo o resto do sistema, um usuário só
pode consultar a auditoria das AÇÕES QUE ELE MESMO REALIZOU (não existe
um papel de administrador nesta aplicação — cada profissional só vê seus
próprios pacientes, e por consequência só vê sua própria auditoria).
"""
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.deps import obter_usuario_atual

router = APIRouter(prefix="/auditoria", tags=["Auditoria"])


@router.get("", response_model=List[schemas.RegistroAuditoriaPublico])
def listar_auditoria(
    paciente_id: Optional[str] = Query(None, description="Filtra por um paciente específico"),
    acao: Optional[str] = Query(None, description="Filtra por tipo de ação (ex: visualizar, editar, excluir, exportar_pdf)"),
    sucesso: Optional[bool] = Query(None, description="Filtra por sucesso (true) ou tentativas não autorizadas/falhas (false)"),
    data_inicio: Optional[datetime] = Query(None, description="Início do período (inclusive)"),
    data_fim: Optional[datetime] = Query(None, description="Fim do período (inclusive)"),
    limite: int = Query(200, le=1000),
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Lista os registros de auditoria do usuário autenticado, com filtros
    por paciente, ação, sucesso/falha e período. Sempre ordenado do mais
    recente para o mais antigo."""
    query = db.query(models.RegistroAuditoria).filter(
        models.RegistroAuditoria.usuario_id == usuario_atual.id
    )

    if paciente_id:
        query = query.filter(models.RegistroAuditoria.paciente_id == paciente_id)
    if acao:
        query = query.filter(models.RegistroAuditoria.acao == acao)
    if sucesso is not None:
        query = query.filter(models.RegistroAuditoria.sucesso == sucesso)
    if data_inicio:
        query = query.filter(models.RegistroAuditoria.criado_em >= data_inicio)
    if data_fim:
        query = query.filter(models.RegistroAuditoria.criado_em <= data_fim)

    registros = query.order_by(models.RegistroAuditoria.criado_em.desc()).limit(limite).all()
    return registros


@router.get("/pacientes/{paciente_id}", response_model=List[schemas.RegistroAuditoriaPublico])
def listar_auditoria_do_paciente(
    paciente_id: str,
    limite: int = Query(200, le=1000),
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Atalho para a trilha de auditoria completa de UM paciente específico
    (equivalente a GET /auditoria?paciente_id=...)."""
    registros = (
        db.query(models.RegistroAuditoria)
        .filter(
            models.RegistroAuditoria.usuario_id == usuario_atual.id,
            models.RegistroAuditoria.paciente_id == paciente_id,
        )
        .order_by(models.RegistroAuditoria.criado_em.desc())
        .limit(limite)
        .all()
    )
    return registros
