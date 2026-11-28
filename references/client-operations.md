# Operação de projetos de clientes

Use este fluxo para preparar ou manter um site com o Builder e o Starter v1.0.0. O briefing pode começar por conversa, pela planilha oficial ou pelo JSON interno já convertido.

## Atendimento e estrutura privada

Conduza a [entrevista de atendimento](workflow.md) e registre escopo e aprovações. Para Excel, preencha uma cópia da planilha oficial, mantendo os nomes das abas e os cabeçalhos. Digite instantes como texto ISO com `Z` ou offset. Informe o orçamento na unidade da moeda e o valor de ingresso em centésimos. Use o [contrato](briefing-contract.md#limites-e-formatos) para revisar tipos, unidades e seletores. Se o cliente entregou JSON, comece pela validação.

Ative o ambiente instalado conforme o [README](../README.md). Execute os comandos na raiz do Builder.

```sh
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

Com o Starter disponível localmente, importe a tag aprovada no diretório `site/` vazio. Ajuste o caminho de origem para sua instalação.

```sh
starter="$HOME/projetos/profissional/event-experience-starter"
git -C "$starter" archive v1.0.0 | tar -x -C "$cliente/site"
```


## Converter, validar e desenvolver

Preencha `briefing.xlsx` com dados verificados. Guarde documentos e evidências em `documentos/` e arquivos de trabalho em `materiais/`. Use a estrutura de caminhos do [contrato do briefing](briefing-contract.md) para preparar imagens e variantes. Se o cliente já entregou JSON, guarde-o fora de `site/` e prossiga para a validação.

```sh
python3 scripts/convert-briefing.py \
  --input "$cliente/briefing.xlsx" --output "$cliente/documentos/briefing.json"

python3 scripts/validate-briefing.py --input "$cliente/documentos/briefing.json" \
  --materials-dir "$cliente/materiais"

python3 scripts/generate-event-config.py --mode desenvolvimento \
  --input "$cliente/documentos/briefing.json" --site-dir "$cliente/site" \
  --materials-dir "$cliente/materiais" --prepare
```

Se `site/` estiver sem `event.ts`, execute sem `--prepare` para gravar a configuração inicial. Se a cópia já contém o arquivo de demonstração original da tag v1.0.0, revise a candidata e use `--apply TOKEN`. A saída é `site/src/content/event.ts`. O modo preliminar conserva `demo` ou usa `draft` para conteúdo oficial, desliga indexação, remove o destino externo de inscrição e encerra CTAs nativos de inscrição que estavam abertos. Na falta de um retrato autorizado e utilizável, o Starter usa as iniciais. Para compartilhar prévias, siga as [regras de acesso](#privacidade-e-controle-de-acesso).

Use a [arquitetura](architecture.md#aplicação-da-direção-visual) para aplicar a direção visual. Em Express, configure seções, variante e tokens. Em Premium, implemente a composição aprovada em Theme e mantenha extensões em componentes próprios.

### Prévia e validação funcional

Em `site/`, execute `npm ci` e `npm run dev` e abra o endereço local indicado pelo Next.js. Revise com o responsável os conteúdos, agenda e fuso, preços, CTAs, imagens e experiência móvel. Em atualizações, compare as seções alteradas e confira os componentes personalizados que consomem os dados. Registre aprovação e pendências conforme os [critérios de qualidade](quality-gates.md).

## Regenerar a configuração de um site existente

Use o mesmo briefing, pasta de materiais, modo e pasta de histórico durante a revisão e a aplicação. Por padrão, a pasta de histórico fica ao lado do briefing. Use `--state-dir` para indicar outra pasta privada existente, fora do site e das saídas públicas. Guarde essa pasta junto dos documentos do cliente e fora do repositório do site.

```sh
gerar_evento() {
  python3 scripts/generate-event-config.py --mode desenvolvimento \
    --input "$cliente/documentos/briefing.json" --site-dir "$cliente/site" \
    --materials-dir "$cliente/materiais" --state-dir "$cliente/documentos" "$@"
}

gerar_evento --dry-run
gerar_evento --prepare
```

`--dry-run` mostra o estado, os caminhos alterados e a previsão de imagens sem gravar arquivos. `--prepare` guarda `event.candidato.ts` e `comparacao.json` com os valores anteriores e candidatos no caminho privado informado pelo comando. Examine inclusões, remoções, alterações e reordenações. Dias, atividades, palestrantes e ingressos com IDs únicos são comparados por ID. Outras listas podem aparecer como uma alteração do conjunto.

Com a versão aprovada, execute `gerar_evento --apply TOKEN` com o token da prévia. O token vincula o site, a configuração instalada, a candidata e os bytes dos materiais selecionados. Mudanças nesses dados exigem nova revisão. A aplicação revalida o briefing e os materiais, guarda o backup antes da troca atômica e copia apenas novas imagens. Um destino público com bytes diferentes impede a aplicação. Arquivos públicos anteriores, inclusive imagens que ficaram sem referência, permanecem no site. `--overwrite` aceita apenas a criação inicial ou a repetição idêntica sem cópias pendentes.

Se o relatório indicar `revisao-humana`, compare a candidata com o arquivo atual e integre as mudanças editoriais e técnicas manualmente. Isso inclui comentários, imports, funções e mudanças no arquivo gerado. O comparador lê apenas o literal JSON no formato emitido pelo gerador. Para registrar uma geração antiga, execute `--adopt` com o briefing e os materiais originais. O registro exige bytes idênticos aos da configuração atual e grava apenas no histórico privado. Alterações em Theme, componentes e extensões exigem verificação na prévia do site, inclusive quando os arquivos ficaram intactos.

Se uma tentativa for interrompida, siga a [recuperação por diagnóstico](troubleshooting.md#recuperar-após-uma-interrupção).

### Restaurar uma configuração

Use o identificador mostrado em `Backup privado` na aplicação que deseja desfazer.

```sh
python3 scripts/generate-event-config.py --site-dir "$cliente/site" \
  --state-dir "$cliente/documentos" --rollback ID_DO_BACKUP
```

O rollback verifica a integridade do backup e se o `event.ts` atual ainda corresponde à versão instalada naquela aplicação. Ele guarda a configuração deslocada em outro backup e restaura os bytes anteriores por troca atômica. Se o arquivo foi editado depois, revise a recuperação manualmente. O backup JSON contém os bytes anteriores em Base64 e a respectiva soma SHA-256. A restauração é local e mantém os arquivos públicos. Confira as referências da configuração restaurada, gere uma nova prévia e trate qualquer publicação como uma operação separada.

## Revisar compatibilidade com o modelo contratado

Use o relatório de `validate-briefing.py` para comparar a solicitação com a matriz Express e Premium. Revise seções selecionadas sem conteúdo e blocos preenchidos fora da seleção Express. Para cada extensão, confirme se a entrega é editorial, exige mudanças na estrutura do site ou depende de serviço adicional. Um link externo pode atender a um encaminhamento. Para integração, defina a operação, os dados, os responsáveis e o aceite antes da implementação. Registre decisões comerciais e adaptações aprovadas em `documentos/`. [Matriz de compatibilidade](briefing-contract.md#compatibilidade-técnica-e-comercial)

Compare o início e o fim da disponibilidade com o calendário do evento. Defina a transição pós-evento, incluindo o fechamento da inscrição, a manutenção e o destino dos materiais. Se o projeto peça uma janela intencionalmente diferente, registre a justificativa e revise a publicação adaptada com os responsáveis.

## Organizar materiais visuais

```text
cliente/
├── materiais/
│   ├── originais/palestrantes/ana.webp
│   ├── originais/redes/card.webp
│   └── speakers/ana-480.webp
├── documentos/
└── site/
    └── public/
        ├── speakers/ana.webp
        ├── speakers/ana-480.webp
        └── media/social.webp
```

Guarde cada original uma vez, na raiz de `materiais/` ou em um subdiretório. Registre `originais/palestrantes/ana.webp` como `source` e `/speakers/ana.webp` como destino público. Para a imagem social, use `originais/redes/card.webp` e `/media/social.webp`. A variante de retrato em `materiais/speakers/ana-480.webp` é um arquivo preparado para outro tamanho. Ela é localizada pelo destino `/speakers/ana-480.webp`.

Use um derivado no caminho público espelhado dentro de `materiais/` somente quando precisar publicar uma versão preparada, por exemplo para reduzir peso, remover metadados ou entregar WebP a partir de JPEG. Um derivado existente nesse caminho tem precedência para manter a compatibilidade com o fluxo anterior. Confira seu conteúdo antes de gerar. Escolha a extensão pública compatível com o formato real dos bytes. A geração preserva pixels, transparência e metadados do arquivo escolhido.

Avalie WebP foto a foto e compare tamanho e qualidade visual. Para imagens com transparência, confira bordas e aparência sobre os fundos reais do site. Para retratos, prepare larguras que atendam ao tamanho de exibição e à densidade de pixels e mantenha a proporção. O v1 só declara variantes nativas para retratos. Hero e galeria podem definir `srcset` e `sizes` na implementação aprovada. Revise orientação, perfis de cor, canal alfa e metadados antes de liberar cada derivado. [Formato WebP e transparência](https://developers.google.com/speed/webp/docs/riff_container) · [Imagens responsivas](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images)

## Privacidade e controle de acesso

Mantenha planilha, briefing JSON, orçamento, originais, evidências, relatórios e backups na área privada. Guarde `documentos/` e `materiais/` fora do repositório do site e da raiz servida. Restrinja o acesso conforme os responsáveis e mantenha uma cópia protegida do histórico. O gerador cria pastas privadas de histórico com modo `0700` e arquivos com modo `0600`. Trate relatórios como privados, inclusive quando o conteúdo analisado for uma configuração manual.

### Destinos aceitos para gravações privadas

Use uma base privada para `create-client.py` e uma pasta existente como `documentos/` para o JSON do conversor e para `--state-dir`. A política rejeita os componentes completos `public`, `out`, `.next`, `dist`, `build` e `.git`, inclusive aninhados e com outra capitalização. Um nome como `publicacoes-internas` pode ser usado fora do site. Os caminhos são percorridos por descritores de diretório. Caminhos relativos seguem as mesmas regras, inclusive quando há `.` ou `..`, e links simbólicos no percurso são recusados.

O histórico fica fora de `--site-dir`. A política também identifica o `site/` criado pelo Builder quando os marcadores da estrutura do cliente estão presentes e reconhece projetos com `next.config.js`, `.mjs`, `.cjs` ou `.ts`. Isso protege destinos personalizados dentro desses sites sem executar sua configuração. `--overwrite` mantém essas verificações. Se um destino for bloqueado, escolha outra pasta e revise os arquivos já existentes. O Builder conserva esses arquivos.

Uma pasta servida por configuração externa, especialmente fora do projeto, pode ter um nome que o Builder desconhece. Confirme a raiz servida antes de escolher o destino. O redirecionamento de relatórios do terminal é controlado pelo shell. Mantenha também essa saída em área privada.

O validador e o gerador abrem materiais por descritores de diretório, rejeitam caminhos relativos com travessia e recusam links simbólicos nos componentes verificados. Use caminhos públicos reservados e revise extensões que instalem arquivos manualmente. A projeção usa uma lista de propriedades públicas. Revise o export e qualquer conteúdo adicionado fora do gerador.

`noindex` orienta mecanismos de busca. Para restringir quem pode ver uma prévia, use autenticação ou outro controle de acesso no ambiente que a serve.

### Retirar uma imagem revogada

1. Registre a revogação no catálogo privado, use autorização `restrito` para tornar o ativo inelegível e retire o bloco `publication` do ativo restrito no briefing. Identifique as referências no briefing, em Theme, em componentes e no conteúdo.
2. Retire ou substitua essas referências por um material autorizado. Prepare e revise a configuração. Só remova o arquivo de `public/` após conferir os demais consumidores. A regeneração conserva arquivos públicos sem referência.
3. Gere novo `out/` e confira HTML, CSS, metadados e acesso direto ao caminho antigo. Na hospedagem, retire o objeto servido e trate cache ou CDN conforme o ambiente. Verifique a URL antiga após a operação.
4. Registre a retirada e mantenha originais ou evidências segundo a retenção aplicável. Revise backups antes de restaurar uma versão que possa recolocar a referência revogada.

## Aprovar e instalar materiais de extensões

1. Vincule cada imagem à extensão aprovada. Use `extraResources[].publicContent.assetId` quando couber ou mantenha em `documentos/` o mapeamento privado de IDs e componentes. Logotipos individuais de parceiros podem ser registrados em `logoAssetId`. Hero, logotipo do evento e galeria dependem da implementação em Theme ou Content.
2. Com `--materials-dir`, revise os diagnósticos, a origem, o derivado efetivo, a licença, a validade, os créditos, o consentimento, o texto alternativo e os metadados. Confirme a autorização do responsável antes de instalar.
3. Instale apenas a versão aprovada no destino reservado em `site/public/`, sem seguir links simbólicos nem substituir arquivos existentes. Compare os bytes para reutilizar um arquivo idêntico. Em caso de conflito, escolha outro destino e atualize o componente. Use apenas o caminho público no site.
4. Revise a extensão na prévia e na exportação final. Registre a aprovação e mantenha o catálogo, as origens e as evidências privados. Para a geração final nativa, use uma cópia de trabalho do briefing com as extensões já tratadas fora do EventConfig, mantendo o briefing integral em `documentos/`.

## Revisar e preparar publicação

Resolva erros impeditivos e registre a decisão sobre avisos. Confirme aprovação do conteúdo, direitos sobre os ativos e destinos externos com os responsáveis. Revise extensões e valide se a versão final do site contempla o escopo.

```sh
python3 scripts/validate-briefing.py --level publicacao \
  --input "$cliente/documentos/briefing.json" --materials-dir "$cliente/materiais"

python3 scripts/generate-event-config.py --mode publicacao \
  --input "$cliente/documentos/briefing.json" --site-dir "$cliente/site" \
  --materials-dir "$cliente/materiais" --prepare
```

Revise a candidata de publicação e repita o comando com `--apply TOKEN` no lugar de `--prepare`. Depois, valide o site.

```sh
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

A geração final repete a validação de publicação. Para antecipar a avaliação de vencimento, use `--as-of AAAA-MM-DD` com data atual ou futura em UTC. Recursos fora do contrato nativo mantidos no briefing e metadados avançados de parceiros impedem a geração final integrada. Registre o escopo da extensão em documentos privados e ajuste o briefing usado para geração somente após resolver a incompatibilidade com o cliente. O gerador copia retratos e suas variantes na seção visível de palestrantes e a imagem social no modo de publicação oficial com estado `published`. Essa seleção vale em Express e Premium. O relatório distingue imagens registradas, localizadas entre os registros, selecionadas, ignoradas, copiadas e reutilizadas. A contagem de cópias e reutilizações considera os arquivos, incluindo variantes. As imagens são conferidas por formato raster e seus bytes são preservados. Revise metadados, licença, crédito e consentimento antes de aprová-las. Arquivos públicos existentes de conteúdo diferente exigem resolução manual.

A partir da raiz do Builder, execute `python3 scripts/validate-project.py "$cliente/site"` para checar a estrutura e os scripts esperados. Sirva `out/` na raiz em uma prévia local, por exemplo com `python3 -m http.server 8000 --bind 127.0.0.1 --directory "$cliente/site/out"`. Antes de liberar o site, inspecione `out/`, a configuração gerada, imagens, links, responsividade, inscrições, indexação e dados estruturados. Revise o export com o responsável e solicite aprovação humana antes da publicação. Mantenha briefing, orçamento, documentos e evidências de autorização fora do repositório do site. O preparo local termina com os artefatos verificados.

## Projetos que exigem adaptações

| Projeto ou recurso | Plano de implementação |
| --- | --- |
| Casamento Classic Premium | Use a configuração preliminar de hero e conteúdo editorial. Planeje RSVP por convite e dados de convidados em serviço separado. Modele cerimônia e recepção como locais distintos e teste conteúdo e navegação em dispositivos móveis. |
| Institucional permanente sem evento datado | Preserve a ausência de datas. Planeje detalhes institucionais sem estados pré ou pós-evento, SEO próprio e rotas para serviços e portfólio. Valide o formulário e o tratamento de dados antes de publicar. |
| Extensões e ativos especiais | Defina a adaptação ou integração com o cliente. Revise imagens vetoriais, arquivos externos, licenças e metadados separadamente. Gere a configuração nativa apenas onde o contrato se aplica. |

Para decisões sobre arquivos antigos e requisitos do ambiente, consulte [privacidade](#privacidade-e-controle-de-acesso) e [instalação](../README.md#instalação).
