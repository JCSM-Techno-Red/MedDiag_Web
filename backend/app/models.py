# -*- coding: utf-8 -*-
"""Modelos de banco de dados (SQLAlchemy ORM)."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, Boolean, DateTime, ForeignKey, Float, Text, Integer
)
from sqlalchemy.orm import relationship

from app.crypto import EncryptedString
from app.database import Base


def gerar_id() -> str:
    return str(uuid.uuid4())


def agora() -> datetime:
    return datetime.now(timezone.utc)


class Usuario(Base):
    """Profissional que usa o sistema. Cada usuário só vê seus próprios
    pacientes e diagnósticos (isolamento multiusuário)."""
    __tablename__ = "usuarios"

    id = Column(String, primary_key=True, default=gerar_id)
    nome = Column(String, nullable=False)
    email = Column(String, nullable=False, unique=True, index=True)
    senha_hash = Column(String, nullable=False)
    especialidade = Column(String, nullable=True)
    ativo = Column(Boolean, default=True)
    # Confirmação obrigatória de e-mail. Contas criadas ANTES desta feature
    # são migradas como já verificadas (ver migration correspondente) para
    # não bloquear usuários existentes; contas novas nascem False e só
    # passam a True após clicar no link de confirmação.
    email_verificado = Column(Boolean, default=False, nullable=False)
    criado_em = Column(DateTime, default=agora)

    pacientes = relationship("Paciente", back_populates="usuario", cascade="all, delete-orphan")
    diagnosticos = relationship("Diagnostico", back_populates="usuario", cascade="all, delete-orphan")


class Paciente(Base):
    """Paciente cadastrado por um usuário (profissional)."""
    __tablename__ = "pacientes"

    id = Column(String, primary_key=True, default=gerar_id)
    usuario_id = Column(String, ForeignKey("usuarios.id"), nullable=False, index=True)

    # Dados pessoais
    nome = Column(String, nullable=False)
    # CRIPTOGRAFADOS EM REPOUSO (ver app/crypto.py): CPF, RG e data de
    # nascimento são dados diretamente identificadores. A busca por CPF
    # (antes feita com ILIKE no banco) passou a ser filtrada em Python
    # depois de carregar os pacientes do usuário — ver routers/pacientes.py.
    data_nascimento = Column(EncryptedString, nullable=True)  # DD/MM/AAAA
    sexo = Column(String, nullable=True)
    cpf = Column(EncryptedString, nullable=True)
    rg = Column(EncryptedString, nullable=True)
    estado_civil = Column(String, nullable=True)
    tipo_sanguineo = Column(String, nullable=True)

    # Contato — CRIPTOGRAFADOS
    telefone = Column(EncryptedString, nullable=True)
    celular = Column(EncryptedString, nullable=True)
    email = Column(EncryptedString, nullable=True)

    # Endereço — CRIPTOGRAFADO (LGPD: dado pessoal)
    cep = Column(EncryptedString, nullable=True)
    endereco = Column(EncryptedString, nullable=True)
    numero = Column(EncryptedString, nullable=True)
    bairro = Column(EncryptedString, nullable=True)
    cidade = Column(EncryptedString, nullable=True)
    estado = Column(EncryptedString, nullable=True)
    pais = Column(String, nullable=True, default="Brasil")

    # Emergência — CRIPTOGRAFADOS (dados pessoais de terceiro)
    contato_emergencia_nome = Column(EncryptedString, nullable=True)
    contato_emergencia_telefone = Column(EncryptedString, nullable=True)
    contato_emergencia_parentesco = Column(EncryptedString, nullable=True)

    # Dado clínico sensível — CRIPTOGRAFADO
    observacoes = Column(EncryptedString, nullable=True)
    ativo = Column(Boolean, default=True)
    criado_em = Column(DateTime, default=agora)
    atualizado_em = Column(DateTime, default=agora, onupdate=agora)

    usuario = relationship("Usuario", back_populates="pacientes")
    diagnosticos = relationship("Diagnostico", back_populates="paciente", cascade="all, delete-orphan")


class Diagnostico(Base):
    """Registro histórico de um diagnóstico executado para um paciente."""
    __tablename__ = "diagnosticos"

    id = Column(String, primary_key=True, default=gerar_id)
    usuario_id = Column(String, ForeignKey("usuarios.id"), nullable=False, index=True)
    paciente_id = Column(String, ForeignKey("pacientes.id"), nullable=False, index=True)

    paciente_nome = Column(String, nullable=False)  # snapshot do nome no momento
    sintomas_selecionados = Column(Text, nullable=False)  # JSON: lista de strings
    resultados = Column(Text, nullable=False)  # JSON: lista de resultados (doença, %, etc.)
    top_resultado = Column(String, nullable=True)
    top_porcentagem = Column(Float, nullable=True)

    # Mapa Corporal Interativo: JSON com a lista de regiões marcadas pelo
    # paciente (região, lado, vista, intensidade, tipo, coordenadas, horário).
    # Nullable para manter compatibilidade com diagnósticos antigos, que não
    # possuíam essa funcionalidade.
    mapa_corporal = Column(Text, nullable=True)

    data_hora = Column(DateTime, default=agora)

    usuario = relationship("Usuario", back_populates="diagnosticos")
    paciente = relationship("Paciente", back_populates="diagnosticos")


class PasswordResetToken(Base):
    """Token de uso único para o fluxo de 'esqueci minha senha'.

    Armazenamos apenas o HASH SHA-256 do token (nunca o valor em texto puro),
    seguindo a mesma lógica de não reversibilidade usada para senhas: mesmo
    com acesso de leitura ao banco, não é possível reconstruir o token válido.
    O valor original só existe (a) na memória durante a geração e (b) no link
    enviado por e-mail ao usuário.
    """
    __tablename__ = "password_reset_tokens"

    id = Column(String, primary_key=True, default=gerar_id)
    usuario_id = Column(String, ForeignKey("usuarios.id"), nullable=False, index=True)
    token_hash = Column(String, nullable=False, unique=True, index=True)

    criado_em = Column(DateTime, default=agora, nullable=False)
    expira_em = Column(DateTime, nullable=False)
    usado_em = Column(DateTime, nullable=True)

    # Contexto de auditoria/segurança de quem solicitou (não sensível para LGPD).
    ip_solicitante = Column(String, nullable=True)
    user_agent_solicitante = Column(String, nullable=True)

    usuario = relationship("Usuario")


class EmailVerificationToken(Base):
    """Token de uso único para confirmação de e-mail no cadastro.

    Mesma lógica de segurança do PasswordResetToken: guardamos apenas o
    hash SHA-256 do token, nunca o valor em texto puro.
    """
    __tablename__ = "email_verification_tokens"

    id = Column(String, primary_key=True, default=gerar_id)
    usuario_id = Column(String, ForeignKey("usuarios.id"), nullable=False, index=True)
    token_hash = Column(String, nullable=False, unique=True, index=True)

    criado_em = Column(DateTime, default=agora, nullable=False)
    expira_em = Column(DateTime, nullable=False)
    usado_em = Column(DateTime, nullable=True)

    ip_solicitante = Column(String, nullable=True)
    user_agent_solicitante = Column(String, nullable=True)

    usuario = relationship("Usuario")


class LoginAttempt(Base):
    """Registro de cada tentativa de login (sucesso ou falha).

    Serve dois propósitos:
    1) Base de dados para o bloqueio progressivo contra força bruta
       (contagem de falhas recentes por e-mail, por IP e pela combinação
       dos dois).
    2) Trilha de auditoria de autenticação (quem tentou logar, de onde,
       com qual navegador, e se teve sucesso).

    Só entram aqui falhas por CREDENCIAL incorreta (senha errada / usuário
    inexistente). Falhas por "conta desativada" ou "e-mail não confirmado"
    NÃO contam para o bloqueio por força bruta, pois nesses casos a senha
    já pode estar correta — contar isso puniria o dono legítimo da conta
    em vez de um atacante.
    """
    __tablename__ = "login_attempts"

    id = Column(String, primary_key=True, default=gerar_id)
    # E-mail exatamente como foi digitado no formulário de login — mantido
    # mesmo quando a conta não existe, pois o bloqueio por IP e por
    # combinação IP+e-mail também precisa funcionar para e-mails inválidos
    # (senão um atacante poderia contornar o bloqueio testando e-mails
    # aleatórios pelo mesmo IP).
    email_tentado = Column(String, nullable=False, index=True)
    usuario_id = Column(String, ForeignKey("usuarios.id"), nullable=True, index=True)
    ip = Column(String, nullable=False, index=True)
    user_agent = Column(String, nullable=True)
    sucesso = Column(Boolean, nullable=False)
    criado_em = Column(DateTime, default=agora, nullable=False, index=True)

    usuario = relationship("Usuario")


class RegistroAuditoria(Base):
    """Trilha de auditoria de acesso a dados de pacientes: quem fez o
    quê, quando, de onde, e se teve sucesso — incluindo TENTATIVAS NÃO
    AUTORIZADAS (ex: tentar acessar um paciente de outro usuário).

    Propositalmente SEM ForeignKey em paciente_id: o registro de
    auditoria precisa sobreviver mesmo depois que o paciente é excluído
    (a ação "excluir" é, ela mesma, o que está sendo auditado). Por isso
    também guardamos `paciente_nome` como um "snapshot" no momento da
    ação, para o registro continuar legível mesmo sem o paciente existir
    mais.
    """
    __tablename__ = "auditoria_acessos"

    id = Column(String, primary_key=True, default=gerar_id)
    usuario_id = Column(String, ForeignKey("usuarios.id"), nullable=True, index=True)
    paciente_id = Column(String, nullable=True, index=True)
    paciente_nome = Column(String, nullable=True)

    acao = Column(String, nullable=False, index=True)
    endpoint = Column(String, nullable=False)
    metodo_http = Column(String, nullable=False)

    ip = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)

    sucesso = Column(Boolean, nullable=False, index=True)
    detalhe = Column(String, nullable=True)

    criado_em = Column(DateTime, default=agora, nullable=False, index=True)

    usuario = relationship("Usuario")


class RegistroBackup(Base):
    """Histórico de execuções de backup (diário, semanal ou manual).

    Serve tanto como log estruturado (consultável) quanto para a lógica
    de limpeza automática de backups antigos, que precisa saber quais
    arquivos existem e de que tipo/data são.
    """
    __tablename__ = "registros_backup"

    id = Column(String, primary_key=True, default=gerar_id)
    tipo = Column(String, nullable=False, index=True)  # diario | semanal | manual
    nome_arquivo = Column(String, nullable=False)
    caminho = Column(String, nullable=False)
    tamanho_bytes = Column(Integer, nullable=True)
    sucesso = Column(Boolean, nullable=False, index=True)
    integridade_verificada = Column(Boolean, nullable=False, default=False)
    mensagem = Column(Text, nullable=True)
    duracao_ms = Column(Integer, nullable=True)
    criado_em = Column(DateTime, default=agora, nullable=False, index=True)
