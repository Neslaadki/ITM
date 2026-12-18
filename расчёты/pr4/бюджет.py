"""Бюджет ПР4: разовые и постоянные затраты по статьям, эффект по строкам P&L, окупаемость по сценариям.
Берёт помесячные результаты из модель_сценарии.py (режим «календарь» — как будет на самом деле).
Запуск: python3 бюджет.py  (пишет CSV в папку «выход»)."""
import csv, os
import модель_сценарии as M

OUT = M.OUT
RATE = dict(аналитик=0.256, backend=0.332, mobile=0.390, QA=0.215, юрист=0.218, ЗПД=0.218)   # млн руб. в месяц (ПР2, табл. 15)

# Разовые: трудозатраты Z по ролям (ПР2, табл. 16 + ПР3, А47), чел.-мес.
Z = {
    'Г1': dict(аналитик=2.0, backend=4.25, mobile=1.25, QA=1.0, юрист=0.25),
    'Г2': dict(аналитик=2.5, backend=3.0, mobile=1.5, QA=1.0, юрист=0.75, ЗПД=0.5),
    'Г3': dict(аналитик=0.75, backend=1.5, mobile=0.75, QA=0.75, юрист=0.25),
}
EXTRA = [  # статьи, которых не было в Z (допущения А51, А52)
    ('общие', 'Витрина метрик и экран руководства: аналитик 1,0 + backend 0,5 чел.-мес.', 1.0 * RATE['аналитик'] + 0.5 * RATE['backend']),
    ('Г1', 'Обучение операторов контакт-центра приёмке итогов звонка (И7): 30 операторов × 2 ч × 650 руб.', 30 * 2 * 650 / 1e6),
    ('Г2', 'Инструктаж тренеров Smart Start 20 пилотных клубов: 20 × 3 тренера × 1 ч × 1 450 руб.', 20 * 3 * 1450 / 1e6),
    ('Г2', 'Инструктаж тренеров Smart Start остальных 45 клубов при раскатке: 45 × 3 × 1 ч × 1 450 руб.', 45 * 3 * 1450 / 1e6),
]
# месяцев от первого рубля разовых затрат до 01.02.2027 (А51, п. 8.1): Г1, Г3, общие — с ноября 2026 года;
# Г2 — аналитика и юрист с декабря 2026 года, разработка — в феврале 2027 года после решения 31.01.2027
LEAD = {'Г1': 3, 'Г2': 2, 'Г3': 3, 'все': 3}
one_off = {}
rows = []
for h, roles in Z.items():
    tot = 0
    for role, mm in roles.items():
        v = mm * RATE[role]; tot += v
        rows.append([h, f'{role}: {mm} чел.-мес.', f'{v:.3f}'])
    one_off[h] = tot
for h, name, v in EXTRA:
    one_off[h] = one_off.get(h, 0) + v
    rows.append([h, name, f'{v:.3f}'])
with open(os.path.join(OUT, 'бюджет_разовые.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['гипотеза', 'статья', 'млн_руб']); w.writerows(rows)
print('Разовые, млн руб.:', {k: round(v, 3) for k, v in one_off.items()}, 'итого', round(sum(one_off.values()), 3))
for h in Z: print(' ', h, 'Z =', sum(Z[h].values()), 'чел.-мес.')

COMMON_YEAR = 0.1 * 12 * RATE['аналитик'] + 0.1        # сопровождение витрины (0,1 ставки аналитика) + резерв инфраструктуры (А51, А53)

def payback(name, mode='календарь'):
    """Окупаемость без дисконтирования. Прибыль — как в модели: 0,37 × выручка − затраты программы без комиссии
    эквайринга (она уже внутри 63 % затрат по EBITDA, А38) − рост ставки. Разовые — в начале, консервативно."""
    rs = [r for r in M.ALL if r['сценарий'] == name and r['режим'] == mode]
    res = {}
    streams = {
        'Г1': lambda r: M.MARGIN * r['выручка_Г1'] - (r['затраты_Г1'] - r['комиссия_Г1']) - r['рост_ставки'],
        'Г2': lambda r: M.MARGIN * r['выручка_Г2'] - r['затраты_Г2'],
        'Г3': lambda r: r['экономия_Г3'] - r['затраты_Г3'],
    }
    streams['все'] = lambda r: sum(streams[h](r) for h in ('Г1', 'Г2', 'Г3')) - COMMON_YEAR / 12
    for h, fn in streams.items():
        start = sum(one_off.values()) if h == 'все' else one_off[h]
        cum = -start; month = None; series = []
        for i, r in enumerate(rs):
            prev = cum; cum += fn(r); series.append(cum)
            if month is None and cum >= 0:
                month = i + (-prev / (cum - prev) if cum != prev else 0)   # доля месяца
        res[h] = (start, month, series[11], series[23])
    return res

with open(os.path.join(OUT, 'бюджет_окупаемость.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['вариант_Г2', 'сценарий', 'гипотеза', 'разовые', 'мес_от_01.02.2027', 'мес_от_первого_рубля', 'итог_12_мес', 'итог_24_мес'])
    for mode in ('календарь', 'календарь_в'):
        for name in ('ожидаемый', 'пессимистичный'):
            for h, (s_, mth, c12, c24) in payback(name, mode).items():
                if mode == 'календарь_в' and h not in ('Г2', 'все'): continue
                w.writerow([mode, name, h, f'{s_:.2f}', '' if mth is None else f'{mth:.1f}', '' if mth is None else f'{mth + LEAD[h]:.1f}', f'{c12:.1f}', f'{c24:.1f}'])
                print(f'{mode:11s} {name:15s} {h:4s} разовые {s_:5.2f}  окупаемость {"не окупается за 24 мес." if mth is None else f"{mth:4.1f} мес. от 01.02.2027, {mth + LEAD[h]:4.1f} от первого рубля"}  '
                      f'накоплено к 12-му мес. {c12:6.1f}, к 24-му {c24:6.1f}')

# Постоянные затраты за год (режим «коридор», ожидаемый и пессимистичный)
for name in ('ожидаемый', 'пессимистичный'):
    x = M.summary(name, 'коридор')
    comm = M.G1_COMM * x['rev1']
    print(f'{name}: постоянные Г1 {x["c1"]:.2f} (из них комиссия {comm:.2f}), Г2 {x["c2"]:.2f}, Г3 {x["c3"]:.2f}, '
          f'общие {COMMON_YEAR:.2f}, ставка {x["rate"]:.2f}; итого {x["c1"]+x["c2"]+x["c3"]+COMMON_YEAR+x["rate"]:.2f}')
    print(f'   выручка Г1+Г2 {x["rev1"]+x["rev2"]:.1f} = {(x["rev1"]+x["rev2"])/M.REV:.2%} выручки; '
          f'статья комиссии {M.S*0.015:.1f}: Г3 −{x["sav3"]:.1f} ({x["sav3"]/(M.S*0.015):.1%}), комиссия Г1 +{comm:.2f} ({comm/(M.S*0.015):.1%}), ставка +{x["rate"]:.1f} ({x["rate"]/(M.S*0.015):.1%})')
    net = x['rev1'] - x['c1'] - x['rate'] + x['rev2'] - x['c2'] + x['sav3'] - x['c3'] - COMMON_YEAR
    prof = x['profit'] - COMMON_YEAR
    print(f'   эффект набора на выручку за вычетом затрат программы {net:.1f} млн руб. = {net/M.REV:.2%} выручки; прибыль {prof:.1f}')
