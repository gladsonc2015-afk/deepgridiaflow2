"""
Filtro inteligente em duas etapas:
1) Aprendizado não supervisionado (DBSCAN): separa a avalanche do ruído de fundo.
2) Sistema especialista (regras de proteção): aponta a causa provável.
O filtro NUNCA recebe o gabarito da simulação.
"""
from dataclasses import dataclass

import pandas as pd
from sklearn.cluster import DBSCAN

from simulation_engine import CENARIOS


@dataclass
class Diagnostico:
    cenario: str | None
    equipamento: str | None
    resumo: str
    acao: str
    evidencias: pd.DataFrame
    alarmes_na_avalanche: int
    ruido_descartado: int


# (cenário, códigos obrigatórios, códigos que identificam o caso, ação sugerida)
# A ordem importa: regras mais específicas vêm primeiro.
REGRAS = [
    ("falta_trafo", set(), {"87T", "63"},
     "Não reenergizar o transformador antes de ensaios (isolação e análise de gases)."),
    ("falta_barra", {"87B"}, {"87B"},
     "Manter a barra desenergizada e inspecionar antes de recompor."),
    ("falha_religamento", {"79"}, {"79", "86"},
     "Falta permanente: manter bloqueio e enviar equipe de campo."),
    ("falta_alimentador", {"50"}, {"50", "51"},
     "Conferir religamento e inspecionar o trecho protegido."),
]


def detectar_avalanche(df, eps_s=0.3, min_alarmes=8):
    """Marca com True os alarmes que pertencem a grupos densos no tempo."""
    if df.empty:
        return pd.Series(dtype=bool, index=df.index)
    rotulos = DBSCAN(eps=eps_s, min_samples=min_alarmes).fit_predict(df[["tempo_s"]])
    return pd.Series(rotulos != -1, index=df.index)


def diagnosticar(df):
    na_avalanche = detectar_avalanche(df)
    # Janela de análise: do início da primeira avalanche até 10 s depois,
    # para não perder religamentos (eventos isolados, mas importantes).
    if na_avalanche.any():
        inicio = df.loc[na_avalanche, "tempo_s"].min()
        janela = df[df["tempo_s"].between(inicio - 0.5, inicio + 10)]
    else:
        janela = df.iloc[0:0]

    for cenario, obrigatorios, identificam, acao in REGRAS:
        evid = janela[janela["codigo"].isin(identificam)]
        presentes = set(evid["codigo"])
        if not presentes or not obrigatorios <= presentes:
            continue
        equip = evid["equipamento"].mode().iloc[0]
        extras = janela[(janela["equipamento"] == equip) &
                        janela["codigo"].isin(identificam | {"50", "52"})]
        resumo = (f"{CENARIOS[cenario]} em {equip}. Evidências: "
                  f"{', '.join(sorted(set(extras['codigo'])))}.")
        return Diagnostico(cenario, equip, resumo, acao, extras,
                           len(janela), len(df) - len(janela))

    return Diagnostico(
        None, None,
        "Diagnóstico inconclusivo: não há sinal de proteção suficiente para apontar a causa.",
        "Analisar a lista completa de alarmes e verificar a comunicação com os relés.",
        df.iloc[0:0], len(janela), len(df) - len(janela))
