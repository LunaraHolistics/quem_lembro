# -*- coding: utf-8 -*-
"""Mostra o perfil demo, os traços/pesos e os traços de cada pessoa do banco."""
import banco
import motor
import motor_detalhe

print("=" * 70)
print("PERFIL_DEMO:", getattr(motor, "PERFIL_DEMO", None))
print("Constantes em motor.py:", [a for a in dir(motor) if a.isupper()])
print("=" * 70)
for chave, cfg in motor_detalhe.config_tracos().items():
    print("%-14s peso=%-5s opcoes=%s" % (chave, cfg["peso"], cfg["opcoes"]))

print("=" * 70)
conn = banco.conectar()
try:
    pessoas = banco.listar_pessoas(conn)
finally:
    conn.close()

for p in pessoas:
    print("%-22s %-12s %-5s %s" % (p.get("nome"), p.get("categoria"),
                                   p.get("genero"),
                                   motor_detalhe.parse_tracos(p.get("tracos"))))

print("=" * 70)
perfil = dict(getattr(motor, "PERFIL_DEMO", {}))
print("Comparando o PERFIL_DEMO com cada pessoa (ordenado por traços iguais):")
for aba, cat in (("celebridades", "celebridade"), ("personagens", "personagem")):
    print("\n--", aba)
    rank = motor_detalhe.ranquear_detalhado(perfil, pessoas, categoria=cat)
    for i, (p, score, comp) in enumerate(rank, start=1):
        print("%2d. %-22s iguais=%d  ~%d%%  | %s"
              % (i, p.get("nome"), comp["n_iguais"], round(score),
                 motor_detalhe.justificativa(comp)))