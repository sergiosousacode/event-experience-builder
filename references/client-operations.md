# Operação de projetos de clientes

Use este fluxo para preparar um site com o Event Experience Builder v1.1.0 e o Starter v1.0.0. O briefing pode começar por conversa, pela planilha oficial ou pelo JSON interno já convertido.

## Atendimento e estrutura privada

Confirme tipo de projeto, público, objetivo, ação principal, escopo, responsáveis, orçamento, prazo e disponibilidade. Escolha modalidade e direção visual separadamente. Leia a referência visual aplicável antes de definir Theme. Se o atendimento for conversacional, a skill pode orientar o desenvolvimento diretamente. Use Excel ou JSON quando quiser operar a conversão e a validação automatizadas.

A partir da raiz deste projeto, use Python 3.11 ou superior e Node.js 22 com Intl. A instalação segue o ambiente Python do projeto. Os comandos de QA do site usam npm e as dependências do lockfile do Starter.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-briefing.txt

clientes="$HOME/projetos/profissional/event-experience-clientes"
python3 scripts/create-client.py --id 2027-001 --slug congresso-exemplo --base-dir "$clientes"
cliente="$clientes/2027-001-congresso-exemplo"
```

```text
2027-001-congresso-exemplo/
├── briefing.xlsx
├── materiais/
├── documentos/
└── site/
```

O cliente recebe uma cópia íntegra do template. IDs e slugs aceitam letras ASCII minúsculas, dígitos e hífens internos. A raiz do cliente fica privada e fora de um repositório Git. Reserve `site/` para uma cópia independente do Starter. Prepare essa cópia a partir da versão v1.0.0. Só o diretório `site/` pode se tornar o repositório do cliente.

Com o Starter disponível localmente, copie a versão aprovada para o diretório reservado. Ajuste o caminho de origem para sua instalação.

```sh
starter="$HOME/projetos/profissional/event-experience-starter"
git -C "$starter" archive v1.0.0 | tar -x -C "$cliente/site"
```


## Converter, validar e desenvolver

Preencha `briefing.xlsx` com dados verificados. Guarde documentos e evidências em `documentos/` e arquivos de trabalho em `materiais/`. Use a estrutura de caminhos do [contrato do briefing](briefing-contract.md) para preparar imagens e variantes. Se o cliente já entregou JSON, guarde-o fora de `site/` e prossiga para a validação.

```sh
python3 scripts/convert-briefing.py \
  --input "$cliente/briefing.xlsx" --output "$cliente/documentos/briefing.json"

python3 scripts/validate-briefing.py --input "$cliente/documentos/briefing.json"

python3 scripts/generate-event-config.py --mode desenvolvimento \
  --input "$cliente/documentos/briefing.json" --site-dir "$cliente/site" \
  --materials-dir "$cliente/materiais" --overwrite
```

O exemplo presume que `site/` já contém o `event.ts` inicial do Starter. Use `--overwrite` apenas quando a substituição desse arquivo estiver autorizada. A saída é `site/src/content/event.ts`. O modo preliminar conserva `demo` ou usa `draft` para conteúdo oficial, desliga indexação, remove o destino externo de inscrição e encerra CTAs nativos de inscrição que estavam abertos. Na falta de um retrato autorizado e utilizável, o Starter usa as iniciais. Deixe a prévia em ambiente com controle de acesso. `noindex` é uma indicação a mecanismos de busca.

Em Express, os tokens e a variante fornecidos são preservados. Em Premium, a configuração emite a modalidade e deixa a aplicação visual para Theme. Use a direção visual indicada no relatório como referência para aplicar os tokens e revisar contraste, tipografia, responsividade e estados interativos.

## Revisar e preparar publicação

Resolva erros impeditivos e registre a decisão sobre avisos. Confirme aprovação do conteúdo, direitos sobre os ativos e destinos externos com os responsáveis. Revise extensões e valide se a versão final do site contempla o escopo.

```sh
python3 scripts/validate-briefing.py --level publicacao \
  --input "$cliente/documentos/briefing.json" --materials-dir "$cliente/materiais"

python3 scripts/generate-event-config.py --mode publicacao \
  --input "$cliente/documentos/briefing.json" --site-dir "$cliente/site" \
  --materials-dir "$cliente/materiais" --overwrite

(
  cd "$cliente/site" || exit 1
  npm ci
  npm run lint
  npm run typecheck
  npm test
  npm run build
  NEXT_STATIC_EXPORT=1 npm run build
)
```

A geração final repete a validação de publicação. Para antecipar a avaliação de vencimento, use `--as-of AAAA-MM-DD` com data atual ou futura em UTC. Recursos fora do contrato nativo mantidos no briefing e metadados avançados de parceiros impedem a geração final integrada. Registre o escopo da extensão em documentos privados e ajuste o briefing usado para geração somente após resolver a incompatibilidade com o cliente. O gerador copia apenas retratos e respectivas variantes usados em seções visíveis e imagem social usada pelo SEO oficial. As imagens são conferidas por formato raster e seus bytes são preservados. Revise metadados, licença, crédito e consentimento antes de aprová-las. Arquivos públicos existentes de conteúdo diferente exigem resolução manual, inclusive com `--overwrite`.

Antes de liberar o site, inspecione `out/`, a configuração gerada, imagens, links, responsividade, inscrições, indexação e dados estruturados. Revise o export com o responsável e solicite aprovação humana antes da publicação. Mantenha briefing, orçamento, documentos e evidências de autorização fora do repositório do site. O preparo local termina com os artefatos verificados.

## Projetos que exigem adaptações

| Projeto ou recurso | Plano de implementação |
| --- | --- |
| Casamento Classic Premium | Use a configuração preliminar de hero e conteúdo editorial. Planeje RSVP por convite e dados de convidados em serviço separado. Modele cerimônia e recepção como locais distintos e teste conteúdo e navegação em dispositivos móveis. |
| Institucional permanente sem evento datado | Preserve a ausência de datas. Planeje detalhes institucionais sem estados pré ou pós-evento, SEO próprio e rotas para serviços e portfólio. Valide o formulário e o tratamento de dados antes de publicar. |
| Extensões e ativos especiais | Defina a adaptação ou integração com o cliente. Revise imagens vetoriais, arquivos externos, licenças e metadados separadamente. Gere a configuração nativa apenas onde o contrato se aplica. |

O fluxo de arquivos requer um sistema com suporte a descritores de diretório e `O_NOFOLLOW`. A geração conserva ativos públicos antigos que já existiam no site. Revise a necessidade de remover arquivos obsoletos antes de publicar uma nova versão.
