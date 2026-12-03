# -*- coding: utf-8 -*-
"""Administracao do banco "Quem Eu Lembro?".

Rodar:
    streamlit run admin_banco.py

Faz tres coisas:
  1. AUDITORIA  - confere fotos, caminhos, traços invalidos e arquivos orfaos
  2. ADICIONAR  - envia a foto, escolhe os tracos e salva TUDO no lugar certo
  3. REMOVER    - apaga do banco e move a foto para catalogo/_lixeira (reversivel)

Regra de caminho (a mesma do banco atual):
    catalogo/<categoria plural>/<genero plural>/<slug>.jpg
"""
import io
import json
import os
import re
import shutil
import sqlite3
import unicodedata
from collections import Counter
from datetime import datetime

import streamlit as st
from PIL import Image

import motor

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "banco_semelhanca.db")
CAT = os.path.join(BASE, "catalogo")
LIXEIRA = os.path.join(CAT, "_lixeira")

CAT_PLURAL = {"celebridade": "celebridades", "personagem": "personagens"}
GEN_PLURAL = {"fem": "femininas", "masc": "masculinos"}

st.set_page_config(page_title="Admin · Quem Eu Lembro?", page_icon="🗂️", layout="wide")


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------
def sem_acento(txt):
    txt = unicodedata.normalize("NFD", str(txt or ""))
    return "".join(c for c in txt if unicodedata.category(c) != "Mn")


def slugify(nome):
    s = sem_acento(nome).lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s or "sem_nome"


def caminho_relativo(categoria, genero, slug):
    return f"catalogo/{CAT_PLURAL[categoria]}/{GEN_PLURAL[genero]}/{slug}.jpg"


def absoluto(rel):
    rel = str(rel).replace("\\", os.sep).replace("/", os.sep)
    return rel if os.path.isabs(rel) else os.path.join(BASE, rel)


def conectar():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def carregar():
    con = conectar()
    try:
        rows = [dict(r) for r in con.execute("SELECT * FROM pessoas ORDER BY nome")]
        try:
            desc = {r[0] for r in con.execute("SELECT DISTINCT pessoa_id FROM descritores")}
        except Exception:
            desc = set()
    finally:
        con.close()
    for r in rows:
        bruto = r.get("tracos")
        if isinstance(bruto, str):
            try:
                r["tracos"] = json.loads(bruto)
            except Exception:
                r["tracos"] = {}
        r["tracos"] = r.get("tracos") or {}
        r["tem_descritor"] = r["id"] in desc
    return rows


def validar_tracos(tracos):
    erros = []
    for chave, cfg in motor.TRACOS.items():
        valor = tracos.get(chave)
        if valor is None:
            erros.append(f"traço '{chave}' ausente")
        elif valor not in cfg["opcoes"]:
            erros.append(f"'{chave}' = '{valor}' não é uma opção válida")
    return erros


