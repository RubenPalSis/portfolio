# Fuentes incrustadas en el CV

- Antonio Bold: [proyecto Antonio](https://github.com/googlefonts/antonioFont), [fuente variable publicada por Google Fonts](https://github.com/google/fonts/tree/main/ofl/antonio); peso fijo 700. Licencia: `Antonio-OFL.txt`.
- Montserrat Regular y Semibold: [proyecto Montserrat](https://github.com/JulietaUla/Montserrat), [fuente variable publicada por Google Fonts](https://github.com/google/fonts/tree/main/ofl/montserrat); pesos fijos 400 y 600. Licencia: `Montserrat-OFL.txt`.

Las copias de este directorio son instancias estáticas en formato TrueType para ReportLab. Se generaron con FontTools (`fontTools.varLib.instancer --update-name-table`); FontTools no es una dependencia de compilación. Las fuentes se incrustan en el PDF, no se cargan de una CDN.
