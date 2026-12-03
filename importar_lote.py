# -*- coding: utf-8 -*-
"""Importacao em lote: CSV + pasta de imagens -> banco + catalogo.

Fluxo:
    1) python importar_lote.py --template     (gera entrada/modelo.csv com as fotos escolhidas)
    2) preencha genero, origem e os 7 tracos na planilha
    3) python importar_lote.py --simular      (valida tudo, nao grava nada)
    4) python importar_lote.py                (grava de verdade)

Colunas do CSV (aceita ; ou ,):
    nome,categoria,genero,origem,rosto,olhos,pele,cabelo,nariz,sobrancelhas,labios,arquivo,fonte,licenca

Regra de destino (automatica):
    catalogo/<celebridades|personagens>/<femininas|masculinos>/<slug>.jpg
"""
import argparse
import csv
import json
import os
import re
import shutil
import sqlite3
import sys
import unicodedata
from datetime import datetime

from PIL import Image

import motor

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "banco_semelhanca.db")
ENTRADA = os.path.join(BASE, "entrada")
CSV_PADRAO = os.path.join(ENTRADA, "modelo.csv")
ESCOLHAS = os.path.join(ENTRADA, "_escolhas.json")
CAT_PLURAL = {"celebridade": "celebridades", "personagem": "personagens"}
GEN_PLURAL = {"fem": "femininas", "masc": "masculinos"}
COLUNAS = ["nome", "categoria", "genero", "origem"] + list(motor.TRACOS) + \
          ["arquivo", "fonte", "licenca"]
EXTS = (".jpg", ".jpeg", ".png", ".webp")


def slugify(nome):
    txt = unicodedata.normalize("NFD", str(nome or ""))
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "_", txt).strip("_") or "sem_nome"


def caminho_rel(cat, gen, slug):
    return f"catalogo/{CAT_PLURAL[cat]}/{GEN_PLURAL[gen]}/{slug}.jpg"


def absoluto(rel):
    rel = str(rel).replace("\\", os.sep).replace("/", os.sep)
    return rel if os.path.isabs(rel) else os.path.join(BASE, rel)