# ---------------------------------------------------------------------------
# gravacao
# ---------------------------------------------------------------------------
def salvar_imagem(pil, destino, lado_max=900, quadrado=False):
    img = pil.convert("RGB")
    if quadrado:
        w, h = img.size
        m = min(w, h)
        img = img.crop(((w - m) // 2, (h - m) // 2, (w - m) // 2 + m, (h - m) // 2 + m))
    if max(img.size) > lado_max:
        img.thumbnail((lado_max, lado_max), Image.LANCZOS)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    img.save(destino, "JPEG", quality=92, optimize=True)
    return img


def gravar_descritor(pessoa_id, pil):
    """Tenta gerar o descritor do motor visual. Falha aqui nao impede o cadastro."""
    try:
        import numpy as np
        import motor_visual
        vetor = np.asarray(motor_visual.descritor_de_pil(pil.convert("RGB")),
                           dtype="float32").ravel()
        metodo = getattr(motor_visual, "METODO", "hog_cor_dct")
        con = conectar()
        try:
            con.execute("DELETE FROM descritores WHERE pessoa_id=?", (pessoa_id,))
            con.execute(
                "INSERT INTO descritores (pessoa_id, metodo, dim, vetor) VALUES (?,?,?,?)",
                (pessoa_id, str(metodo), int(vetor.size), vetor.tobytes()))
            con.commit()
        finally:
            con.close()
        return True, f"{vetor.size} dimensões"
    except Exception as exc:
        return False, str(exc)


def inserir_pessoa(dados, tracos):
    con = conectar()
    try:
        cur = con.execute(
            """INSERT INTO pessoas
               (nome, categoria, genero, origem, foto, fonte, licenca, tracos, criado_em)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (dados["nome"], dados["categoria"], dados["genero"], dados["origem"],
             dados["foto"], dados["fonte"], dados["licenca"],
             json.dumps(tracos, ensure_ascii=False),
             datetime.now().isoformat(timespec="seconds")))
        con.commit()
        return cur.lastrowid
    finally:
        con.close()


def remover_pessoa(pessoa_id, foto_rel):
    con = conectar()
    try:
        con.execute("DELETE FROM descritores WHERE pessoa_id=?", (pessoa_id,))
        con.execute("DELETE FROM pessoas WHERE id=?", (pessoa_id,))
        con.commit()
    finally:
        con.close()
    origem = absoluto(foto_rel)
    if os.path.isfile(origem):
        os.makedirs(LIXEIRA, exist_ok=True)
        destino = os.path.join(LIXEIRA, f"{pessoa_id}_{os.path.basename(origem)}")
        shutil.move(origem, destino)
        return destino
    return None


# ---------------------------------------------------------------------------
# interface
# ---------------------------------------------------------------------------
st.title("🗂️ Administração do banco")
st.caption("Cadastro, auditoria e organização das imagens. "
           "Rode o app normal em outro terminal: `streamlit run app.py`.")

if not os.path.isfile(DB):
    st.error(f"Banco não encontrado: {DB}. Rode `python construir_banco.py` primeiro.")
    st.stop()

pessoas = carregar()
aba_aud,aba_add,aba_del = st.tabs(["📊 Auditoria", "➕ Adicionar pessoa", "🗑️ Remover"])

# --------------------------------------------------- auditoria
with aba_aud:
    usados = {absoluto(p["foto"]) for p in pessoas}
    sem_foto = [p for p in pessoas if not os.path.isfile(absoluto(p["foto"]))]
    invalidos = [(p, validar_tracos(p["tracos"])) for p in pessoas]
    invalidos = [(p, e) for p, e in invalidos if e]
    sem_desc = [p for p in pessoas if not p["tem_descritor"]]
    orfaos = []
    for raiz, dirs, arquivos in os.walk(CAT):
        dirs[:] = [d for d in dirs if not d.startswith("_")]
        for a in arquivos:
            if os.path.splitext(a)[1].lower() in (".jpg", ".jpeg", ".png", ".webp"):
                caminho = os.path.join(raiz, a)
                if os.path.normcase(caminho) not in {os.path.normcase(u) for u in usados}:
                    orfaos.append(caminho)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Pessoas", len(pessoas))
    c2.metric("Celebridades", sum(1 for p in pessoas if p["categoria"] == "celebridade"))
    c3.metric("Personagens", sum(1 for p in pessoas if p["categoria"] == "personagem"))
    c4.metric("Fotos faltando", len(sem_foto))
    c5.metric("Órfãs / inválidos", f"{len(orfaos)} / {len(invalidos)}")

    if sem_foto:
        st.error("⚠️ Registros sem arquivo em disco: "
                 + ", ".join(p["nome"] for p in sem_foto))
    if invalidos:
        st.error("⚠️ Traços fora do vocabulário: "
                 + "; ".join(f"{p['nome']} ({', '.join(e)})" for p, e in invalidos))
    if sem_desc:
        st.warning("Sem descritor visual (não aparecem no motor 2): "
                   + ", ".join(p["nome"] for p in sem_desc))
    if orfaos:
        st.warning("Imagens em `catalogo/` sem registro no banco: "
                   + ", ".join(os.path.relpath(o, BASE) for o in orfaos))
    if not (sem_foto or invalidos or orfaos):
        st.success("✅ Banco e catálogo estão consistentes.")

    st.subheader("Distribuição por categoria e gênero")
    contagem = Counter((p["categoria"], p["genero"]) for p in pessoas)
    st.bar_chart({f"{CAT_PLURAL.get(c, c)}/{g}": n for (c, g), n in contagem.items()})

    st.subheader("Equilíbrio dos traços")
    st.caption("Categorias com pouca gente tornam o ranking pobre. Use isto para decidir quem adicionar.")
    for chave, cfg in motor.TRACOS.items():
        dist = Counter(p["tracos"].get(chave, "(vazio)") for p in pessoas)
        linha = " · ".join(f"**{o}**: {dist.get(o, 0)}" for o in cfg["opcoes"])
        st.markdown(f"- `{chave}` — {linha}")

    st.subheader("Registros")
    st.dataframe(
        [{"nome": p["nome"], "categoria": p["categoria"], "gênero": p["genero"],
          "foto": p["foto"], "existe": os.path.isfile(absoluto(p["foto"])),
          "descritor": p["tem_descritor"]} for p in pessoas],
        hide_index=True)

# --------------------------------------------------- adicionar
with aba_add:
    st.subheader("Nova pessoa")
    st.caption("A imagem é convertida para JPG e salva automaticamente em "
               "`catalogo/<categoria>/<gênero>/<slug>.jpg`. Você não escolhe a pasta.")

    envio = st.file_uploader("Foto do rosto (JPG/PNG)", type=["jpg", "jpeg", "png", "webp"])
    pil = None
    if envio is not None:
        try:
            pil = Image.open(io.BytesIO(envio.read())).convert("RGB")
        except Exception:
            st.error("Não consegui abrir essa imagem.")

    c1, c2 = st.columns(2)
    with c1:
        nome = st.text_input("Nome", placeholder="Ex.: Ariana Grande / Rapunzel")
        categoria = st.selectbox("Categoria", list(CAT_PLURAL),
                                 format_func=lambda c: CAT_PLURAL[c].capitalize())
        genero = st.selectbox("Gênero", list(GEN_PLURAL),
                              format_func=lambda g: "Feminino" if g == "fem" else "Masculino")
        origem = st.text_input("Origem (aparece no card)",
                               placeholder="Atriz (EUA) / Enrolados (Disney, 2010)")
    with c2:
        slug = st.text_input("Slug do arquivo", value=slugify(nome) if nome else "",
                             help="Nome do arquivo .jpg. Gerado do nome, mas você pode editar.")
        slug = slugify(slug or nome)
        fonte = st.text_input("Fonte da imagem", placeholder="URL ou 'arte oficial'")
        licenca = st.text_input("Licença / crédito", value="recorte de foto pública / arte oficial")
        lado_max = st.slider("Lado máximo (px)", 400, 1600, 900, 100)
        quadrado = st.checkbox("Recortar em quadrado central", value=False,
                               help="Só use se o rosto já estiver centralizado.")

    if nome and slug:
        destino_rel = caminho_relativo(categoria, genero, slug)
        st.info(f"📁 Vai ser salvo em: `{destino_rel}`")
        if os.path.isfile(absoluto(destino_rel)):
            st.warning("Já existe um arquivo nesse caminho. Marque sobrescrever se for intencional.")
        duplicado = [p for p in pessoas if slugify(p["nome"]) == slug]
        if duplicado:
            st.warning(f"Já existe registro com esse nome: {duplicado[0]['nome']} (id {duplicado[0]['id']}).")

    st.markdown("**Traços** (use exatamente as opções — o motor compara texto)")
    tracos = {}
    cols = st.columns(3)
    for i, (chave, cfg) in enumerate(motor.TRACOS.items()):
        with cols[i % 3]:
            tracos[chave] = st.selectbox(cfg["label"], cfg["opcoes"], key=f"novo_{chave}")

    sobrescrever = st.checkbox("Sobrescrever arquivo existente", value=False)
    gerar_desc = st.checkbox("Gerar descritor do motor visual", value=True)

    if st.button("💾 Salvar no banco e no catálogo", type="primary"):
        problemas = []
        if pil is None:
            problemas.append("envie uma foto")
        if not nome.strip():
            problemas.append("informe o nome")
        if not origem.strip():
            problemas.append("informe a origem")
        problemas += validar_tracos(tracos)
        destino_rel = caminho_relativo(categoria, genero, slug)
        destino_abs = absoluto(destino_rel)
        if os.path.isfile(destino_abs) and not sobrescrever:
            problemas.append("arquivo já existe (marque sobrescrever)")

        if problemas:
            st.error("Não salvei: " + "; ".join(problemas))
        else:
            try:
                img = salvar_imagem(pil, destino_abs, lado_max, quadrado)
                dados = {"nome": nome.strip(), "categoria": categoria, "genero": genero,
                         "origem": origem.strip(), "foto": destino_rel,
                         "fonte": fonte.strip(), "licenca": licenca.strip()}
                novo_id = inserir_pessoa(dados, tracos)
                ok, msg = (False, "desligado")
                if gerar_desc:
                    ok, msg = gravar_descritor(novo_id, img)
                st.success(f"✅ {nome} cadastrada(o) com id {novo_id}.")
                st.code(destino_rel)
                st.image(img, caption="Como ficou no catálogo", width=240)
                if gerar_desc and not ok:
                    st.warning("O descritor visual não foi gerado (%s). "
                               "A pessoa já aparece no motor de traços; para o motor visual, "
                               "rode o seu `construir_banco.py`." % msg)
                st.info("Recarregue a aba de Auditoria para ver o banco atualizado.")
            except Exception as exc:
                st.error(f"Falhou ao salvar: {exc}")

# --------------------------------------------------- remover
with aba_del:
    st.subheader("Remover registro")
    st.caption("A foto não é apagada: vai para `catalogo/_lixeira/`, então dá para desfazer na mão.")
    if pessoas:
        opcoes = {f"{p['nome']} · {p['categoria']}/{p['genero']} (id {p['id']})": p for p in pessoas}
        escolha = st.selectbox("Pessoa", list(opcoes))
        alvo = opcoes[escolha]
        c1, c2 = st.columns([1, 2])
        with c1:
            caminho = absoluto(alvo["foto"])
            if os.path.isfile(caminho):
                st.image(Image.open(caminho), width=200)
        with c2:
            st.json({"id": alvo["id"], "nome": alvo["nome"], "foto": alvo["foto"],
                     "tracos": alvo["tracos"]})
        confirmar = st.checkbox(f"Confirmo remover {alvo['nome']}")
        if st.button("🗑️ Remover", disabled=not confirmar):
            try:
                destino = remover_pessoa(alvo["id"], alvo["foto"])
                st.success("Removido do banco.")
                if destino:
                    st.code("Foto movida para: " + os.path.relpath(destino, BASE))
                st.rerun()
            except Exception as exc:
                st.error(f"Falhou: {exc}")