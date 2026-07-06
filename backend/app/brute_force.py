# -*- coding: utf-8 -*-
"""Bloqueio progressivo contra força bruta no login.

Estratégia: cada tentativa de login (sucesso ou falha por credencial
incorreta) é registrada em LoginAttempt. Ao autenticar, contamos quantas
falhas ACONTECERAM DESDE O ÚLTIMO SUCESSO (ou dentro da janela de lookback
configurada, o que for mais recente) em três dimensões independentes:

  - por e-mail tentado    (alguém tentando adivinhar a senha de UMA conta)
  - por IP                (alguém tentando várias contas do mesmo lugar)
  - por IP + e-mail juntos (mesmo par específico)

Cada dimensão usa os mesmos limiares progressivos:
    >= 5 falhas  -> bloqueado por  5 minutos
    >= 10 falhas -> bloqueado por 15 minutos
    >= 15 falhas -> bloqueado por  1 hora

O bloqueio efetivo é o MAIOR "bloqueado até" entre as três dimensões que
ainda estiver no futuro.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import and_
from sqlalchemy.orm import Session

from app import models
from app.config import LOGIN_BRUTE_FORCE_JANELA_HORAS
from app.models import agora


def _como_utc_aware(dt: datetime) -> datetime:
    """Ver app.routers.auth._como_utc_aware — mesma necessidade aqui:
    SQLite não preserva timezone em colunas DateTime."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _duracao_bloqueio(qtd_falhas: int) -> Optional[timedelta]:
    """Mapeia a quantidade de falhas recentes para a duração do bloqueio,
    seguindo os limiares definidos no requisito de produto."""
    if qtd_falhas >= 15:
        return timedelta(hours=1)
    if qtd_falhas >= 10:
        return timedelta(minutes=15)
    if qtd_falhas >= 5:
        return timedelta(minutes=5)
    return None


def _falhas_recentes(db: Session, filtro_identidade) -> tuple[int, Optional[datetime]]:
    """Conta falhas de login para uma dada dimensão (filtro SQLAlchemy),
    considerando apenas falhas ocorridas depois do último sucesso nessa
    mesma dimensão (ou dentro da janela de lookback, o que for mais
    recente). Retorna (quantidade, timestamp da falha mais recente)."""
    janela_minima = agora() - timedelta(hours=LOGIN_BRUTE_FORCE_JANELA_HORAS)

    ultimo_sucesso = (
        db.query(models.LoginAttempt)
        .filter(filtro_identidade, models.LoginAttempt.sucesso.is_(True))
        .order_by(models.LoginAttempt.criado_em.desc())
        .first()
    )
    limite_inferior = janela_minima
    if ultimo_sucesso is not None:
        ts_sucesso = _como_utc_aware(ultimo_sucesso.criado_em)
        if ts_sucesso > limite_inferior:
            limite_inferior = ts_sucesso

    falhas = (
        db.query(models.LoginAttempt)
        .filter(
            filtro_identidade,
            models.LoginAttempt.sucesso.is_(False),
            models.LoginAttempt.criado_em > limite_inferior,
        )
        .order_by(models.LoginAttempt.criado_em.desc())
        .all()
    )
    if not falhas:
        return 0, None
    return len(falhas), _como_utc_aware(falhas[0].criado_em)


def verificar_bloqueio(db: Session, email: str, ip: str) -> Optional[datetime]:
    """Retorna o datetime até quando o login deve ficar bloqueado, ou
    None se não houver bloqueio ativo em nenhuma das três dimensões."""
    dimensoes = [
        models.LoginAttempt.email_tentado == email,
        models.LoginAttempt.ip == ip,
        and_(models.LoginAttempt.email_tentado == email, models.LoginAttempt.ip == ip),
    ]

    bloqueios_ativos = []
    for filtro in dimensoes:
        qtd, ultima_falha = _falhas_recentes(db, filtro)
        duracao = _duracao_bloqueio(qtd)
        if duracao is None or ultima_falha is None:
            continue
        bloqueado_ate = ultima_falha + duracao
        if bloqueado_ate > agora():
            bloqueios_ativos.append(bloqueado_ate)

    return max(bloqueios_ativos) if bloqueios_ativos else None


def registrar_tentativa(
    db: Session, email: str, ip: str, user_agent: Optional[str],
    sucesso: bool, usuario_id: Optional[str] = None,
) -> None:
    """Persiste uma tentativa de login. Deve ser chamada apenas para
    tentativas com CREDENCIAL avaliada (usuário/senha corretos ou não) —
    não para bloqueios já em vigor (evita inflar ainda mais o contador de
    quem já está bloqueado) nem para falhas de "conta desativada" /
    "e-mail não confirmado" (não são tentativas de adivinhação de senha)."""
    db.add(models.LoginAttempt(
        email_tentado=email,
        usuario_id=usuario_id,
        ip=ip,
        user_agent=user_agent,
        sucesso=sucesso,
    ))
    db.commit()


def formatar_duracao(segundos: int) -> str:
    """Formata uma duração em segundos de forma legível em português,
    para compor a mensagem de erro do bloqueio."""
    segundos = max(segundos, 1)
    if segundos < 60:
        return f"{segundos} segundo{'s' if segundos != 1 else ''}"
    minutos = round(segundos / 60)
    if minutos < 60:
        return f"{minutos} minuto{'s' if minutos != 1 else ''}"
    horas = round(segundos / 3600)
    return f"{horas} hora{'s' if horas != 1 else ''}"
