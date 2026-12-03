% Reporte 4: uso de LTI Viewer (Linear System Analyzer)
G  = tf(16, [1 10 18 16]);
Ga = tf(2, [1 2 2]);
ltiview('step', G, Ga)     % en versiones recientes: linearSystemAnalyzer('step',G,Ga)
% En la ventana: clic derecho -> Characteristics -> Peak Response,
% Settling Time, Rise Time, Steady State.
% Para que el tiempo de subida sea 0-100% y el establecimiento al 2%:
% clic derecho -> Properties -> Options -> Rise time from 0 to 100 %,
% Settling time within 2 %.
