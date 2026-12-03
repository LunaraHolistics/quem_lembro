# -*- coding: utf-8 -*-
"""Motor de checklist v3 - transparente, com pesos e penalidades explicitos.

Mudancas em relacao a versao anterior:
  1. Tracos com apenas 2 opcoes nao dao mais 40% de graca: diferente = 0.
     (olhos, sobrancelhas e labios somavam 40 pontos que nunca zeravam)
  2. Pele e cor de cabelo viraram criterios de compatibilidade:
       - pele a 2+ passos de distancia -> multiplica a forca por 0,50
       - cor de cabelo diferente       -> multiplica a forca por 0,70
  3. Peso extra x1,5 em pele e cabelo (ligado por padrao no app).
  4. Ordenacao padrao pela forca final: a % e decrescente, sem inversao.

Os pesos base continuam os de motor.TRACOS (rosto 20, olhos 20, cabelo 20,
pele 12, sobrancelhas 10, labios 10, nariz 8).
"""
import ast
import json
import unicodedata

import numpy as np

try:
    import motor as _motor
except Exception:
    _motor = None

PESOS_PADRAO = {"rosto": 20.0, "olhos": 20.0, "cabelo": 20.0, "pele": 12.0,
                "sobrancelhas": 10.0, "labios": 10.0, "nariz": 8.0}
FATOR_ADJACENTE = 0.4
MULT_PELE_INCOMPATIVEL = 0.50
MULT_COR_CABELO_DIFERENTE = 0.70
MULT_BOOST = 1.5

SIMBOLO = {"igual": "✔", "adjacente": "≈", "diferente": "✘", "sem dado": "–"}

PALAVRAS_CABELO = {
    "preto": [["preto"], ["negro"], ["escuro"]],
    "castanho escuro": [["castanho escuro"], ["escuro"]],
    "castanho": [["castanho"], ["marrom"], ["escuro"]],
    "louro": [["louro"], ["loiro"], ["claro"], ["dourado"]],
    "ruivo": [["ruivo"], ["vermelho"], ["acobreado"], ["cobre"]],
}
PALAVRAS_PELE = {
    "clara": [["clara"], ["branca"], ["palida"]],
    "media": [["media"], ["oliva"], ["clara"]],
    "oliva/dourada": [["oliva"], ["dourada"], ["morena"], ["media"]],
    "morena": [["morena"], ["parda"], ["oliva"], ["media"]],
    "escura": [["escura"], ["negra"], ["retinta"], ["morena"]],
}


def sem_acento(txt):
    txt = unicodedata.normalize("NFD", str(txt if txt is not None else ""))
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn")
    return txt.strip().lower().replace("_", " ").replace("-", " ")


def _chave_norm(txt):
    return sem_acento(txt).replace(" ", "").replace("/", "")


def config_tracos():
    bruto = getattr(_motor, "TRACOS", None) or {}
    cfg = {}
    for chave, item in bruto.items():
        item = item or {}
        peso = None
        for k in ("peso", "weight", "pontos", "valor"):
            if isinstance(item.get(k), (int, float)):
                peso = float(item[k])
                break
        if peso is None:
            peso = PESOS_PADRAO.get(_chave_norm(chave), 10.0)
        cfg[chave] = {"label": item.get("label") or str(chave),
                      "opcoes": list(item.get("opcoes") or []),
                      "peso": peso}
    if not cfg:
        for chave, peso in PESOS_PADRAO.items():
            cfg[chave] = {"label": chave.capitalize(), "opcoes": [], "peso": peso}
    return cfg


def parse_tracos(bruto):
    if isinstance(bruto, dict):
        return bruto
    if isinstance(bruto, (bytes, bytearray)):
        try:
            bruto = bruto.decode("utf-8")
        except Exception:
            return {}
    if isinstance(bruto, str) and bruto.strip():
        try:
            dados = json.loads(bruto)
        except Exception:
            try:
                dados = ast.literal_eval(bruto)
            except Exception:
                return {}
        return dados if isinstance(dados, dict) else {}
    return {}


def _valor(dic, chave):
    if not isinstance(dic, dict):
        return None
    if chave in dic:
        return dic[chave]
    alvo = _chave_norm(chave)
    for k, v in dic.items():
        if _chave_norm(k) == alvo:
            return v
    for k, v in dic.items():
        nk = _chave_norm(k)
        if alvo and nk and (alvo in nk or nk in alvo):
            return v
    return None


def _indice(opcoes, valor):
    if valor is None:
        return None
    alvo = sem_acento(valor)
    for i, opcao in enumerate(opcoes):
        if sem_acento(opcao) == alvo:
            return i
    return None


def _cor_do_cabelo(valor):
    texto = sem_acento(valor)
    if " e " in texto:
        return texto.split(" e ")[0].strip()
    return None


def comparar(perfil, tracos_pessoa, cfg=None, boost=True):
    cfg = cfg or config_tracos()
    tracos_pessoa = parse_tracos(tracos_pessoa)
    detalhes, penalidades = [], {}
    soma = peso_total = 0.0
    n_igual = n_adj = n_dif = n_sem = 0

    for chave, item in cfg.items():
        nc = _chave_norm(chave)
        peso = float(item["peso"])
        if boost and nc in ("pele", "cabelo"):
            peso *= MULT_BOOST
        peso_total += peso

        seu = _valor(perfil, chave)
        dele = _valor(tracos_pessoa, chave)
        opcoes = item["opcoes"]
        i, j = _indice(opcoes, seu), _indice(opcoes, dele)
        vazio = (seu is None or dele is None
                 or str(seu).strip() == "" or str(dele).strip() == "")

        if vazio:
            status, fator = "sem dado", 0.0
            n_sem += 1
        elif sem_acento(seu) == sem_acento(dele):
            status, fator = "igual", 1.0
            n_igual += 1
        elif len(opcoes) > 2 and i is not None and j is not None and abs(i - j) == 1:
            status, fator = "adjacente", FATOR_ADJACENTE
            n_adj += 1
        else:
            status, fator = "diferente", 0.0
            n_dif += 1

        if nc == "pele" and i is not None and j is not None and abs(i - j) >= 2:
            penalidades["pele incompatível"] = MULT_PELE_INCOMPATIVEL
        if nc == "cabelo":
            cor_seu, cor_dele = _cor_do_cabelo(seu), _cor_do_cabelo(dele)
            if cor_seu and cor_dele and cor_seu != cor_dele:
                penalidades["cor de cabelo diferente"] = MULT_COR_CABELO_DIFERENTE

        pontos = peso * fator
        soma += pontos
        detalhes.append({"traco": chave, "label": item["label"], "seu": seu,
                         "dele": dele, "status": status, "simbolo": SIMBOLO[status],
                         "peso": peso, "pontos": pontos})

    base = (100.0 * soma / peso_total) if peso_total else 0.0
    multiplicador = 1.0
    for fator in penalidades.values():
        multiplicador *= fator
    lista_pen = sorted(penalidades.items())
    return {"score": base * multiplicador, "score_base": base,
            "multiplicador": multiplicador, "penalidades": lista_pen,
            "n_iguais": n_igual, "n_adjacentes": n_adj,
            "n_diferentes": n_dif, "n_sem_dado": n_sem,
            "detalhes": detalhes, "peso_total": peso_total}


def lista_por_status(comp, status):
    return [d["label"] for d in comp["detalhes"] if d["status"] == status]


def texto_penalidades(comp):
    return " · ".join(f"{motivo} (×{fator:.2f})"
                      for motivo, fator in comp.get("penalidades", []))


def justificativa(comp):
    partes = []
    for status, prefixo in (("igual", "Igual em "), ("adjacente", "Parecido em "),
                            ("diferente", "Diferente em ")):
        nomes = lista_por_status(comp, status)
        if nomes:
            partes.append(prefixo + ", ".join(nomes))
    pen = texto_penalidades(comp)
    if pen:
        partes.append("Penalidade: " + pen)
    return " · ".join(partes) if partes else "Sem traços para comparar."


def ranquear_detalhado(perfil, pessoas, categoria=None, genero=None,
                       ordem="forca", boost=True, cfg=None):
    """[(pessoa, forca_final, comparacao)] ordenado e filtrado."""
    cfg = cfg or config_tracos()
    saida = []
    for p in pessoas or []:
        if categoria and p.get("categoria") != categoria:
            continue
        if genero and p.get("genero") != genero:
            continue
        comp = comparar(perfil, p.get("tracos"), cfg=cfg, boost=boost)
        saida.append((p, comp["score"], comp))

    if ordem == "tracos":
        saida.sort(key=lambda t: (-t[2]["n_iguais"], -t[2]["n_adjacentes"], -t[1],
                                  str(t[0].get("nome", ""))))
    else:
        saida.sort(key=lambda t: (-t[1], -t[2]["n_iguais"], str(t[0].get("nome", ""))))
    return saida


def tabela_markdown(ranking, cfg=None):
    cfg = cfg or config_tracos()
    labels = [item["label"] for item in cfg.values()]
    linhas = ["| # | Nome | " + " | ".join(labels) + " | Iguais | Penalidade | Força |",
              "|---|---|" + "|".join(["---"] * len(labels)) + "|---|---|---|"]
    for i, (p, score, comp) in enumerate(ranking, start=1):
        celulas = []
        for d in comp["detalhes"]:
            valor = d["dele"] if d["dele"] is not None else "—"
            celulas.append(f"{d['simbolo']} {valor}".replace("|", "/"))
        pen = texto_penalidades(comp) or "—"
        nome = str(p.get("nome", "?")).replace("|", "/")
        linhas.append(f"| {i} | {nome} | " + " | ".join(celulas)
                      + f" | {comp['n_iguais']} | {pen} | ~{score:.0f}% |")
    return "\n".join(linhas)


def resumo_regras(boost=True):
    extra = (f" Pele e cabelo têm peso ×{MULT_BOOST:.1f}." if boost else "")
    return ("Traço igual vale o peso cheio; traço vizinho vale 40% (só em escalas "
            "com 3+ opções); traço diferente vale 0." + extra +
            f" Pele incompatível multiplica a força por {MULT_PELE_INCOMPATIVEL:.2f} "
            f"e cor de cabelo diferente por {MULT_COR_CABELO_DIFERENTE:.2f}.")


# ---------------------------------------------------------------------------
# sugestao de pele e cabelo a partir da foto
# ---------------------------------------------------------------------------
def _lum(rgb):
    r, g, b = [float(x) for x in rgb]
    return 0.299 * r + 0.587 * g + 0.114 * b


def _classe_cabelo(rgb):
    l = _lum(rgb)
    r, g, b = [float(x) for x in rgb]
    mx, mn = max(r, g, b), min(r, g, b)
    sat = (mx - mn) / mx if mx > 0 else 0.0
    if l < 75:
        return "preto", l
    if l < 120:
        return "castanho escuro", l
    if l < 165:
        return "castanho", l
    if sat > 0.30 and r > g * 1.12 and r > b * 1.20:
        return "ruivo", l
    return "louro", l


def _classe_pele(rgb):
    l = _lum(rgb)
    r, g, b = [float(x) for x in rgb]
    quente = (r - b) >= 22
    if l >= 205:
        return "clara", l
    if l >= 135:
        return ("oliva/dourada" if quente else "media"), l
    return "escura", l


def _escolher_opcao(opcoes, grupos):
    norm = [(sem_acento(o), o) for o in opcoes]
    for grupo in grupos:
        for palavra in grupo:
            alvo = sem_acento(palavra)
            for no, original in norm:
                if alvo and alvo in no:
                    return original
    return None


def sugerir_tracos_da_foto(pil, cfg=None):
    """Heuristica: mediana de cor da faixa superior (cabelo) e do centro (pele).

    Retorna (sugestoes, medicoes). E um ponto de partida - confira na tela.
    """
    cfg = cfg or config_tracos()
    arr = np.asarray(pil.convert("RGB"), dtype=float)
    if arr.ndim != 3 or arr.shape[0] < 20 or arr.shape[1] < 20:
        return {}, {}
    h, w = arr.shape[:2]
    faixa = arr[0:max(1, int(h * 0.10)), int(w * 0.25):int(w * 0.75), :]
    centro = arr[int(h * 0.45):int(h * 0.70), int(w * 0.38):int(w * 0.62), :]
    if faixa.size == 0 or centro.size == 0:
        return {}, {}

    cab = np.median(faixa.reshape(-1, 3), axis=0)
    pel = np.median(centro.reshape(-1, 3), axis=0)
    classe_cab, lum_cab = _classe_cabelo(cab)
    classe_pel, lum_pel = _classe_pele(pel)

    sugestoes, medicoes = {}, {}
    for chave, item in cfg.items():
        nc = _chave_norm(chave)
        if "cabelo" in nc:
            opcao = _escolher_opcao(item["opcoes"], PALAVRAS_CABELO[classe_cab])
            if opcao is not None:
                sugestoes[chave] = opcao
            medicoes[chave] = f"{classe_cab} (luminância {lum_cab:.0f})"
        elif "pele" in nc:
            opcao = _escolher_opcao(item["opcoes"], PALAVRAS_PELE[classe_pel])
            if opcao is not None:
                sugestoes[chave] = opcao
            medicoes[chave] = f"{classe_pel} (luminância {lum_pel:.0f})"
    return sugestoes, medicoes