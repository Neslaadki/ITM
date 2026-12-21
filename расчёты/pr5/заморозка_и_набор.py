"""Расчёт гипотезы Г6 «заморозка вместо расторжения» и набора из пяти для ПР5.

Детерминированный расчёт по формуле удержания из ПР2 (п. 1.3): сохранённые клиенты
копятся и дальше уходят с тем же оттоком 3 % в месяц, первый месяц без эффекта.
Входные числа — допущения ПР2 (А21–А24) и новые А39–А41. Результат — плановый,
а не наблюдаемый. Скрипт пишет CSV в models/pr5/выход/ и печатает итоговые цифры.
Второй выход — календарь первого года и пессимистичный сценарий Г1–Г3 из выходов
модели ПР4 (раздел 1 и 3 ПР5, слайд 5 презентации).
"""

import csv
from pathlib import Path

OUT = Path(__file__).resolve().parent / "выход"

# --- База и допущения ПР2 ---------------------------------------------------
BASE_CLIENTS = 420_000      # А22: клиенты 65 сопоставимых клубов
ARPU = 1_840                # А22: руб. подписки на клиента в месяц
CHURN = 0.03                # А23: месячный отток
INVOLUNTARY = 0.0072        # А24: расторжения из-за долга, п. п. в месяц
REV_TOTAL = 16.5e9          # база: выручка РСБУ 2025
SUB_SHARE, COMP_SHARE = 0.8, 0.7   # А21: подписка и доля сопоставимых клубов
MONTHS = 12

# --- Параметры Г6 ----------------------------------------------------------
VOLUNTARY = CHURN - INVOLUNTARY     # расторжения по заявлению, п. п. в месяц
SUPPORT = 1.8e6            # сопровождение Г6 в год, как у Г2 (0,25 аналитика, 0,25 backend, связь)
Z_MONTHS = 4.0             # трудозатраты, чел.-мес. (табл. 16 ПР2)
Z_RUB = 1.2e6              # те же трудозатраты в рублях по ставкам табл. 15 ПР2
CONFIDENCE = 0.3           # величина держится на допущениях
OVERLAP_G2 = 0.10          # пересечение с Г2: часть спасённых — «редкоходы», которых спасла бы Г2

# доля отменяющих, выбравших заморозку (s), и доля вернувшихся к оплате (r)
SCENARIOS = {
    "пессимистичный": {"s": 0.096, "r": 0.50, "s_src": "Recharge: 9,6 % спасённых отмен"},
    "ожидаемый":      {"s": 0.15,  "r": 0.60, "s_src": "между двумя источниками"},
    "оптимистичный":  {"s": 0.25,  "r": 0.60, "s_src": "Recurly: 25 % выбирают паузу вместо отмены"},
}

# --- Слагаемые набора из пяти (ПР5, раздел 3) ------------------------------
G1_G3_AFTER_OVERLAP = 137.4e6
G4 = 26e6
EBITDA_MARGIN = 0.37       # А38
PILOT_START_MONTH = 3      # пилот Г6: 01.03.2027, пять месяцев на 90 % базы (10 % — контроль)
PILOT_MONTHS = 5


def saved_revenue(d):
    """Выручка сохранённых клиентов за 12 месяцев, руб. (формула ПР2 п. 1.3)."""
    total = 0.0
    for t in range(1, MONTHS + 1):
        if t == 1:
            continue
        saved = d * BASE_CLIENTS * (1 - 0.97 ** (t - 1)) / CHURN
        total += saved * ARPU
    return total


def calendar_2027(d):
    """Эффект Г6 в календаре 2027 года: пилот с марта на 90 % базы, с августа — на всей."""
    total = 0.0
    for t in range(1, MONTHS - PILOT_START_MONTH + 2):
        if t == 1:
            continue
        saved = d * BASE_CLIENTS * (1 - 0.97 ** (t - 1)) / CHURN
        factor = 0.9 if t <= PILOT_MONTHS else 1.0
        total += saved * ARPU * factor
    return total


