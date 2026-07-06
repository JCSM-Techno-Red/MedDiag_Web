# -*- coding: utf-8 -*-
"""Endpoints de catálogo de sintomas/doenças e estatísticas."""
from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends

from app import models, schemas
from app.database import get_db
from app.deps import obter_usuario_atual
from app.engine import engine

router = APIRouter(tags=["Catálogo & Estatísticas"])


@router.get("/sintomas", response_model=schemas.CatalogoSintomas)
def listar_sintomas():
    """Retorna o catálogo completo de sintomas (físicos e mentais), público
    para qualquer usuário autenticado — a base de doenças é compartilhada."""
    return schemas.CatalogoSintomas(
        fisicos=engine.sintomas_fisicos,
        mentais=engine.sintomas_mentais,
    )


@router.get("/estatisticas", response_model=schemas.EstatisticasResumo)
def obter_estatisticas(
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Estatísticas combinando dados pessoais do usuário (pacientes, diagnósticos)
    com dados globais da base de conhecimento (doenças, sintomas)."""
    pacientes_total = db.query(models.Paciente).filter(models.Paciente.usuario_id == usuario_atual.id).count()
    pacientes_ativos = (
        db.query(models.Paciente)
        .filter(models.Paciente.usuario_id == usuario_atual.id, models.Paciente.ativo == True)  # noqa: E712
        .count()
    )
    diagnosticos_total = db.query(models.Diagnostico).filter(models.Diagnostico.usuario_id == usuario_atual.id).count()

    doencas_fisicas = sum(1 for d in engine.doencas if d.categoria == "fisica")
    doencas_mentais = sum(1 for d in engine.doencas if d.categoria == "mental")

    return schemas.EstatisticasResumo(
        pacientes_total=pacientes_total,
        pacientes_ativos=pacientes_ativos,
        diagnosticos_total=diagnosticos_total,
        doencas_total=len(engine.doencas),
        doencas_fisicas=doencas_fisicas,
        doencas_mentais=doencas_mentais,
        sintomas_catalogados=len(engine.sintomas_fisicos) + len(engine.sintomas_mentais),
    )
