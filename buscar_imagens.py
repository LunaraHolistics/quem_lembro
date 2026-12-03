# -*- coding: utf-8 -*-
"""Busca candidatos de imagem na Wikimedia Commons (API oficial, sem chave).

Nao cadastra nada no banco. Baixa candidatos + metadados de licenca para
voce revisar e escolher o melhor enquadramento (de frente).

Uso:
    python buscar_imagens.py --lista nomes.txt
    python buscar_imagens.py "Zendaya" "Rapunzel" --por-nome 6

Saida:
    entrada/_candidatos/<slug>/01.jpg ... + meta.json

Depois: copie a escolhida para entrada/<slug>.jpg
"""
import argparse
import json
import os
import re
import sys
import time
import unicodedata

import requests

BASE = os.path.dirname(os.path.abspath(__file__))
DESTINO = os.path.join(BASE, "entrada", "_candidatos")
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "QuemEuLembro/1.0 (app local de comparacao de tracos)"}
LARGURA = 900


def slugify(nome):
    txt = unicodedata.normalize("NFD", str(nome or ""))
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "_", txt).strip("_") or "sem_nome"


def buscar(termo, limite):
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"filetype:bitmap {termo}",
        "gsrnamespace": "6", "gsrlimit": str(limite),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": str(LARGURA),
    }
    r = requests.get(API, params=params, headers=HEADERS, timeout=30)
    r.raise_for_status()
    paginas = (r.json().get("query") or {}).get("pages") or {}
    saida = []
    for p in paginas.values():
        infos = p.get("imageinfo") or []
        if not infos:
            continue
        i = infos[0]
        if i.get("mime") not in ("image/jpeg", "image/png"):
            continue
        if min(i.get("width", 0), i.get("height", 0)) < 300:
            continue
        meta = i.get("extmetadata") or {}

        def campo(k):
            v = (meta.get(k) or {}).get("value", "")
            return re.sub(r"<[^>]+>", "", str(v)).strip()

        saida.append({
            "titulo": p.get("title", ""),
            "url": i.get("thumburl") or i.get("url"),
            "largura": i.get("width"), "altura": i.get("height"),
            "licenca": campo("LicenseShortName") or "verificar",
            "autor": campo("Artist") or "verificar",
            "pagina": i.get("descriptionurl", ""),
        })
    saida.sort(key=lambda x: -(x["largura"] or 0) * (x["altura"] or 0))
    return saida


def baixar(termo, limite):
    slug = slugify(termo)
    pasta = os.path.join(DESTINO, slug)
    try:
        itens = buscar(termo, limite)
    except Exception as exc:
        print(f"  ! busca falhou para '{termo}': {exc}")
        return 0
    if not itens:
        print(f"  ! nada no Commons para '{termo}' (normal para personagens de animacao)")
        return 0
    os.makedirs(pasta, exist_ok=True)
    salvos = 0
    for n, item in enumerate(itens, start=1):
        try:
            r = requests.get(item["url"], headers=HEADERS, timeout=40)
            r.raise_for_status()
            ext = ".png" if item["url"].lower().endswith(".png") else ".jpg"
            caminho = os.path.join(pasta, f"{n:02d}{ext}")
            with open(caminho, "wb") as fh:
                fh.write(r.content)
            item["arquivo"] = os.path.basename(caminho)
            salvos += 1
            print(f"  {n:02d}  {item['largura']}x{item['altura']}  {item['licenca']}")
        except Exception as exc:
            print(f"  ! download falhou: {exc}")
        time.sleep(0.4)
    with open(os.path.join(pasta, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump({"termo": termo, "itens": itens}, fh, ensure_ascii=False, indent=2)
    print(f"  -> {salvos} candidato(s) em entrada/_candidatos/{slug}/")
    return salvos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nomes", nargs="*", help="nomes para buscar")
    ap.add_argument("--lista", help="arquivo .txt com um nome por linha")
    ap.add_argument("--por-nome", type=int, default=5)
    args = ap.parse_args()

    nomes = list(args.nomes)
    if args.lista:
        with open(args.lista, encoding="utf-8") as fh:
            nomes += [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    if not nomes:
        sys.exit("Informe nomes ou use --lista nomes.txt")

    print(f"Buscando {len(nomes)} nome(s) na Wikimedia Commons...\n")
    total = 0
    for nome in nomes:
        print(f"[{nome}]")
        total += baixar(nome, args.por_nome)
        time.sleep(0.6)
    print(f"\n{total} imagem(ns) baixada(s).")
    print("Abra entrada/_candidatos/, escolha a melhor de frente e copie para entrada/<slug>.jpg")
    print("A licenca e o autor de cada uma estao em meta.json — use no CSV.")


if __name__ == "__main__":
    main()