% Ejercicio 2: efecto de agregar un cero z = -1/a
% G(s) = (a s + 1)/(s^2 + 0.6 s + 1)
clear; clc; close all
a = [0 0.1 0.3 0.5 1 3];
t = 0:0.01:25;
estilos = {'k-','b-','g-.','m:','r--','c-'};
for i = 1:length(a)
    G = tf([a(i) 1], [1 0.6 1]);
    y = step(G, t);
    plot(t, y, estilos{i}, 'LineWidth', 1.5); hold on
    fprintf('a = %4.1f :  ', a(i));
    [tr,tp,Mp,ts] = parametros_escalon(G, 25);
    leyenda{i} = sprintf('a = %.1f', a(i));
end
grid on; legend(leyenda)
xlabel('Tiempo (s)'); ylabel('y(t)')
title('Ejercicio 2: efecto de un cero en z = -1/a')
