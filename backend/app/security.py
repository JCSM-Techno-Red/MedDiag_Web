# -*- coding: utf-8 -*-
"""Funções de segurança: hashing de senha (bcrypt), tokens JWT e
tokens de uso único (recuperação de senha, confirmação de e-mail)."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import JWTError, jwt

from app.config import JWT_SECRET_KEY, JWT_ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES


def hash_senha(senha: str) -> str:
    """Gera o hash bcrypt de uma senha em texto puro."""
    senha_bytes = senha.encode("utf-8")[:72]  # bcrypt limita a 72 bytes
    hash_bytes = bcrypt.hashpw(senha_bytes, bcrypt.gensalt(rounds=12))
    return hash_bytes.decode("utf-8")


def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Verifica se a senha em texto puro corresponde ao hash armazenado."""
    senha_bytes = senha.encode("utf-8")[:72]
    try:
        return bcrypt.checkpw(senha_bytes, senha_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def criar_token_acesso(dados: dict, expira_em: Optional[timedelta] = None) -> str:
    """Cria um JWT assinado contendo os dados fornecidos (ex: {'sub': user_id})."""
    para_codificar = dados.copy()
    expira = datetime.now(timezone.utc) + (
        expira_em if expira_em else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    para_codificar.update({"exp": expira})
    return jwt.encode(para_codificar, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decodificar_token(token: str) -> Optional[dict]:
    """Decodifica e valida um JWT. Retorna o payload ou None se inválido/expirado."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return payload
    except JWTError:
        return None


def gerar_token_seguro() -> str:
    """Gera um token de uso único criptograficamente seguro (256 bits de
    entropia), usado em fluxos como recuperação de senha e confirmação de
    e-mail. Usa secrets.token_urlsafe, adequado para segredos (não expõe
    estado interno de um PRNG previsível como random/uuid4)."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Aplica SHA-256 a um token de uso único antes de persistir no banco.
    Diferente de senhas, esses tokens já possuem alta entropia própria
    (256 bits), então um hash rápido e determinístico (sem salt) é
    apropriado e permite buscar o token diretamente por igualdade no banco,
    sem custo de bcrypt por tentativa."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
