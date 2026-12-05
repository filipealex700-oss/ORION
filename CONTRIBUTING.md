# Contribuir para o ORION

## Preparar o ambiente

```bash
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
cp config.example.json config.json
```

O `config.json` e o `.env` nunca são versionados.

## Correr a aplicação

```bash
python main.py            # janela normal
python main.py --texto    # só teclado, sem microfone
```

## Antes de abrir um PR

```bash
python -m compileall -q .
ruff check .
```

O `ruff` ainda tem dívida técnica da triagem; um PR não deve aumentar a contagem de erros.

## Convenção de commits

- `feat:` funcionalidade nova
- `fix:` correção de comportamento
- `chore:` manutenção, dependências, ficheiros de higiene
- `docs:` documentação
- `refactor:` alteração sem mudança de comportamento

Um assunto por PR. Se o PR muda comportamento, inclui teste ou explica no corpo porque não dá.

## Estilo

- Interface e mensagens em português; nomes de funções e variáveis em português, como no resto do código.
- Caminhos sempre derivados de `config.BASE`, nunca absolutos de máquina.
- Código específico de Windows fica atrás de uma verificação de plataforma.
