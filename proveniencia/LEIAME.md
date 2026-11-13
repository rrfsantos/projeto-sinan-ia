# Procedência do código dos experimentos

Cópias exatas do `sinan_ia.py` de commits publicados no repositório, usadas pelo notebook 06 para provar,
sem Git e sem tabelas declaradas, com que código um experimento foi criado e o que mudou desde então.

| Arquivo | Commit | SHA-256 (12) | Uso |
|---|---|---|---|
| `sinan_ia_01cf4c5.py` | 01cf4c5 | a98bd659136c | código que criou o experimento v1.4.0 (01–05, treino e seleção; 1º acesso ao teste) |
| `sinan_ia_f84f8e8.py` | f84f8e8 | b37b5d058035 | código do 2º acesso ao teste (correções só em métricas) |

Verificação independente: o SHA-256 do arquivo arquivado deve ser igual ao `sha256_modulo` gravado em
`resultados/<experimento>/config.json`; e, num clone do repositório,
`git show 01cf4c5:sinan_ia.py | sha256sum` deve dar o mesmo valor.
