# Event Experience Builder

Ferramentas e referências para transformar o briefing de um evento em um site Express ou Premium. O Builder converte a planilha, valida o escopo e projeta os campos públicos para o Starter. O Starter fornece a aplicação Next.js. Cada site de cliente tem sua própria cópia, conteúdo e identidade visual.

| Componente | Compatibilidade documentada |
| --- | --- |
| Builder | Versão oficial 1.2.0. O [changelog](CHANGELOG.md#v120-2026-11-28) reúne as mudanças do lançamento. |
| Briefing | `schemaVersion: 1` no [Schema Draft 2020-12](references/briefing-schema.json). |
| Starter | Tag `v1.0.0` e contrato `EventConfig` com `schemaVersion: 1`. Use uma cópia independente por cliente. Para outras versões, valide o contrato e a exportação antes de migrar. |

## Instalação

Use Python 3.11 ou superior com `venv` e `pip`, Node.js 22 ou superior com Intl, npm, Git e tar. Use um ambiente POSIX com descritores de diretório, `O_NOFOLLOW` e `flock` para o fluxo de arquivos. Debian é o ambiente de referência. Excel desktop serve para preencher e revisar a planilha. A conversão em linha de comando usa openpyxl.

Execute na raiz do Builder.

```sh
python3 -m venv .venv
printf '%s\n' 'pip==26.3 --hash=sha256:f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13' |
  .venv/bin/python -m pip --isolated install --no-deps --only-binary=:all: \
    --index-url https://pypi.org/simple --require-hashes -r /dev/stdin
.venv/bin/python -m pip --version
.venv/bin/python -m pip --isolated install --index-url https://pypi.org/simple -r requirements-briefing.txt
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s tests -v
```

Atualize o pip do ambiente virtual antes de instalar as bibliotecas. O comando usa a versão estável auditada e verifica o SHA-256 do wheel oficial. Confira se `pip --version` aponta para `.venv/`. Para trabalhar com os exemplos do guia operacional, ative o ambiente com `. .venv/bin/activate`. Ao trocar a versão do instalador, revise os avisos e o hash publicado para o novo wheel. [Wheel oficial do pip 26.3](https://pypi.org/project/pip/26.3/#pip-26.3-py3-none-any.whl)

Mantenha um checkout separado do Starter com a tag `v1.0.0` disponível. Instale as dependências de frontend com `npm ci` na cópia do site, conforme o [guia operacional](references/client-operations.md).

## Usar a skill no Codex

Na raiz do Builder, crie um link simbólico para o diretório inteiro. Faça isso quando o destino ainda estiver livre. Se já existir um link, confira o destino antes de alterá-lo.

```sh
builder="$(pwd -P)"
mkdir -p "$HOME/.agents/skills"
ln -s "$builder" "$HOME/.agents/skills/event-experience-builder"
test -r "$HOME/.agents/skills/event-experience-builder/SKILL.md"
```

No Codex, invoque `$event-experience-builder`. O link mantém scripts, modelos e referências acessíveis a partir da mesma cópia. Para disponibilizar a skill apenas em um projeto, o Codex também procura em `.agents/skills/` desse projeto. Se a skill não aparecer, reinicie o Codex e confira a leitura do arquivo pelo link. [Documentação de skills do Codex](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

## Guias

- [Atendimento e entrega](references/workflow.md) organiza entrevista, aprovações, escopo e responsabilidades.
- [Guia operacional](references/client-operations.md) cobre criação, materiais, prévia, publicação, atualização e rollback.
- [Contrato do briefing](references/briefing-contract.md) documenta os campos, a projeção pública e a matriz técnica e comercial.
- [Diagnóstico](references/troubleshooting.md) reúne erros frequentes e recuperação após interrupções.
- [Limitações conhecidas](references/known-limitations.md) registra os limites do Starter e as verificações pendentes.
- A [planilha oficial](assets/briefing-template.xlsx) é o ponto de partida para o fluxo Excel. Os [briefings fictícios](references/briefing-examples/valid/) permitem testar a validação. O [modelo conceitual de conteúdo](assets/templates/event.example.json) serve para planejamento editorial.
