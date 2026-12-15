"""Regras de negócio da dieta: metas, totais e ofensivas (sem Flask, fácil de testar)."""
from datetime import timedelta

DEFAULT = dict(weight=66.4, goal=70.0, height=170, age=22, sex="Feminino", train_min=30,
               train_days=5, surplus=300, bedtime="22:30", fri_no_meat=True, fri_fast=True, fri_start="08:00")

def metas(p):
    w, h, age = float(p["weight"]), float(p["height"]), int(p["age"])
    tmb = 10 * w + 6.25 * h - 5 * age + (5 if p["sex"] == "Masculino" else -161)
    d = int(p["train_days"])
    fator = 1.65 if d >= 6 else 1.5 if d >= 4 else 1.375 if d >= 2 else 1.28 if d == 1 else 1.2
    get = tmb * fator
    kcal = max(1000, round(get + float(p["surplus"])))
    prot, gord = round(w * 1.8), round(w * 0.9)
    carb = round(max(0, kcal - prot * 4 - gord * 9) / 4)
    return dict(tmb=round(tmb), gasto=round(get), fator=fator, kcal=kcal, prot=prot, carb=carb, gord=gord,
                agua=round(w * 35 + float(p["train_min"]) * 10), cafe=round(min(400, w * 6) / 0.73),
                imc=w / (h / 100) ** 2, imc_meta=float(p["goal"]) / (h / 100) ** 2)

def totais(items):
    t = dict(kcal=0, protein=0, carbs=0, fat=0, water=0, cafe_ml=0)
    for i in items:
        for k in t: t[k] += float(i.get(k) or 0)
    return t

def dia_ok(items, m):
    """≥ 85% de calorias, proteínas e água."""
    if not items: return False
    t = totais(items)
    return t["kcal"] >= m["kcal"] * .85 and t["protein"] >= m["prot"] * .85 and t["water"] >= m["agua"] * .85

def seq_atual(oks, ref):
    d = ref if ref in oks else ref - timedelta(days=1)
    n = 0
    while d in oks: n += 1; d -= timedelta(days=1)
    return n

def seq_recorde(oks):
    best = run = 0; prev = None
    for d in sorted(oks):
        run = run + 1 if prev and d - prev == timedelta(days=1) else 1
        best = max(best, run); prev = d
    return best

def limite_cafe(bedtime):
    h, m = map(int, bedtime.split(":"))
    t = (h * 60 + m - 420) % 1440
    return f"{t // 60:02d}:{t % 60:02d}"

def mais_4h(hhmm):
    h, m = map(int, hhmm.split(":"))
    t = (h * 60 + m + 240) % 1440
    return f"{t // 60:02d}:{t % 60:02d}"

PROIBIDOS = ["carne", "boi", "bovina", "picanha", "alcatra", "patinho", "acem", "musculo", "costela", "hamburguer",
             "frango", "galinha", "peito de frango", "coxa", "sobrecoxa", "strogonoff de frango", "porco", "suina",
             "bacon", "linguica", "presunto", "mortadela", "salsicha", "calabresa"]
def carne_sexta(texto):
    import unicodedata
    n = unicodedata.normalize("NFD", texto.lower()).encode("ascii", "ignore").decode()
    return any(k in n for k in PROIBIDOS)
