"""Модель ПР4: что произойдёт с показателями 65 сопоставимых клубов DDX, если изменения ПР3 заработают.

Один вопрос — три сценария: базовый (без изменений), ожидаемый, пессимистичный (с событиями-триггерами).
Горизонт эффекта — 12 месяцев с 01.02.2027 (запуск пилота Г1 и Г3) по 31.01.2028, шаг — месяц;
для окупаемости модель считает 24 месяца, до 31.01.2029.
Режимы счёта:
  «коридор» — эффект первых 12 месяцев после запуска на всех 65 клубах, как в ПР2 и ПР3 (для сравнения с коридором);
  «календарь» — как будет на самом деле при основном варианте пилота Г2 (вариант «б» реакции на лебедя 4):
  контрольная группа Г1 10 % пять месяцев; пилот Г2 на 20 клубах без замены считывателей с 01.03.2027,
  итог 31.07.2027, решение 15.08.2027, все 65 клубов — с 01.09.2027;
  «календарь_в» — запасной вариант «в»: те же 20 клубов с 01.04.2027, итог 31.08.2027, все 65 клубов — с 01.10.2027.
Три меры эффекта: выручка; эффект на выручку за вычетом затрат программы (как ПР2, табл. 13 — с ним сравнивается
коридор); прибыль = 0,37 × выручка − затраты программы. 37 % — рентабельность по EBITDA (А38), комиссия эквайринга
уже входит в 63 % затрат, поэтому в прибыли комиссия с восстановленной выручки отдельно не вычитается.
Все входные величины — из ПР2, ПР3 и реакции на лебедей; номера допущений указаны рядом.
Запуск: python3 модель_сценарии.py  (пишет CSV в папку «выход»)."""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'выход'); os.makedirs(OUT, exist_ok=True)

REV = 16500.0                 # выручка 2025, млн руб. (РСБУ)
S = REV * 0.8 * 0.7           # подписка 65 сопоставимых клубов, млн руб. в год (ПР2, п. 1.3; А21)
SM = S / 12
N = 420_000                   # клиентов на 65 клубах (А22)
CHURN = 0.03                  # месячный отток (А23)
MARGIN = 0.37                 # доля дополнительной выручки, доходящая до прибыли (А38)
MONTHS = [f'{(1 + i) % 12 + 1:02d}.{2027 + (1 + i) // 12}' for i in range(24)]   # 02.2027 … 01.2029
H = 12                        # горизонт эффекта по правилам коридора — первые 12 месяцев

SCEN = {
    'базовый': dict(on=False),
    'ожидаемый': dict(on=True, debt=0.0072, rel=0.2/0.72, consent=1.0, sbp=0.10, card=0.015,
                      rate_up=None, retries_cut_from=None, churn_saved=0.03),
    # Пессимистичный: триггеры — (1) выгрузка 15.12.2026 даёт долю долга 0,43 % (лебедь 1, граница коридора);
    # (2) внешнее событие: эквайер с апреля 2027 года повышает ставку на 0,1 п. п. — по своему правилу о повторах,
    #     порог которого в договоре не раскрыт (А45), или при пересмотре тарифа; сеть в тот же день сокращает повторы
    #     до двух (И10), ставка держится до конца первого года после запуска, по январь 2028 года (А59);
    # (3) юрист признаёт приглашение Г2 продвижением, согласие есть у половины базы (ПР3, табл. 16);
    # (4) доля СБП — 5 %, порог опровержения Г3 (А30);
    # (5) «спасённые» Г1 клиенты уходят с оттоком 7 % в месяц, а не 3 % (А63).
    'пессимистичный': dict(on=True, debt=0.0043, rel=0.2/0.72, consent=0.5, sbp=0.05, card=0.015,
                           rate_up=(2, 11), retries_cut_from=2, churn_saved=0.07),
}

F_FAIL = 12_000               # неуспешных первых списаний в месяц при доле долга 0,72 % (А36)
HARD = 0.10                   # жёсткие отказы (А44)
P_RETRY = 0.20                # успех одного повтора по мягкому отказу (А44)
BASE_BLIND = 2                # нынешние повторы: до двух по всем отказам без учёта кода (А62; ≈30 % возврата, А55)
G1_PEOPLE, G1_NOTIF, G1_ACCEPT, G1_COMM = 3.4, 0.8, 0.8, 0.015   # ПР2, табл. 6; ПР3, табл. 13
G2_TRAINERS, G2_SUPPORT, PT_EXCL = 9.0, 1.8, 0.98                # ПР2, п. 3.2; А46
G3_SUPPORT, SBP_RATE = 1.0, 0.007                                # А37; А29
G2_FLAG, G2_GROUP_EFFECT = 0.15, 0.01                            # А26, А27
RECOVERED_BY_3RD = 10_800 * 0.8 * 0.8 * 0.2                      # платежей в месяц, возвращаемых третьим повтором
RECOVERED_TOTAL = 9_800                                          # восстановленных платежей в месяц (ПР3, табл. 14)

