"""Reproduce en Python (python-control) los resultados de los scripts .m
y genera las figuras del reporte. Practica 9 y 10, LCA I."""
import numpy as np, control as ct, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt, os
OUT = os.path.join(os.path.dirname(__file__), "..", "figuras")
plt.rcParams.update({"figure.figsize": (7.5, 4.3), "axes.grid": True, "font.size": 10})

def params(G, tfinal):
    t = np.linspace(0, tfinal, 20001)
    t, y = ct.step_response(G, t)
    yf = float(ct.dcgain(G)); k = np.argmax(y); ymax = y[k]
    tp, Mp = t[k], ymax - yf
    if Mp <= 1e-9: Mp, tp = 0.0, np.nan
    i = np.argmax(y >= yf) if np.any(y >= yf) else None
    tr = np.interp(yf, y[i-1:i+1], t[i-1:i+1]) if i else np.nan
    out = np.where(np.abs(y - yf) > 0.02*abs(yf))[0]
    ts = t[out[-1]+1] if len(out) else 0.0
    return dict(tr=tr, tp=tp, Mp=Mp, Mp_pct=100*Mp/yf, ts=ts, yf=yf, t=t, y=y)

def save(name):
    plt.tight_layout(); plt.savefig(os.path.join(OUT, name), dpi=150); plt.close()

# ---------- Ejemplo rampa: 4 metodos ----------
G = ct.tf([1], [1, 1, 1]); t = np.arange(0, 12.0001, 0.01)
_, y1 = ct.forced_response(G, t, t)
_, h = ct.impulse_response(G, t); y2 = (np.convolve(h, t)*0.01)[:len(t)]
_, y3 = ct.impulse_response(ct.tf([1], [1, 1, 1, 0, 0]), t)
_, y4 = ct.step_response(ct.tf([1], [1, 1, 1, 0]), t)
plt.plot(t[::20], y1[::20], 'b+', label='1) lsim'); plt.plot(t, y2, 'r', label='2) convolución')
plt.plot(t, y3, 'm:', lw=2, label='3) impulse(G/s²)'); plt.plot(t, y4, 'c--', label='4) step(G/s)')
plt.plot(t, t, 'k--', label='rampa unitaria'); plt.legend(); plt.xlabel('tiempo (s)'); plt.ylabel('y(t)')
plt.title('Respuesta a la rampa unitaria por cuatro métodos'); save('ej_rampa.png')
print("rampa: max diff metodos", max(abs(y1-y3)), max(abs(y2-y3)), max(abs(y4-y3)))

# ---------- Ejercicio 1 ----------
K, wn, z = 1, 1, 0.3
G = ct.tf([K*wn**2], [1, 2*z*wn, wn**2]); t = np.arange(0, 20.0001, 0.05)
_, ys = ct.step_response(G, t); wd = wn*np.sqrt(1-z**2)
ya = K*(1 - np.exp(-z*wn*t)*(np.cos(wd*t) + z/np.sqrt(1-z**2)*np.sin(wd*t)))
plt.plot(t, ys, 'b', lw=2.5, label='step(G)'); plt.plot(t, ya, 'r--', lw=2, label='analítica (9.14)')
plt.legend(); plt.xlabel('Tiempo (s)'); plt.ylabel('y(t)')
plt.title('Ejercicio 1: K=1, ωn=1, ζ=0.3'); save('ejercicio1.png')
print("Ej1 error max:", np.max(np.abs(ys-ya)))
p = params(G, 25); print("Ej1 params:", {k: round(v, 4) for k, v in p.items() if k not in 't y'})

# ---------- Ejercicio 2 ----------
t = np.arange(0, 25.0001, 0.01); st = ['k-', 'b-', 'g-.', 'm:', 'r--', 'c-']
print("Ej2:")
for a, s in zip([0, 0.1, 0.3, 0.5, 1, 3], st):
    G = ct.tf([a, 1], [1, 0.6, 1]); _, y = ct.step_response(G, t)
    plt.plot(t, y, s, lw=1.6, label=f'a = {a}')
    p = params(G, 25); print(f"  a={a}: tr={p['tr']:.3f} tp={p['tp']:.3f} Mp={p['Mp']:.3f} ({p['Mp_pct']:.1f}%) ts={p['ts']:.2f}")
