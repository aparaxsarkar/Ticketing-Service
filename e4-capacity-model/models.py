"""Two capacity models.

USL (fitted):    X(N) = l*N / (1 + a(N-1) + b*N(N-1))
Bound:            X(N) = min(N * X(1), ceiling), with the ceiling taken either
                  from the design (1 / lock_time) or from the highest throughput seen in E1
"""


def fit_usl(cap):
    ns = sorted(cap)
    rows = [[1, n - 1, n * (n - 1)] for n in ns]
    y = [n / cap[n] for n in ns]  # N/X is linear in the coefficients

    def solve(cols):
        A = [[sum(r[i] * r[j] for r in rows) for j in cols] for i in cols]
        b = [sum(r[i] * v for r, v in zip(rows, y)) for i in cols]
        m = len(cols)
        for i in range(m):
            for k in range(i + 1, m):
                f = A[k][i] / A[i][i]
                A[k] = [a - f * c for a, c in zip(A[k], A[i])]
                b[k] -= f * b[i]
        x = [0.0] * m
        for i in reversed(range(m)):
            x[i] = (b[i] - sum(A[i][k] * x[k] for k in range(i + 1, m))) / A[i][i]
        return x

    c = solve([0, 1, 2])
    if c[1] < 0 or c[2] < 0:  # negative coefficients are not physical: drop terms
        c = solve([0, 1]) + [0.0]
        if c[1] < 0:
            c = solve([0]) + [0.0, 0.0]
    return dict(lam=1 / c[0], alpha=c[1] / c[0], beta=c[2] / c[0])


def usl(p, n):
    return p["lam"] * n / (1 + p["alpha"] * (n - 1) + p["beta"] * n * (n - 1))


def bound(x1, ceiling, n):
    return min(n * x1, ceiling)


def predict(cap, n, lock_ms):
    p = fit_usl(cap)
    return dict(measured=cap, usl=p, x1=cap[1], lock_ms=lock_ms, n=n,
                predicted=dict(usl=usl(p, n), bound_design=bound(cap[1], 1000 / lock_ms, n),
                               bound_measured=bound(cap[1], max(cap.values()), n)))
