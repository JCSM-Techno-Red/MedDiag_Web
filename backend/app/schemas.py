# -*- coding: utf-8 -*-
"""Schemas Pydantic — validação e serialização da API."""
from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, EmailStr, Field, ConfigDict


# ========== AUTENTICAÇÃO / USUÁRIO ==========

class UsuarioCriar(BaseModel):
    nome: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    senha: str = Field(..., min_length=6, max_length=72)
    especialidade: Optional[str] = None


class UsuarioLogin(BaseModel):
    email: EmailStr
    senha: str


class UsuarioPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    nome: str
    email: str
    especialidade: Optional[str] = None
    email_verificado: bool = False
    criado_em: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioPublico


class MensagemResposta(BaseModel):
    """Resposta genérica usada em fluxos onde o conteúdo exato da mensagem
    não deve variar conforme o estado interno (ex: proteção contra
    enumeração de usuários)."""
    mensagem: str


class EsqueciSenhaRequest(BaseModel):
    email: EmailStr


class RedefinirSenhaRequest(BaseModel):
    token: str = Field(..., min_length=10)
    nova_senha: str = Field(..., min_length=6, max_length=72)


class RegistroResposta(BaseModel):
    """Resposta do cadastro. Note que NÃO inclui access_token: a conta é
    criada mas fica inativa para login até a confirmação de e-mail."""
    mensagem: str
    usuario: UsuarioPublico


class ConfirmarEmailRequest(BaseModel):
    token: str = Field(..., min_length=10)


class ReenviarConfirmacaoRequest(BaseModel):
    email: EmailStr


class RegistroAuditoriaPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    usuario_id: Optional[str] = None
    paciente_id: Optional[str] = None
    paciente_nome: Optional[str] = None
    acao: str
    endpoint: str
    metodo_http: str
    ip: Optional[str] = None
    user_agent: Optional[str] = None
    sucesso: bool
    detalhe: Optional[str] = None
    criado_em: datetime


# ========== PACIENTE ==========

class PacienteBase(BaseModel):
    nome: str = Field(..., min_length=2, max_length=200)
    data_nascimento: Optional[str] = None
    sexo: Optional[str] = None
    cpf: Optional[str] = None
    rg: Optional[str] = None
    estado_civil: Optional[str] = None
    tipo_sanguineo: Optional[str] = None

    telefone: Optional[str] = None
    celular: Optional[str] = None
    email: Optional[str] = None

    cep: Optional[str] = None
    endereco: Optional[str] = None
    numero: Optional[str] = None
    bairro: Optional[str] = None
    cidade: Optional[str] = None
    estado: Optional[str] = None
    pais: Optional[str] = "Brasil"

    contato_emergencia_nome: Optional[str] = None
    contato_emergencia_telefone: Optional[str] = None
    contato_emergencia_parentesco: Optional[str] = None

    observacoes: Optional[str] = None


class PacienteCriar(PacienteBase):
    pass


class PacienteAtualizar(PacienteBase):
    nome: Optional[str] = Field(None, min_length=2, max_length=200)
    ativo: Optional[bool] = None


class PacientePublico(PacienteBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ativo: bool
    criado_em: datetime
    atualizado_em: datetime
    idade: Optional[int] = None


# ========== MAPA CORPORAL ==========

class RegiaoCorporal(BaseModel):
    """Uma região marcada pelo paciente no Mapa Corporal Interativo."""

    regiao_id: str
    regiao_label: str
    lado: Optional[str] = None  # "esquerdo" | "direito" | None
    vista: str  # "frontal" | "posterior"
    intensidade: int = Field(..., ge=0, le=10)
    tipo: Optional[str] = None
    observacao: Optional[str] = None
    coordenadas: Optional[dict] = None  # {"x": float, "y": float} — posição no SVG
    horario: Optional[datetime] = None


# ========== DIAGNÓSTICO ==========

class DiagnosticoExecutar(BaseModel):
    paciente_id: str
    sintomas: List[str] = Field(default_factory=list)
    mapa_corporal: Optional[List[RegiaoCorporal]] = None


class ResultadoDoenca(BaseModel):
    doenca: str
    tipo: str
    categoria: Optional[str] = None
    descricao: str
    tratamento: str
    severidade: str
    porcentagem: float
    sintomas_correspondentes: List[str]
    sintomas_faltantes: List[str]
    pontuacao_bruta: float
    pontuacao_maxima: float


class DiagnosticoResultado(BaseModel):
    id: Optional[str] = None
    paciente_id: str
    paciente_nome: str
    sintomas_selecionados: List[str]
    mapa_corporal: List[RegiaoCorporal] = Field(default_factory=list)
    resultados: List[ResultadoDoenca]
    data_hora: datetime


class DiagnosticoHistoricoItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    paciente_id: str
    paciente_nome: str
    top_resultado: Optional[str] = None
    top_porcentagem: Optional[float] = None
    data_hora: datetime
    regioes_mapa_corporal: int = 0


# ========== SINTOMAS / DOENÇAS (catálogo) ==========

class CatalogoSintomas(BaseModel):
    fisicos: List[str]
    mentais: List[str]


class EstatisticasResumo(BaseModel):
    pacientes_total: int
    pacientes_ativos: int
    diagnosticos_total: int
    doencas_total: int
    doencas_fisicas: int
    doencas_mentais: int
    sintomas_catalogados: int