rows = []
for name, sc in SCENARIOS.items():
    d = VOLUNTARY * sc["s"] * sc["r"]
    gross = saved_revenue(d)
    net = gross - SUPPORT
    profit = gross * EBITDA_MARGIN - SUPPORT
    rows.append({
        "сценарий": name,
        "доля_выбравших_заморозку": f"{sc['s']:.3f}",
        "доля_вернувшихся": f"{sc['r']:.2f}",
        "снижение_оттока_п.п.": f"{d * 100:.3f}",
        "эффект_млн_руб_год": f"{gross / 1e6:.1f}",
        "эффект_процент_выручки": f"{gross / REV_TOTAL * 100:.3f}",
        "контроль_формула_2.8xd": f"{2.8 * d * 100:.3f}",
        "за_вычетом_сопровождения_млн": f"{net / 1e6:.1f}",
        "результат_для_прибыли_млн": f"{profit / 1e6:.1f}",
        "окупаемость_мес": f"{Z_RUB / (profit / 12):.1f}",
        "приоритет_P": f"{net / 1e6 * CONFIDENCE / Z_MONTHS:.1f}",
        "пересечение_с_Г2_млн": f"{net * OVERLAP_G2 / 1e6:.1f}",
        "набор_из_пяти_млн": f"{(G1_G3_AFTER_OVERLAP + G4 + net * (1 - OVERLAP_G2)) / 1e6:.1f}",
        "набор_из_пяти_процент": f"{(G1_G3_AFTER_OVERLAP + G4 + net * (1 - OVERLAP_G2)) / REV_TOTAL * 100:.2f}",
        "календарь_2027_млн": f"{calendar_2027(d) / 1e6:.1f}",
        "источник_dоли_s": sc["s_src"],
    })

OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "г6_заморозка_сценарии.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

# --- Календарь первого года и пессимистичный сценарий Г1–Г3 ----------------
PR4_OUT = OUT.parent.parent / "pr4" / "выход"
COMMON_YEAR = 0.41          # сопровождение витрины за год, как в бюджет.py ПР4, млн руб.
OVERLAP_G1_G2 = 0.20        # пересечение Г1 и Г2 — 20 % эффекта Г2 (п. 3.2 ПР5)


def first_year():
    """Эффект Г1–Г3 за вычетом затрат программы и роста ставки эквайринга, млн руб.:
    в коридоре (12 месяцев после полного запуска) и по календарю первого года с 01.02.2027,
    до и после поправки на пересечение Г1 и Г2."""
    with open(PR4_OUT / "сценарии_итог.csv", encoding="utf-8-sig") as f:
        corridor = [r for r in csv.DictReader(f) if r["режим"] == "коридор"]
    with open(PR4_OUT / "сценарии_помесячно.csv", encoding="utf-8-sig") as f:
        months = [r for r in csv.DictReader(f) if r["режим"] == "календарь"]
    out = []
    for mode in ("коридор", "календарь"):
        for sc in ("ожидаемый", "пессимистичный"):
            if mode == "коридор":
                parts = {h: sum(float(r["эффект_за_вычетом_затрат"]) for r in corridor
                                if r["сценарий"] == sc and r["гипотеза"] == h) for h in ("Г1", "Г2", "Г3")}
                rate = 0.0            # рост ставки уже внутри эффекта Г1
            else:
                take = [r for r in months if r["сценарий"] == sc][:MONTHS]
                parts = {h: sum(float(r[c]) - float(r[f"затраты_{h}"]) for r in take)
                         for h, c in (("Г1", "выручка_Г1"), ("Г2", "выручка_Г2"), ("Г3", "экономия_Г3"))}
                rate = sum(float(r["рост_ставки"]) for r in take)
            before = sum(parts.values()) - rate - COMMON_YEAR
            cut = OVERLAP_G1_G2 * parts["Г2"]
            out.append({"режим": mode, "сценарий": sc, **{h: f"{v:.2f}" for h, v in parts.items()},
                        "рост_ставки": f"{rate:.2f}", "общие": f"{COMMON_YEAR:.2f}",
                        "до_поправки": f"{before:.1f}", "поправка": f"{cut:.1f}",
                        "после_поправки": f"{before - cut:.1f}"})
    return out


year = first_year()
with open(OUT / "календарь_первого_года.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(year[0]))
    w.writeheader()
    w.writerows(year)

for r in rows:
    print(r)
for r in year:
    print(r)
