"""Prospector de Leads — Portal Park & Safety One. Rodar com: streamlit run app.py"""

import math
import os
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv, set_key

import config
import db
from scraper import PlacesAPIError, buscar_places, enriquecer_leads
from utils import gerar_excel, preparar_para_exibicao, slug

load_dotenv(config.ENV_PATH)

st.set_page_config(page_title="Prospector de Leads", page_icon="📍", layout="wide")

st.markdown(
    """
    <style>
    /* Esconde elementos do Streamlit em inglês */
    #MainMenu, footer, [data-testid="stStatusWidget"], [data-testid="stDeployButton"],
    [data-testid="stAppDeployButton"] { display: none !important; }
    header[data-testid="stHeader"] { background: transparent; }
    .block-container { padding-top: 2rem; max-width: 1200px; }

    .hero {
        background: linear-gradient(120deg, #0E7C66 0%, #12907A 55%, #2BA88F 100%);
        color: #fff; padding: 1.8rem 2rem; border-radius: 18px; margin-bottom: 1.4rem;
        box-shadow: 0 8px 24px rgba(14, 124, 102, .18);
    }
    .hero h1 { color: #fff; margin: 0; font-size: 2.1rem; font-weight: 700; padding: 0; }
    .hero p { margin: .35rem 0 .9rem; opacity: .92; font-size: 1.05rem; }
    .hero .selo {
        display: inline-block; background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.35);
        padding: .25rem .8rem; border-radius: 999px; margin-right: .5rem; font-size: .88rem; font-weight: 600;
    }

    .passo { display: flex; align-items: center; gap: .6rem; margin-bottom: .4rem; }
    .passo .num {
        background: #0E7C66; color: #fff; width: 1.9rem; height: 1.9rem; border-radius: 50%;
        display: flex; align-items: center; justify-content: center; font-weight: 700; flex-shrink: 0;
    }
    .passo .titulo { font-size: 1.15rem; font-weight: 650; }
    .passo-sub { color: #5B6B67; font-size: .92rem; margin: -.2rem 0 .8rem 2.5rem; }

    .resumo {
        background: #fff; border: 1px dashed #0E7C66; border-radius: 14px;
        padding: 1rem 1.3rem; display: flex; gap: 2.2rem; flex-wrap: wrap; margin: .6rem 0 1rem;
    }
    .resumo div span { display: block; color: #5B6B67; font-size: .82rem; }
    .resumo div b { font-size: 1.35rem; color: #1B2B27; }

    [data-testid="stMetric"] { background: #fff; border-radius: 14px; padding: .9rem 1.1rem; }
    .stTabs [data-baseweb="tab-list"] { gap: .4rem; }
    .stTabs [data-baseweb="tab"] { font-size: 1.02rem; padding: .5rem 1rem; }
    div.stButton > button[kind="primary"] { font-size: 1.08rem; padding: .7rem 1.4rem; font-weight: 650; }
    </style>
    """,
    unsafe_allow_html=True,
)


def titulo_passo(numero: int, titulo: str, subtitulo: str) -> None:
    st.markdown(
        f'<div class="passo"><div class="num">{numero}</div><div class="titulo">{titulo}</div></div>'
        f'<div class="passo-sub">{subtitulo}</div>',
        unsafe_allow_html=True,
    )


COLUNAS_LINK = {
    "Website": st.column_config.LinkColumn("Website"),
    "Google Maps": st.column_config.LinkColumn("Google Maps", display_text="📍 abrir"),
    "Link WhatsApp": st.column_config.LinkColumn("Link WhatsApp", display_text="💬 conversar"),
}


# --- Barra lateral: chave da API ----------------------------------------------------------

with st.sidebar:
    st.markdown("### ⚙️ Configuração")
    chave_salva = os.getenv("GOOGLE_MAPS_API_KEY", "")
    api_key = st.text_input(
        "Chave da API do Google Maps",
        value=chave_salva,
        type="password",
        placeholder="Cole sua chave aqui",
        help="Precisa da \"Places API (New)\" ativada no Google Cloud.",
    )
    if api_key and api_key == chave_salva:
        st.success("Chave configurada", icon="✅")
    elif api_key:
        if st.button("Salvar chave neste computador", width="stretch"):
            config.ENV_PATH.touch(exist_ok=True)
            set_key(str(config.ENV_PATH), "GOOGLE_MAPS_API_KEY", api_key)
            os.environ["GOOGLE_MAPS_API_KEY"] = api_key
            st.rerun()
        st.caption("Salve pra não precisar colar de novo.")
    else:
        st.warning("Cole a chave da API pra começar.", icon="🔑")

    st.divider()
    st.caption("A chave fica só no arquivo `.env` desta pasta. Não compartilhe esse arquivo.")


