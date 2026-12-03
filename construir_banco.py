# -*- coding: utf-8 -*-
"""Constroi/atualiza o banco de dados do app (banco_semelhanca.db).

Uso:
    python construir_banco.py              # reconstrui do catalogo_dados.py
    python construir_banco.py add --nome "Nome" --categoria celebridade \
        --genero masc --imagem caminho/foto.jpg --origem "Ator (Pais)"
                                           # adicionar UMA pessoa nova

No modo `add`, a foto e recortada automaticamente (Haar, margem 1.75),
salva em catalogo/<categoria>s/<genero>s/<slug>.jpg e o descritor visual
e calculado e gravado no banco. Se a imagem ja for um recorte de rosto,
use --sem-recorte.
"""
import argparse
import os
import sys
import unicodedata

import cv2
import numpy as np
from PIL import Image

import banco
import motor_visual
import rostos

BASE = os.path.dirname(os.path.abspath(__file__))

TRACOS_PADRAO = {"rosto": "oval", "olhos": "amendoados", "pele": "media",
                 "nariz": "medio", "sobrancelhas": "grossas",
                 "labios": "medios", "cabelo": "escuro e curto"}

PASTA_GENERO = {"fem": "femininas", "masc": "masculinos"}


def slug(texto):
    t = unicodedata.normalize("NFKD", texto)
    t = t.encode("ascii", "ignore").decode("ascii").lower()
    return "_".join(p for p in "".join(
        ch if ch.isalnum() else " " for ch in t).split())


def reconstruir():
    import catalogo_dados
    conn = banco.conectar()
    banco.criar_tabelas(conn)
    conn.execute("DELETE FROM pessoas")   # rebuild limpo (descritores caem por CASCADE)
    conn.commit()
    for dados in catalogo_dados.CATALOGO_DADOS:
        caminho_foto = os.path.join(BASE, dados["foto"])
        if not os.path.exists(caminho_foto):
            print("  [ERRO] foto nao encontrada:", dados["foto"])
            continue
        pid = banco.upsert_pessoa(conn, dados)
        img = cv2.imread(caminho_foto)
        if img is None:
            print("  [ERRO] foto ilegivel:", dados["foto"])
            continue
        banco.salvar_descritor(conn, pid, motor_visual.descritor(img))
        print("  ok: %-20s (%s/%s)" % (dados["nome"], dados["categoria"], dados["genero"]))
    conn.close()
    resumo()


def adicionar(nome, categoria, genero, imagem, origem, sem_recorte=False):
    conn = banco.conectar()
    banco.criar_tabelas(conn)

    # 1) preparar foto do catalogo
    img = cv2.imread(imagem)
    if img is None:
        sys.exit("Erro: nao consegui abrir a imagem " + imagem)
    if sem_recorte:
        rec = cv2.resize(img, (rostos.TAM_SAIDA, rostos.TAM_SAIDA),
                         interpolation=cv2.INTER_AREA)
    else:
        rosto_pil, detectado = rostos.recortar_rosto(
            Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
        if not detectado:
            print("Aviso: rosto nao detectado - usando recorte central.")
        rec = cv2.cvtColor(np.array(rosto_pil), cv2.COLOR_RGB2BGR)

    pasta = os.path.join(BASE, "catalogo", categoria + "s",
                         PASTA_GENERO[genero])
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, slug(nome) + ".jpg")
    cv2.imwrite(destino, rec)

    # 2) registrar no banco
    dados = {"nome": nome, "categoria": categoria, "genero": genero,
             "origem": origem,
             "foto": os.path.relpath(destino, BASE).replace("\\", "/"),
             "fonte": "imagem enviada pelo usuario",
             "tracos": dict(TRACOS_PADRAO)}
    pid = banco.upsert_pessoa(conn, dados)
    banco.salvar_descritor(conn, pid, motor_visual.descritor(rec))
    conn.close()
    print("Adicionada: %s -> %s" % (nome, dados["foto"]))
    print("Tracos padrao usados no checklist - edite catalogo_dados.py ou o "
          "banco para personalizar.")
    resumo()


def resumo():
    if not os.path.exists(banco.ARQUIVO_BANCO):
        return
    conn = banco.conectar()
    print("\nBanco atual:", banco.estatisticas(conn))
    conn.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Banco do Quem Eu Lembro?")
    ap.add_argument("acao", nargs="?", default="rebuild",
                    choices=["rebuild", "add"])
    ap.add_argument("--nome")
    ap.add_argument("--categoria", choices=["celebridade", "personagem"])
    ap.add_argument("--genero", choices=["fem", "masc"])
    ap.add_argument("--imagem")
    ap.add_argument("--origem", default="")
    ap.add_argument("--sem-recorte", action="store_true")
    args = ap.parse_args()

    if args.acao == "rebuild":
        reconstruir()
    else:
        faltando = [c for c in ("nome", "categoria", "genero", "imagem")
                    if not getattr(args, c)]
        if faltando:
            sys.exit("Faltam argumentos: " + ", ".join("--" + f for f in faltando))
        adicionar(args.nome, args.categoria, args.genero, args.imagem,
                  args.origem, args.sem_recorte)
