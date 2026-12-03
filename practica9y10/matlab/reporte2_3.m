% Reporte 2 y 3: sistema dominante de segundo orden
% G(s) = 16/(s^3 + 10 s^2 + 18 s + 16)
clear; clc; close all
den = [1 10 18 16];
G   = tf(16, den);
p   = roots(den)                    % polos: -8, -1+j, -1-j

s = tf('s');
factor = (s - p(2))*(s - p(3))      % s^2 + 2 s + 2
K = dcgain(G)                       % K = G(0) = 1

% Se desprecia el polo en -8 cuidando la ganancia: 16/8 = 2
Ga = tf(2, [1 2 2])
wn   = sqrt(2)                      % wn^2 = 2
zeta = 2/(2*wn)                     % 2*zeta*wn = 2

% --- Comparacion grafica ---
t = 0:0.01:8;
step(G, t); hold on; step(Ga, t); grid on
legend('Original (3er orden)', 'Aproximado (2o orden)')

% --- Reporte 3: valores del programa contra expresiones analiticas ---
disp('Programa, sistema original:');   parametros_escalon(G, 10);
disp('Programa, sistema aproximado:'); parametros_escalon(Ga, 10);
wd   = wn*sqrt(1 - zeta^2);
beta = acos(zeta);
tr_a = (pi - beta)/wd
tp_a = pi/wd
Mp_a = exp(-zeta*pi/sqrt(1 - zeta^2))
ts_a = 4/(zeta*wn)
