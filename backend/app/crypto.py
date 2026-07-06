# -*- coding: utf-8 -*-
"""Criptografia em repouso para campos sensíveis do paciente (CPF, RG,
telefone, endereço, observações clínicas etc.), via Fernet (AES-128-CBC
com HMAC-SHA256 de autenticação — criptografia autenticada, não apenas
ofuscação).

Uso: os campos sensíveis do model Paciente usam o tipo `EncryptedString`
definido aqui em vez de `sqlalchemy.String`/`Text` diretamente. Isso torna
a criptografia/descriptografia TRANSPARENTE para o resto da aplicação —
routers, schemas e templates de PDF continuam lendo/gravando texto puro
em Python; só o que vai para o disco é que fica cifrado.

Rotação de chave: ENCRYPTION_KEY pode conter várias chaves separadas por
vírgula. A primeira é usada para CRIPTOGRAFAR; todas são tentadas ao
DESCRIPTOGRAFAR — permite trocar a chave em produção sem invalidar dados
já gravados (mantenha a chave antiga na lista até rodar um backfill que
regrave tudo com a chave nova).
"""
import logging
from typing import List, Optional

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from app.config import ENCRYPTION_KEY

logger = logging.getLogger("meddiag.crypto")

# Nomes dos campos do model Paciente que são armazenados criptografados.
# Mantido aqui (e não espalhado pelo models.py) para servir de referência
# única também para a migration de backfill de dados legados.
CAMPOS_CRIPTOGRAFADOS_PACIENTE: List[str] = [
    "cpf", "rg", "data_nascimento",
    "telefone", "celular", "email",
    "cep", "endereco", "numero", "bairro", "cidade", "estado",
    "contato_emergencia_nome", "contato_emergencia_telefone", "contato_emergencia_parentesco",
    "observacoes",
]

# Campos DELIBERADAMENTE NÃO criptografados, e por quê:
#   - id, usuario_id: chaves primária/estrangeira (nunca criptografar).
#   - nome: usado em busca (ILIKE) e ordenação no banco; criptografar
#     exigiria um índice cego (blind index) ou filtragem em memória para
#     TODA listagem — fora do escopo pedido explicitamente. A busca por
#     CPF (que É criptografado) foi adaptada para filtrar em Python, já
#     que o volume de pacientes por usuário é pequeno (ver routers/pacientes.py).
#   - sexo, estado_civil, tipo_sanguineo, pais, ativo: dados categóricos
#     de baixa sensibilidade, não identificam ninguém isoladamente.


def _construir_fernet() -> MultiFernet:
    chaves_str = [k.strip() for k in ENCRYPTION_KEY.split(",") if k.strip()]
    if not chaves_str:
        raise RuntimeError(
            "ENCRYPTION_KEY não configurada. Defina uma chave Fernet válida "
            "na variável de ambiente ENCRYPTION_KEY (veja .env.example)."
        )
    try:
        return MultiFernet([Fernet(chave.encode("utf-8")) for chave in chaves_str])
    except (ValueError, TypeError) as exc:
        raise RuntimeError(
            "ENCRYPTION_KEY inválida: cada chave deve ser uma Fernet key "
            "válida (32 bytes url-safe base64). Gere uma com: "
            "python -c \"from cryptography.fernet import Fernet; "
            "print(Fernet.generate_key().decode())\""
        ) from exc


_fernet = _construir_fernet()


def criptografar(valor: str) -> str:
    """Criptografa uma string, retornando o token Fernet como texto."""
    return _fernet.encrypt(valor.encode("utf-8")).decode("utf-8")


def descriptografar(valor: str) -> str:
    """Descriptografa um token Fernet. Se o valor não for um token válido
    (dado legado em texto puro, gravado antes desta feature, ou chave
    incorreta), retorna o valor original sem quebrar a aplicação —
    priorizamos disponibilidade sobre uma falha dura aqui, já que a
    trilha de auditoria (feature 5) e os logs continuam funcionando
    normalmente; o dado legado deve ser corrigido via o backfill da
    migration desta feature."""
    try:
        return _fernet.decrypt(valor.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeDecodeError):
        logger.warning(
            "Não foi possível descriptografar um campo sensível — "
            "retornando valor bruto (dado legado anterior à criptografia, "
            "ou ENCRYPTION_KEY divergente da usada para gravar)."
        )
        return valor


def esta_criptografado(valor: str) -> bool:
    """Verifica se um valor já está no formato de token Fernet (usado
    pela migration de backfill para evitar recriptografar dados que já
    passaram por essa migration, tornando-a idempotente)."""
    try:
        _fernet.decrypt(valor.encode("utf-8"))
        return True
    except (InvalidToken, ValueError, UnicodeDecodeError):
        return False


def criptografar_se_necessario(valor: Optional[str]) -> Optional[str]:
    """Usado pela migration de backfill: criptografa apenas se ainda não
    estiver criptografado. None e string vazia passam direto."""
    if not valor:
        return valor
    if esta_criptografado(valor):
        return valor
    return criptografar(valor)


class EncryptedString(TypeDecorator):
    """Tipo de coluna SQLAlchemy que criptografa/descriptografa
    transparentemente uma string usando Fernet.

    Usa TEXT como tipo físico de armazenamento (independente do tamanho
    do dado original) porque o texto cifrado é sempre maior que o
    original e de tamanho variável — um VARCHAR(n) dimensionado para o
    dado em claro estouraria facilmente.
    """
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):  # Python -> banco
        if value is None:
            return None
        if not isinstance(value, str):
            value = str(value)
        if value == "":
            # Não há necessidade de criptografar string vazia; evita
            # tokens Fernet desnecessários para campos "preenchidos com
            # vazio" pelo frontend.
            return ""
        return criptografar(value)

    def process_result_value(self, value, dialect):  # banco -> Python
        if value is None or value == "":
            return value
        return descriptografar(value)
