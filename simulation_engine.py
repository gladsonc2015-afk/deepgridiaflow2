"""Simula uma subestação 138/13,8 kV e a avalanche de alarmes após uma falta."""
import numpy as np
import pandas as pd

ALIMENTADORES = ["AL-01", "AL-02", "AL-03", "AL-04"]
EQUIPAMENTOS = ["BARRA-13.8", "TR-01"] + ALIMENTADORES

CENARIOS = {
    "falta_barra": "Curto-circuito no barramento",
    "falta_trafo": "Falta interna no transformador",
    "falta_alimentador": "Curto-circuito em alimentador",
    "falha_religamento": "Falha de religamento",
}


def _alarme(t, equip, codigo, descricao, valor=np.nan, unidade="", prioridade=3):
    return dict(tempo_s=round(float(t), 3), equipamento=equip, codigo=codigo,
                descricao=descricao, valor=round(float(valor), 2),
                unidade=unidade, prioridade=prioridade)


def _consequencias(rng, t0, barras_afetadas, n):
    """Alarmes secundários: efeitos da falta, não a causa."""
    tipos = [("27", "Subtensão", 0.0, 6.0, "kV"),
             ("81", "Subfrequência", 56.5, 59.0, "Hz"),
             ("RTU", "Falha de comunicação do relé", None, None, ""),
             ("MED", "Medição fora de faixa", 0.0, 50.0, "A")]
    saida = []
    for _ in range(n):
        codigo, desc, lo, hi, un = tipos[rng.integers(len(tipos))]
        valor = np.nan if lo is None else rng.uniform(lo, hi)
        equip = barras_afetadas[rng.integers(len(barras_afetadas))]
        saida.append(_alarme(t0 + rng.exponential(0.6), equip, codigo, desc, valor, un))
    return saida


def _ruido(rng, n, duracao):
    """Alarmes espúrios espalhados no tempo, sem relação com a falta."""
    tipos = [("49", "Temperatura elevada"), ("RTU", "Falha de comunicação do relé"),
             ("MED", "Medição fora de faixa"), ("AUX", "Tensão auxiliar CC oscilando")]
    saida = []
    for _ in range(n):
        codigo, desc = tipos[rng.integers(len(tipos))]
        equip = EQUIPAMENTOS[rng.integers(len(EQUIPAMENTOS))]
        saida.append(_alarme(rng.uniform(0, duracao), equip, codigo, desc))
    return saida


def simular(cenario, intensidade=150, perda=0.0, semente=None):
    """
    Retorna (DataFrame de alarmes, gabarito).

    intensidade: quantidade de alarmes secundários.
    perda: probabilidade de cada alarme se perder (falha de comunicação).
    """
    if cenario not in CENARIOS:
        raise ValueError(f"Cenário desconhecido: {cenario}")
    rng = np.random.default_rng(semente)
    t0 = rng.uniform(10, 20)
    al = ALIMENTADORES[rng.integers(len(ALIMENTADORES))]
    a = []

    if cenario == "falta_barra":
        alvo = "BARRA-13.8"
        a.append(_alarme(t0, alvo, "87B", "Atuação diferencial de barra",
                         rng.uniform(8000, 12000), "A", 1))
        for i, equip in enumerate(["TR-01"] + ALIMENTADORES):
            a.append(_alarme(t0 + 0.05 + 0.01 * i, equip, "52", "Disjuntor aberto", prioridade=2))
        afetados = EQUIPAMENTOS
    elif cenario == "falta_trafo":
        alvo = "TR-01"
        a.append(_alarme(t0, alvo, "87T", "Atuação diferencial do transformador",
                         rng.uniform(2000, 5000), "A", 1))
        a.append(_alarme(t0 + 0.04, alvo, "63", "Relé de gás (Buchholz)", prioridade=1))
        a.append(_alarme(t0 + 0.07, alvo, "52", "Disjuntor aberto", prioridade=2))
        afetados = EQUIPAMENTOS
    else:
        alvo = al
        corrente = rng.uniform(3000, 7000)
        a.append(_alarme(t0, al, "50", "Sobrecorrente instantânea", corrente, "A", 1))
        a.append(_alarme(t0 + 0.05, al, "52", "Disjuntor aberto", prioridade=2))
        afetados = [al, "BARRA-13.8"]
        if cenario == "falha_religamento":
            for tentativa, atraso in enumerate([2.0, 7.0], start=1):
                a.append(_alarme(t0 + atraso, al, "79", f"Religamento {tentativa} sem sucesso",
                                 prioridade=2))
                a.append(_alarme(t0 + atraso + 0.02, al, "50", "Sobrecorrente instantânea",
                                 corrente * rng.uniform(0.9, 1.1), "A", 1))
            a.append(_alarme(t0 + 7.1, al, "86", "Bloqueio do religamento", prioridade=1))

    a += _consequencias(rng, t0 + 0.05, afetados, intensidade)
    a += _ruido(rng, 25, 60)

    df = pd.DataFrame(a)
    df = df[rng.random(len(df)) >= perda]
    df = df.sort_values("tempo_s").reset_index(drop=True)
    return df, {"cenario": cenario, "equipamento": alvo}