# --- Cabeçalho ---------------------------------------------------------------------------

st.markdown(
    """
    <div class="hero">
      <h1>📍 Prospector de Leads</h1>
      <p>Encontre condomínios, administradoras e síndicos no Google Maps, já com e-mail e WhatsApp.</p>
      <span class="selo">🅿️ Portal Park</span><span class="selo">🛡️ Safety One</span>
    </div>
    """,
    unsafe_allow_html=True,
)

aba_busca, aba_base, aba_ajuda = st.tabs(["🔎 Nova prospecção", "📋 Meus leads", "❓ Como usar"])


# --- Aba 1: Nova prospecção ------------------------------------------------------------

with aba_busca:
    with st.container(border=True):
        titulo_passo(1, "O que você procura?", "Clique para selecionar um ou mais tipos de lead.")
        categorias = st.pills(
            "Alvos",
            options=list(config.CATEGORIAS),
            format_func=lambda c: f"{config.CATEGORIAS[c]['icone']} {c}",
            selection_mode="multi",
            default=["Condomínios / Residenciais", "Administradoras de condomínio"],
            label_visibility="collapsed",
        )

        termos_por_categoria: dict[str, list[str]] = {}
        if categorias:
            with st.expander("✏️ Ajustar termos de busca"):
                st.caption("Cada linha vira uma busca no Google Maps. Adicione ou remova à vontade.")
                for cat in categorias:
                    texto = st.text_area(
                        f"{config.CATEGORIAS[cat]['icone']} {cat}",
                        value="\n".join(config.CATEGORIAS[cat]["termos"]),
                        key=f"termos_{cat}",
                    )
                    termos_por_categoria[cat] = [t.strip() for t in texto.splitlines() if t.strip()]

    with st.container(border=True):
        titulo_passo(2, "Onde?", "Uma cidade por linha. Liste bairros para varrer a cidade inteira.")
        col1, col2 = st.columns(2)
        cidades_txt = col1.text_area(
            "🏙️ Cidades", value="Jundiaí, SP", height=120, placeholder="Ex.: Jundiaí, SP"
        )
        bairros_txt = col2.text_area(
            "🗺️ Bairros (opcional)",
            height=120,
            placeholder="Ex.:\nAnhangabaú\nEloy Chaves\nMedeiros",
            help=(
                "O Google devolve no máximo 60 resultados por busca. Com bairros, o robô faz "
                "uma busca por bairro e junta tudo sem repetir."
            ),
        )

    with st.container(border=True):
        titulo_passo(3, "Ajustes finais", "Os padrões já funcionam bem. Mude só se precisar.")
        col3, col4 = st.columns(2)
        max_por_consulta = col3.select_slider(
            "Resultados por busca", options=[20, 40, 60], value=60,
            help="Menos resultados = busca mais rápida e mais barata.",
        )
        enriquecer = col4.toggle(
            "Procurar e-mail e WhatsApp nos sites", value=True,
            help="Acessa o site de cada lead novo e as páginas de contato. Deixa a busca mais lenta.",
        )

    cidades = [c.strip() for c in cidades_txt.splitlines() if c.strip()]
    bairros = [b.strip() for b in bairros_txt.splitlines() if b.strip()]
    locais = [f"{b}, {c}" for c in cidades for b in bairros] if bairros else cidades

    consultas = [
        (cat, termo, local)
        for cat, termos in termos_por_categoria.items()
        for termo in termos
        for local in locais
    ]
    max_requisicoes = len(consultas) * math.ceil(max_por_consulta / config.RESULTADOS_POR_PAGINA)
    custo = max_requisicoes * config.CUSTO_USD_POR_REQUISICAO

    st.markdown(
        f"""
        <div class="resumo">
          <div><span>Buscas</span><b>{len(consultas)}</b></div>
          <div><span>Leads possíveis</span><b>até {len(consultas) * max_por_consulta}</b></div>
          <div><span>Custo máximo estimado</span><b>US$ {custo:.2f}</b></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("O Google oferece uma cota gratuita mensal; o custo real costuma ser menor que a estimativa.")

    if not consultas:
        st.info("Escolha pelo menos um alvo e uma cidade para começar.", icon="👆")

    if st.button("🚀 Iniciar prospecção", type="primary", disabled=not consultas):
        if not api_key:
            st.error("Cole a chave da API na barra lateral (à esquerda) antes de começar.", icon="🔑")
            st.stop()

        encontrados = {}
        saturadas = []
        requisicoes = 0

        with st.status("Prospectando...", expanded=True) as status_box:
            progresso = st.progress(0.0, text="Buscando no Google Maps...")
            try:
                for i, (cat, termo, local) in enumerate(consultas, start=1):
                    progresso.progress(
                        i / len(consultas) * 0.5,
                        text=f"🔎 Buscando “{termo}” em {local} ({i} de {len(consultas)})",
                    )
                    resultado = buscar_places(api_key, f"{termo} em {local}", max_por_consulta)
                    requisicoes += resultado.requisicoes
                    if resultado.saturada:
                        saturadas.append(f"{termo} em {local}")
                    for lead in resultado.leads:
                        if lead.place_id in encontrados:
                            continue
                        lead.categoria = cat
                        lead.empresa = config.CATEGORIAS[cat]["empresa"]
                        lead.termo = termo
                        lead.regiao = local
                        encontrados[lead.place_id] = lead
            except PlacesAPIError as e:
                status_box.update(label="Não foi possível concluir a busca", state="error")
                st.error(str(e))
                st.stop()

            ja_existentes = db.ids_existentes(list(encontrados))
            novos = [l for pid, l in encontrados.items() if pid not in ja_existentes]

            if enriquecer and novos:
                def ao_progredir(feitos, total, lead):
                    progresso.progress(
                        0.5 + feitos / total * 0.5,
                        text=f"🌐 Visitando sites ({feitos} de {total}): {lead.nome}",
                    )
                enriquecer_leads(novos, ao_progredir)

            db.salvar_leads(novos)
            progresso.progress(1.0, text="Pronto!")
            status_box.update(
                label=f"Prospecção concluída: {len(novos)} leads novos", state="complete", expanded=False
            )

        st.session_state["ultima_busca"] = {
            "ids": [l.place_id for l in novos],
            "total": len(encontrados),
            "repetidos": len(ja_existentes),
            "requisicoes": requisicoes,
            "saturadas": saturadas,
        }
        if novos:
            st.balloons()

    ultima = st.session_state.get("ultima_busca")
    if ultima:
        st.markdown("### 🎯 Resultado da última prospecção")
        df_novos = db.carregar_leads(ultima["ids"])
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Leads novos", len(df_novos))
        c2.metric("Já estavam na base", ultima["repetidos"])
        c3.metric("Com e-mail", int((df_novos["emails"].fillna("") != "").sum()))
        c4.metric("Com WhatsApp", int((df_novos["whatsapp"].fillna("") != "").sum()))

        if ultima["saturadas"]:
            with st.expander(f"💡 Dica: {len(ultima['saturadas'])} buscas podem ter mais resultados"):
                st.write(
                    "Essas buscas bateram o limite de 60 resultados do Google. Liste os bairros "
                    "no passo 2 para encontrar o restante:"
                )
                st.write("\n".join(f"- {s}" for s in ultima["saturadas"]))

        if df_novos.empty:
            st.info(
                "Nenhum lead novo dessa vez: tudo o que foi encontrado já estava na sua base. "
                "Tente outros bairros, cidades ou alvos.",
                icon="🔁",
            )
        else:
            df_exibir = preparar_para_exibicao(df_novos)
            st.dataframe(df_exibir, width="stretch", hide_index=True, column_config=COLUNAS_LINK)
            st.download_button(
                "⬇️ Baixar planilha Excel",
                data=gerar_excel(df_exibir),
                file_name=f"leads-novos-{datetime.now():%Y-%m-%d-%H%M}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
            )
        st.caption(f"{ultima['requisicoes']} requisições à API usadas nesta prospecção.")


# --- Aba 2: Meus leads -----------------------------------------------------------------

with aba_base:
    df = db.carregar_leads()
    if df.empty:
        st.markdown(
            """
            <div style="text-align:center; padding:3rem 1rem;">
              <div style="font-size:3rem">📭</div>
              <h3>Sua base ainda está vazia</h3>
              <p style="color:#5B6B67">Faça a primeira prospecção na aba <b>🔎 Nova prospecção</b>.
              Todos os leads encontrados aparecem aqui, sem repetição.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        tem_email_total = df["emails"].fillna("") != ""
        tem_whats_total = df["whatsapp"].fillna("") != ""
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total de leads", len(df))
        k2.metric("Com e-mail", int(tem_email_total.sum()))
        k3.metric("Com WhatsApp", int(tem_whats_total.sum()))
        k4.metric("Já contatados", int((df["status"] != "Novo").sum()))

        with st.container(border=True):
            st.markdown("**🔍 Filtrar leads**")
            f1, f2, f3, f4 = st.columns(4)
            empresa = f1.selectbox("Empresa", ["Todas", config.PORTAL_PARK, config.SAFETY_ONE])
            cats = f2.multiselect(
                "Tipo de lead", sorted(df["categoria"].dropna().unique()), placeholder="Todos"
            )
            status = f3.multiselect("Status", config.STATUS_LEAD, placeholder="Todos")
            contato = f4.selectbox(
                "Contato", ["Todos", "Com e-mail", "Com WhatsApp", "Com e-mail ou WhatsApp"]
            )
            busca = st.text_input(
                "Buscar", placeholder="Digite um nome, endereço ou bairro...", label_visibility="collapsed"
            )

        filtro = df.copy()
        if empresa != "Todas":
            filtro = filtro[filtro["empresa"].isin([empresa, config.AMBAS])]
        if cats:
            filtro = filtro[filtro["categoria"].isin(cats)]
        if status:
            filtro = filtro[filtro["status"].isin(status)]
        tem_email = filtro["emails"].fillna("") != ""
        tem_whats = filtro["whatsapp"].fillna("") != ""
        if contato == "Com e-mail":
            filtro = filtro[tem_email]
        elif contato == "Com WhatsApp":
            filtro = filtro[tem_whats]
        elif contato == "Com e-mail ou WhatsApp":
            filtro = filtro[tem_email | tem_whats]
        if busca:
            texto = filtro[["nome", "endereco", "regiao"]].fillna("").agg(" ".join, axis=1)
            filtro = filtro[texto.str.contains(busca, case=False, regex=False)]

        st.caption(
            f"Mostrando **{len(filtro)}** de {len(df)} leads. "
            "Clique nas colunas **Status** e **Observações** para editar."
        )

        editavel = preparar_para_exibicao(filtro)
        editavel.insert(4, "Observações", filtro["observacoes"].fillna("").values)
        editavel.index = filtro["place_id"].values
        editado = st.data_editor(
            editavel,
            width="stretch",
            hide_index=True,
            disabled=[c for c in editavel.columns if c not in ("Status", "Observações")],
            column_config={
                "Status": st.column_config.SelectboxColumn("Status", options=config.STATUS_LEAD, required=True),
                "Observações": st.column_config.TextColumn("Observações", help="Anotações sobre o contato"),
                **COLUNAS_LINK,
            },
            key="editor_base",
        )

        mudou = (editado["Status"] != editavel["Status"]) | (
            editado["Observações"] != editavel["Observações"]
        )
        b1, b2, _ = st.columns([1.3, 1.3, 2])
        if b1.button(
            f"💾 Salvar alterações ({int(mudou.sum())})", type="primary",
            disabled=not mudou.any(), width="stretch",
        ):
            alteracoes = {
                pid: {"status": linha["Status"], "observacoes": linha["Observações"]}
                for pid, linha in editado[mudou].iterrows()
            }
            db.atualizar_status(alteracoes)
            st.toast(f"{len(alteracoes)} lead(s) atualizado(s)", icon="✅")
            st.rerun()

        nome_arquivo = "leads" if empresa == "Todas" else f"leads-{slug(empresa)}"
        b2.download_button(
            "⬇️ Baixar lista em Excel",
            data=gerar_excel(editado),
            file_name=f"{nome_arquivo}-{datetime.now():%Y-%m-%d}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )


# --- Aba 3: Como usar ------------------------------------------------------------------

with aba_ajuda:
    a1, a2 = st.columns(2)
    with a1:
        with st.container(border=True):
            st.markdown(
                """
                #### 🚀 Primeiros passos
                1. No **Google Cloud Console**, ative a **Places API (New)** no projeto da sua chave.
                2. Cole a chave na barra lateral e clique em **Salvar chave neste computador**.
                3. Na aba **🔎 Nova prospecção**, escolha os alvos e a cidade e clique em **Iniciar**.
                """
            )
        with st.container(border=True):
            st.markdown(
                """
                #### 🗺️ Como cobrir uma cidade inteira
                O Google devolve **no máximo 60 resultados por busca**. Para não perder nada,
                liste os **bairros** no passo 2: o robô faz uma busca por bairro e junta tudo,
                sem repetir.
                """
            )
    with a2:
        with st.container(border=True):
            st.markdown(
                """
                #### 💬 De onde vêm e-mail e WhatsApp
                - **E-mail:** encontrado no site do lead e nas páginas de contato.
                - **WhatsApp:** links do WhatsApp no site, ou o telefone do Google quando é celular.
                - Telefone fixo **não** entra como WhatsApp.
                """
            )
        with st.container(border=True):
            st.markdown(
                """
                #### 🤝 Boas práticas (LGPD)
                Os dados vêm de perfis públicos. Na abordagem, apresente a empresa e respeite quem
                pedir para não ser contatado: marque o lead como **Sem interesse**.
                """
            )
