% Ejercicio 1: comparar step() con la respuesta analitica (9.14)
% K = 1, wn = 1, zeta = 0.3
clear; clc; close all
K = 1; wn = 1; z = 0.3;
G = tf(K*wn^2, [1 2*z*wn wn^2]);

t  = 0:0.05:20;
y1 = step(G, t);                                   % respuesta numerica

wd = wn*sqrt(1 - z^2);                             % (9.15)
y2 = K*(1 - exp(-z*wn*t).*(cos(wd*t) + z/sqrt(1-z^2)*sin(wd*t)));  % (9.14)

plot(t, y1, 'b', 'LineWidth', 2); hold on
plot(t, y2, 'r--', 'LineWidth', 2); grid on
legend('step(G)', 'Analitica (9.14)')
xlabel('Tiempo (s)'); ylabel('y(t)')
title('Ejercicio 1: K=1, \omega_n=1, \zeta=0.3')
fprintf('Error maximo entre ambas = %.2e\n', max(abs(y1(:) - y2(:))));
