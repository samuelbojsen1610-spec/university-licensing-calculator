from bisect import bisect_right

INDUSTRIES = {
    "Life science incl. pharma": (2, 1, 3, 4),
    "Deep tech": (3, 1, 4, 4),
    "Software & AI": (3, 2, 6, 8),
    "Market-ready industry": (3, 1, 6, 6),
}
# Matrices transcribed from the Guide to University Standard Licensing, p. 14.
# Rows are in ascending order in the software even where the source prints
# them descending. Values reproduce the original matrix scores.
MATRICES = {
    "Supply & demand": (
        [5, 10, 25, 50, 100, 250, 500, 1000, 2500],
        [2, 4, 6, 8, 10, 15, 20, 25, 30],
        [[2 * (i + j - 8) for j in range(9)] for i in range(9)],
    ),
    "Technology maturation": (
        list(range(9)), list(range(1, 10)),
        [[2 * (j - i) for j in range(9)] for i in range(9)],
    ),
    "Required effort": (
        [1, 2, 5, 10, 25, 50, 100, 200, 500],
        list(range(9)),
        [[8 - i - j for j in range(9)] for i in range(9)],
    ),
    "IP position": (
        list(range(1, 10)), list(range(1, 10)),
        [[i + j - 8 for j in range(9)] for i in range(9)],
    ),
}
FACTORS = [.25, .37, .49, .63, .74, .86, 1, 1.12, 1.23, 1.37]
# Table 8 fixed buyout matrix (values in million DKK).
BUYOUT = (
    [25, 50, 100, 250, 500, 1000, 5000, 10000],
    [1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 5.5, 6],
    [
        [.1, .1, .1, .125, .15, .175, .2, .225, .25, .275, .3],
        [.1, .15, .2, .25, .3, .35, .4, .45, .5, .55, .6],
        [.2, .3, .4, .5, .6, .7, .8, .9, 1, 1.1, 1.2],
        [.5, .75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3],
        [1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 5.5, 6],
        [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        [10, 15, 20, 25, 30, 35, 40, 45, 50, 50, 50],
        [20, 30, 40, 40, 40, 45, 50, 50, 50, 50, 50],
    ],
)

def weights(axis, x):
    x = max(axis[0], min(axis[-1], x))
    i = min(len(axis) - 2, max(0, bisect_right(axis, x) - 1))
    t = (x - axis[i]) / (axis[i + 1] - axis[i])
    return [(i, 1 - t), (i + 1, t)]

def interpolate(matrix, y, x):
    ys, xs, z = matrix
    return sum(z[i][j] * a * b for i, a in weights(ys, y)
               for j, b in weights(xs, x))

def calculate(industry, sam, cagr, trl, time, investment, barriers, coverage, strength, margin):
    pairs = [(sam, cagr), (time, trl), (investment, barriers), (strength, coverage)]
    scores = {k: interpolate(m, *p) for (k, m), p in zip(MATRICES.items(), pairs)}
    base, lo, hi, stack = INDUSTRIES[industry]
    factor = FACTORS[min(9, max(0, int(margin // 10)))]
    raw = (base + .1 * sum(scores.values())) * factor
    return dict(base=base, floor=lo, cap=hi, stack=stack,
                scores=scores, factor=factor, raw=raw,
                royalty=max(lo, min(hi, raw)))

def buyout(sam, royalty):
    return interpolate(BUYOUT, sam, royalty) * 1_000_000

def taf(year):
    return 0 if year < 3 else 15_000 if year == 3 else 30_000 if year == 4 else 50_000

def annual(year, sales, royalty):
    fee = taf(year)
    gross = sales * royalty / 100
    return fee, gross, max(0, gross - fee), max(fee, gross)

def exit_windfall(valuation):
    return 375_000 if valuation < 15 else 750_000 if valuation <= 35 else 1_500_000

BIG = {"Incremental": 1_000_000, "Moderate": 3_000_000, "Radical": 7_500_000}
