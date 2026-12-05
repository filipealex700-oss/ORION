# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-PT/1.1.0/).

## [Não publicado]

### Alterado
- Triagem do repositório: o framework de agentes saiu para
  [axiom-framework](https://github.com/filipealex700-oss/axiom-framework); a app ficou com 6 315
  linhas de Python em vez de 324 125.
- Removidos `agente_autonomo.py`, `auto_aprender.py`, `test_orion.py`, `utils/daemon_autonomy.py`
  e `iniciar_core.bat` (duplicados ou mortos).
- Dependências do framework retiradas do `pyproject.toml`; import de `orion` passou a ser proibido
  pelo ruff.

### Adicionado
- `.editorconfig`, `CONTRIBUTING.md`, `SECURITY.md`, este changelog e templates de issue/PR.

## [2.0.0] - 2026-12-04
- Versão inicial pública: app desktop (Windows), voz PT-PT, memória SQLite, 67 ferramentas.
