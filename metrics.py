"""Métricas de carga visual, desempenho e estado de flow."""
import numpy as np
import pandas as pd


def entropia(df):
    """Entropia de Shannon (bits) dos pares equipamento/código exibidos."""
    if df.empty:
        return 0.0
    p = df.groupby(["equipamento", "codigo"]).size().to_numpy() / len(df)
    return float(-(p * np.log2(p)).sum()) + 0.0


def reducao_percentual(total, exibidos):
    return 0.0 if total == 0 else 100 * (1 - exibidos / total)


def estado_mental(desafio, habilidade):
    """
    Classificação didática (escala 1 a 5) inspirada no modelo desafio x habilidade
    de Csikszentmihalyi. NÃO é um instrumento psicométrico validado.
    """
    if desafio - habilidade >= 2:
        return "Ansiedade (desafio muito acima da habilidade)"
    if habilidade - desafio >= 2:
        return "Tédio (habilidade muito acima do desafio)"
    if desafio >= 3 and habilidade >= 3:
        return "Condição favorável ao flow"
    if desafio <= 2 and habilidade <= 2:
        return "Apatia (desafio e habilidade baixos)"
    return "Intermediário"


def resumo_por_modo(tentativas):
    """Compara os modos a partir da lista de tentativas registradas."""
    t = pd.DataFrame(tentativas)
    return t.groupby("modo").agg(
        tentativas=("acertou", "size"),
        tempo_medio_s=("tempo_s", "mean"),
        taxa_acerto=("acertou", "mean"),
        clareza_media=("clareza", "mean"),
    ).round(2)
