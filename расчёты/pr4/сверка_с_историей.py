"""Сверка моделей ПР4 с историей на открытых данных (настройка на одном периоде, проверка на другом).

С1. Доля жалоб на оплату среди негативных отзывов App Store (сигнал процесса 1).
    Данные: research/pr3/app_store_reviews_ddx_2026-11-05.csv (555 отзывов, 01.06.2025 — 01.11.2026).
    Разметка — та же, что в ПР1 и ПР3: оценка 1–2 звезды; «оплата» — списа, оплат, деньг, карт.
    Настройка: 06.2025 — 01.2026. Проверка: 02.2026 — 10.2026. Ноябрь 2026 неполный, не берётся.
С2. Балансовая модель клиентской базы DDX (основа: база сопоставимых клубов сама не растёт).
    Настройка: 31.12.2024 → 31.12.2025. Проверка: начало марта 2026 и рост за I квартал 2026 к I кварталу 2025.

Запуск: python3 сверка_с_историей.py  (пишет CSV в папку «выход»)."""
import csv, re, math, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'выход'); os.makedirs(OUT, exist_ok=True)
SRC = os.path.join(HERE, '..', '..', 'research', 'pr3', 'app_store_reviews_ddx_2026-11-05.csv')

# ---------- С1. Отзывы ----------
PAY = re.compile(r'списа|оплат|деньг|карт', re.I)
rows = list(csv.DictReader(open(SRC, encoding='utf-8')))
m = collections.OrderedDict()
for r in sorted(rows, key=lambda r: r['дата']):
    k = r['дата'][:7]
    a = m.setdefault(k, dict(всего=0, нег=0, опл=0))
    a['всего'] += 1
    if int(r['оценка']) <= 2:
        a['нег'] += 1
        if PAY.search((r['заголовок'] + ' ' + r['текст']).lower()):
            a['опл'] += 1

CAL = [k for k in m if '2025-06' <= k <= '2026-01']
TST = [k for k in m if '2026-02' <= k <= '2026-10']

def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p**i * (1-p)**(n-i) for i in range(0, k+1))
def binom_interval(n, p, lo=0.10, hi=0.90):
    """Центральный 80-процентный интервал числа успехов из n при вероятности p."""
    a = next(k for k in range(n+1) if binom_cdf(k, n, p) >= lo)
    b = next(k for k in range(n+1) if binom_cdf(k, n, p) >= hi)
    return a, b

p_cal = sum(m[k]['опл'] for k in CAL) / sum(m[k]['нег'] for k in CAL)
n_tst = sum(m[k]['нег'] for k in TST); x_tst = sum(m[k]['опл'] for k in TST)
p_tst = x_tst / n_tst
lo, hi = binom_interval(n_tst, p_cal)

out = []
inside = 0; mae_model = 0; mae_persist = 0; mae_ma3 = 0; cover = 0
prev = m[CAL[-1]]['опл'] / m[CAL[-1]]['нег']
keys_all = list(m.keys())
for k in TST:
    n, x = m[k]['нег'], m[k]['опл']
    a, b = binom_interval(n, p_cal)
    cover += binom_cdf(b, n, p_cal) - (binom_cdf(a - 1, n, p_cal) if a > 0 else 0)   # точная вероятность попасть в [a; b]
    ok = a <= x <= b; inside += ok
    share = x / n
    i = keys_all.index(k); last3 = keys_all[i-3:i]
    ma3 = sum(m[j]['опл'] for j in last3) / sum(m[j]['нег'] for j in last3)      # скользящая доля за 3 предыдущих месяца
    mae_model += abs(share - p_cal); mae_persist += abs(share - prev); mae_ma3 += abs(share - ma3)
    out.append([k, m[k]['всего'], n, x, f'{share:.3f}', f'{p_cal:.3f}', f'{a}–{b}', 'да' if ok else 'нет', f'{prev:.3f}'])
    prev = share
