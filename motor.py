# -*- coding: utf-8 -*-
"""Motor de semelhanca do app "Quem Eu Lembro?" - Motor 1: checklist.

Modelo: checklist de 7 tracos ponderados. Cada entrada do banco tem um
valor por traco; a similaridade e a soma ponderada dos acertos (1.0 =
igual, 0.4 = traco adjacente, 0.0 = diferente) normalizada para 0-100.

O catalogo vem do banco SQLite (banco.py). Se o banco ainda nao existir,
cai para catalogo_dados.py para nao quebrar o app antes da construcao.
"""
import json
import os

import banco

# ---------------------------------------------------------------------------
# Tracos, opcoes, adjacencias e pesos (soma dos pesos = 100)
# ---------------------------------------------------------------------------
TRACOS = {
    "rosto": {
        "label": "Formato do rosto",
        "opcoes": ["alongado", "oval", "redondo"],
        "adjacentes": [("alongado", "oval"), ("oval", "redondo")],
        "peso": 20,
    },
    "olhos": {
        "label": "Formato dos olhos",
        "opcoes": ["arredondados e grandes", "amendoados"],
        "adjacentes": [],
        "peso": 20,
    },
    "pele": {
        "label": "Tom de pele",
        "opcoes": ["clara", "media", "oliva/dourada", "escura/morena"],
        "adjacentes": [("clara", "media"), ("media", "oliva/dourada"),
                       ("oliva/dourada", "escura/morena")],
        "peso": 12,
    },
    "cabelo": {
        "label": "Cabelo",
        "opcoes": ["escuro e longo", "escuro e curto", "claro e longo", "claro e curto"],
        "adjacentes": [("escuro e longo", "escuro e curto"),
                       ("escuro e longo", "claro e longo")],
        "peso": 20,
    },
    "nariz": {
        "label": "Nariz",
        "opcoes": ["fino/delicado", "medio", "largo"],
        "adjacentes": [("fino/delicado", "medio"), ("medio", "largo")],
        "peso": 8,
    },
    "sobrancelhas": {
        "label": "Sobrancelhas",
        "opcoes": ["finas e arqueadas", "grossas"],
        "adjacentes": [],
        "peso": 10,
    },
    "labios": {
        "label": "Labios",
        "opcoes": ["medios", "volumosos"],
        "adjacentes": [],
        "peso": 10,
    },
}

ACEITO_FULL = 1.0
ACEITO_ADJ = 0.4

_BASE = os.path.dirname(os.path.abspath(__file__))

# Perfil da modelo da foto que deu origem ao projeto (preset demo)
PERFIL_DEMO = {
    "rosto": "alongado",
    "olhos": "arredondados e grandes",
    "pele": "clara",
    "nariz": "fino/delicado",
    "sobrancelhas": "finas e arqueadas",
    "labios": "medios",
    "cabelo": "escuro e longo",
}


def _catalogo_do_banco():
    conn = banco.conectar()
    try:
        return banco.listar_pessoas(conn)
    finally:
        conn.close()


def _catalogo_fallback():
    import catalogo_dados
    saida = []
    for d in catalogo_dados.CATALOGO_DADOS:
        e = dict(d)
        e["foto"] = os.path.join(_BASE, d["foto"])
        saida.append(e)
    return saida


def catalogo():
    """Entradas do banco (ou fallback se o banco nao foi construido)."""
    if os.path.exists(banco.ARQUIVO_BANCO):
        try:
            return _catalogo_do_banco()
        except Exception:
            pass
    return _catalogo_fallback()


def _pontuar_traco(valor_usuario, valor_entrada, traco):
    if valor_usuario == valor_entrada:
        return ACEITO_FULL
    adj = TRACOS[traco]["adjacentes"]
    for a, b in adj:
        if {valor_usuario, valor_entrada} == {a, b}:
            return ACEITO_ADJ
    return 0.0


def pontuar(perfil, entrada):
    """Score 0-100 de um perfil vs uma entrada do banco."""
    soma = 0.0
    total = 0.0
    for traco, cfg in TRACOS.items():
        peso = cfg["peso"]
        total += peso
        soma += peso * _pontuar_traco(perfil.get(traco),
                                      entrada["tracos"].get(traco), traco)
    return round(100.0 * soma / total)


def ranquear(perfil, categoria=None, genero=None):
    """Lista de (entrada, score) ordenada, com filtros opcionais.

    categoria: 'celebridade' | 'personagem' | None (todos)
    genero:    'fem' | 'masc' | None (todos)
    """
    itens = [e for e in catalogo()
             if (categoria is None or e["categoria"] == categoria)
             and (genero is None or e["genero"] == genero)]
    lista = [(e, pontuar(perfil, e)) for e in itens]
    lista.sort(key=lambda par: -par[1])
    return lista
