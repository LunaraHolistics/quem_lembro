# -*- coding: utf-8 -*-
"""Organiza as fotos do catalogo conforme os caminhos registrados no banco.

Uso:
    python organizar_catalogo.py            # simulacao: so mostra o que faria
    python organizar_catalogo.py --aplicar  # cria as pastas e move os arquivos

O banco (banco_semelhanca.db) e a fonte da verdade: o campo `foto` de cada
pessoa diz ONDE o arquivo deve estar. Se a imagem estiver em outra pasta do
catalogo, o script move para o lugar certo. Nada e apagado, nada e sobrescrito
e o banco NAO e alterado.
"""
import argparse
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "banco_semelhanca.db")
CATALOGO = os.path.join(BASE, "catalogo")
EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def caminho_abs(rel):
    """Converte o caminho do banco em caminho absoluto com separadores do SO."""
    rel = str(rel).replace("\\", os.sep).replace("/", os.sep)
    return rel if os.path.isabs(rel) else os.path.join(BASE, rel)


def indexar_arquivos():
    """nome-do-arquivo (minusculo) -> [caminhos absolutos encontrados]"""
    idx = {}
    for raiz, _dirs, arquivos in os.walk(CATALOGO):
        for nome in arquivos:
            if os.path.splitext(nome)[1].lower() in EXTS:
                idx.setdefault(nome.lower(), []).append(os.path.join(raiz, nome))
    return idx


def main():
    ap = argparse.ArgumentParser(description="Organiza o catalogo pelo banco.")
    ap.add_argument("--aplicar", action="store_true",
                    help="executa as movimentacoes (sem esta flag, apenas simula)")
    args = ap.parse_args()

    if not os.path.isfile(DB):
        sys.exit("Banco nao encontrado: %s\nRode primeiro: python construir_banco.py" % DB)
    if not os.path.isdir(CATALOGO):
        sys.exit("Pasta nao encontrada: %s" % CATALOGO)

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    pessoas = con.execute("SELECT id, nome, foto FROM pessoas ORDER BY id").fetchall()
    con.close()

    idx = indexar_arquivos()
    no_lugar, mover, problemas = 0, [], []

    for p in pessoas:
        alvo = caminho_abs(p["foto"])
        if os.path.isfile(alvo):
            no_lugar += 1
            continue
        achados = [c for c in idx.get(os.path.basename(alvo).lower(), [])
                   if os.path.isfile(c)]
        if len(achados) == 1:
            mover.append((p["nome"], achados[0], alvo))
        elif len(achados) > 1:
            problemas.append((p["nome"], alvo,
                              "nome duplicado: %s" % ", ".join(os.path.relpath(c, BASE) for c in achados)))
        else:
            problemas.append((p["nome"], alvo, "arquivo nao existe em catalogo/"))

    print("Banco: %d pessoas" % len(pessoas))
    print("Ja no lugar certo : %d" % no_lugar)
    print("Para mover        : %d" % len(mover))
    print("Sem solucao       : %d" % len(problemas))
    print("-" * 70)
    for nome, de, para in mover:
        print("MOVER  %-20s %s  ->  %s" % (nome,
                                          os.path.relpath(de, BASE),
                                          os.path.relpath(para, BASE)))
    for nome, alvo, motivo in problemas:
        print("AVISO  %-20s %s  (%s)" % (nome, os.path.relpath(alvo, BASE), motivo))

    if mover and not args.aplicar:
        print("\n(simulacao - nada foi movido. Rode com --aplicar para executar)")
        return

    feitos = 0
    for nome, de, para in mover:
        os.makedirs(os.path.dirname(para), exist_ok=True)
        if os.path.exists(para):
            print("PULADO (destino ja existe): %s" % os.path.relpath(para, BASE))
            continue
        shutil.move(de, para)
        feitos += 1
    if feitos:
        print("\n%d arquivo(s) movido(s)." % feitos)

    # reconferencia
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    faltando = [r["nome"] for r in con.execute("SELECT nome, foto FROM pessoas")
                if not os.path.isfile(caminho_abs(r["foto"]))]
    total = con.execute("SELECT COUNT(*) FROM pessoas").fetchone()[0]
    con.close()
    print("-" * 70)
    print("CONFERENCIA FINAL: %d/%d fotos encontradas" % (total - len(faltando), total))
    for nome in faltando:
        print("  ainda falta: %s" % nome)
    if not faltando:
        print("Tudo certo. Pode rodar: streamlit run app.py")


if __name__ == "__main__":
    main()