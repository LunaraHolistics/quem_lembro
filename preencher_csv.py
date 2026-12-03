# -*- coding: utf-8 -*-
"""Preenche entrada/modelo.csv automaticamente a partir de uma tabela de sugestoes.

Uso:
    python importar_lote.py --template
    python preencher_csv.py
    python importar_lote.py --simular --atualizar
    python importar_lote.py --atualizar

So preenche linhas cujo slug (nome normalizado) esteja em SUGESTOES.
"""
import csv
import os
import re
import shutil
import unicodedata

import motor

BASE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(BASE, "entrada", "modelo.csv")
CAMPOS = ["categoria", "genero", "origem"] + list(motor.TRACOS)

SUGESTOES = {
    # ---- celebridades (mantidas para --atualizar e re-imports) ----
    "adam_sandler":       dict(categoria="celebridade", genero="masc", origem="Ator e comediante (EUA)", rosto="alongado", olhos="amendoados", pele="media", cabelo="escuro e curto", nariz="largo", sobrancelhas="grossas", labios="medios"),
    "anya_taylor_joy":    dict(categoria="celebridade", genero="fem", origem="Atriz (Reino Unido/Argentina)", rosto="oval", olhos="arredondados e grandes", pele="clara", cabelo="claro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "bruna_marquezine":   dict(categoria="celebridade", genero="fem", origem="Atriz (Brasil)", rosto="alongado", olhos="amendoados", pele="media", cabelo="escuro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "chris_hemsworth":    dict(categoria="celebridade", genero="masc", origem="Ator (Austrália)", rosto="alongado", olhos="amendoados", pele="clara", cabelo="claro e curto", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "dev_patel":          dict(categoria="celebridade", genero="masc", origem="Ator (Reino Unido)", rosto="alongado", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e curto", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "idris_elba":         dict(categoria="celebridade", genero="masc", origem="Ator (Reino Unido)", rosto="alongado", olhos="amendoados", pele="escura/morena", cabelo="escuro e curto", nariz="largo", sobrancelhas="grossas", labios="medios"),
    "jessica_alba":       dict(categoria="celebridade", genero="fem", origem="Atriz (EUA)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "john_boyega":        dict(categoria="celebridade", genero="masc", origem="Ator (Reino Unido)", rosto="redondo", olhos="arredondados e grandes", pele="escura/morena", cabelo="escuro e curto", nariz="largo", sobrancelhas="grossas", labios="medios"),
    "lupita_nyong_o":     dict(categoria="celebridade", genero="fem", origem="Atriz (Quênia/México)", rosto="oval", olhos="amendoados", pele="escura/morena", cabelo="escuro e curto", nariz="largo", sobrancelhas="grossas", labios="volumosos"),
    "michael_fassbender": dict(categoria="celebridade", genero="masc", origem="Ator (Alemanha/Irlanda)", rosto="alongado", olhos="amendoados", pele="clara", cabelo="claro e curto", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "ryan_gosling":       dict(categoria="celebridade", genero="masc", origem="Ator (Canadá)", rosto="oval", olhos="amendoados", pele="clara", cabelo="claro e curto", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "tobey_maguire":      dict(categoria="celebridade", genero="masc", origem="Ator (EUA)", rosto="redondo", olhos="amendoados", pele="clara", cabelo="escuro e curto", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "tom_holland":        dict(categoria="celebridade", genero="masc", origem="Ator (Reino Unido)", rosto="oval", olhos="amendoados", pele="clara", cabelo="escuro e curto", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "zendaya":            dict(categoria="celebridade", genero="fem", origem="Atriz e cantora (EUA)", rosto="alongado", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="volumosos"),
    "angelina_jolie":     dict(categoria="celebridade", genero="fem", origem="Atriz (EUA)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="volumosos"),
    "blake_lively":       dict(categoria="celebridade", genero="fem", origem="Atriz (EUA)", rosto="oval", olhos="amendoados", pele="clara", cabelo="claro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "brad_pitt":          dict(categoria="celebridade", genero="masc", origem="Ator (EUA)", rosto="alongado", olhos="amendoados", pele="clara", cabelo="claro e curto", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "denzel_washington":  dict(categoria="celebridade", genero="masc", origem="Ator (EUA)", rosto="alongado", olhos="amendoados", pele="escura/morena", cabelo="escuro e curto", nariz="largo", sobrancelhas="grossas", labios="medios"),
    "george_clooney":     dict(categoria="celebridade", genero="masc", origem="Ator (EUA)", rosto="alongado", olhos="amendoados", pele="clara", cabelo="escuro e curto", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "halle_berry":        dict(categoria="celebridade", genero="fem", origem="Atriz (EUA)", rosto="oval", olhos="amendoados", pele="escura/morena", cabelo="escuro e curto", nariz="medio", sobrancelhas="finas e arqueadas", labios="volumosos"),
    "javier_bardem":      dict(categoria="celebridade", genero="masc", origem="Ator (Espanha)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e curto", nariz="largo", sobrancelhas="grossas", labios="volumosos"),
    "leonardo_dicaprio":  dict(categoria="celebridade", genero="masc", origem="Ator (EUA)", rosto="alongado", olhos="amendoados", pele="clara", cabelo="claro e curto", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "mel_gibson":         dict(categoria="celebridade", genero="masc", origem="Ator e diretor (EUA/Austrália)", rosto="alongado", olhos="amendoados", pele="clara", cabelo="escuro e curto", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "nicole_kidman":      dict(categoria="celebridade", genero="fem", origem="Atriz (Austrália/EUA)", rosto="oval", olhos="amendoados", pele="clara", cabelo="claro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "rihanna":            dict(categoria="celebridade", genero="fem", origem="Cantora e empresária (Barbados)", rosto="oval", olhos="amendoados", pele="escura/morena", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="volumosos"),
    "tom_cruise":         dict(categoria="celebridade", genero="masc", origem="Ator (EUA)", rosto="alongado", olhos="amendoados", pele="media", cabelo="escuro e curto", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "viola_davis":        dict(categoria="celebridade", genero="fem", origem="Atriz (EUA)", rosto="alongado", olhos="amendoados", pele="escura/morena", cabelo="escuro e curto", nariz="largo", sobrancelhas="finas e arqueadas", labios="volumosos"),
    "will_smith":         dict(categoria="celebridade", genero="masc", origem="Ator (EUA)", rosto="alongado", olhos="amendoados", pele="escura/morena", cabelo="escuro e curto", nariz="largo", sobrancelhas="finas e arqueadas", labios="medios"),
    "antonio_fagundes":   dict(categoria="celebridade", genero="masc", origem="Ator (Brasil)", rosto="alongado", olhos="amendoados", pele="oliva/dourada", cabelo="claro e curto", nariz="largo", sobrancelhas="grossas", labios="medios"),
    # ---- personagens de animacao ----
    "rapunzel":       dict(categoria="personagem", genero="fem", origem="Enrolados (Disney, 2010)", rosto="oval", olhos="arredondados e grandes", pele="clara", cabelo="claro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "aurora":         dict(categoria="personagem", genero="fem", origem="A Bela Adormecida (Disney, 1959)", rosto="oval", olhos="arredondados e grandes", pele="clara", cabelo="claro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "cinderela":      dict(categoria="personagem", genero="fem", origem="Cinderela (Disney, 1950)", rosto="oval", olhos="arredondados e grandes", pele="clara", cabelo="claro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "branca_de_neve": dict(categoria="personagem", genero="fem", origem="Branca de Neve (Disney, 1937)", rosto="oval", olhos="arredondados e grandes", pele="clara", cabelo="escuro e curto", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "ariel":          dict(categoria="personagem", genero="fem", origem="A Pequena Sereia (Disney, 1989)", rosto="oval", olhos="arredondados e grandes", pele="clara", cabelo="claro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "anna":           dict(categoria="personagem", genero="fem", origem="Frozen (Disney, 2013)", rosto="oval", olhos="arredondados e grandes", pele="clara", cabelo="claro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "mulan":          dict(categoria="personagem", genero="fem", origem="Mulan (Disney, 1998)", rosto="oval", olhos="amendoados", pele="media", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "pocahontas":     dict(categoria="personagem", genero="fem", origem="Pocahontas (Disney, 1995)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="volumosos"),
    "tiana":          dict(categoria="personagem", genero="fem", origem="A Princesa e o Sapo (Disney, 2009)", rosto="oval", olhos="amendoados", pele="escura/morena", cabelo="escuro e curto", nariz="medio", sobrancelhas="finas e arqueadas", labios="volumosos"),
    "merida":         dict(categoria="personagem", genero="fem", origem="Valente (Pixar, 2012)", rosto="redondo", olhos="arredondados e grandes", pele="clara", cabelo="claro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "mirabel":        dict(categoria="personagem", genero="fem", origem="Encanto (Disney, 2021)", rosto="redondo", olhos="arredondados e grandes", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "isabela":        dict(categoria="personagem", genero="fem", origem="Encanto (Disney, 2021)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="fino/delicado", sobrancelhas="finas e arqueadas", labios="medios"),
    "luisa":          dict(categoria="personagem", genero="fem", origem="Encanto (Disney, 2021)", rosto="alongado", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "tarzan":         dict(categoria="personagem", genero="masc", origem="Tarzan (Disney, 1999)", rosto="alongado", olhos="amendoados", pele="media", cabelo="escuro e longo", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "gaston":         dict(categoria="personagem", genero="masc", origem="A Bela e a Fera (Disney, 1991)", rosto="alongado", olhos="amendoados", pele="clara", cabelo="escuro e curto", nariz="largo", sobrancelhas="grossas", labios="medios"),
    "principe_eric":  dict(categoria="personagem", genero="masc", origem="A Pequena Sereia (Disney, 1989)", rosto="oval", olhos="amendoados", pele="clara", cabelo="escuro e curto", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "li_shang":       dict(categoria="personagem", genero="masc", origem="Mulan (Disney, 1998)", rosto="oval", olhos="amendoados", pele="media", cabelo="escuro e curto", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "joe_gardner":    dict(categoria="personagem", genero="masc", origem="Soul (Pixar, 2020)", rosto="alongado", olhos="amendoados", pele="escura/morena", cabelo="escuro e curto", nariz="largo", sobrancelhas="grossas", labios="medios"),
    "miguel":         dict(categoria="personagem", genero="masc", origem="Viva (Pixar, 2017)", rosto="redondo", olhos="arredondados e grandes", pele="oliva/dourada", cabelo="escuro e curto", nariz="medio", sobrancelhas="grossas", labios="medios"),
    "hiro":           dict(categoria="personagem", genero="masc", origem="Operação Big Hero (Disney, 2014)", rosto="redondo", olhos="arredondados e grandes", pele="media", cabelo="escuro e curto", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "woody":          dict(categoria="personagem", genero="masc", origem="Toy Story (Pixar, 1995)", rosto="alongado", olhos="amendoados", pele="clara", cabelo="claro e curto", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
        # ---- atrizes mediterraneas/latinas/sul-asiaticas (pele oliva/dourada e escura/morena) ----
       "penelope_cruz":    dict(categoria="celebridade", genero="fem", origem="Atriz (Espanha)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "salma_hayek":      dict(categoria="celebridade", genero="fem", origem="Atriz e produtora (México)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="grossas", labios="volumosos"),
    "sofia_vergara":    dict(categoria="celebridade", genero="fem", origem="Atriz e empresária (Colômbia)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="volumosos"),
    "monica_bellucci":  dict(categoria="celebridade", genero="fem", origem="Atriz (Itália)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "zoe_saldana":      dict(categoria="celebridade", genero="fem", origem="Atriz (EUA/Rep. Dominicana)", rosto="oval", olhos="amendoados", pele="escura/morena", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "gal_gadot":        dict(categoria="celebridade", genero="fem", origem="Atriz (Israel)", rosto="alongado", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "aishwarya_rai":    dict(categoria="celebridade", genero="fem", origem="Atriz e Miss Mundo (Índia)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    "priyanka_chopra":  dict(categoria="celebridade", genero="fem", origem="Atriz (Índia)", rosto="oval", olhos="amendoados", pele="oliva/dourada", cabelo="escuro e longo", nariz="medio", sobrancelhas="finas e arqueadas", labios="medios"),
    }

def slugify(nome):
    txt = unicodedata.normalize("NFD", str(nome or ""))
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "_", txt).strip("_") or "sem_nome"


def main():
    if not os.path.isfile(CSV):
        raise SystemExit("CSV nao encontrado. Rode: python importar_lote.py --template")

    with open(CSV, encoding="utf-8-sig", newline="") as fh:
        amostra = fh.read(4096); fh.seek(0)
        try:
            delim = csv.Sniffer().sniff(amostra, delimiters=";,\t").delimiter
        except Exception:
            delim = ";"
        leitor = csv.DictReader(fh, delimiter=delim)
        campos = leitor.fieldnames
        linhas = list(leitor)

    shutil.copy2(CSV, CSV + ".bak")
    print("Backup: entrada/modelo.csv.bak\n")

    preenchidas, pendentes = [], []
    for linha in linhas:
        slug = slugify(linha.get("nome", ""))
        sug = SUGESTOES.get(slug)
        if not sug:
            pendentes.append(linha.get("nome") or "(sem nome)")
            continue
        for campo in CAMPOS:
            if campo in linha:
                linha[campo] = sug[campo]
        ruins = [c for c in motor.TRACOS if linha.get(c) not in motor.TRACOS[c]["opcoes"]]
        if ruins:
            pendentes.append(f"{linha['nome']} (traco invalido: {', '.join(ruins)})")
        else:
            preenchidas.append(linha["nome"])

    with open(CSV, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos, delimiter=";")
        w.writeheader()
        w.writerows(linhas)

    print(f"Preenchidas: {len(preenchidas)}")
    for n in preenchidas:
        print("  ok  " + n)
    if pendentes:
        print(f"\nAinda precisam de atencao manual: {len(pendentes)}")
        for n in pendentes:
            print("  ??  " + n)
    print("\nProximo passo:")
    print("  python importar_lote.py --simular --atualizar")
    print("  python importar_lote.py --atualizar")


if __name__ == "__main__":
    main()