function [tr, tp, Mp, ts, yfinal] = parametros_escalon(G, tfinal)
% PARAMETROS_ESCALON  Calcula las especificaciones de respuesta transitoria
% a partir de los datos generados por la funcion step.
%   [tr,tp,Mp,ts,yfinal] = parametros_escalon(G)
%   [tr,tp,Mp,ts,yfinal] = parametros_escalon(G, tfinal)
%
%   tr : tiempo de subida (primera vez que y(t) alcanza el valor final, 0-100%)
%   tp : tiempo de pico (instante en que ocurre el maximo)
%   Mp : maximo sobreimpulso medido respecto al valor final (ymax - yfinal)
%   ts : tiempo de establecimiento (criterio del 2% del valor final)
%
% Practica 9 y 10 - Laboratorio de Control Analogico I, UMSNH-FIE
% Alumno: Carlos Ivan Martinez Nava

    % --- 1. Respuesta al escalon con resolucion temporal fina ---
    if nargin < 2
        [~, tAuto] = step(G);          % Matlab elige el horizonte de simulacion
        tfinal = tAuto(end);
    end
    t = linspace(0, tfinal, 20001)';   % vector de tiempo con paso pequeno
    y = step(G, t);                    % salida del sistema ante escalon unitario

    % --- 2. Valor final (estado estable) ---
    yfinal = dcgain(G);                % K = G(0)

    % --- 3. Tiempo de pico y maximo sobreimpulso ---
    [ymax, kmax] = max(y);             % valor maximo y su indice
    tp = t(kmax);                      % instante del maximo
    Mp = ymax - yfinal;                % sobreimpulso absoluto
    if Mp <= 0                         % respuesta sin sobreimpulso
        Mp = 0;  tp = NaN;
    end

    % --- 4. Tiempo de subida: primer cruce del valor final ---
    k = find(y >= yfinal, 1, 'first');
    if isempty(k)
        tr = NaN;                      % nunca alcanza el valor final
    else
        % interpolacion lineal entre las dos muestras que rodean el cruce
        tr = interp1(y(k-1:k), t(k-1:k), yfinal);
    end

    % --- 5. Tiempo de establecimiento (banda del 2%) ---
    banda = 0.02*abs(yfinal);
    fuera = find(abs(y - yfinal) > banda);   % muestras fuera de la banda
    if isempty(fuera)
        ts = 0;
    else
        ts = t(fuera(end) + 1);        % primer instante despues de la ultima salida
    end

    % --- 6. Reporte en pantalla ---
    fprintf('Valor final      yfinal = %.4f\n', yfinal);
    fprintf('Tiempo de subida tr     = %.4f s\n', tr);
    fprintf('Tiempo de pico   tp     = %.4f s\n', tp);
    fprintf('Max. sobreimp.   Mp     = %.4f (%.2f %%)\n', Mp, 100*Mp/yfinal);
    fprintf('Tiempo establec. ts     = %.4f s (2%%)\n', ts);
end
