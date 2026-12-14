"""Análisis de patrones entre sesiones (sustituye a la antigua nube de palabras).

- text.py: tokeniza, normaliza y lematiza el texto de una nota (simplemma, sin red).
- store.py: guarda los conteos por nota en NoteTerm y los mantiene al día.
- report.py: arma la pestaña «Análisis» del expediente (burbujas, mapa de calor, fragmentos).

Todo se calcula en el servidor para el psicólogo dueño: no se generan imágenes ni archivos y nada
sale a servicios externos.
"""
