"""Распределения двух ключевых метрик ПР4 — что прячет свёртка в среднее и в зону по сети.

Р1. Время от отказа банка до оплаты (процесс 1), «до» и «после» изменений ПР3.
    До: клиент узнаёт о долге при следующем визите; визиты — пуассоновские вокруг собственного среднего,
    средние клиентов — гамма-распределение со средним 1,27 визита в неделю и формой 1,75 (как в ПР3, прил. А; А40).
    Узнав, клиент платит с вероятностью q; кроме того, срабатывают нынешние повторы (вероятность r за окно).
    q и r подобраны так, чтобы до расторжения платили 75 % (ПР3, табл. 14).
    После: push через 5 минут; 35 % платят за 48 часов (А42); остальные — повторы в дни 1, 5, 9, звонок агента,
    предупреждение в день 7 и визиты; суточная вероятность оплаты подобрана под 82 % к 10-му дню (ПР3, табл. 14).
Р2. Доля договоров, расторгнутых из-за долга, по 65 клубам за месяц (до И9): размер клубов, случайный шум
    и 10 клубов, где долг и заявление пишутся одним основанием (лебедь 1; допущение А56).
Р3. Полнота проходов: сеть в целом против клубов с заменой считывателей (лебедь 4; В4).
Запуск: python3 распределения.py"""
import random, math, os, csv
random.seed(7)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'выход')

def pct(xs, p):
    xs = sorted(xs); k = (len(xs) - 1) * p; f = math.floor(k); c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)

N = 100_000
lams = [random.gammavariate(1.75, 1.27 / 1.75) for _ in range(N)]
def before(q, r):
    out = []
    for l in lams:
        t_vis = random.expovariate(l / 7) if l > 0 else 99
        t_ret = random.uniform(0, 10) if random.random() < r else 99
        t_pay = 99
        if t_vis <= 10 and random.random() < q: t_pay = t_vis + random.uniform(0, 0.5)
        t_pay = min(t_pay, t_ret)
        out.append(t_pay if t_pay <= 10 else None)
    return out
# подбор q и r: r — доля, возвращаемая нынешними повторами без участия клиента; берём r = 0,30 (А55), q подбираем
best = None
for q100 in range(30, 101):
    q = q100 / 100; res = before(q, 0.30); share = sum(1 for x in res if x is not None) / N
    if best is None or abs(share - 0.75) < abs(best[1] - 0.75): best = (q, share, res)
q, sh_b, res_b = best
paid_b = [x for x in res_b if x is not None]

def after():
    """Профиль оплат после изменений по дням окна (допущение А55): 25 % — в первые сутки после push,
    10 % — на вторые сутки, 17 % — после звонка агента (дни 2–3), 6 % — повтор дня 5,
    14 % — после предупреждения дня 7 (дни 7–8), 10 % — повтор дня 9; итого 82 % (ПР3, табл. 14)."""
    chunks = [(0.25, lambda: min(random.expovariate(1 / 0.3), 1.0)), (0.10, lambda: random.uniform(1, 2)),
              (0.17, lambda: random.uniform(2, 3)), (0.06, lambda: random.uniform(5, 5.5)),
              (0.14, lambda: random.uniform(7, 8)), (0.10, lambda: random.uniform(9, 9.5))]
    out = []
    for _ in range(N):
        u = random.random(); acc = 0; t = None
        for w, g in chunks:
            acc += w
            if u < acc: t = g(); break
        out.append(t)
    return out
res_a = after(); paid_a = [x for x in res_a if x is not None]
sh_a = len(paid_a) / N

def row(name, paid, share):
    allx = sorted([x if x is not None else 99 for x in (paid + [None] * int(round(len(paid) / share - len(paid))))])
    mean = sum(paid) / len(paid)
    return [name, f'{share:.0%}', f'{mean:.1f}', f'{pct(paid, 0.5):.1f}', f'{pct(paid, 0.9):.1f}',
            f'{pct(allx, 0.5):.1f}' if pct(allx, 0.5) < 99 else 'не оплатили',
            f'{pct(allx, 0.9):.1f}' if pct(allx, 0.9) < 99 else 'не оплатили',
            f'{sum(1 for x in paid if x > 5) / len(paid):.0%}', f'{sum(1 for x in paid if x <= 1) / (len(paid) / share):.0%}']
R1 = [row('до', paid_b, sh_b), row('после', paid_a, sh_a)]
print(f'Р1: q = {q:.2f}, r = 0,30; до — оплатили {sh_b:.1%}; после — {sh_a:.1%}')
print('   [этап, оплатили, среднее среди оплативших, p50 опл., p90 опл., p50 всех, p90 всех, доля оплативших позже 5 дня]')
for r in R1: print('  ', r)

# Р2. По клубам
sizes = [random.randint(4000, 9000) for _ in range(65)]
scale = 420_000 / sum(sizes); sizes = [round(s * scale) for s in sizes]
mixed = set(random.sample(range(65), 10))
shares = []
for i, n in enumerate(sizes):
    p = 0.0072 * (0.6 if i in mixed else 1.0)              # в клубах со смешанным основанием 40 % долга записано заявлением (А56)
    x = sum(1 for _ in range(n) if random.random() < p)
    shares.append((x / n, i in mixed, n))
net = sum(s * n for s, _, n in shares) / sum(sizes)
sv = [s for s, _, _ in shares]
mix_mean = sum(s for s, m, _ in shares if m) / 10
clean_mean = sum(s for s, m, _ in shares if not m) / 55
sd_noise = math.sqrt(0.0072 * (1 - 0.0072) / (420_000 / 65))
print(f'Р2: по сети {net:.3%}; по клубам p10 {pct(sv, .1):.2%}, p50 {pct(sv, .5):.2%}, p90 {pct(sv, .9):.2%}, мин {min(sv):.2%}, макс {max(sv):.2%}')
print(f'    клубы со смешанным основанием {mix_mean:.2%}, остальные {clean_mean:.2%}; шум одного клуба за месяц ±{2*sd_noise:.2%} (2σ)')

# Р3. Полнота проходов
clubs = [99.9] * 62 + [80.0, 85.0, 90.0]
net_c = sum(clubs) / len(clubs)
print(f'Р3: полнота по сети {net_c:.1f} % при трёх клубах 80–90 %; доля ложных отметок в этих клубах 28–40 % (реакция, табл. 4)')

with open(os.path.join(OUT, 'распределения.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['Р1_этап', 'оплатили', 'среднее_дн', 'p50_оплативших', 'p90_оплативших', 'p50_всех', 'p90_всех', 'позже_5_дня', 'за_24_ч_от_всех'])
    w.writerows(R1)
    w.writerow([]); w.writerow(['Р1_кривая_день', 'до_доля_оплативших_от_всех', 'после_доля_оплативших_от_всех'])
    for day in [x / 4 for x in range(0, 41)]:
        w.writerow([day, f'{sum(1 for x in paid_b if x <= day) / N:.4f}', f'{sum(1 for x in paid_a if x <= day) / N:.4f}'])
    w.writerow([]); w.writerow(['Р2_клуб', 'доля_долга', 'смешанное_основание', 'клиентов'])
    for i, (s, m, n) in enumerate(shares): w.writerow([i + 1, f'{s:.4f}', 'да' if m else 'нет', n])
