"""Converte o .sqlite baixado da versão antiga (página única) para o banco do Flask.

Versão antiga: tabelas `perfis`, `registros_v2` e `treinos_v1`.
Versão nova: `profiles` (medidas em JSON) e `records` (um registro por item).
Os dados entram JUNTO com os que já existem: perfil com o mesmo id é atualizado,
itens antigos ganham id próprio e não apagam nada da versão nova.
"""
import json
import sqlite3
import time

TABELAS_ANTIGAS = {"perfis"}


def _linhas(con, tabela):
    """Todas as linhas da tabela como dicionário; tabela ausente = lista vazia."""
    try:
        cur = con.execute(f"SELECT * FROM {tabela}")
    except sqlite3.DatabaseError:
        return []
    colunas = [c[0] for c in cur.description]
    return [dict(zip(colunas, linha)) for linha in cur.fetchall()]


def _num(valor, padrao, tipo=float):
    try:
        return tipo(float(valor))
    except (TypeError, ValueError):
        return padrao


def _perfil(p):
    """Colunas do perfil antigo -> chaves do perfil novo (as de calculos.DEFAULT)."""
    return dict(
        weight=_num(p.get("weight"), 66.4),
        goal=_num(p.get("goal_weight"), 70.0),
        height=_num(p.get("height"), 170),
        age=_num(p.get("age"), 22, int),
        sex="Masculino" if p.get("sex") == "Masculino" else "Feminino",
        train_min=_num(p.get("train_minutes"), 0, int),
        train_days=min(7, _num(p.get("train_days"), 0, int)),
        surplus=_num(p.get("surplus"), 0),
        bedtime=p.get("bedtime") or "22:30",
        fri_no_meat=bool(_num(p.get("friday_no_red_meat"), 0, int)),
        fri_fast=bool(_num(p.get("friday_fasting_4h"), 0, int)),
        fri_start=p.get("friday_fast_start") or "08:00",
    )


def mesclar(caminho_antigo, destino):
    """Lê o arquivo antigo e grava no banco novo (conexão `destino`).

    Devolve quantos perfis, itens do dia e treinos entraram.
    """
    origem = sqlite3.connect(caminho_antigo)
    try:
        perfis = _linhas(origem, "perfis")
        registros = _linhas(origem, "registros_v2")
        treinos = _linhas(origem, "treinos_v1")
    finally:
        origem.close()

    agora = time.time()
    ids = set()
    for p in perfis:
        pid = str(p["id"])
        ids.add(pid)
        destino.execute(
            "INSERT OR REPLACE INTO profiles VALUES (?,?,?)",
            (pid, str(p.get("name") or "Perfil"), json.dumps(_perfil(p))),
        )

    n_itens = 0
    for r in registros:
        pid, dia = str(r.get("profile_id")), str(r.get("date_iso") or "")
        if pid not in ids or not dia:
            continue
        # O id antigo vem como "<perfil>::<item>".
        item = str(r["id"]).split("::", 1)[-1]
        dados = dict(
            meal=r.get("meal") or "Outros",
            desc=r.get("description") or "",
            qty=r.get("quantity") or "",
            kcal=_num(r.get("kcal"), 0),
            protein=_num(r.get("protein"), 0),
            carbs=_num(r.get("carbs"), 0),
            fat=_num(r.get("fat"), 0),
            water=_num(r.get("water"), 0),
            cafe_ml=_num(r.get("caffeine_ml"), 0),
        )
        if item == "fasting_water_400":
            # Água em jejum: mesmo id que a tela nova usa, para a caixinha vir marcada.
            rid = f"{pid}_jejum_{dia}"
            dados["id"] = f"jejum_{dia}"
        else:
            rid = f"{pid}_antigo_{item}"
        destino.execute(
            "INSERT OR REPLACE INTO records VALUES (?,?,?,?,?,?,?)",
            (rid, pid, "dieta", "refeicao", dia, json.dumps(dados), agora),
        )
        n_itens += 1

    n_treinos = 0
    for t in treinos:
        pid, dia = str(t.get("profile_id")), str(t.get("date_iso") or "")
        if pid not in ids or not dia or not _num(t.get("done"), 1, int):
            continue
        destino.execute(
            "INSERT OR REPLACE INTO records VALUES (?,?,?,?,?,?,?)",
            (f"{pid}_treino_{dia}", pid, "treino", "treino", dia,
             json.dumps(dict(done=True, note=t.get("note") or "")), agora),
        )
        n_treinos += 1

    destino.commit()
    return dict(perfis=len(perfis), itens=n_itens, treinos=n_treinos)
