"""Limpeza de dados: extração de e-mails/WhatsApp, normalização de telefones e exportação."""

import io
import re
import unicodedata
from urllib.parse import unquote

import pandas as pd
import phonenumbers

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# wa.me/5511999999999, api.whatsapp.com/send?phone=..., web.whatsapp.com/send?phone=...
WHATSAPP_LINK_RE = re.compile(
    r"(?:wa\.me/|whatsapp\.com/send/?\?(?:[^\"'\s]*&)?phone=)\+?(\d[\d\s().-]{8,18}\d)",
    re.IGNORECASE,
)

# Falsos positivos comuns em HTML (imagens com @2x, domínios de plataforma, exemplos).
EMAIL_IGNORAR_SUFIXOS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")
EMAIL_IGNORAR_DOMINIOS = (
    "example.com", "exemplo.com", "email.com", "seuemail.com", "dominio.com",
    "sentry.io", "sentry-next.wixpress.com", "wixpress.com", "wix.com",
    "godaddy.com", "domain.com", "yourdomain.com",
)


def extrair_emails(texto: str) -> set[str]:
    emails = set()
    for e in EMAIL_RE.findall(unquote(texto)):
        e = e.strip(".").lower()
        if e.endswith(EMAIL_IGNORAR_SUFIXOS):
            continue
        dominio = e.split("@", 1)[1]
        if any(dominio == d or dominio.endswith("." + d) for d in EMAIL_IGNORAR_DOMINIOS):
            continue
        emails.add(e)
    return emails


def extrair_whatsapps(texto: str) -> set[str]:
    numeros = set()
    for bruto in WHATSAPP_LINK_RE.findall(unquote(texto)):
        num = normalizar_telefone(bruto)
        if num:
            numeros.add(num)
    return numeros


def normalizar_telefone(numero: str | None) -> str | None:
    """Devolve o telefone no formato E.164 (+5511999999999) ou None se inválido."""
    if not numero:
        return None
    digitos = re.sub(r"\D", "", numero)
    if not digitos:
        return None
    if not digitos.startswith("55") or len(digitos) <= 11:
        digitos = "55" + digitos.lstrip("0")
    try:
        parsed = phonenumbers.parse("+" + digitos, "BR")
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def eh_celular(numero_e164: str | None) -> bool:
    """Celular brasileiro: +55 DD 9XXXX-XXXX — candidato a WhatsApp."""
    if not numero_e164:
        return False
    try:
        parsed = phonenumbers.parse(numero_e164, "BR")
    except phonenumbers.NumberParseException:
        return False
    return phonenumbers.number_type(parsed) in (
        phonenumbers.PhoneNumberType.MOBILE,
        phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE,
    )


def formatar_telefone(numero_e164: str | None) -> str:
    if not numero_e164:
        return ""
    try:
        parsed = phonenumbers.parse(numero_e164, "BR")
    except phonenumbers.NumberParseException:
        return numero_e164
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL)


def link_whatsapp(numero_e164: str | None) -> str:
    return f"https://wa.me/{numero_e164.lstrip('+')}" if numero_e164 else ""


def slug(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


# Colunas exibidas/exportadas, na ordem, com o nome amigável.
COLUNAS_EXPORT = {
    "nome": "Nome",
    "categoria": "Categoria",
    "empresa": "Empresa",
    "status": "Status",
    "telefone": "Telefone Google",
    "whatsapp": "WhatsApp",
    "whatsapp_link": "Link WhatsApp",
    "emails": "E-mail",
    "website": "Website",
    "endereco": "Endereço",
    "regiao": "Região",
    "maps_url": "Google Maps",
    "primeira_captura": "Captado em",
}


def preparar_para_exibicao(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=list(COLUNAS_EXPORT.values()))
    df = df.copy()
    df["telefone"] = df["telefone"].map(formatar_telefone)
    df["whatsapp_link"] = df["whatsapp"].map(lambda w: link_whatsapp(w.split(", ")[0]) if w else "")
    df["whatsapp"] = df["whatsapp"].map(
        lambda w: ", ".join(formatar_telefone(n) for n in w.split(", ")) if w else ""
    )
    return df[list(COLUNAS_EXPORT)].rename(columns=COLUNAS_EXPORT)


def gerar_excel(df: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Leads")
        ws = writer.sheets["Leads"]
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for col in ws.columns:
            largura = max((len(str(c.value)) for c in col if c.value), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max(largura + 2, 12), 60)
    return buffer.getvalue()
