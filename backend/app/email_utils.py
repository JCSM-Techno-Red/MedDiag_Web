# -*- coding: utf-8 -*-
"""Envio de e-mails transacionais (recuperação de senha, confirmação de conta).

Em desenvolvimento (SMTP_HOST vazio), o e-mail não é enviado de verdade:
o conteúdo é apenas registrado no log da aplicação, para permitir testar o
fluxo completo sem depender de um servidor SMTP real. Em produção, defina
as variáveis SMTP_* no .env para envio real.

Importante (segurança): esta camada nunca lança exceção para quem chamou a
funcionalidade de negócio (ex: esqueci-senha) — falhas de envio são
registradas em log, mas não devem vazar detalhes de infraestrutura para o
usuário final nem impedir a resposta genérica de sucesso (proteção contra
enumeração de usuários).
"""
import logging
import smtplib
from email.message import EmailMessage

from app.config import (
    SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_USE_TLS, EMAIL_FROM,
)

logger = logging.getLogger("meddiag.email")


def enviar_email(destinatario: str, assunto: str, corpo_texto: str, corpo_html: str | None = None) -> bool:
    """Envia um e-mail transacional. Retorna True se o envio (ou o log de
    desenvolvimento) foi concluído sem erro, False em caso de falha real de
    SMTP. Nunca lança exceção."""
    if not SMTP_HOST:
        # Modo desenvolvimento: apenas loga o conteúdo do e-mail.
        logger.info(
            "[EMAIL-DEV] Para: %s | Assunto: %s\n%s",
            destinatario, assunto, corpo_texto,
        )
        return True

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = EMAIL_FROM
    msg["To"] = destinatario
    msg.set_content(corpo_texto)
    if corpo_html:
        msg.add_alternative(corpo_html, subtype="html")

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as servidor:
            if SMTP_USE_TLS:
                servidor.starttls()
            if SMTP_USER and SMTP_PASSWORD:
                servidor.login(SMTP_USER, SMTP_PASSWORD)
            servidor.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        # Não vazamos detalhes de infraestrutura SMTP para o usuário final.
        logger.error("Falha ao enviar e-mail para %s: %s", destinatario, exc)
        return False


def _template_base_html(
    titulo: str,
    saudacao_html: str,
    texto_botao: str,
    link_acao: str,
    aviso_expiracao: str,
    aviso_rodape: str,
) -> str:
    """Envelope HTML compartilhado por todos os e-mails transacionais do
    MedDiag, garantindo identidade visual consistente entre confirmação de
    cadastro e recuperação de senha.

    Usa tabelas (não <div>/flex) porque clientes de e-mail como o Outlook
    renderizam HTML com um motor limitado — tabelas com estilos inline são
    a forma mais confiável de manter o layout em qualquer cliente.
    """
    return f"""\
<!DOCTYPE html>
<html lang="pt-BR">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{titulo}</title>
  </head>
  <body style="margin:0;padding:0;background-color:#f1f5f9;
               font-family:Segoe UI, Arial, sans-serif;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
           style="background-color:#f1f5f9;padding:32px 16px;">
      <tr>
        <td align="center">
          <table role="presentation" width="480" cellpadding="0" cellspacing="0"
                 style="max-width:480px;width:100%;background-color:#ffffff;
                        border-radius:12px;overflow:hidden;
                        box-shadow:0 1px 3px rgba(0,0,0,0.08);">
            <tr>
              <td style="background-color:#2563eb;padding:24px 32px;">
                <span style="color:#ffffff;font-size:20px;font-weight:700;
                             letter-spacing:0.3px;">MedDiag</span>
              </td>
            </tr>
            <tr>
              <td style="padding:32px;color:#1e293b;">
                <h1 style="font-size:19px;margin:0 0 16px 0;color:#0f172a;">
                  {titulo}
                </h1>
                <p style="font-size:15px;line-height:1.6;margin:0 0 16px 0;">
                  {saudacao_html}
                </p>
                <table role="presentation" cellpadding="0" cellspacing="0" style="margin:24px 0;">
                  <tr>
                    <td style="border-radius:8px;background-color:#2563eb;">
                      <a href="{link_acao}"
                         style="display:inline-block;padding:12px 28px;font-size:15px;
                                font-weight:600;color:#ffffff;text-decoration:none;">
                        {texto_botao}
                      </a>
                    </td>
                  </tr>
                </table>
                <p style="font-size:13px;line-height:1.5;color:#64748b;margin:0 0 8px 0;">
                  Se o botão não funcionar, copie e cole este link no navegador:<br>
                  <a href="{link_acao}" style="color:#2563eb;word-break:break-all;">{link_acao}</a>
                </p>
                <p style="font-size:13px;line-height:1.5;color:#64748b;margin:16px 0 0 0;">
                  {aviso_expiracao}
                </p>
              </td>
            </tr>
            <tr>
              <td style="padding:20px 32px;background-color:#f8fafc;
                         border-top:1px solid #e2e8f0;">
                <p style="font-size:12px;line-height:1.5;color:#94a3b8;margin:0;">
                  {aviso_rodape}
                </p>
                <p style="font-size:12px;color:#94a3b8;margin:8px 0 0 0;">
                  Este é um e-mail automático — não responda a esta mensagem.<br>
                  &copy; MedDiag — projeto de estudo, não substitui avaliação médica profissional.
                </p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
"""


