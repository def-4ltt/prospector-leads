# Prospector de Leads — Portal Park & Safety One

App local para prospectar condomínios, administradoras, síndicos profissionais e
alvos de estacionamento via Google Maps, com varredura de sites atrás de e-mail e WhatsApp.

## Como abrir

Dê dois cliques em **`iniciar.bat`**. O app abre no navegador (http://localhost:8501).
Na primeira vez, ele prepara o ambiente sozinho (leva 1-2 minutos).

## Primeiro uso

1. No Google Cloud Console, ative a **Places API (New)** no projeto da sua chave.
2. No app, cole a chave na barra lateral e clique em **Salvar chave neste computador**.

## Como funciona

- **Nova prospecção:** escolha os alvos, as cidades e, opcionalmente, os bairros. O Google
  devolve no máximo 60 resultados por busca, então para cobrir uma cidade inteira liste os
  bairros. O app avisa quando uma busca bate esse limite.
- **Meus leads:** todos os leads ficam salvos em `dados/leads.db`. Leads já captados não
  são duplicados nem varridos de novo. Dá pra filtrar por empresa, categoria e contato,
  marcar o status (Contatado, Em negociação...) e baixar a planilha filtrada.
- **WhatsApp:** vem de links `wa.me` nos sites ou do telefone do Google quando é celular.
  Telefone fixo não entra como WhatsApp.

## Custo

Cada requisição de busca com telefone e site é cobrada pelo Google (há uma cota gratuita
mensal). O app mostra uma estimativa do custo máximo antes de iniciar. O valor por requisição
fica em `config.py` (`CUSTO_USD_POR_REQUISICAO`).

## LGPD

Os dados vêm de perfis públicos de empresas e condomínios. Ao abordar os leads, identifique a
empresa e respeite pedidos para não ser contatado (marque o lead como **Sem interesse**).

## Arquivos

| Arquivo | O que faz |
|---|---|
| `app.py` | Interface (Streamlit) |
| `scraper.py` | Busca na Places API e varredura dos sites |
| `utils.py` | Extração de e-mail/WhatsApp, telefones e exportação Excel |
| `db.py` | Base histórica em SQLite |
| `config.py` | Categorias, termos de busca, custos e limites |