plt.legend(); plt.xlabel('Tiempo (s)'); plt.ylabel('y(t)')
plt.title('Ejercicio 2: G(s)=(as+1)/(s²+0.6s+1)'); save('ejercicio2.png')

# ---------- Reporte 2 ----------
den = [1, 10, 18, 16]; G = ct.tf([16], den); Ga = ct.tf([2], [1, 2, 2])
print("polos:", np.roots(den), "K=", ct.dcgain(G))
t = np.arange(0, 8.0001, 0.01)
_, y = ct.step_response(G, t); _, ya = ct.step_response(Ga, t)
plt.plot(t, y, 'b', lw=2.5, label='original 16/(s³+10s²+18s+16)')
plt.plot(t, ya, 'r--', lw=2, label='aproximado 2/(s²+2s+2)'); plt.axhline(1, color='k', lw=.8)
plt.legend(loc='lower right'); plt.xlabel('Tiempo (s)'); plt.ylabel('y(t)')
plt.title('Reporte 2: sistema original vs. aproximación de 2º orden'); save('reporte2.png')

# ---------- Reporte 3 ----------
wn = np.sqrt(2); z = 1/np.sqrt(2); wd = wn*np.sqrt(1-z**2); b = np.arccos(z)
an = dict(tr=(np.pi-b)/wd, tp=np.pi/wd, Mp=np.exp(-z*np.pi/np.sqrt(1-z**2)), ts=4/(z*wn))
pg, pa = params(G, 10), params(Ga, 10)
print("analitico:", an)
for n, p in [('orig', pg), ('aprox', pa)]:
    print(n, {k: round(v, 4) for k, v in p.items() if k not in 't y'})

# ---------- Reporte 4: grafica tipo LTI Viewer con marcadores ----------
fig, ax = plt.subplots()
for p, c, lbl in [(pg, 'b', 'G original'), (pa, 'r', 'G aproximada')]:
    ax.plot(p['t'], p['y'], c, lw=2, label=lbl)
    yi = lambda tt: np.interp(tt, p['t'], p['y'])
    ax.plot(p['tr'], yi(p['tr']), c+'s', ms=7); ax.plot(p['tp'], yi(p['tp']), c+'o', ms=7)
    ax.plot(p['ts'], yi(p['ts']), c+'^', ms=8)
ax.axhline(1, color='k', lw=.8); ax.axhspan(0.98, 1.02, color='gray', alpha=.15)
ax.annotate(f"tp={pg['tp']:.2f} s\nMp={pg['Mp']:.3f}", (pg['tp'], 1+pg['Mp']), (4.3, 0.75),
            arrowprops=dict(arrowstyle='->', color='b'), color='b')
ax.annotate(f"tr={pg['tr']:.2f} s", (pg['tr'], 1), (0.6, 1.08), arrowprops=dict(arrowstyle='->', color='b'), color='b')
ax.annotate(f"ts={pg['ts']:.2f} s", (pg['ts'], np.interp(pg['ts'], pg['t'], pg['y'])), (6.5, 0.85),
            arrowprops=dict(arrowstyle='->', color='b'), color='b')
ax.set_xlim(0, 10); ax.set_ylim(0, 1.15); ax.legend(loc='lower right')
ax.set_xlabel('Tiempo (s)'); ax.set_ylabel('Amplitud')
ax.set_title('Reporte 4: marcadores ■ tr, ● tp, ▲ ts (banda ±2%)'); save('reporte4.png')
print("stepinfo orig:", ct.step_info(G, SettlingTimeThreshold=0.02, RiseTimeLimits=(0.1, 0.9)))
