"""DeepGrid AI - interface Streamlit.  Executar: streamlit run app.py"""
import random
import time

import pandas as pd
import streamlit as st

import metrics
from ai_filter import diagnosticar
from simulation_engine import CENARIOS, EQUIPAMENTOS, simular

TRADICIONAL, INTELIGENTE = "Tradicional", "DeepGrid (IA)"

st.set_page_config(page_title="DeepGrid AI", page_icon="⚡", layout="wide")
st.title("⚡ DeepGrid AI")
st.caption("Estado de flow e impacto da IA na operação de sistemas elétricos (simulação didática)")

estado = st.session_state
estado.setdefault("tentativas", [])
estado.setdefault("rodada", None)
estado.setdefault("resultado", None)
estado.setdefault("n_rodada", 0)

with st.sidebar:
    st.header("Configuração")
    modo = st.radio("Modo de operação", [TRADICIONAL, INTELIGENTE])
    intensidade = st.slider("Alarmes secundários", 30, 400, 150, 10)
    perda = st.slider("Perda de sinais (%)", 0, 60, 0, 5,
                      help="Simula falhas de comunicação. Mostra os limites da IA.")
    if st.button("▶ Injetar falta", type="primary"):
        df, gabarito = simular(random.choice(list(CENARIOS)), intensidade, perda / 100)
        estado.n_rodada += 1
        estado.rodada = dict(df=df, gabarito=gabarito, modo=modo, perda=perda,
                             diag=diagnosticar(df), inicio=time.time())
        estado.resultado = None

rodada = estado.rodada
if rodada is None:
    st.info("Escolha o modo e clique em **Injetar falta**. O cronômetro começa na hora: "
            "identifique o tipo de falta e o equipamento o mais rápido possível.")
else:
    df, diag = rodada["df"], rodada["diag"]
    inteligente = rodada["modo"] == INTELIGENTE
    exibidos = diag.evidencias if inteligente and diag.cenario else df

    c1, c2, c3 = st.columns(3)
    c1.metric("Alarmes recebidos", len(df))
    c2.metric("Alarmes na tela", len(exibidos),
              f"-{metrics.reducao_percentual(len(df), len(exibidos)):.0f}%", delta_color="inverse")
    c3.metric("Entropia visual (bits)", f"{metrics.entropia(exibidos):.2f}")

    st.subheader(f"Painel: modo {rodada['modo']}")
    if inteligente:
        (st.success if diag.cenario else st.warning)(diag.resumo)
        st.write(f"**Ação sugerida:** {diag.acao}")
        st.caption(f"{diag.ruido_descartado} alarmes fora da janela do evento. "
                   "A decisão final é do operador: confira as evidências.")
    st.dataframe(exibidos, hide_index=True, height=350)
    if inteligente and diag.cenario:
        with st.expander("Ver todos os alarmes"):
            st.dataframe(df, hide_index=True)

    if estado.resultado is None:
        with st.form(f"resposta_{estado.n_rodada}"):
            st.subheader("Sua resposta")
            tipo = st.selectbox("Tipo de falta", list(CENARIOS), index=None,
                                format_func=CENARIOS.get)
            equip = st.selectbox("Equipamento", EQUIPAMENTOS, index=None)
            st.markdown("**Como você se sentiu?** (1 = muito baixo, 5 = muito alto)")
            desafio = st.slider("Desafio percebido", 1, 5, 3)
            habilidade = st.slider("Sua habilidade para resolver", 1, 5, 3)
            clareza = st.slider("Clareza da informação", 1, 5, 3)
            enviar = st.form_submit_button("Confirmar diagnóstico")
        if enviar:
            if tipo is None or equip is None:
                st.error("Preencha o tipo de falta e o equipamento.")
            else:
                gab = rodada["gabarito"]
                estado.resultado = dict(
                    modo=rodada["modo"], cenario=gab["cenario"], perda_pct=rodada["perda"],
                    alarmes=len(df), tempo_s=round(time.time() - rodada["inicio"], 1),
                    acertou=tipo == gab["cenario"] and equip == gab["equipamento"],
                    ia_acertou=(diag.cenario == gab["cenario"]
                                and diag.equipamento == gab["equipamento"]),
                    desafio=desafio, habilidade=habilidade, clareza=clareza)
                estado.tentativas.append(estado.resultado)
                st.rerun()
    else:
        r, gab = estado.resultado, rodada["gabarito"]
        correto = f"{CENARIOS[gab['cenario']]} em {gab['equipamento']}"
        if r["acertou"]:
            st.success(f"Correto em {r['tempo_s']} s: {correto}.")
        else:
            st.error(f"Incorreto ({r['tempo_s']} s). Resposta certa: {correto}.")
        st.write(f"**Diagnóstico da IA:** {'acertou' if r['ia_acertou'] else 'não acertou'}")
        st.write(f"**Estado estimado:** {metrics.estado_mental(r['desafio'], r['habilidade'])}")

if estado.tentativas:
    st.divider()
    st.subheader("Comparativo entre modos")
    resumo = metrics.resumo_por_modo(estado.tentativas)
    st.dataframe(resumo)
    st.bar_chart(resumo["tempo_medio_s"], y_label="Tempo médio (s)")
    st.download_button("Baixar dados (CSV)",
                       pd.DataFrame(estado.tentativas).to_csv(index=False),
                       "tentativas.csv", "text/csv")
