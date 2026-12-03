# -*- coding: utf-8 -*-
"""Banco de dados do app "Quem Eu Lembro?" (SQLite) - Fase 2.

Guarda junto com o app um arquivo unico (banco_semelhanca.db) com:
  - pessoas/personagens (nome, categoria, genero, origem, foto, fonte)
  - descritores visuais pre-calculados (um vetor por pessoa)
  - tracos do checklist (JSON) usados pelo motor 1

O banco substitui a lista estatica do motor: adicionar alguem novo ao
banco e suficiente para a pessoa aparecer nos dois motores.
"""
import json
import os
import sqlite3

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
ARQUIVO_BANCO = os.path.join(BASE, "banco_semelhanca.db")

METODO_PADRAO = "visual_v1"   # descritor do motor_visual.py

SCHEMA = """
CREATE TABLE IF NOT EXISTS pessoas (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nome       TEXT NOT NULL UNIQUE,
    categoria  TEXT NOT NULL CHECK (categoria IN ('celebridade', 'personagem')),
    genero     TEXT NOT NULL CHECK (genero IN ('fem', 'masc')),
    origem     TEXT DEFAULT '',
    foto       TEXT NOT NULL,
    fonte      TEXT DEFAULT '',
    licenca    TEXT DEFAULT 'uso particular/demonstracao',
    tracos     TEXT DEFAULT '{}',
    criado_em  TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS descritores (
    pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE,
    metodo    TEXT NOT NULL,
    dim       INTEGER NOT NULL,
    vetor     BLOB NOT NULL,
    PRIMARY KEY (pessoa_id, metodo)
);
"""


def conectar(caminho=ARQUIVO_BANCO):
    conn = sqlite3.connect("file:" + CAMINHO_DO_DB + "?mode=ro", uri=True)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def criar_tabelas(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def upsert_pessoa(conn, dados):
    """Insere ou atualiza uma pessoa; devolve o id."""
    cur = conn.execute(
        "SELECT id FROM pessoas WHERE nome = ?", (dados["nome"],))
    linha = cur.fetchone()
    campos = (dados["categoria"], dados["genero"], dados.get("origem", ""),
              dados["foto"], dados.get("fonte", ""),
              dados.get("licenca", "uso particular/demonstracao"),
              json.dumps(dados.get("tracos", {}), ensure_ascii=False))
    if linha:
        conn.execute(
            "UPDATE pessoas SET categoria=?, genero=?, origem=?, foto=?, "
            "fonte=?, licenca=?, tracos=? WHERE id=?",
            campos + (linha[0],))
        conn.commit()
        return linha[0]
    cur = conn.execute(
        "INSERT INTO pessoas (nome, categoria, genero, origem, foto, fonte, "
        "licenca, tracos) VALUES (?,?,?,?,?,?,?,?)",
        (dados["nome"],) + campos)
    conn.commit()
    return cur.lastrowid


def salvar_descritor(conn, pessoa_id, vetor, metodo=METODO_PADRAO):
    vetor = np.asarray(vetor, dtype=np.float32)
    conn.execute(
        "INSERT OR REPLACE INTO descritores (pessoa_id, metodo, dim, vetor) "
        "VALUES (?,?,?,?)",
        (pessoa_id, metodo, int(vetor.size), vetor.tobytes()))
    conn.commit()


def listar_pessoas(conn, categoria=None, genero=None, metodo=METODO_PADRAO):
    """Lista pessoas (com descritor, quando existir) filtrando por
    categoria ('celebridade'/'personagem') e genero ('fem'/'masc')."""
    sql = ("SELECT id, nome, categoria, genero, origem, foto, fonte, tracos, "
           "d.vetor FROM pessoas p "
           "LEFT JOIN descritores d ON d.pessoa_id = p.id AND d.metodo = ?")
    cond, params = [], [metodo]
    if categoria:
        cond.append("p.categoria = ?")
        params.append(categoria)
    if genero:
        cond.append("p.genero = ?")
        params.append(genero)
    if cond:
        sql += " WHERE " + " AND ".join(cond)
    sql += " ORDER BY p.nome"
    saida = []
    for (pid, nome, cat, gen, origem, foto, fonte, tracos, vetor) in \
            conn.execute(sql, params):
        entrada = {
            "id": pid, "nome": nome, "categoria": cat, "genero": gen,
            "origem": origem,
            "foto": os.path.join(BASE, foto) if not os.path.isabs(foto) else foto,
            "fonte": fonte,
            "tracos": json.loads(tracos or "{}"),
        }
        if vetor is not None:
            entrada["descritor"] = np.frombuffer(vetor, dtype=np.float32)
        saida.append(entrada)
    return saida


def estatisticas(conn):
    q = conn.execute(
        "SELECT categoria, genero, COUNT(*) FROM pessoas "
        "GROUP BY categoria, genero")
    return {"%s_%s" % (cat, gen): n for cat, gen, n in q}


if __name__ == "__main__":
    if os.path.exists(ARQUIVO_BANCO):
        conn = conectar()
        print("banco:", ARQUIVO_BANCO)
        print("pessoas:", estatisticas(conn))
    else:
        print("banco ainda nao existe - rode construir_banco.py")