def decline_share(retries, fail=F_FAIL, n=N, blind=False):
    """Доля отказов в карточном потоке. blind=True — нынешние повторы по всем отказам, включая жёсткие."""
    soft = fail * (1 - HARD); hard = fail * HARD
    att = sum((1 - P_RETRY) ** i for i in range(retries))        # ожидаемое число повторов на мягкий отказ
    ok = soft * (1 - (1 - P_RETRY) ** retries)
    hard_att = hard * retries if blind else 0
    req = n + soft * att + hard_att
    dec = fail + soft * att - ok + hard_att
    return dec / req, soft * att + hard_att, ok

def g2_cover(mode, t):
    """Доля эффекта Г2 в месяце t (0 — февраль 2027)."""
    if mode == 'коридор':
        return 1.0
    pilot = 20 / 65 * 0.8                                        # 20 клубов, контроль 20 % отмеченных
    if mode == 'календарь':                                      # вариант «б»: март — август пилот, с сентября — 65 клубов
        return 0.0 if t == 0 else (pilot if t <= 6 else 1.0)
    if mode == 'календарь_в':                                    # вариант «в»: апрель — сентябрь пилот, с октября — 65 клубов
        return 0.0 if t <= 1 else (pilot if t <= 7 else 1.0)
    raise ValueError(mode)

def run(name, mode, k=1.0):
    """k — множитель базы клиентов и выручки подписки сопоставимых клубов (чувствительность ±10 %)."""
    p = SCEN[name]; n = N * k; sm = SM * k
    rows = []
    stock1 = stock2 = 0.0     # сохранённые клиенты Г1 и Г2, доля базы
    for t, mon in enumerate(MONTHS):
        r = dict(сценарий=name, режим=mode, месяц=mon)
        if not p['on']:
            r.update(доля_расторжений_долг=0.0072, расторжений_долг=round(0.0072 * n), отток_общий=CHURN,
                     доля_отказов_карта=decline_share(BASE_BLIND, F_FAIL * k, n, blind=True)[0], доля_оплаченных_в_окне=0.75,
                     доля_СБП=0.0, занятий_SmartStart=0, выручка_Г1=0, выручка_Г2=0, экономия_Г3=0,
                     затраты_Г1=0, комиссия_Г1=0, затраты_Г2=0, затраты_Г3=0, рост_ставки=0, прибыль=0)
            rows.append(r); continue
        # ---- Г1 ----
        cut = p['retries_cut_from'] is not None and t >= p['retries_cut_from']
        d1 = p['debt'] * p['rel']
        if cut:
            d1 *= 1 - RECOVERED_BY_3RD / RECOVERED_TOTAL               # А54: вклад третьего повтора пропорционален
        cover1 = 0.9 if (mode != 'коридор' and t < 5) else 1.0          # контроль 10 % — пять месяцев
        rev1 = sm * stock1                                               # платят те, кого сохранили раньше
        stock1 = stock1 * (1 - p['churn_saved']) + d1 * cover1
        scale = p['debt'] / 0.0072                                       # число отказов пропорционально доле долга
        fail = F_FAIL * scale * k
        ds_new = decline_share(2 if cut else 3, fail, n)[0]
        ds_old = decline_share(BASE_BLIND, fail, n, blind=True)[0]
        ds = cover1 * ds_new + (1 - cover1) * ds_old                     # контроль живёт по старым повторам
        debt_share = p['debt'] - d1 * cover1
        comm1 = G1_COMM * rev1
        cost1 = (G1_PEOPLE + (G1_NOTIF + G1_ACCEPT) * scale * k) / 12 + comm1
        rate_up = 0.0
        if p['rate_up'] and p['rate_up'][0] <= t <= p['rate_up'][1]:
            rate_up = sm * (1 - p['sbp']) * 0.001                        # +0,1 п. п. на карточный поток
        # ---- Г2 ----
        cover2 = g2_cover(mode, t)
        d2 = G2_FLAG * G2_GROUP_EFFECT * PT_EXCL * p['consent'] * cover2
        rev2 = sm * stock2
        stock2 = stock2 * (1 - CHURN) + d2
        visits = n * G2_FLAG * PT_EXCL * p['consent'] * cover2 * 0.2
        cost2 = (G2_TRAINERS * k * PT_EXCL * p['consent'] * cover2 + (G2_SUPPORT if cover2 > 0 else 0)) / 12
        # ---- Г3 ----
        card = p['card'] + (0.001 if rate_up else 0)
        sav3 = sm * p['sbp'] * (card - SBP_RATE)
        cost3 = G3_SUPPORT / 12
        profit = MARGIN * (rev1 + rev2) - (cost1 - comm1) - cost2 - rate_up + sav3 - cost3
        r.update(доля_расторжений_долг=debt_share, расторжений_долг=round(debt_share * n),
                 отток_общий=CHURN - d1 * cover1 - d2, доля_отказов_карта=ds,
                 доля_оплаченных_в_окне=1 - debt_share * n / fail,
                 доля_СБП=p['sbp'], занятий_SmartStart=round(visits / 6.5),
                 выручка_Г1=rev1, выручка_Г2=rev2, экономия_Г3=sav3,
                 затраты_Г1=cost1, комиссия_Г1=comm1, затраты_Г2=cost2, затраты_Г3=cost3, рост_ставки=rate_up, прибыль=profit)
        rows.append(r)
    return rows