def conectar():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def ler_escolhas():
    if os.path.isfile(ESCOLHAS):
        try:
            with open(ESCOLHAS, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return {}
    return {}


def gerar_template():
    os.makedirs(ENTRADA, exist_ok=True)
    arquivos = [f for f in sorted(os.listdir(ENTRADA))
                if os.path.splitext(f)[1].lower() in EXTS]
    escolhas = ler_escolhas()

    if os.path.isfile(CSV_PADRAO):
        backup = CSV_PADRAO + ".bak"
        shutil.copy2(CSV_PADRAO, backup)
        print(f"Backup do CSV anterior: {os.path.relpath(backup, BASE)}")

    with open(CSV_PADRAO, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(COLUNAS)
        for arq in arquivos:
            slug = os.path.splitext(arq)[0]
            info = escolhas.get(slug, {})
            w.writerow([info.get("nome", slug.replace("_", " ").title()),
                        info.get("categoria", "celebridade"),
                        "", "",                      # genero, origem  <- preencher
                        "", "", "", "", "", "", "",  # 7 tracos        <- preencher
                        arq,
                        info.get("fonte", ""), info.get("licenca", "")])

    print(f"Modelo criado: {os.path.relpath(CSV_PADRAO, BASE)}")
    print(f"{len(arquivos)} foto(s) de entrada/ listadas.")
    if not arquivos:
        print("\nNenhuma foto em entrada/ ainda.")
        print("Escolha os candidatos primeiro:")
        print("    streamlit run escolher_fotos.py --server.port 8503")
        return
    print("\nPreencha na planilha: genero, origem e os 7 tracos.")
    print("Vocabulario valido:")
    for chave, cfg in motor.TRACOS.items():
        print(f"  {chave:14s} {' | '.join(cfg['opcoes'])}")


def ler_csv(caminho):
    with open(caminho, encoding="utf-8-sig", newline="") as fh:
        amostra = fh.read(4096)
        fh.seek(0)
        try:
            delim = csv.Sniffer().sniff(amostra, delimiters=";,\t").delimiter
        except Exception:
            delim = ";"
        return list(csv.DictReader(fh, delimiter=delim))


def descritor(pessoa_id, img):
    try:
        import numpy as np
        import motor_visual
        vetor = np.asarray(motor_visual.descritor_de_pil(img.convert("RGB")),
                           dtype="float32").ravel()
        metodo = getattr(motor_visual, "METODO", "hog_cor_dct")
        con = conectar()
        try:
            con.execute("DELETE FROM descritores WHERE pessoa_id=?", (pessoa_id,))
            con.execute("INSERT INTO descritores (pessoa_id, metodo, dim, vetor) VALUES (?,?,?,?)",
                        (pessoa_id, str(metodo), int(vetor.size), vetor.tobytes()))
            con.commit()
        finally:
            con.close()
        return True
    except Exception as exc:
        print(f"     ! descritor nao gerado: {exc}")
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=CSV_PADRAO)
    ap.add_argument("--template", action="store_true")
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--atualizar", action="store_true")
    ap.add_argument("--lado-max", type=int, default=900)
    args = ap.parse_args()

    if args.template:
        gerar_template()
        return
    if not os.path.isfile(DB):
        sys.exit(f"Banco nao encontrado: {DB}")
    if not os.path.isfile(args.csv):
        sys.exit(f"CSV nao encontrado: {args.csv}\nRode: python importar_lote.py --template")

    linhas = ler_csv(args.csv)
    con = conectar()
    existentes = {slugify(r["nome"]): dict(r) for r in con.execute("SELECT * FROM pessoas")}
    con.close()

    plano, erros = [], []
    for n, linha in enumerate(linhas, start=2):
        nome = (linha.get("nome") or "").strip()
        if not nome:
            continue
        cat = (linha.get("categoria") or "").strip().lower()
        gen = (linha.get("genero") or "").strip().lower()
        if cat not in CAT_PLURAL:
            erros.append(f"linha {n} ({nome}): categoria '{cat}' (use celebridade|personagem)")
            continue
        if gen not in GEN_PLURAL:
            erros.append(f"linha {n} ({nome}): genero '{gen}' (use fem|masc)")
            continue
        tracos, ruins = {}, []
        for chave, cfg in motor.TRACOS.items():
            valor = (linha.get(chave) or "").strip()
            if valor not in cfg["opcoes"]:
                ruins.append(f"{chave}='{valor}'")
            tracos[chave] = valor
        if ruins:
            erros.append(f"linha {n} ({nome}): traco invalido -> " + ", ".join(ruins))
            continue
        arq = (linha.get("arquivo") or "").strip()
        origem_img = arq if os.path.isabs(arq) else os.path.join(ENTRADA, arq)
        if not arq or not os.path.isfile(origem_img):
            erros.append(f"linha {n} ({nome}): imagem nao encontrada '{arq}'")
            continue
        slug = slugify(nome)
        acao = "novo"
        if slug in existentes:
            if not args.atualizar:
                erros.append(f"linha {n} ({nome}): ja existe no banco (use --atualizar)")
                continue
            acao = "atualizar"
        plano.append({"nome": nome, "cat": cat, "gen": gen, "slug": slug,
                      "rel": caminho_rel(cat, gen, slug), "origem_img": origem_img,
                      "tracos": tracos, "acao": acao,
                      "origem": (linha.get("origem") or "").strip(),
                      "fonte": (linha.get("fonte") or "").strip(),
                      "licenca": (linha.get("licenca") or "").strip(),
                      "id": existentes.get(slug, {}).get("id")})

    print(f"\n{len(linhas)} linha(s) lidas · {len(plano)} prontas · {len(erros)} com problema")
    print("-" * 72)
    for p in plano:
        print(f"  [{p['acao']:9s}] {p['nome']:24s} -> {p['rel']}")
    for e in erros:
        print("  ERRO " + e)

    if args.simular:
        print("\n(simulacao — nada foi gravado)")
        return
    if erros:
        print("\nCorrija os erros acima antes de importar. Nada foi gravado.")
        return
    if not plano:
        print("\nNada para importar.")
        return

    feitos = 0
    for p in plano:
        destino = absoluto(p["rel"])
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        img = Image.open(p["origem_img"]).convert("RGB")
        if max(img.size) > args.lado_max:
            img.thumbnail((args.lado_max, args.lado_max), Image.LANCZOS)
        img.save(destino, "JPEG", quality=92, optimize=True)

        con = conectar()
        try:
            if p["acao"] == "atualizar":
                con.execute("""UPDATE pessoas SET nome=?,categoria=?,genero=?,origem=?,
                               foto=?,fonte=?,licenca=?,tracos=? WHERE id=?""",
                            (p["nome"], p["cat"], p["gen"], p["origem"], p["rel"],
                             p["fonte"], p["licenca"],
                             json.dumps(p["tracos"], ensure_ascii=False), p["id"]))
                pid = p["id"]
            else:
                cur = con.execute("""INSERT INTO pessoas
                    (nome,categoria,genero,origem,foto,fonte,licenca,tracos,criado_em)
                    VALUES (?,?,?,?,?,?,?,?,?)""",
                    (p["nome"], p["cat"], p["gen"], p["origem"], p["rel"],
                     p["fonte"], p["licenca"], json.dumps(p["tracos"], ensure_ascii=False),
                     datetime.now().isoformat(timespec="seconds")))
                pid = cur.lastrowid
            con.commit()
        finally:
            con.close()
        descritor(pid, img)
        feitos += 1
        print(f"  ok  {p['nome']}")

    print("-" * 72)
    print(f"{feitos} registro(s) gravados.")
    con = conectar()
    total = con.execute("SELECT COUNT(*) FROM pessoas").fetchone()[0]
    faltando = [r["nome"] for r in con.execute("SELECT nome,foto FROM pessoas")
                if not os.path.isfile(absoluto(r["foto"]))]
    con.close()
    print(f"Banco agora: {total} pessoas · {len(faltando)} foto(s) faltando")
    for nome in faltando:
        print("  falta: " + nome)


if __name__ == "__main__":
    main()