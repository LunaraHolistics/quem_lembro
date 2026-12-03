# -*- coding: utf-8 -*-
"""Confere se cada foto registrada no banco existe em disco."""
import os
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "banco_semelhanca.db")

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

tabelas = [r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table'")]
print("Tabelas encontradas:", tabelas, "\n")

ok, faltando = 0, []
for t in tabelas:
    cols = [r[1] for r in con.execute("PRAGMA table_info('%s')" % t)]
    print("== %s == colunas: %s" % (t, cols))
    if "foto" not in cols:
        continue
    for row in con.execute("SELECT * FROM '%s'" % t):
        bruto = row["foto"]
        caminho = bruto if os.path.isabs(bruto) else os.path.join(BASE, bruto)
        nome = row["nome"] if "nome" in cols else "?"
        if os.path.isfile(caminho):
            ok += 1
        else:
            faltando.append((nome, bruto))
    print()

print("-" * 60)
print("%d fotos OK  |  %d fotos FALTANDO" % (ok, len(faltando)))
for nome, caminho in faltando:
    print("  FALTA: %-22s -> %s" % (nome, caminho))
con.close()