MODES = ('коридор', 'календарь', 'календарь_в')
ALL = []
for mode in MODES:
    for name in SCEN:
        ALL += run(name, mode)

keys = list(ALL[0].keys())
with open(os.path.join(OUT, 'сценарии_помесячно.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
    for r in ALL:
        w.writerow({k: (f'{v:.5f}' if isinstance(v, float) else v) for k, v in r.items()})

def summary(name, mode, rows=None):
    rs = (rows or [r for r in ALL if r['сценарий'] == name and r['режим'] == mode])[:H]
    s = lambda k: sum(r[k] for r in rs)
    return dict(rev1=s('выручка_Г1'), rev2=s('выручка_Г2'), sav3=s('экономия_Г3'), comm1=s('комиссия_Г1'),
                c1=s('затраты_Г1'), c2=s('затраты_Г2'), c3=s('затраты_Г3'), rate=s('рост_ставки'),
                profit=s('прибыль'), rows=rs)

def measures(x):
    """Три меры эффекта по гипотезам за 12 месяцев."""
    return {
        'Г1': dict(выручка=x['rev1'], эффект=x['rev1'] - x['c1'] - x['rate'],
                   прибыль=MARGIN * x['rev1'] - (x['c1'] - x['comm1']) - x['rate']),
        'Г2': dict(выручка=x['rev2'], эффект=x['rev2'] - x['c2'], прибыль=MARGIN * x['rev2'] - x['c2']),
        'Г3': dict(выручка=0.0, эффект=x['sav3'] - x['c3'], прибыль=x['sav3'] - x['c3']),
    }

if __name__ == '__main__':
    print(f'S = {S:.0f} млн руб. в год, {SM:.1f} в месяц')
    print(f'база (нынешние повторы, до {BASE_BLIND} по всем отказам): доля отказов {decline_share(BASE_BLIND, blind=True)[0]:.2%}, '
          f'возврат повторами {decline_share(BASE_BLIND, blind=True)[2]/F_FAIL:.1%} отказов; без повторов {decline_share(0)[0]:.2%}')
    for kk in (3, 2):
        ds, nr, ok = decline_share(kk)
        print(f'новые правила, повторов {kk}: доля отказов {ds:.2%}, повторов {nr:.0f}, успешных {ok:.0f}')
    f43 = F_FAIL * 0.43 / 0.72
    print(f'при доле долга 0,43 %: отказов {f43:.0f}; сейчас {decline_share(BASE_BLIND, f43, blind=True)[0]:.2%}, '
          f'три повтора {decline_share(3, f43)[0]:.2%}, два {decline_share(2, f43)[0]:.2%}')
    with open(os.path.join(OUT, 'сценарии_итог.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['режим', 'сценарий', 'гипотеза', 'выручка', 'эффект_за_вычетом_затрат', 'прибыль'])
        for mode in MODES:
            for name in SCEN:
                x = summary(name, mode); m = measures(x)
                tot = {k: sum(m[h][k] for h in m) for k in ('выручка', 'эффект', 'прибыль')}
                for h in m:
                    w.writerow([mode, name, h] + [f'{m[h][k]:.2f}' for k in ('выручка', 'эффект', 'прибыль')])
                print(f'{mode:11s} {name:15s} ' + ' | '.join(
                    f'{h}: выр {m[h]["выручка"]:5.1f} эфф {m[h]["эффект"]:5.1f} ({m[h]["эффект"]/REV:.2%}) приб {m[h]["прибыль"]:5.1f}' for h in m)
                    + f' | итого эфф {tot["эффект"]:.1f} приб {tot["прибыль"]:.1f}; ставка {x["rate"]:.2f}; комиссия {x["comm1"]:.2f}')
    print('чувствительность к базе (коридор, ожидаемый и пессимистичный):')
    for name in ('ожидаемый', 'пессимистичный'):
        for kk in (0.9, 1.0, 1.1):
            m = measures(summary(name, 'коридор', run(name, 'коридор', kk)))
            print(f'  {name} база ×{kk}: Г1 эфф {m["Г1"]["эффект"]:.1f} ({m["Г1"]["эффект"]/REV:.2%}), Г2 эфф {m["Г2"]["эффект"]:.1f} ({m["Г2"]["эффект"]/REV:.2%}), Г3 {m["Г3"]["эффект"]:.1f}')
    for name in ('ожидаемый', 'пессимистичный'):
        rs = summary(name, 'коридор')['rows']
        print(name, 'коридор:', ' '.join(f'{r["месяц"]}:{r["доля_расторжений_долг"]*100:.3f}%/{r["расторжений_долг"]}/{r["доля_отказов_карта"]*100:.2f}%/окно{r["доля_оплаченных_в_окне"]*100:.1f}/отток{r["отток_общий"]*100:.3f}/выр{r["выручка_Г1"]+r["выручка_Г2"]:.2f}' for r in rs[::11]))
    b = [r for r in ALL if r['сценарий'] == 'базовый'][0]
    print('базовый:', b['доля_отказов_карта'])