def enviar_email_recuperacao_senha(destinatario: str, nome: str, link_reset: str, expira_em_minutos: int) -> bool:
    """Monta e envia o e-mail de recuperação de senha."""
    assunto = "MedDiag — Redefinição de senha"
    corpo_texto = (
        f"Olá, {nome}.\n\n"
        f"Recebemos uma solicitação para redefinir a senha da sua conta MedDiag.\n"
        f"Se foi você, acesse o link abaixo para escolher uma nova senha:\n\n"
        f"{link_reset}\n\n"
        f"Este link expira em {expira_em_minutos} minutos e só pode ser usado uma vez.\n"
        f"Se você não solicitou essa alteração, ignore este e-mail — sua senha "
        f"atual permanece válida.\n\n"
        f"— Equipe MedDiag"
    )
    corpo_html = _template_base_html(
        titulo="Redefinição de senha",
        saudacao_html=(
            f"Olá, <strong>{nome}</strong>. Recebemos uma solicitação para "
            f"redefinir a senha da sua conta no MedDiag. Clique no botão "
            f"abaixo para escolher uma nova senha."
        ),
        texto_botao="Redefinir minha senha",
        link_acao=link_reset,
        aviso_expiracao=(
            f"⏱ Este link expira em <strong>{expira_em_minutos} minutos</strong> "
            f"e só pode ser usado uma vez."
        ),
        aviso_rodape=(
            "Se você não solicitou essa alteração, ignore este e-mail — "
            "sua senha atual permanece válida e nenhuma ação é necessária."
        ),
    )
    return enviar_email(destinatario, assunto, corpo_texto, corpo_html)


def enviar_email_confirmacao_cadastro(destinatario: str, nome: str, link_confirmacao: str, expira_em_horas: int) -> bool:
    """Monta e envia o e-mail de confirmação de cadastro (verificação de e-mail)."""
    assunto = "MedDiag — Confirme seu e-mail"
    corpo_texto = (
        f"Olá, {nome}.\n\n"
        f"Bem-vindo(a) ao MedDiag! Para ativar sua conta, confirme seu e-mail "
        f"acessando o link abaixo:\n\n"
        f"{link_confirmacao}\n\n"
        f"Este link expira em {expira_em_horas} horas e só pode ser usado uma vez.\n"
        f"Se você não criou esta conta, ignore este e-mail.\n\n"
        f"— Equipe MedDiag"
    )
    corpo_html = _template_base_html(
        titulo="Confirme seu e-mail",
        saudacao_html=(
            f"Olá, <strong>{nome}</strong>. Bem-vindo(a) ao MedDiag! Para "
            f"ativar sua conta e liberar o login, confirme seu e-mail "
            f"clicando no botão abaixo."
        ),
        texto_botao="Confirmar meu e-mail",
        link_acao=link_confirmacao,
        aviso_expiracao=(
            f"⏱ Este link expira em <strong>{expira_em_horas} horas</strong> "
            f"e só pode ser usado uma vez."
        ),
        aviso_rodape="Se você não criou esta conta, pode ignorar este e-mail com segurança.",
    )
    return enviar_email(destinatario, assunto, corpo_texto, corpo_html)
