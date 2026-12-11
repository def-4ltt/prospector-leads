"""Busca na Google Places API (New) e enriquecimento de contatos pelos sites."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

import config
from utils import eh_celular, extrair_emails, extrair_whatsapps, normalizar_telefone

PLACES_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = ",".join([
    "places.id",
    "places.displayName",
    "places.formattedAddress",
    "places.nationalPhoneNumber",
    "places.internationalPhoneNumber",
    "places.websiteUri",
    "places.location",
    "places.googleMapsUri",
    "places.businessStatus",
    "nextPageToken",
])

PALAVRAS_CONTATO = ("contato", "contact", "fale-conosco", "faleconosco", "fale conosco", "atendimento")


class PlacesAPIError(Exception):
    pass


@dataclass
class Lead:
    place_id: str
    nome: str
    endereco: str
    telefone: str | None
    website: str | None
    maps_url: str | None
    lat: float | None
    lng: float | None
    categoria: str = ""
    empresa: str = ""
    termo: str = ""
    regiao: str = ""
    emails: set[str] = field(default_factory=set)
    whatsapps: set[str] = field(default_factory=set)


@dataclass
class ResultadoConsulta:
    leads: list[Lead]
    requisicoes: int
    saturada: bool  # atingiu o limite de 60 — provavelmente há mais resultados


def buscar_places(api_key: str, consulta: str, limite: int = config.MAX_POR_CONSULTA) -> ResultadoConsulta:
    """Text Search paginado. A API devolve no máximo 60 resultados por consulta."""
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": FIELD_MASK,
    }
    body = {
        "textQuery": consulta,
        "languageCode": "pt-BR",
        "regionCode": "BR",
        "pageSize": config.RESULTADOS_POR_PAGINA,
    }
    leads: list[Lead] = []
    requisicoes = 0
    proxima = None

    while len(leads) < limite:
        if proxima:
            body["pageToken"] = proxima
        resp = requests.post(PLACES_URL, json=body, headers=headers, timeout=20)
        requisicoes += 1
        if resp.status_code != 200:
            raise PlacesAPIError(_mensagem_erro(resp))
        dados = resp.json()

        for p in dados.get("places", []):
            if p.get("businessStatus") == "CLOSED_PERMANENTLY":
                continue
            loc = p.get("location", {})
            leads.append(Lead(
                place_id=p["id"],
                nome=p.get("displayName", {}).get("text", ""),
                endereco=p.get("formattedAddress", ""),
                telefone=normalizar_telefone(
                    p.get("internationalPhoneNumber") or p.get("nationalPhoneNumber")
                ),
                website=p.get("websiteUri"),
                maps_url=p.get("googleMapsUri"),
                lat=loc.get("latitude"),
                lng=loc.get("longitude"),
            ))

        proxima = dados.get("nextPageToken")
        if not proxima:
            break

    saturada = bool(proxima) or len(leads) >= config.MAX_POR_CONSULTA
    return ResultadoConsulta(leads[:limite], requisicoes, saturada)


def _mensagem_erro(resp: requests.Response) -> str:
    try:
        erro = resp.json().get("error", {})
        msg, status = erro.get("message", resp.text), erro.get("status", "")
    except ValueError:
        msg, status = resp.text, ""
    if resp.status_code == 403 or status == "PERMISSION_DENIED":
        return (
            "Acesso negado pela API do Google. Confira se a chave está correta e se a "
            "\"Places API (New)\" está ativada no Google Cloud Console (APIs e serviços > "
            f"Biblioteca). Detalhe: {msg}"
        )
    if resp.status_code == 429:
        return f"Limite de uso (cota) da API atingido. Detalhe: {msg}"
    return f"Erro {resp.status_code} na API do Google: {msg}"


# --- Enriquecimento -------------------------------------------------------------------

def _baixar(session: requests.Session, url: str) -> str | None:
    try:
        resp = session.get(url, timeout=config.TIMEOUT_SITE, allow_redirects=True)
    except requests.RequestException:
        return None
    if resp.status_code != 200 or "text/html" not in resp.headers.get("Content-Type", ""):
        return None
    return resp.text


def _links_contato(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    dominio = urlparse(base_url).netloc
    links = []
    for a in soup.find_all("a", href=True):
        texto = (a.get_text(" ", strip=True) + " " + a["href"]).lower()
        if not any(p in texto for p in PALAVRAS_CONTATO):
            continue
        url = urljoin(base_url, a["href"]).split("#")[0]
        if urlparse(url).netloc == dominio and url not in links and url != base_url:
            links.append(url)
    return links[: config.MAX_PAGINAS_CONTATO]


def enriquecer_lead(lead: Lead) -> Lead:
    """Varre a home e as páginas de contato do site atrás de e-mails e WhatsApp."""
    if lead.telefone and eh_celular(lead.telefone):
        lead.whatsapps.add(lead.telefone)
    if not lead.website:
        return lead

    session = requests.Session()
    session.headers["User-Agent"] = config.USER_AGENT
    home = _baixar(session, lead.website)
    if not home:
        return lead

    paginas = [home]
    for url in _links_contato(home, lead.website):
        html = _baixar(session, url)
        if html:
            paginas.append(html)

    for html in paginas:
        lead.emails |= extrair_emails(html)
        lead.whatsapps |= extrair_whatsapps(html)
    return lead


def enriquecer_leads(leads: list[Lead], ao_progredir=None) -> list[Lead]:
    """Enriquece em paralelo. `ao_progredir(feitos, total, lead)` é chamado a cada lead."""
    total = len(leads)
    with ThreadPoolExecutor(max_workers=config.WORKERS_ENRIQUECIMENTO) as pool:
        futuros = [pool.submit(enriquecer_lead, lead) for lead in leads]
        for feitos, futuro in enumerate(as_completed(futuros), start=1):
            lead = futuro.result()
            if ao_progredir:
                ao_progredir(feitos, total, lead)
    return leads
