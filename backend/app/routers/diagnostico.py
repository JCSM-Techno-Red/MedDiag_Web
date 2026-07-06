# -*- coding: utf-8 -*-
"""Endpoints de execução de diagnóstico e consulta de histórico."""
import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app import models, schemas
from app.audit import AcaoAuditoria, registrar_auditoria
from app.database import get_db
from app.deps import obter_usuario_atual
from app.engine import engine
from app.mapa_corporal import sintomas_das_regioes
from app.pdf_export import gerar_pdf_diagnostico, gerar_png_mapa_corporal
from app.utils import nome_arquivo_seguro

router = APIRouter(prefix="/diagnostico", tags=["Diagnóstico"])


@router.post("/executar", response_model=schemas.DiagnosticoResultado)
def executar_diagnostico(
    dados: schemas.DiagnosticoExecutar,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Avalia os sintomas informados (checklist + Mapa Corporal Interativo)
    contra a base de doenças e grava o resultado no histórico do paciente
    (sempre vinculado ao usuário autenticado)."""
    paciente = (
        db.query(models.Paciente)
        .filter(models.Paciente.id == dados.paciente_id, models.Paciente.usuario_id == usuario_atual.id)
        .first()
    )
    if not paciente:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paciente não encontrado.")

    mapa_corporal_dicts = [r.model_dump(mode="json") for r in (dados.mapa_corporal or [])]
    sintomas_do_mapa = sintomas_das_regioes(mapa_corporal_dicts)

    # União dos sintomas marcados manualmente na lista com os sintomas
    # inferidos automaticamente a partir das regiões clicadas no mapa
    # corporal — é isso que dá ao Mapa Corporal influência real sobre o
    # resultado calculado pela engine de IA (requisito de integração).
    sintomas_completos = sorted(set(dados.sintomas) | set(sintomas_do_mapa))

    if not sintomas_completos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selecione ao menos um sintoma ou marque uma região no mapa corporal.",
        )

    resultados = engine.avaliar(sintomas_completos)

    registro = models.Diagnostico(
        usuario_id=usuario_atual.id,
        paciente_id=paciente.id,
        paciente_nome=paciente.nome,
        sintomas_selecionados=json.dumps(sintomas_completos, ensure_ascii=False),
        resultados=json.dumps(resultados, ensure_ascii=False),
        top_resultado=resultados[0]["doenca"] if resultados else None,
        top_porcentagem=resultados[0]["porcentagem"] if resultados else None,
        mapa_corporal=json.dumps(mapa_corporal_dicts, ensure_ascii=False) if mapa_corporal_dicts else None,
    )
    db.add(registro)
    db.commit()
    db.refresh(registro)

    return schemas.DiagnosticoResultado(
        id=registro.id,
        paciente_id=paciente.id,
        paciente_nome=paciente.nome,
        sintomas_selecionados=sintomas_completos,
        mapa_corporal=dados.mapa_corporal or [],
        resultados=resultados,
        data_hora=registro.data_hora,
    )


@router.get("/historico", response_model=List[schemas.DiagnosticoHistoricoItem])
def listar_historico(
    paciente_id: str = Query(None, description="Filtra histórico de um paciente específico"),
    limite: int = Query(100, le=500),
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Lista o histórico de diagnósticos do usuário autenticado (mais recentes primeiro)."""
    query = db.query(models.Diagnostico).filter(models.Diagnostico.usuario_id == usuario_atual.id)
    if paciente_id:
        query = query.filter(models.Diagnostico.paciente_id == paciente_id)
    registros = query.order_by(models.Diagnostico.data_hora.desc()).limit(limite).all()

    return [
        schemas.DiagnosticoHistoricoItem(
            id=r.id,
            paciente_id=r.paciente_id,
            paciente_nome=r.paciente_nome,
            top_resultado=r.top_resultado,
            top_porcentagem=r.top_porcentagem,
            data_hora=r.data_hora,
            regioes_mapa_corporal=len(json.loads(r.mapa_corporal)) if r.mapa_corporal else 0,
        )
        for r in registros
    ]


@router.get("/historico/{diagnostico_id}", response_model=schemas.DiagnosticoResultado)
def obter_diagnostico(
    diagnostico_id: str,
    request: Request,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Retorna o detalhe completo (todos os resultados) de um diagnóstico do histórico."""
    registro = (
        db.query(models.Diagnostico)
        .filter(models.Diagnostico.id == diagnostico_id, models.Diagnostico.usuario_id == usuario_atual.id)
        .first()
    )
    if not registro:
        registrar_auditoria(
            db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.VISUALIZAR_DIAGNOSTICO,
            sucesso=False, detalhe="Diagnóstico não encontrado ou não pertencente ao usuário.",
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diagnóstico não encontrado.")

    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.VISUALIZAR_DIAGNOSTICO, sucesso=True,
        paciente_id=registro.paciente_id, paciente_nome=registro.paciente_nome,
    )
    return schemas.DiagnosticoResultado(
        id=registro.id,
        paciente_id=registro.paciente_id,
        paciente_nome=registro.paciente_nome,
        sintomas_selecionados=json.loads(registro.sintomas_selecionados),
        mapa_corporal=json.loads(registro.mapa_corporal) if registro.mapa_corporal else [],
        resultados=json.loads(registro.resultados),
        data_hora=registro.data_hora,
    )


@router.get("/historico/{diagnostico_id}/mapa-corporal.png")
def exportar_mapa_corporal_png(
    diagnostico_id: str,
    request: Request,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Exporta apenas a imagem (PNG) do mapa corporal de um diagnóstico do
    histórico — 'Histórico Visual' (seção 12 da especificação). A imagem é
    gerada dinamicamente a partir das regiões salvas, não é um arquivo fixo."""
    registro = (
        db.query(models.Diagnostico)
        .filter(models.Diagnostico.id == diagnostico_id, models.Diagnostico.usuario_id == usuario_atual.id)
        .first()
    )
    if not registro:
        registrar_auditoria(
            db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.BAIXAR_MAPA_CORPORAL,
            sucesso=False, detalhe="Diagnóstico não encontrado ou não pertencente ao usuário.",
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diagnóstico não encontrado.")
    if not registro.mapa_corporal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Este diagnóstico não possui mapa corporal.")

    try:
        png_bytes = gerar_png_mapa_corporal(json.loads(registro.mapa_corporal))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    nome_arquivo = nome_arquivo_seguro(f"mapa_corporal_{registro.paciente_nome}", extensao="png")

    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.BAIXAR_MAPA_CORPORAL, sucesso=True,
        paciente_id=registro.paciente_id, paciente_nome=registro.paciente_nome,
    )
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )


@router.get("/historico/{diagnostico_id}/pdf")
def exportar_diagnostico_pdf(
    diagnostico_id: str,
    request: Request,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Gera e retorna o laudo em PDF de um diagnóstico do histórico, incluindo
    a imagem dinâmica do mapa corporal quando o diagnóstico possuir regiões marcadas."""
    registro = (
        db.query(models.Diagnostico)
        .filter(models.Diagnostico.id == diagnostico_id, models.Diagnostico.usuario_id == usuario_atual.id)
        .first()
    )
    if not registro:
        registrar_auditoria(
            db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.EXPORTAR_PDF_DIAGNOSTICO,
            sucesso=False, detalhe="Diagnóstico não encontrado ou não pertencente ao usuário.",
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diagnóstico não encontrado.")

    pdf_bytes = gerar_pdf_diagnostico(
        paciente_nome=registro.paciente_nome,
        sintomas=json.loads(registro.sintomas_selecionados),
        resultados=json.loads(registro.resultados),
        data_hora=registro.data_hora,
        mapa_corporal=json.loads(registro.mapa_corporal) if registro.mapa_corporal else None,
    )

    nome_arquivo = nome_arquivo_seguro(f"diagnostico_{registro.paciente_nome}")

    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.EXPORTAR_PDF_DIAGNOSTICO, sucesso=True,
        paciente_id=registro.paciente_id, paciente_nome=registro.paciente_nome,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )
