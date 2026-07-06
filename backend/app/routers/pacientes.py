# -*- coding: utf-8 -*-
"""Endpoints de gerenciamento de pacientes.
Todo paciente pertence a um usuário (usuario_id); as consultas sempre
filtram por usuario_id == usuário autenticado, garantindo isolamento.

Toda operação que acessa dado de paciente é auditada (ver app/audit.py),
incluindo tentativas de acessar um paciente que não existe ou não
pertence ao usuário autenticado — essas contam como tentativa não
autorizada para fins de auditoria (feature 5).
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app import models, schemas
from app.audit import AcaoAuditoria, registrar_auditoria
from app.database import get_db
from app.deps import obter_usuario_atual
from app.utils import calcular_idade, nome_arquivo_seguro
from app.pdf_export import gerar_pdf_ficha_paciente

router = APIRouter(prefix="/pacientes", tags=["Pacientes"])


def _serializar(paciente: models.Paciente) -> schemas.PacientePublico:
    pub = schemas.PacientePublico.model_validate(paciente)
    pub.idade = calcular_idade(paciente.data_nascimento) or None
    return pub


def _obter_paciente_do_usuario_auditado(
    db: Session, paciente_id: str, usuario_atual: models.Usuario,
    request: Request, acao: str,
) -> models.Paciente:
    """Busca um paciente garantindo que pertence ao usuário autenticado.
    Se não encontrar (não existe, ou pertence a outro usuário), registra
    a tentativa como NÃO AUTORIZADA na auditoria antes de retornar 404 —
    a resposta continua sendo "não encontrado" (não "não autorizado") de
    propósito, para não revelar a um usuário mal-intencionado se o ID
    pertence a outro profissional."""
    paciente = (
        db.query(models.Paciente)
        .filter(models.Paciente.id == paciente_id, models.Paciente.usuario_id == usuario_atual.id)
        .first()
    )
    if not paciente:
        registrar_auditoria(
            db, usuario=usuario_atual, request=request, acao=acao, sucesso=False,
            paciente_id=paciente_id,
            detalhe="Tentativa de acesso a paciente inexistente ou não pertencente ao usuário.",
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paciente não encontrado.")
    return paciente


@router.get("", response_model=List[schemas.PacientePublico])
def listar_pacientes(
    request: Request,
    busca: Optional[str] = Query(None, description="Filtra por nome ou CPF"),
    apenas_ativos: bool = Query(False),
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Lista os pacientes do usuário autenticado, com busca opcional.

    Nota (criptografia em repouso): o CPF é armazenado criptografado com
    Fernet (não determinístico — o mesmo CPF gera um texto cifrado
    diferente a cada gravação), então não é possível filtrar por CPF
    diretamente no banco com ILIKE como antes. Em vez disso, carregamos
    os pacientes do usuário (conjunto pequeno por definição — sempre
    isolado por usuario_id) e filtramos em memória após o SQLAlchemy
    descriptografar os campos automaticamente ao carregar cada linha.
    """
    query = db.query(models.Paciente).filter(models.Paciente.usuario_id == usuario_atual.id)
    if apenas_ativos:
        query = query.filter(models.Paciente.ativo == True)  # noqa: E712

    pacientes = query.order_by(models.Paciente.nome).all()

    if busca:
        termo = busca.strip().lower()
        pacientes = [
            p for p in pacientes
            if termo in (p.nome or "").lower() or termo in (p.cpf or "").lower()
        ]

    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.LISTAR, sucesso=True,
        detalhe=f"{len(pacientes)} paciente(s) retornado(s)." + (f" busca='{busca}'" if busca else ""),
    )
    return [_serializar(p) for p in pacientes]


@router.post("", response_model=schemas.PacientePublico, status_code=status.HTTP_201_CREATED)
def criar_paciente(
    dados: schemas.PacienteCriar,
    request: Request,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Cadastra um novo paciente vinculado ao usuário autenticado."""
    paciente = models.Paciente(usuario_id=usuario_atual.id, **dados.model_dump())
    db.add(paciente)
    db.commit()
    db.refresh(paciente)

    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.CRIAR, sucesso=True,
        paciente_id=paciente.id, paciente_nome=paciente.nome,
    )
    return _serializar(paciente)


@router.get("/{paciente_id}", response_model=schemas.PacientePublico)
def obter_paciente(
    paciente_id: str,
    request: Request,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    paciente = _obter_paciente_do_usuario_auditado(
        db, paciente_id, usuario_atual, request, AcaoAuditoria.VISUALIZAR,
    )
    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.VISUALIZAR, sucesso=True,
        paciente_id=paciente.id, paciente_nome=paciente.nome,
    )
    return _serializar(paciente)


@router.put("/{paciente_id}", response_model=schemas.PacientePublico)
def atualizar_paciente(
    paciente_id: str,
    dados: schemas.PacienteAtualizar,
    request: Request,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    paciente = _obter_paciente_do_usuario_auditado(
        db, paciente_id, usuario_atual, request, AcaoAuditoria.EDITAR,
    )
    campos_alterados = list(dados.model_dump(exclude_unset=True).keys())
    for campo, valor in dados.model_dump(exclude_unset=True).items():
        setattr(paciente, campo, valor)
    db.commit()
    db.refresh(paciente)

    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.EDITAR, sucesso=True,
        paciente_id=paciente.id, paciente_nome=paciente.nome,
        detalhe=f"Campos alterados: {', '.join(campos_alterados)}" if campos_alterados else None,
    )
    return _serializar(paciente)


@router.delete("/{paciente_id}", status_code=status.HTTP_204_NO_CONTENT)
def excluir_paciente(
    paciente_id: str,
    request: Request,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Remove definitivamente o paciente (e seu histórico de diagnósticos)."""
    paciente = _obter_paciente_do_usuario_auditado(
        db, paciente_id, usuario_atual, request, AcaoAuditoria.EXCLUIR,
    )
    # Snapshot ANTES de excluir: depois do commit, o registro não existe
    # mais no banco, então capturamos o nome agora.
    nome_snapshot = paciente.nome
    id_snapshot = paciente.id

    db.delete(paciente)
    db.commit()

    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.EXCLUIR, sucesso=True,
        paciente_id=id_snapshot, paciente_nome=nome_snapshot,
    )
    return None


@router.patch("/{paciente_id}/ativo", response_model=schemas.PacientePublico)
def alternar_ativo(
    paciente_id: str,
    request: Request,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Alterna o status ativo/inativo do paciente (alternativa mais segura à exclusão)."""
    paciente = _obter_paciente_do_usuario_auditado(
        db, paciente_id, usuario_atual, request, AcaoAuditoria.ALTERAR_STATUS,
    )
    paciente.ativo = not paciente.ativo
    db.commit()
    db.refresh(paciente)

    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.ALTERAR_STATUS, sucesso=True,
        paciente_id=paciente.id, paciente_nome=paciente.nome,
        detalhe=f"Novo status: {'ativo' if paciente.ativo else 'inativo'}",
    )
    return _serializar(paciente)


@router.get("/{paciente_id}/pdf")
def exportar_ficha_pdf(
    paciente_id: str,
    request: Request,
    usuario_atual: models.Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Gera e retorna a ficha completa do paciente em PDF, incluindo seu
    histórico recente de diagnósticos."""
    paciente = _obter_paciente_do_usuario_auditado(
        db, paciente_id, usuario_atual, request, AcaoAuditoria.EXPORTAR_PDF,
    )
    paciente_pub = _serializar(paciente)

    registros = (
        db.query(models.Diagnostico)
        .filter(models.Diagnostico.paciente_id == paciente_id, models.Diagnostico.usuario_id == usuario_atual.id)
        .order_by(models.Diagnostico.data_hora.desc())
        .limit(15)
        .all()
    )
    historico = [
        {"data_hora": r.data_hora, "top_resultado": r.top_resultado, "top_porcentagem": r.top_porcentagem}
        for r in registros
    ]

    pdf_bytes = gerar_pdf_ficha_paciente(paciente_pub, historico)
    nome_arquivo = nome_arquivo_seguro(f"ficha_{paciente.nome}")

    registrar_auditoria(
        db, usuario=usuario_atual, request=request, acao=AcaoAuditoria.EXPORTAR_PDF, sucesso=True,
        paciente_id=paciente.id, paciente_nome=paciente.nome,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )
