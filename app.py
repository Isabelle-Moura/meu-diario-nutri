import os, uuid
from datetime import date, timedelta
from flask import Flask, flash, redirect, render_template, request, send_file, session, url_for
import db, calculos as C

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "troque-esta-chave")
app.teardown_appcontext(db.close)

QUICK = {  # desc, água ml, café ml eq., carbs, kcal
    "agua250": ("Água (atalho rápido)", 250, 0, 0, 0), "agua500": ("Água (garrafinha 500 ml)", 500, 0, 0, 0),
    "cafe100": ("Café coado Pilão (100 ml)", 0, 100, 0, 0), "espresso": ("Café Espresso (1 dose)", 0, 90, 0, 0),
    "energetico": ("Energético (lata 250 ml)", 0, 115, 27.5, 112)}

MODULOS = {  # cada módulo novo = só configuração
    "estudos": dict(titulo="📚 Estudos", kinds=[
        ("livro", "Livro atual", [("titulo", "Título", "text"), ("autor", "Autor", "text"),
                                  ("pagina_atual", "Página atual", "number"), ("total_paginas", "Total de páginas", "number"),
                                  ("aprendizado", "O que aprendi", "textarea")]),
        ("idioma", "Idioma", [("idioma", "Idioma (ex.: Inglês)", "text"), ("minutos", "Minutos estudados", "number"),
                              ("palavras", "Palavras novas", "textarea")])]),
    "fe": dict(titulo="✝️ Fé", kinds=[
        ("oracao", "Orações do dia", [("terco", "Terço", "checkbox"), ("liturgia", "Liturgia das Horas", "checkbox"),
                                      ("missa", "Missa", "checkbox")]),
        ("leitura", "Evangelho / Leitura", [("passagem", "Passagem (ex.: Lc 1,26-38)", "text"), ("reflexao", "Reflexão", "textarea")]),
        ("intencao", "Intenção", [("texto", "Intenção", "textarea")])]),
    "hobbies": dict(titulo="🎨 Hobbies", kinds=[
        ("sessao", "Sessão", [("hobby", "Hobby", "text"), ("minutos", "Minutos", "number"), ("nota", "Anotação", "textarea")])])}

# ---------- helpers ----------
def hoje(): return date.today().isoformat()

def perfil():
    ps = db.profiles()
    if not ps:
        db.save_profile("profile_main", "Meu Perfil", C.DEFAULT); ps = db.profiles()
    p = next((x for x in ps if x["id"] == session.get("pid")), ps[0])
    return {**C.DEFAULT, **p["data"], "id": p["id"], "name": p["name"]}

def dia_sel():
    d = request.values.get("d") or hoje()
    try: date.fromisoformat(d); return d
    except ValueError: return hoje()

def volta(endpoint="dieta", **kw): return redirect(url_for(endpoint, **kw))

@app.context_processor
def globais():
    return dict(perfil=perfil(), perfis=db.profiles(), hoje=hoje(),
                abas=[("dieta", "🌸 Dieta & Treino", url_for("dieta")), ("perfil", "🌿 Perfil & Metas", url_for("perfil_page")),
                      ("historico", "✨ Histórico", url_for("historico"))] +
                     [(k, v["titulo"], url_for("modulo", mod=k)) for k, v in MODULOS.items()])

@app.template_filter("br")
def br(v, dec=0):
    return f"{float(v or 0):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")

@app.template_filter("dbr")
def dbr(iso): return "/".join(reversed(iso.split("-")))

# ---------- Dieta & Treino ----------
@app.route("/")
def home(): return volta()

