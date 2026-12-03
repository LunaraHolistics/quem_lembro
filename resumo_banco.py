# -*- coding: utf-8 -*-
"""Resumo do banco: quantos rostos, equilibrio de tracos, dados ausentes."""
import json
import os
import sqlite3
from collections import Counter

import motor

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "banco_semelhanca.db")

CAT_PLURAL = {"celebridade": "celebridades", "personagem": "personagens"}
GEN_PLURAL = {"fem": "femininas", "masc": "masculinos"}


def carregar():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute("SELECT * FROM pessoas ORDER BY nome")]
    con.close()
    for r in rows:
        t = r.get("tracos")
        if isinstance(t, str):
            try:
                t = json.loads(t)
            except Exception:
                t = {}
        r["tracos"] = t or {}
    return rows


def main():
    if not os.path.isfile(DB):
        print("Banco nao encontrado:", DB)
        return
    pessoas = carregar()

    print("=" * 60)
    print(f"Total: {len(pessoas)} pessoas")
    por_cat = Counter(p["categoria"] for p in pessoas)
    por_gen = Counter(p["genero"] for p in pessoas)
    print(f"  Celebridades: {por_cat.get('celebridade', 0)}")
    print(f"  Personagens : {por_cat.get('personagem', 0)}")
    print(f"  Feminino    : {por_gen.get('fem', 0)}")
    print(f"  Masculino   : {por_gen.get('masc', 0)}")
    print("=" * 60)
    print("Equilibrio dos tracos:")
    for chave, cfg in motor.TRACOS.items():
        dist = Counter(p["tracos"].get(chave) for p in pessoas)
        vazios = dist.pop(None, 0) + dist.pop("", 0)
        print(f"\n  {cfg['label']}  ({chave}):")
        for opcao in cfg["opcoes"]:
            n = dist.get(opcao, 0)
            barra = "#" * n + "." * (10 - min(n, 10))
            print(f"    {opcao:24s} {n:3d}  {barra}")
        if vazios:
            print(f"    (vazio)                 {vazios:3d}")
    print("=" * 60)


if __name__ == "__main__":
    main()