with open(os.path.join(OUT, 'сверка_отзывы_помесячно.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['месяц', 'отзывов', 'негативных', 'об_оплате', 'доля_факт', 'доля_модель', 'интервал_80_шт', 'попал', 'прогноз_инерции'])
    w.writerows(out)

vol_cal = sum(m[k]['всего'] for k in CAL) / len(CAL)
vol_tst = sum(m[k]['всего'] for k in TST) / len(TST)
neg_cal = sum(m[k]['нег'] for k in CAL) / sum(m[k]['всего'] for k in CAL)
neg_tst = sum(m[k]['нег'] for k in TST) / sum(m[k]['всего'] for k in TST)

print('С1. Доля жалоб на оплату среди негативных отзывов')
print(f'  настройка {CAL[0]}..{CAL[-1]}: {sum(m[k]["опл"] for k in CAL)} из {sum(m[k]["нег"] for k in CAL)} = {p_cal:.1%}')
print(f'  проверка  {TST[0]}..{TST[-1]}: {x_tst} из {n_tst} = {p_tst:.1%}; 80 % интервал модели {lo}–{hi} шт. ({lo/n_tst:.1%}–{hi/n_tst:.1%})')
print(f'  расхождение: {100*(p_tst-p_cal):+.1f} п. п., {100*(p_tst/p_cal-1):+.1f} % от значения модели')
print(f'  помесячно в интервал попали {inside} из {len(TST)} месяцев; точная вероятность попасть в дискретный интервал в среднем {cover/len(TST):.1%} '
      f'(ожидали {cover:.1f} из {len(TST)}); MAE модели {mae_model/len(TST):.3f}, инерции {mae_persist/len(TST):.3f}, скользящей за 3 мес. {mae_ma3/len(TST):.3f}')
print(f'  объём отзывов: настройка {vol_cal:.1f} в месяц, проверка {vol_tst:.1f} ({100*(vol_tst/vol_cal-1):+.0f} %)')
print(f'  доля негативных: настройка {neg_cal:.1%}, проверка {neg_tst:.1%}')
last12 = [k for k in m if '2025-11' <= k <= '2026-10']
print('  последние 12 мес.: отзывов', [m[k]['всего'] for k in last12], 'негативных', sum(m[k]['нег'] for k in last12), 'из', sum(m[k]['всего'] for k in last12))

# ---------- С2. Клиентская база ----------
# Открытые цифры (источники — ПР1, ПР2 и retail.ru): 475 тыс. платящих и 65 клубов на конец 2024 года;
# 800 тыс. и 151 клуб на конец 2025 года, из них 86 открыты в 2025 году; 100-й клуб — 23.06.2025;
# более 900 тыс. клиентов и 152 клуба на начало марта 2026 года; база за I кв. 2026 года +73 % к I кв. 2025 года.
from datetime import date
C24, C25 = 475.0, 800.0
CLUBS24 = 65
cm = C24 / CLUBS24                       # клиентов в зрелом клубе, тыс.
d0, d100, d1 = date(2025, 1, 1), date(2025, 6, 23), date(2025, 12, 31)
# график открытий: 35 клубов равномерно до 23.06.2025, 51 — равномерно до 31.12.2025
open_dates = []
for i in range(35):
    open_dates.append(d0.toordinal() + (i + 0.5) * (d100.toordinal() - d0.toordinal()) / 35)
for i in range(51):
    open_dates.append(d100.toordinal() + (i + 0.5) * (d1.toordinal() - d100.toordinal()) / 51)
open_dates.append(date(2026, 1, 12).toordinal())   # 152-й клуб: открыт в январе 2026 года (дата — допущение А57)

def base(on, T):
    t = on.toordinal(); s = C24
    for od in open_dates:
        age = (t - od) / 30.44
        if age > 0:
            s += cm * min(age / T, 1.0)
    return s

lo_T, hi_T = 1.0, 60.0
for _ in range(80):
    mid = (lo_T + hi_T) / 2
    if base(d1, mid) > C25: lo_T = mid
    else: hi_T = mid
T = (lo_T + hi_T) / 2
mar26 = base(date(2026, 3, 1), T)
q1_25 = base(date(2025, 3, 31), T); q1_26 = base(date(2026, 3, 31), T)
growth = q1_26 / q1_25 - 1
print('\nС2. Клиентская база')
print(f'  зрелый клуб {cm:.2f} тыс.; срок выхода нового клуба на полную базу T = {T:.1f} мес. (настройка 2025)')
print(f'  проверка 1: модель на 01.03.2026 — {mar26:.0f} тыс.; факт — «более 900 тыс.»: расхождение {mar26-900:+.0f} тыс., {100*(mar26/900-1):+.1f} %')
print(f'  проверка 2: модель 31.03.2025 — {q1_25:.0f} тыс., 31.03.2026 — {q1_26:.0f} тыс., рост {growth:.0%}; факт +73 %: расхождение {100*(growth-0.73):+.0f} п. п.')
with open(os.path.join(OUT, 'сверка_клиентская_база.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['точка', 'период', 'модель_тыс', 'факт', 'расхождение'])
    w.writerow(['31.12.2025', 'настройка', f'{base(d1, T):.0f}', '800', 'подогнано'])
    w.writerow(['01.03.2026', 'проверка', f'{mar26:.0f}', 'более 900', f'{mar26-900:+.0f} тыс. ({100*(mar26/900-1):+.1f} %)'])
    w.writerow(['I кв. 2026 к I кв. 2025', 'проверка', f'{growth:.0%}', '73 %', f'{100*(growth-0.73):+.0f} п. п.'])