@app.route("/dieta")
def dieta():
    p, d = perfil(), dia_sel()
    m = C.metas(p)
    por_dia = {}
    for r in db.records(p["id"], "dieta"): por_dia.setdefault(r["date"], []).append({**r["data"], "id": r["id"]})
    treinos = {r["date"]: r["data"] for r in db.records(p["id"], "treino")}
    items = por_dia.get(d, [])
    t = C.totais(items)
    ref = date.fromisoformat(d)
    oks = {date.fromisoformat(k) for k, v in por_dia.items() if C.dia_ok(v, m)}
    tr = {date.fromisoformat(k) for k, v in treinos.items() if v.get("done")}
    domingo = ref - timedelta(days=(ref.weekday() + 1) % 7)
    corte = C.limite_cafe(p["bedtime"])
    barras = []
    for titulo, cur, alvo, un, dec, limite in [
            ("🔥 Calorias", t["kcal"], m["kcal"], "kcal", 0, 0), ("🥩 Proteínas", t["protein"], m["prot"], "g", 1, 0),
            ("🍚 Carboidratos", t["carbs"], m["carb"], "g", 1, 0), ("🥑 Gorduras", t["fat"], m["gord"], "g", 1, 0),
            ("💧 Água", t["water"], m["agua"], "ml", 0, 0), ("☕ Café / Cafeína", t["cafe_ml"], m["cafe"], "ml", 0, 1)]:
        dif = alvo - cur
        barras.append(dict(titulo=titulo, cur=cur, alvo=alvo, un=un, dec=dec, limite=limite, estourou=limite and dif < 0,
                           pct=min(100, round(cur / alvo * 100)) if alvo else 0, dif=abs(dif), falta=dif > 0))
    grupos = {}
    for i in items: grupos.setdefault(i.get("meal", "Outros"), []).append(i)
    ordem = ["Café da Manhã", "Almoço", "Lanche", "Jantar", "Ceia", "Hidratação"]
    refeicoes = [(n, grupos[n], C.totais(grupos[n])) for n in ordem + [g for g in grupos if g not in ordem] if n in grupos]
    sexta = ref.weekday() == 4 and (p["fri_no_meat"] or p["fri_fast"])
    return render_template("dieta.html", aba="dieta", d=d, m=m, barras=barras, refeicoes=refeicoes, n_itens=len(items),
                           treino=treinos.get(d), jejum=any(i["id"] == f"jejum_{d}" for i in items),
                           dieta_atual=C.seq_atual(oks, ref), dieta_rec=C.seq_recorde(oks), dieta_ok=ref in oks,
                           treino_atual=C.seq_atual(tr, ref), treino_rec=C.seq_recorde(tr),
                           treino_semana=sum(1 for i in range(7) if domingo + timedelta(days=i) in tr),
                           corte=corte, passou=d == hoje() and __import__("datetime").datetime.now().strftime("%H:%M") > corte,
                           sexta=sexta, fim_jejum=C.mais_4h(p["fri_start"]), anterior=(ref - timedelta(days=1)).isoformat(),
                           proximo=(ref + timedelta(days=1)).isoformat(),
                           prox_sexta=(ref + timedelta(days=(4 - ref.weekday()) % 7 or 7)).isoformat())

def _f(n): 
    try: return max(0.0, float(request.form.get(n) or 0))
    except ValueError: return 0.0

@app.post("/dieta/add")
def dieta_add():
    p, d = perfil(), request.form.get("date") or dia_sel()
    desc = request.form.get("desc", "").strip()
    if not desc: flash("Informe o nome do alimento ou bebida.", "err"); return volta(d=d)
    if date.fromisoformat(d).weekday() == 4 and p["fri_no_meat"] and C.carne_sexta(desc):
        flash("🌿 Lembrete de sexta: este item parece conter carne vermelha ou frango.", "info")
    db.save_record(p["id"], "dieta", "refeicao", d, dict(
        meal=request.form.get("meal", "Lanche"), desc=desc, qty=request.form.get("qty", ""), kcal=_f("kcal"),
        protein=_f("protein"), carbs=_f("carbs"), fat=_f("fat"), water=_f("water"), cafe_ml=_f("cafe_ml")))
    flash(f'✨ "{desc}" salvo!'); return volta(d=d)

@app.post("/dieta/rapido/<tipo>")
def dieta_rapido(tipo):
    p, d = perfil(), dia_sel()
    desc, agua, cafe, carb, kcal = QUICK[tipo]
    db.save_record(p["id"], "dieta", "refeicao", d, dict(meal="Hidratação", desc=desc, qty=f"{agua or cafe} ml",
                   kcal=kcal, protein=0, carbs=carb, fat=0, water=agua, cafe_ml=cafe))
    flash(f"+ {desc} registrado!"); return volta(d=d)

@app.post("/dieta/jejum")
def dieta_jejum():
    p, d = perfil(), dia_sel(); rid = f"{p['id']}_jejum_{d}"
    if any(r["id"] == rid for r in db.records(p["id"], "dieta", d)): db.delete_record(rid); flash("Água em jejum desmarcada.", "info")
    else:
        db.save_record(p["id"], "dieta", "refeicao", d, dict(id=f"jejum_{d}", meal="Hidratação", desc="Água em jejum ao acordar",
                       qty="400 ml", kcal=0, protein=0, carbs=0, fat=0, water=400, cafe_ml=0), rid=rid)
        flash("💧 +400 ml em jejum!")
    return volta(d=d)

@app.post("/dieta/treino")
def dieta_treino():
    p, d = perfil(), dia_sel(); rid = f"{p['id']}_treino_{d}"
    if request.form.get("feito") == "1": db.delete_record(rid); flash("Treino desmarcado.", "info")
    else:
        db.save_record(p["id"], "treino", "treino", d, dict(done=True, note=request.form.get("note", "").strip() or f"Treino ({p['train_min']} min)"), rid=rid)
        flash("💪 Treino concluído! Ofensiva atualizada.")
    return volta(d=d)

@app.post("/apagar/<rid>")
def apagar(rid):
    db.delete_record(rid); flash("Item removido.", "info"); return redirect(request.form.get("volta") or url_for("dieta"))

@app.post("/dieta/limpar")
def dieta_limpar():
    d = dia_sel(); db.clear_day(perfil()["id"], "dieta", d); flash("Dia limpo.", "info"); return volta(d=d)

# ---------- Perfil ----------
@app.post("/trocar")
def trocar():
    session["pid"] = request.form["pid"]; return redirect(request.referrer or url_for("dieta"))

@app.route("/perfil", methods=["GET", "POST"])
def perfil_page():
    p = perfil()
    if request.method == "POST":
        f = request.form
        dados = dict(weight=float(f["weight"]), goal=float(f["goal"]), height=float(f["height"]), age=int(f["age"]),
                     sex=f["sex"], train_min=int(f["train_min"]), train_days=int(f["train_days"]), surplus=float(f["surplus"]),
                     bedtime=f["bedtime"], fri_no_meat="fri_no_meat" in f, fri_fast="fri_fast" in f, fri_start=f["fri_start"])
        db.save_profile(p["id"], f["name"].strip() or "Meu Perfil", dados); flash("✨ Perfil salvo e metas recalculadas!")
        return redirect(url_for("perfil_page"))
    return render_template("perfil.html", aba="perfil", m=C.metas(p), corte=C.limite_cafe(p["bedtime"]), fim=C.mais_4h(p["fri_start"]))

@app.post("/perfil/novo")
def perfil_novo():
    pid = f"profile_{uuid.uuid4().hex[:8]}"
    db.save_profile(pid, request.form["name"].strip() or "Novo", {**C.DEFAULT, "weight": 60.0, "goal": 62.0, "height": 165, "age": 20})
    session["pid"] = pid; flash("👩‍👧‍👧 Perfil criado! Ajuste as medidas abaixo."); return redirect(url_for("perfil_page"))

@app.post("/perfil/excluir")
def perfil_excluir():
    if len(db.profiles()) > 1: db.delete_profile(perfil()["id"]); session.pop("pid", None); flash("Perfil excluído.", "info")
    return redirect(url_for("perfil_page"))

# ---------- Histórico, módulos, backup ----------
@app.route("/historico")
def historico():
    p = perfil(); m = C.metas(p); por_dia = {}
    for r in db.records(p["id"], "dieta"): por_dia.setdefault(r["date"], []).append(r["data"])
    treinos = {r["date"]: r["data"] for r in db.records(p["id"], "treino")}
    dias = [dict(d=d, t=C.totais(por_dia.get(d, [])), ok=C.dia_ok(por_dia.get(d, []), m), treino=treinos.get(d))
            for d in sorted(set(por_dia) | set(treinos), reverse=True)]
    return render_template("historico.html", aba="historico", dias=dias, m=m)

@app.route("/m/<mod>")
def modulo(mod):
    cfg = MODULOS[mod]
    return render_template("modulo.html", aba=mod, mod=mod, cfg=cfg, registros=db.records(perfil()["id"], mod))

@app.post("/m/<mod>/<kind>")
def modulo_add(mod, kind):
    campos = next(k[2] for k in MODULOS[mod]["kinds"] if k[0] == kind)
    dados = {n: ("sim" if t == "checkbox" and n in request.form else request.form.get(n, "").strip()) for n, _, t in campos}
    db.save_record(perfil()["id"], mod, kind, request.form.get("date") or hoje(), dados)
    flash("✨ Salvo!"); return redirect(url_for("modulo", mod=mod))

@app.route("/backup.sqlite")
def backup(): return send_file(db.PATH, as_attachment=True, download_name=f"diario_{hoje()}.sqlite")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
