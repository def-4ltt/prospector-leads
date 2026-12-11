"""Configurações e categorias de busca do Prospector de Leads."""

from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "dados" / "leads.db"
ENV_PATH = BASE_DIR / ".env"

# Empresas atendidas
PORTAL_PARK = "Portal Park"
SAFETY_ONE = "Safety One"
AMBAS = "Ambas"
EMPRESAS = [AMBAS, PORTAL_PARK, SAFETY_ONE]

# Categorias de alvo: termos de busca sugeridos e pra qual empresa o lead serve.
CATEGORIAS = {
    "Condomínios / Residenciais": {
        "empresa": AMBAS,
        "icone": "🏢",
        "termos": [
            "condomínio residencial",
            "edifício residencial",
            "condomínio fechado",
            "condomínio de casas",
        ],
    },
    "Administradoras de condomínio": {
        "empresa": AMBAS,
        "icone": "📑",
        "termos": ["administradora de condomínios"],
    },
    "Síndicos profissionais": {
        "empresa": AMBAS,
        "icone": "🧑‍💼",
        "termos": ["síndico profissional", "sindicância profissional de condomínios"],
    },
    "Estacionamento (Portal Park)": {
        "empresa": PORTAL_PARK,
        "icone": "🅿️",
        "termos": [
            "hospital",
            "clínica médica",
            "shopping center",
            "centro comercial",
            "faculdade",
            "supermercado",
            "academia",
            "igreja",
            "centro empresarial",
        ],
    },
}

STATUS_LEAD = ["Novo", "Contatado", "Em negociação", "Cliente", "Sem interesse", "Inválido"]

# Places API (New) — Text Search devolve no máximo 20 por página e 60 por consulta.
RESULTADOS_POR_PAGINA = 20
MAX_POR_CONSULTA = 60

# Estimativa de custo por requisição de Text Search com telefone/site (SKU Enterprise).
# Confira o valor atual em https://developers.google.com/maps/billing-and-pricing/pricing
CUSTO_USD_POR_REQUISICAO = 0.035

# Enriquecimento (varredura de sites)
TIMEOUT_SITE = 8
MAX_PAGINAS_CONTATO = 3
WORKERS_ENRIQUECIMENTO = 8
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0 Safari/537.36"
)
