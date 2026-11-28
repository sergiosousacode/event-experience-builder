# Contrato do briefing comercial v1

O [JSON Schema](briefing-schema.json) usa Draft 2020-12. `schemaVersion: 1` versiona o briefing interno. `technical.starterSchemaVersion: 1` registra a versão contratual do Starter que o projeto toma como base. A [planilha oficial](../assets/briefing-template.xlsx) define os campos de entrada do fluxo Excel. Os [exemplos válidos](briefing-examples/valid/) e [inválidos](briefing-examples/invalid/) são fictícios.

## Fronteira de publicação

O JSON de entrada e saída do conversor é privado. Use a [política de destinos privados](client-operations.md#destinos-aceitos-para-gravações-privadas) para escolher o diretório da conversão, os relatórios, as candidatas e o histórico.

| Bloco | Finalidade |
| --- | --- |
| `private` | Dados administrativos e comerciais, controles de uso, marca, implantação e catálogo de ativos. A origem, evidência, autorização e IDs internos ficam no briefing. Do catálogo, projete somente os atributos públicos de ativos selecionados e autorizados. |
| `technical` | Estado editorial, direção visual, parâmetros Express, versão do Starter e formatação. O modo vem de `private.commercial.mode`. Projete as configurações técnicas uma a uma. |
| `content` | Conteúdo elegível para publicação após revisão, inclusive os canais de contato do rodapé e os metadados de SEO. IDs de catálogo servem para junção interna. |
| `extraResources` | Especificações sem campo nativo. `publicContent` pode alimentar uma extensão aprovada. `internalRequirement` fica privado. |

Todos os objetos têm propriedades fechadas. Novos campos exigem revisão do contrato e da versão conforme compatibilidade. Nunca inclua senhas, tokens, chaves, URLs assinadas nem dados de convidados. As expressões de URL rejeitam credenciais no host. Segredos em parâmetros, texto ou caminhos exigem revisão adicional. Nunca copie o briefing integral para `public/`, HTML, JSON-LD ou código cliente.

## Normalização e ativação

- Converta Express e Premium para `express` e `premium`, seletores Sim e Não para booleanos e período para o texto aprovado na planilha. Tipo de projeto, direção visual, modo e período são dimensões independentes.
- Converta células vazias em propriedades omitidas. Remova espaços periféricos e trate células só com espaços como vazias. Ignore exemplos, cabeçalhos e linhas vazias. Agrupe as linhas filhas com os IDs da planilha e preserve a ordem. As chaves de junção consumidas no agrupamento não precisam de cópia no documento normalizado.
- Para cada ficha opcional, `private.sectionActivation.<seção>` igual a `true` exige um bloco completo em `content`. `false` exige que o bloco esteja ausente. Sem seletor, determine o uso pelo conteúdo substantivo da ficha e das listas auxiliares. Rótulos padrão ou personalizados isolados não geram bloco. Preserve os rótulos obrigatórios quando o bloco estiver ativo. Em particular, o rodapé sem decisão explícita exige contato substantivo, navegação preenchida, redes, parceiros ou crédito.
- Conteúdo substantivo incompleto pede correção antes de gerar o bloco. Sinalize conteúdo preenchido com seletor Não, rótulo personalizado isolado e seção pedida no Express sem conteúdo. O JSON Schema valida o documento normalizado. O conversor identifica esses sinais durante a leitura da planilha. O [manual de diagnóstico](troubleshooting.md) orienta a correção.
- Em Express, `technical.sections` continua sendo a lista ordenada de exibição. Pode existir conteúdo completo de uma seção ausente dessa lista, por exemplo, perfis que só alimentam a agenda. Em Premium, a disponibilidade resulta da presença de blocos, na ordem fixa do Starter.
- Projetos sem evento datado podem omitir `content.event.timing`. Ao informar um evento datado, o bloco exige data, fuso e formato. Conteúdo oficial datado exige janela e datas nos dias de agenda. Para demo, omita datas de dias pendentes e a janela ausente. Formato online exige rótulo, omite cidade e impede o bloco de localização física. Essa restrição evita guardar conteúdo de localização que o Starter ocultaria.
- Período temporário exige uma ação de encerramento e admite data inicial pendente. Redirecionar exige destino HTTPS. Período permanente permite registrar o início, com encerramento e redirecionamento omitidos. Calcule o fim de um período temporário em dias corridos a partir de `availability.startsAt`, no fuso acordado.

## Limites e formatos

- Use validação Draft 2020-12 **com asserção de `format` habilitada**, inclusive para `date`, `date-time`, `uri` e `email`. Por padrão, alguns validadores tratam `format` como anotação. Datas são `AAAA-MM-DD`, horários são `HH:mm` de 00:00 a 23:59 e instantes são RFC 3339 com segundos e `Z` ou offset explícito, com até três casas de milissegundos. Os limites de cada campo estão no Schema.
- IDs têm até 64 caracteres ASCII em minúsculas, com dígitos e separadores internos `-` ou `_`. Em geral, rótulos têm até 200 caracteres, textos longos até 5.000 e listas repetíveis até 100 itens. Navegação, dimensões e demais campos especializados têm limites próprios.
- Links públicos são HTTPS, com hostname de domínio ASCII, incluindo nomes internacionalizados em Punycode. Origens de SEO usam apenas esquema, host e porta opcional. Caminhos públicos começam com uma barra e admitem segmentos de letras ASCII, dígitos, ponto, hífen e sublinhado, sem segmentos de navegação, query ou fragmento. Origens de trabalho admitem também caminho relativo de entrega.
- Orçamento e ingressos usam inteiros em centésimos da moeda indicada, até 99.999.999.999 centésimos. Converta o orçamento decimal da planilha com aritmética decimal, por exemplo `4500,00` em `450000`. Orçamento aceita zero e exige código de moeda. Ingresso pago exige valor positivo. Ingresso gratuito omite valor. A moeda de ingressos vem de `technical.formatting.currency` e o Starter usa BRL por padrão. A formatação monetária segue a convenção de divisão por 100 do Starter.
- O briefing restringe ajustes Express a HEX de seis dígitos, pilha simples de fontes e comprimento positivo com unidade aceita pelo Schema. Customizações CSS mais amplas exigem trabalho na camada Theme.

## Projeção para EventConfig v1

| Briefing | EventConfig v1 e transformação |
| --- | --- |
| `technical.starterSchemaVersion`, `kind`, `status` | `schemaVersion`, `kind` e `status`. `status` existe somente no ramo oficial. |
| `private.commercial.mode`, `technical.heroVariant`, `sections`, `theme` | `experience.mode`; em Express, `experience.hero`, `sections` e `theme`. Premium emite somente o modo. `technical.visualDirection` orienta Theme. |
| `technical.formatting` | `formatting`, com as quatro chaves existentes. |
| `content.event` | `details`. Copie título, edição, descrição e o ramo de formato. Promova `timing.date`, `timeZone` e `window` para `details`. Demo usa `window: null` quando ausente. Se `timing` estiver ausente, sinalize que o projeto exige adaptação antes de emitir EventConfig. |
| `content.hero`, `about`, `schedule`, `location` | Blocos de mesmo nome em `content`. Em `about`, complete `pillars: []` quando omitido. Em agenda demo, preencha datas omitidas com `null`. |
| `content.speakers` | `content.speakers`. Para `photoAssetId`, resolva um retrato publicado e autorizado. Crie `photo` com `src` derivado de `publication.path`, `alt`, dimensões e variantes `{ src, width }`. Preserve somente links aprovados. |
| `content.registration` | `content.registration`. Promova `destination` a `registrationDestination` apenas no ramo oficial. O esquema exige destino HTTPS em inscrição aberta, visível e oficialmente publicada por política de briefing. Para pós-evento, ajuste o estado comercial da inscrição para `closed` quando apropriado. O Starter calcula a disponibilidade efetiva no build. |
| `content.footer` | `content.footer`. Complete `navigation: []` quando omitido. De `partners.entries[]`, emita `partners.names[]`. Categoria, site e logo individuais ficam para extensão. |
| `content.seo` | `seo`. Para demo emita `allowIndexing: false`. Em oficial, resolva `socialImageAssetId` para `socialImage: { path, alt }` e emita `confirmedEventDetails` somente quando verdadeiro e aplicável. O Starter aplica SEO oficial no estado `published` e só gera Schema.org Event para localização física disponível. |
| Demais campos de `private`, `extraResources` e ativos fora dos mapeamentos acima | Planejamento, operação ou extensões. Sem campo no EventConfig v1. |

### Regeneração e propriedade do arquivo

O gerador emite um literal JSON tipado como `EventConfig` em `src/content/event.ts`. A primeira geração registra seus bytes no histórico privado. Atualizações automáticas exigem que a configuração instalada corresponda a um registro de geração ou à demonstração original da tag v1.0.0. Este último caso é identificado pela soma SHA-256 do arquivo. Qualquer divergência do histórico exige revisão humana, mesmo que o conteúdo seja um literal comparável.

O relatório de comparação trata o arquivo como dados e suporta apenas a declaração emitida pelo gerador. Imports adicionais, expressões, funções ou outras formas de código TypeScript ficam para revisão manual. O histórico mantém candidatas, relatórios e backups em uma pasta privada por caminho de site. Mantenha o mesmo `--state-dir` entre operações. Se o site mudar de local, um arquivo idêntico à geração por um briefing anterior pode ser registrado com `--adopt`.

O gerador serializa aplicações e rollbacks concorrentes entre suas próprias instâncias. Evite edições por outros processos durante a troca. Consulte os [limites de atomicidade](known-limitations.md) e o [procedimento de regeneração e rollback](client-operations.md#regenerar-a-configuração-de-um-site-existente).

## Validação automatizada do briefing

A partir da raiz, instale as [dependências Python](../requirements-briefing.txt) em um ambiente virtual. Use Python 3.11 ou superior e Node.js com `Intl.supportedValuesOf` e os dados de locale do projeto consumidor. O ambiente verificado usou Node.js 22. O Python usa a base IANA do sistema ou o pacote `tzdata`. Pillow inspeciona os arquivos de imagem locais.

```sh
python3 -m pip install -r requirements-briefing.txt
python3 scripts/validate-briefing.py --input /caminho/privado/briefing.json
python3 scripts/validate-briefing.py --input /caminho/privado/briefing.json \
  --level publicacao --materials-dir /caminho/privado/materiais
python3 -m unittest discover -s tests -v
```

O nível padrão `briefing` avalia a consistência para desenvolvimento. `publicacao` aplica também os requisitos operacionais de prontidão para o Starter v1.0.0. A saída distingue erro, aviso e informação e omite valores do briefing. O código é `0` para execução sem erros impeditivos, `1` para erros de validação e `2` para entrada ou argumentos inválidos. A classificação técnica e comercial depende da aprovação estrutural. A inspeção de privacidade e os diagnósticos de conflito entre seletor e bloco também rodam quando o Schema rejeita os dados.

| Área | Verificações automatizadas |
| --- | --- |
| Calendário | Fuso IANA, data local de início, ordenação dos instantes e compatibilidade dos offsets numéricos com o fuso do evento. `Z` representa UTC e é convertido para o fuso local. As atividades datadas ficam entre o início inclusivo e o término exclusivo. Horas locais inexistentes são erros, horas ambíguas geram aviso. Demos podem omitir datas pendentes. |
| Comercial | Validade estrutural de responsáveis, valores, período e ação de encerramento. Início temporário a confirmar no briefing, obrigatório para prontidão. O prazo em dias corridos parte do início contratual. A validação compara a janela resultante com o período do evento e revisa a transição pós-evento. Indique responsável por manutenção em site permanente ou com arquivamento, e responsável pelo deploy em publicação. O locale e a moeda são conferidos pelo `Intl` local. |
| Vínculos | Unicidade de IDs por coleção, IDs de atividades por dia, larguras de variantes por imagem e chaves da navegação. Valida referências de palestrantes e de arquivos e o uso esperado de cada ativo. |
| Starter e SEO | Ordem efetiva Express, ordem fixa Premium, rodapé no fim, navegação e seções sem bloco utilizável. O Schema rege as direções visuais, a ativação, os campos de cada modo e o destino HTTPS para inscrição oficial aberta e visível. O nível de publicação exige estado oficial `published` ou `archived` e ao menos uma seção efetiva. A indexação vale para `published` e dados estruturados Event exigem localização visível. O Starter encerra inscrições em conteúdo arquivado. |
| Arquivos | Com `--materials-dir`, arquivos locais são abertos dentro da raiz autorizada, sem atravessar links simbólicos. Valida existência, dimensões e proporção das variantes de imagens raster reconhecidas, com tolerância de um pixel. Registros pendentes, restritos, sem evidência ou expirados geram aviso, impeditivo na publicação para ativos escolhidos ou referenciados em extensão pública. |
| Privacidade | Campos internos em blocos públicos, reprodução de certos textos internos, sinais de segredos em textos ou chaves e URLs com credenciais ou assinaturas. Usa lista explícita de elegibilidade e remove chaves desconhecidas e valores dos diagnósticos. |

### Compatibilidade técnica e comercial

| Recurso solicitado | Express | Premium |
| --- | --- | --- |
| Seções disponíveis do Starter e seus campos editoriais | `NATIVO`, conforme a seleção | `NATIVO`, conforme o conteúdo disponível e a ordem do Starter |
| Apresentação no modelo contratado | `CONFIGURAVEL`, com ordem, variante do hero e tokens previstos | `CONFIGURAVEL`, com composição do Starter e personalização via Theme |
| Destino HTTPS de inscrição | `CONFIGURAVEL` | `CONFIGURAVEL` |
| FAQ, galeria, depoimento, guia de hospedagem, materiais pós-evento, contador e apresentação avançada de parceiros | `EXTENSAO_VISUAL` | `EXTENSAO_VISUAL` |
| Política, player incorporado e site sem fases de evento | `ADAPTACAO_ESTRUTURAL` | `ADAPTACAO_ESTRUTURAL` |
| Pagamento integrado, formulário persistente, painel e analytics | `INFRAESTRUTURA_ADICIONAL` | `INFRAESTRUTURA_ADICIONAL` |
| URL em pagamento, formulário ou transmissão sem requisito interno | `CONFIGURAVEL`, como possibilidade de link | `CONFIGURAVEL`, como possibilidade de link |
| Recurso `outro` ou ação principal alternativa | `REVISAO_COMERCIAL` | `REVISAO_COMERCIAL` |

Recursos extras também recebem orientação de revisão comercial. Confirme o que foi contratado, os responsáveis, o comportamento esperado, as dependências e os critérios de aceite. Em Express, avalie manter a seleção do template ou aprovar um complemento. Em Premium, confirme se a personalização específica consta no escopo aprovado. Campos de texto registram requisitos para revisão. O validador mantém os valores comerciais informados e indica os pontos a resolver sem calcular orçamento.

Um endereço HTTPS indica referência ou encaminhamento. Quando há um requisito interno em conjunto com a URL, mantenha a avaliação da integração até esclarecer a operação. Um formulário persistente precisa de serviço ou backend e armazenamento. Um painel exige autenticação, autorização e persistência. Um pagamento integrado precisa de provedor, confirmação e registro das transações. O RSVP em casamento também envolve convites, acompanhantes, acesso às respostas e retenção.

A disponibilidade temporária é comparada aos instantes do evento. Quando há apenas data, a comparação considera o dia civil inteiro no fuso informado. Abertura posterior ao início ou fechamento anterior ao término gera aviso no briefing e erro no nível de publicação. Em caso de entrega intencionalmente pós-evento, registre a decisão e valide a adaptação em um fluxo de publicação revisado. Arquivamento pede versão arquivada e fechamento de CTAs. Desativação e redirecionamento exigem execução na hospedagem. Revise o acesso a materiais pós-evento, a manutenção em sites permanentes e o encerramento de inscrições.

### Operação com materiais

Aponte `source` local para o arquivo em `--materials-dir`, com caminho relativo à raiz privada. Por exemplo, `originais/palestrantes/ana.webp` aponta para `materiais/originais/palestrantes/ana.webp`. Use `publication.path` como endereço sob `site/public/`. Nesse exemplo, `/speakers/ana.webp` aponta para `site/public/speakers/ana.webp`, com os mesmos bytes da origem quando ela já é adequada.

Para preservar briefings anteriores, um derivado preparado em `materiais/speakers/ana.webp`, no caminho público sem a barra inicial, tem precedência. Use esse arranjo apenas quando a entrega realmente requer outro arquivo, como um original JPEG e um derivado WebP. Uma origem HTTPS é apenas referência. O fluxo trabalha sem requisições de rede e exige um derivado local para publicar essa origem. As variantes de retrato continuam sendo arquivos preparados e localizados pelo caminho da variante sem a barra inicial, pois o contrato v1 não tem campo de origem por variante. Nenhuma imagem é convertida durante a validação ou a geração.

A publicação exige `--materials-dir` quando há ativos selecionados. O validador acusa destinos duplicados, inclusive diferenças apenas de caixa, e conflitos entre arquivo e diretório. Configuração nativa e extensões usam a mesma conferência de autorização. Links simbólicos e travessia de diretório são rejeitados na resolução local. A operação requer descritores de diretório e `O_NOFOLLOW`. Imagens vetoriais exigem um fluxo de revisão próprio.

Quando houver vencimento conhecido, registre `Validade: AAAA-MM-DD` em `authorizationEvidence`. A data declarada é inclusiva. Use `--as-of AAAA-MM-DD` para reproduzir uma avaliação. O padrão é a data corrente em UTC. Evidência em texto livre serve como registro operacional. A equipe responsável confirma a autorização e o escopo efetivo.

### Elegibilidade, recursos e aprovação humana

- O briefing JSON permanece no ambiente interno. A [lista explícita de elegibilidade](../scripts/briefing_publication.py) enumera as propriedades para o EventConfig e para extensões aprovadas. Em `private.commercial`, a modalidade é o único campo elegível. Do catálogo de ativos, só atributos públicos selecionados e autorizados entram no futuro EventConfig. Origens, evidências, condições de autorização, contatos administrativos, orçamento, instruções internas e chaves de junção do catálogo ficam no briefing.
- O relatório classifica seções efetivas como nativas, elementos como FAQ ou galeria como dependentes de adaptação e integrações como RSVP, pagamentos ou analytics como desenvolvimento adicional. Projetos sem data passam no nível de briefing com aviso. Sua publicação pelo Starter depende de adaptação da configuração e da experiência. Confirme o escopo de cada extensão antes de considerá-la disponível.
- A aprovação humana cobre identidade e alçada dos responsáveis, licença e validade jurídica dos ativos, direitos de imagem, atribuição, consentimento, revisão de dados pessoais, legitimidade e disponibilidade de URLs, conteúdo real e ambiente de publicação. A inspeção de segredos é heurística e admite falsos positivos e negativos.
- Use a projeção descrita no [guia operacional](client-operations.md). Verifique os tipos e resolvers do Starter, os fluxos e a visibilidade renderizada, contraste, acessibilidade, rastreamento e SEO no projeto consumidor. O relatório avalia os registros do briefing e os materiais fornecidos.

## Reprodução dos testes dos exemplos

Em um ambiente com `jsonschema[format]` instalado, execute a partir da raiz.

```sh
python3 - <<'PY'
import json
from pathlib import Path
from jsonschema import Draft202012Validator

schema = json.loads(Path("references/briefing-schema.json").read_text())
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
for folder, expected in (("valid", True), ("invalid", False)):
    paths = sorted(Path("references/briefing-examples", folder).glob("*.json"))
    assert paths, folder
    for path in paths:
        errors = list(validator.iter_errors(json.loads(path.read_text())))
        assert (not errors) == expected, (path, [error.message for error in errors])
        print("PASSOU", path)
PY
```

## Correspondência de todos os campos da planilha

O marcador `[]` indica um item de lista. Campos de junção agrupam linhas pelo ID indicado, sem duplicá-lo no filho.

| Aba | Campo na planilha | Caminho no briefing |
| --- | --- | --- |
| Administrativo | ID do projeto | `private.administrative.projectId` |
| Administrativo | Cliente contratante | `private.administrative.clientName` |
| Administrativo | Responsável pelo briefing | `private.administrative.briefingOwner` |
| Administrativo | E-mail do responsável | `private.administrative.briefingEmail` |
| Administrativo | Telefone do responsável | `private.administrative.briefingPhone` |
| Administrativo | Aprovador da publicação | `private.administrative.publicationApprover` |
| Administrativo | Responsável por atualizações | `private.administrative.updatesOwner` |
| Administrativo | Observações e pendências internas | `private.administrative.internalNotes` |
| Comercial | Modalidade de entrega | `private.commercial.mode` |
| Comercial | Público-alvo | `private.commercial.audience` |
| Comercial | Objetivo principal | `private.commercial.goal` |
| Comercial | Ação principal desejada | `private.commercial.primaryAction` |
| Comercial | Descrição da ação alternativa | `private.commercial.alternativeActionDescription` |
| Comercial | Escopo acordado | `private.commercial.scope` |
| Comercial | Fora do escopo e dependências do cliente | `private.commercial.outOfScope` |
| Comercial | Prazo de entrega | `private.commercial.deliveryDate` |
| Comercial | Orçamento negociado | `private.commercial.budgetInCents` |
| Comercial | Moeda do orçamento | `private.commercial.budgetCurrency` |
| Comercial | Disponibilidade contratada | `private.commercial.availability.period` |
| Comercial | Início da disponibilidade | `private.commercial.availability.startsAt` |
| Comercial | Destino ao fim da janela | `private.commercial.availability.endAction` |
| Comercial | URL de redirecionamento | `private.commercial.availability.redirectUrl` |
| Comercial | Plano pós-evento | `private.commercial.postEventPlan` |
| Comercial | Tipo de projeto | `private.commercial.projectType` |
| Comercial | Descrição de outro tipo de projeto | `private.commercial.otherProjectTypeDescription` |
| Implementacao | Versão do contrato | `technical.starterSchemaVersion` |
| Implementacao | Tipo de conteúdo | `technical.kind` |
| Implementacao | Estado editorial | `technical.status` |
| Implementacao | Direção visual | `technical.visualDirection` |
| Implementacao | Restrições de marca | `private.brandRestrictions` |
| Implementacao | Variante do hero | `technical.heroVariant` |
| Implementacao | Locale | `technical.formatting.locale` |
| Implementacao | Moeda dos ingressos | `technical.formatting.currency` |
| Implementacao | Estilo da data | `technical.formatting.dateStyle` |
| Implementacao | Ciclo de horas | `technical.formatting.hourCycle` |
| Implementacao | Ambiente de deploy | `private.deploymentEnvironment` |
| Implementacao | Responsável pelo deploy | `private.deploymentOwner` |
| Secoes_Express | Seção | `technical.sections[]` |
| Tema_Express | Fundo | `technical.theme.background` |
| Tema_Express | Superfície | `technical.theme.surface` |
| Tema_Express | Texto principal | `technical.theme.text` |
| Tema_Express | Texto secundário | `technical.theme.muted` |
| Tema_Express | Cor de ação | `technical.theme.accent` |
| Tema_Express | Texto sobre ação | `technical.theme.onAccent` |
| Tema_Express | Linha ou borda | `technical.theme.line` |
| Tema_Express | Fonte de títulos | `technical.theme.displayFont` |
| Tema_Express | Espaço entre seções | `technical.theme.sectionSpace` |
| Evento | Nome do evento | `content.event.title` |
| Evento | Edição | `content.event.edition` |
| Evento | Descrição pública | `content.event.description` |
| Evento | Data local de referência | `content.event.timing.date` |
| Evento | Fuso horário | `content.event.timing.timeZone` |
| Evento | Formato do evento | `content.event.format` |
| Evento | Cidade | `content.event.city.name` |
| Evento | Região | `content.event.city.region` |
| Evento | País | `content.event.city.country` |
| Evento | Rótulo de local online | `content.event.onlineLabel` |
| Evento | Início do evento | `content.event.timing.window.startsAt` |
| Evento | Término do evento | `content.event.timing.window.endsAt` |
| Evento | Rótulo para explorar | `content.hero.exploreLabel` |
| Evento | Rótulo de programação no hero | `content.hero.scheduleLabel` |
| Sobre | Rótulo da seção | `content.about.label` |
| Sobre | Título | `content.about.title` |
| Sobre | Trecho em destaque | `content.about.titleAccent` |
| Sobre | Aviso de demonstração | `content.about.demoNotice` |
| Sobre | Introdução | `content.about.introduction` |
| Sobre | Propósito | `content.about.purpose` |
| Sobre | Usar esta seção? | `private.sectionActivation.about` |
| Pilares | Título | `content.about.pillars[].title` |
| Pilares | Descrição | `content.about.pillars[].description` |
| Palestrantes | Título | `content.speakers.title` |
| Palestrantes | Introdução | `content.speakers.intro` |
| Palestrantes | Aviso de demonstração | `content.speakers.demoNotice` |
| Palestrantes | Usar esta seção? | `private.sectionActivation.speakers` |
| Perfis | ID do perfil | `content.speakers.profiles[].id` |
| Perfis | Nome | `content.speakers.profiles[].name` |
| Perfis | Especialidade | `content.speakers.profiles[].specialty` |
| Perfis | Biografia | `content.speakers.profiles[].bio` |
| Perfis | Iniciais | `content.speakers.profiles[].initials` |
| Perfis | ID da foto | `content.speakers.profiles[].photoAssetId` |
| Links_Perfis | ID do perfil | `content.speakers.profiles[].id` (junção) |
| Links_Perfis | Rótulo | `content.speakers.profiles[].links[].label` |
| Links_Perfis | URL | `content.speakers.profiles[].links[].href` |
| Programacao | Título | `content.schedule.title` |
| Programacao | Rótulo do seletor de dia | `content.schedule.dayPickerLabel` |
| Programacao | Aviso de demonstração | `content.schedule.demoNotice` |
| Programacao | Rótulo de palestra | `content.schedule.activityLabels.talk` |
| Programacao | Rótulo de oficina | `content.schedule.activityLabels.workshop` |
| Programacao | Rótulo de intervalo | `content.schedule.activityLabels.break` |
| Programacao | Usar esta seção? | `private.sectionActivation.schedule` |
| Dias | ID do dia | `content.schedule.days[].id` |
| Dias | Data | `content.schedule.days[].date` |
| Dias | Rótulo | `content.schedule.days[].label` |
| Atividades | ID do dia | `content.schedule.days[].id` (junção) |
| Atividades | ID da atividade | `content.schedule.days[].activities[].id` |
| Atividades | Horário | `content.schedule.days[].activities[].time` |
| Atividades | Tipo | `content.schedule.days[].activities[].kind` |
| Atividades | Título | `content.schedule.days[].activities[].title` |
| Atividades | Descrição | `content.schedule.days[].activities[].description` |
| Atividades | ID do palestrante | `content.schedule.days[].activities[].speakerId` |
| Localizacao | Título | `content.location.title` |
| Localizacao | Aviso de demonstração | `content.location.demoNotice` |
| Localizacao | Nome do local | `content.location.venue` |
| Localizacao | Endereço | `content.location.address` |
| Localizacao | Orientações de acesso | `content.location.access` |
| Localizacao | Legenda do mapa | `content.location.mapCaption` |
| Localizacao | Rótulo de rota | `content.location.directions.label` |
| Localizacao | Nota sobre a rota | `content.location.directions.note` |
| Localizacao | Usar esta seção? | `private.sectionActivation.location` |
| Detalhes_Local | Título | `content.location.details[].title` |
| Detalhes_Local | Descrição | `content.location.details[].description` |
| Inscricoes | Título | `content.registration.title` |
| Inscricoes | Chamada | `content.registration.headline` |
| Inscricoes | Descrição | `content.registration.description` |
| Inscricoes | Título dos ingressos | `content.registration.ticketHeading` |
| Inscricoes | Rótulo gratuito | `content.registration.freeLabel` |
| Inscricoes | Estado | `content.registration.status` |
| Inscricoes | Rótulo de abertas | `content.registration.statusLabels.open` |
| Inscricoes | Rótulo de em breve | `content.registration.statusLabels.soon` |
| Inscricoes | Rótulo de encerradas | `content.registration.statusLabels.closed` |
| Inscricoes | Rótulo de esgotadas | `content.registration.statusLabels.sold-out` |
| Inscricoes | Rótulo do botão | `content.registration.ctaLabel` |
| Inscricoes | Aviso de demonstração | `content.registration.demoNotice` |
| Inscricoes | Destino externo | `content.registration.destination` |
| Inscricoes | Usar esta seção? | `private.sectionActivation.registration` |
| Ingressos | ID | `content.registration.tickets[].id` |
| Ingressos | Nome | `content.registration.tickets[].name` |
| Ingressos | Descrição | `content.registration.tickets[].description` |
| Ingressos | Tipo de preço | `content.registration.tickets[].price.kind` |
| Ingressos | Valor em centésimos | `content.registration.tickets[].price.amountInCents` |
| Rodape | Título de contato | `content.footer.contact.heading` |
| Rodape | Organização pública | `content.footer.contact.organization` |
| Rodape | E-mail público | `content.footer.contact.email` |
| Rodape | Telefone exibido | `content.footer.contact.phone.label` |
| Rodape | Número discável | `content.footer.contact.phone.number` |
| Rodape | Nota de contato | `content.footer.contact.note` |
| Rodape | Título de redes sociais | `content.footer.social.heading` |
| Rodape | Título de parceiros | `content.footer.partners.heading` |
| Rodape | Rótulo de voltar ao topo | `content.footer.backToTopLabel` |
| Rodape | Ano de copyright | `content.footer.copyrightYear` |
| Rodape | Exibir crédito de desenvolvimento | `content.footer.developmentCredit.enabled` |
| Rodape | Prefixo do crédito | `content.footer.developmentCredit.prefix` |
| Rodape | Nome no crédito | `content.footer.developmentCredit.link.label` |
| Rodape | URL do crédito | `content.footer.developmentCredit.link.href` |
| Rodape | Usar esta seção? | `private.sectionActivation.footer` |
| Navegacao_Rodape | Seção | `content.footer.navigation[].section` |
| Navegacao_Rodape | Rótulo | `content.footer.navigation[].label` |
| Redes_Sociais | Rótulo | `content.footer.social.links[].label` |
| Redes_Sociais | URL | `content.footer.social.links[].href` |
| Parceiros | Nome público | `content.footer.partners.entries[].name` |
| Parceiros | Categoria pública | `content.footer.partners.entries[].category` |
| Parceiros | Site | `content.footer.partners.entries[].site` |
| Parceiros | ID do logotipo | `content.footer.partners.entries[].logoAssetId` |
| SEO | Permitir indexação | `content.seo.allowIndexing` |
| SEO | Origem oficial | `content.seo.officialOrigin` |
| SEO | ID da imagem social | `content.seo.socialImageAssetId` |
| SEO | Confirmar dados para Schema.org Event | `content.seo.confirmedEventDetails` |
| Arquivos | ID do arquivo | `private.assets[].id` |
| Arquivos | Uso | `private.assets[].use` |
| Arquivos | Referência de origem | `private.assets[].source` |
| Arquivos | Autorização de uso | `private.assets[].authorization` |
| Arquivos | Evidência, condições e validade | `private.assets[].authorizationEvidence` |
| Arquivos | Crédito público | `private.assets[].publication.credit` |
| Arquivos | Caminho publicado | `private.assets[].publication.path` |
| Arquivos | Texto alternativo | `private.assets[].publication.alt` |
| Arquivos | Largura | `private.assets[].publication.width` |
| Arquivos | Altura | `private.assets[].publication.height` |
| Variantes_Imagem | ID do arquivo principal | `private.assets[].id` (junção) |
| Variantes_Imagem | Caminho publicado | `private.assets[].publication.variants[].path` |
| Variantes_Imagem | Largura | `private.assets[].publication.variants[].width` |
| Recursos_Extras | Recurso | `extraResources[].resource` |
| Recursos_Extras | Título público | `extraResources[].publicContent.title` |
| Recursos_Extras | Texto público | `extraResources[].publicContent.text` |
| Recursos_Extras | URL pública | `extraResources[].publicContent.url` |
| Recursos_Extras | ID do arquivo | `extraResources[].publicContent.assetId` |
| Recursos_Extras | Requisito interno ou referência de configuração | `extraResources[].internalRequirement` |
