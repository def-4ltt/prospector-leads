"""Base histórica de leads em SQLite — evita captar o mesmo lead duas vezes."""

import sqlite3
from datetime import datetime

import pandas as pd

import config
from scraper import Lead

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    place_id TEXT PRIMARY KEY,
    nome TEXT,
    endereco TEXT,
    telefone TEXT,
    whatsapp TEXT,
    emails TEXT,
    website TEXT,
    maps_url TEXT,
    lat REAL,
    lng REAL,
    categoria TEXT,
    empresa TEXT,
    termo TEXT,
    regiao TEXT,
    status TEXT DEFAULT 'Novo',
    observacoes TEXT DEFAULT '',
    primeira_captura TEXT,
    ultima_atualizacao TEXT
);
"""


def conectar() -> sqlite3.Connection:
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute(SCHEMA)
    return conn


def ids_existentes(place_ids: list[str]) -> set[str]:
    if not place_ids:
        return set()
    with conectar() as conn:
        marcadores = ",".join("?" * len(place_ids))
        linhas = conn.execute(
            f"SELECT place_id FROM leads WHERE place_id IN ({marcadores})", place_ids
        ).fetchall()
    return {l[0] for l in linhas}


def salvar_leads(leads: list[Lead]) -> None:
    """Insere novos leads; nos já existentes só acrescenta contatos encontrados."""
    agora = datetime.now().strftime("%Y-%m-%d %H:%M")
    with conectar() as conn:
        for lead in leads:
            atual = conn.execute(
                "SELECT emails, whatsapp FROM leads WHERE place_id = ?", (lead.place_id,)
            ).fetchone()
            if atual:
                emails = _juntar(atual[0], lead.emails)
                whats = _juntar(atual[1], lead.whatsapps)
                conn.execute(
                    "UPDATE leads SET emails=?, whatsapp=?, telefone=COALESCE(?, telefone), "
                    "website=COALESCE(?, website), ultima_atualizacao=? WHERE place_id=?",
                    (emails, whats, lead.telefone, lead.website, agora, lead.place_id),
                )
            else:
                conn.execute(
                    "INSERT INTO leads (place_id, nome, endereco, telefone, whatsapp, emails, "
                    "website, maps_url, lat, lng, categoria, empresa, termo, regiao, "
                    "primeira_captura, ultima_atualizacao) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        lead.place_id, lead.nome, lead.endereco, lead.telefone,
                        ", ".join(sorted(lead.whatsapps)), ", ".join(sorted(lead.emails)),
                        lead.website, lead.maps_url, lead.lat, lead.lng, lead.categoria,
                        lead.empresa, lead.termo, lead.regiao, agora, agora,
                    ),
                )


def _juntar(existente: str | None, novos: set[str]) -> str:
    itens = {i for i in (existente or "").split(", ") if i} | novos
    return ", ".join(sorted(itens))


def carregar_leads(place_ids: list[str] | None = None) -> pd.DataFrame:
    with conectar() as conn:
        if place_ids is None:
            return pd.read_sql("SELECT * FROM leads ORDER BY primeira_captura DESC", conn)
        if not place_ids:
            return pd.read_sql("SELECT * FROM leads WHERE 0", conn)
        marcadores = ",".join("?" * len(place_ids))
        return pd.read_sql(
            f"SELECT * FROM leads WHERE place_id IN ({marcadores})", conn, params=place_ids
        )


def atualizar_status(alteracoes: dict[str, dict]) -> None:
    """`alteracoes`: {place_id: {"status": ..., "observacoes": ...}}"""
    agora = datetime.now().strftime("%Y-%m-%d %H:%M")
    with conectar() as conn:
        for place_id, campos in alteracoes.items():
            conn.execute(
                "UPDATE leads SET status=?, observacoes=?, ultima_atualizacao=? WHERE place_id=?",
                (campos["status"], campos["observacoes"], agora, place_id),
            )
