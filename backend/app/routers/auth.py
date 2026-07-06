# -*- coding: utf-8 -*-
"""Endpoints de autenticação: registro de conta, login e recuperação de senha."""
import logging
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app import models, schemas
from app.brute_force import verificar_bloqueio, registrar_tentativa, formatar_duracao
from app.config import (
    RESET_TOKEN_EXPIRE_MINUTES, FRONTEND_URL,
    EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS, EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS,
    RATE_LIMIT_LOGIN, RATE_LIMIT_REGISTRAR, RATE_LIMIT_ESQUECI_SENHA,
    RATE_LIMIT_REENVIAR_CONFIRMACAO, RATE_LIMIT_TOKEN_ENDPOINTS,
)
from app.database import get_db
from app.email_utils import enviar_email_recuperacao_senha, enviar_email_confirmacao_cadastro
from app.rate_limit import limiter
from app.security import (
    hash_senha, verificar_senha, criar_token_acesso,
    gerar_token_seguro, hash_token,
)
from app.deps import obter_usuario_atual
from app.models import agora

router = APIRouter(prefix="/auth", tags=["Autenticação"])
logger = logging.getLogger("meddiag.auth")

# Mensagem única e genérica usada nas duas ramificações (e-mail existe / não
# existe) do fluxo de "esqueci minha senha", para não permitir que um
# atacante descubra quais e-mails estão cadastrados no sistema.
_MSG_GENERICA_ESQUECI_SENHA = (
    "Se este e-mail estiver cadastrado, enviaremos instruções de "
    "redefinição de senha em instantes."
)

# Mesma lógica anti-enumeração para o reenvio de confirmação de e-mail.
_MSG_GENERICA_REENVIAR_CONFIRMACAO = (
    "Se este e-mail estiver cadastrado e pendente de confirmação, "
    "enviaremos um novo link em instantes."
)


def _como_utc_aware(dt):
    """Normaliza um datetime lido do banco para UTC timezone-aware.

    O SQLite (banco padrão em desenvolvimento) não preserva timezone nas
    colunas DateTime: um valor gravado como UTC-aware volta "naive" na
    leitura. Por convenção, todo datetime da aplicação é gerado por
    app.models.agora() (sempre UTC), então um valor naive vindo do banco é
    tratado como UTC. Isso evita o TypeError de comparar naive com aware
    (e um bug de segurança sutil: sem essa normalização, a expiração do
    token de reset poderia nunca ser avaliada corretamente em SQLite)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _emitir_e_enviar_token_confirmacao(
    db: Session, usuario: models.Usuario, request: Request,
) -> None:
    """Gera um novo token de confirmação de e-mail, persiste e envia o
    e-mail correspondente. Função compartilhada entre /registrar e
    /reenviar-confirmacao."""
    token_bruto = gerar_token_seguro()
    verificacao = models.EmailVerificationToken(
        usuario_id=usuario.id,
        token_hash=hash_token(token_bruto),
        expira_em=agora() + timedelta(hours=EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS),
        ip_solicitante=request.client.host if request.client else None,
        user_agent_solicitante=request.headers.get("user-agent"),
    )
    db.add(verificacao)
    db.commit()

    link_confirmacao = f"{FRONTEND_URL.rstrip('/')}/confirmar-email?token={token_bruto}"
    enviar_email_confirmacao_cadastro(
        destinatario=usuario.email,
        nome=usuario.nome,
        link_confirmacao=link_confirmacao,
        expira_em_horas=EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS,
    )
    logger.info("Token de confirmação de e-mail emitido para usuario_id=%s", usuario.id)


@router.post("/registrar", response_model=schemas.RegistroResposta, status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMIT_REGISTRAR)
def registrar(dados: schemas.UsuarioCriar, request: Request, db: Session = Depends(get_db)):
    """Cria uma nova conta de usuário (profissional) e envia um e-mail de
    confirmação. IMPORTANTE: a conta NÃO retorna um token de acesso aqui —
    o login só é liberado após a confirmação do e-mail (ver /auth/login)."""
    existente = db.query(models.Usuario).filter(models.Usuario.email == dados.email).first()
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma conta cadastrada com este e-mail.",
        )

    usuario = models.Usuario(
        nome=dados.nome,
        email=dados.email,
        senha_hash=hash_senha(dados.senha),
        especialidade=dados.especialidade,
        email_verificado=False,
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)

    _emitir_e_enviar_token_confirmacao(db, usuario, request)

    return schemas.RegistroResposta(
        mensagem="Conta criada com sucesso! Verifique seu e-mail para ativar o acesso.",
        usuario=schemas.UsuarioPublico.model_validate(usuario),
    )


@router.post("/login", response_model=schemas.Token)
@limiter.limit(RATE_LIMIT_LOGIN)
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Autentica um usuário existente (e-mail no campo username) e retorna
    um token. Protegido contra força bruta com bloqueio progressivo por
    e-mail, por IP e pela combinação dos dois (ver app.brute_force)."""
    ip = request.client.host if request.client else "desconhecido"
    user_agent = request.headers.get("user-agent")
    email_tentado = form_data.username

    bloqueado_ate = verificar_bloqueio(db, email_tentado, ip)
    if bloqueado_ate is not None:
        segundos_restantes = int((bloqueado_ate - agora()).total_seconds())
        logger.warning(
            "Login bloqueado por força bruta: email=%s ip=%s restam=%ss",
            email_tentado, ip, segundos_restantes,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Muitas tentativas de login incorretas. Tente novamente "
                f"em {formatar_duracao(segundos_restantes)}."
            ),
            headers={"Retry-After": str(max(segundos_restantes, 1))},
        )

    usuario = db.query(models.Usuario).filter(models.Usuario.email == email_tentado).first()

    credenciais_invalidas = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="E-mail ou senha incorretos.",
    )

    if not usuario or not verificar_senha(form_data.password, usuario.senha_hash):
        # Falha de CREDENCIAL: conta para o bloqueio por força bruta.
        registrar_tentativa(
            db, email_tentado, ip, user_agent, sucesso=False,
            usuario_id=usuario.id if usuario else None,
        )
        raise credenciais_invalidas

    if not usuario.ativo:
        # Senha estava correta — não é tentativa de adivinhação, não conta
        # para o bloqueio por força bruta.
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Conta desativada.")
    if not usuario.email_verificado:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="E-mail ainda não confirmado. Verifique sua caixa de entrada ou solicite um novo link.",
        )

    registrar_tentativa(db, email_tentado, ip, user_agent, sucesso=True, usuario_id=usuario.id)

    token = criar_token_acesso({"sub": usuario.id})
    return schemas.Token(access_token=token, usuario=schemas.UsuarioPublico.model_validate(usuario))


@router.get("/me", response_model=schemas.UsuarioPublico)
def obter_perfil(usuario_atual: models.Usuario = Depends(obter_usuario_atual)):
    """Retorna os dados do usuário autenticado (útil para o frontend validar a sessão)."""
    return usuario_atual


@router.post("/esqueci-senha", response_model=schemas.MensagemResposta)
@limiter.limit(RATE_LIMIT_ESQUECI_SENHA)
def esqueci_senha(
    dados: schemas.EsqueciSenhaRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Inicia o fluxo de recuperação de senha.

    Segurança (proteção contra enumeração de usuários): a resposta é
    SEMPRE a mesma mensagem genérica de sucesso, independentemente de o
    e-mail existir ou não na base — só assim é feito o trabalho de gerar
    token e enviar e-mail, sem nunca revelar isso na resposta HTTP.
    """
    usuario = db.query(models.Usuario).filter(models.Usuario.email == dados.email).first()

    if usuario and usuario.ativo:
        token_bruto = gerar_token_seguro()
        reset = models.PasswordResetToken(
            usuario_id=usuario.id,
            token_hash=hash_token(token_bruto),
            expira_em=agora() + timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES),
            ip_solicitante=request.client.host if request.client else None,
            user_agent_solicitante=request.headers.get("user-agent"),
        )
        db.add(reset)
        db.commit()

        link_reset = f"{FRONTEND_URL.rstrip('/')}/redefinir-senha?token={token_bruto}"
        enviar_email_recuperacao_senha(
            destinatario=usuario.email,
            nome=usuario.nome,
            link_reset=link_reset,
            expira_em_minutos=RESET_TOKEN_EXPIRE_MINUTES,
        )
        logger.info("Token de redefinição de senha emitido para usuario_id=%s", usuario.id)
    else:
        # Não revelamos se o e-mail existe. Mesmo tempo de resposta
        # aproximado é garantido por não haver early-return antes daqui.
        logger.info("Tentativa de recuperação de senha para e-mail não cadastrado ou inativo.")

    return schemas.MensagemResposta(mensagem=_MSG_GENERICA_ESQUECI_SENHA)


@router.post("/redefinir-senha", response_model=schemas.MensagemResposta)
@limiter.limit(RATE_LIMIT_TOKEN_ENDPOINTS)
def redefinir_senha(
    request: Request,
    dados: schemas.RedefinirSenhaRequest,
    db: Session = Depends(get_db),
):
    """Conclui o fluxo de recuperação de senha, validando o token de uso
    único e definindo a nova senha do usuário."""
    token_hash = hash_token(dados.token)
    reset = (
        db.query(models.PasswordResetToken)
        .filter(models.PasswordResetToken.token_hash == token_hash)
        .first()
    )

    token_invalido = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Token inválido, expirado ou já utilizado.",
    )

    if not reset:
        raise token_invalido
    if reset.usado_em is not None:
        raise token_invalido
    if _como_utc_aware(reset.expira_em) < agora():
        raise token_invalido

    usuario = db.query(models.Usuario).filter(models.Usuario.id == reset.usuario_id).first()
    if not usuario or not usuario.ativo:
        raise token_invalido

    # Atualiza a senha.
    usuario.senha_hash = hash_senha(dados.nova_senha)

    # Marca este token como usado (uso único).
    reset.usado_em = agora()

    # Invalida TODOS os demais tokens de redefinição pendentes deste
    # usuário — evita que um token antigo, vazado por engano, ainda sirva
    # após a senha já ter sido trocada.
    outros_tokens_pendentes = (
        db.query(models.PasswordResetToken)
        .filter(
            models.PasswordResetToken.usuario_id == usuario.id,
            models.PasswordResetToken.id != reset.id,
            models.PasswordResetToken.usado_em.is_(None),
        )
        .all()
    )
    for token_pendente in outros_tokens_pendentes:
        token_pendente.usado_em = agora()

    db.commit()
    logger.info("Senha redefinida com sucesso para usuario_id=%s", usuario.id)

    return schemas.MensagemResposta(mensagem="Senha redefinida com sucesso. Você já pode fazer login.")


@router.post("/confirmar-email", response_model=schemas.MensagemResposta)
@limiter.limit(RATE_LIMIT_TOKEN_ENDPOINTS)
def confirmar_email(
    request: Request,
    dados: schemas.ConfirmarEmailRequest,
    db: Session = Depends(get_db),
):
    """Confirma o e-mail do usuário a partir do token enviado por e-mail
    no cadastro (ou reenviado via /reenviar-confirmacao)."""
    token_hash = hash_token(dados.token)
    verificacao = (
        db.query(models.EmailVerificationToken)
        .filter(models.EmailVerificationToken.token_hash == token_hash)
        .first()
    )

    token_invalido = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Token de confirmação inválido, expirado ou já utilizado.",
    )

    if not verificacao:
        raise token_invalido
    if verificacao.usado_em is not None:
        raise token_invalido
    if _como_utc_aware(verificacao.expira_em) < agora():
        raise token_invalido

    usuario = db.query(models.Usuario).filter(models.Usuario.id == verificacao.usuario_id).first()
    if not usuario:
        raise token_invalido

    usuario.email_verificado = True
    verificacao.usado_em = agora()

    # Invalida quaisquer outros tokens de confirmação pendentes deste
    # usuário (ex: gerados por múltiplos cliques em "reenviar").
    outros_pendentes = (
        db.query(models.EmailVerificationToken)
        .filter(
            models.EmailVerificationToken.usuario_id == usuario.id,
            models.EmailVerificationToken.id != verificacao.id,
            models.EmailVerificationToken.usado_em.is_(None),
        )
        .all()
    )
    for token_pendente in outros_pendentes:
        token_pendente.usado_em = agora()

    db.commit()
    logger.info("E-mail confirmado com sucesso para usuario_id=%s", usuario.id)

    return schemas.MensagemResposta(mensagem="E-mail confirmado com sucesso! Você já pode fazer login.")


@router.post("/reenviar-confirmacao", response_model=schemas.MensagemResposta)
@limiter.limit(RATE_LIMIT_REENVIAR_CONFIRMACAO)
def reenviar_confirmacao(
    dados: schemas.ReenviarConfirmacaoRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Reenvia o e-mail de confirmação de cadastro.

    Segurança: resposta genérica (anti-enumeração), igual ao fluxo de
    esqueci-senha. Além disso aplica um cooldown entre reenvios para o
    mesmo usuário, evitando que o endpoint seja usado para inundar a
    caixa de entrada de alguém.
    """
    usuario = db.query(models.Usuario).filter(models.Usuario.email == dados.email).first()

    if usuario and usuario.ativo and not usuario.email_verificado:
        ultimo_token = (
            db.query(models.EmailVerificationToken)
            .filter(models.EmailVerificationToken.usuario_id == usuario.id)
            .order_by(models.EmailVerificationToken.criado_em.desc())
            .first()
        )
        cooldown_ativo = (
            ultimo_token is not None
            and (agora() - _como_utc_aware(ultimo_token.criado_em)).total_seconds()
            < EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS
        )
        if not cooldown_ativo:
            _emitir_e_enviar_token_confirmacao(db, usuario, request)
        else:
            logger.info("Reenvio de confirmação ignorado por cooldown para usuario_id=%s", usuario.id)
    else:
        logger.info("Reenvio de confirmação solicitado para e-mail inexistente, inativo ou já verificado.")

    return schemas.MensagemResposta(mensagem=_MSG_GENERICA_REENVIAR_CONFIRMACAO)
