# Arquitetura sugerida

A base padrão é o Event Experience Starter v1.0.0 com Next.js App Router, TypeScript e Tailwind CSS. Em projetos de cliente, parta de uma cópia versionada do Starter.

| Caminho | Responsabilidade |
| --- | --- |
| `src/app/` | Composição das páginas, layout, metadados, robots e sitemap. |
| `src/core/` | Contratos serializáveis, fases, regras do evento e componentes comuns. |
| `src/content/` | Dados editoriais, configurações do evento e SEO. |
| `src/theme/` | Tokens semânticos, estilos e movimento. |
| `src/components/event/` | Hero por modalidade e composição das seções sobre o Core. |

## Aplicação da direção visual

- No projeto de cliente, aplique os papéis de cor, tipografia e espaço aos tokens existentes em `src/theme/`. Use um seletor de tema no contêiner da experiência quando precisar de escopo próprio. Preserve os contratos do Core e os módulos de Content.
- Em Express, reutilize o hero `split` ou `centered`, as seções configuráveis e os campos existentes de `experience.theme` (`background`, `surface`, `text`, `muted`, `accent`, `onAccent`, `line`, `displayFont` e `sectionSpace`). Esses campos são aplicados em linha e têm precedência sobre os valores padrão do CSS. Para os demais papéis, use a camada Theme.
- Em Premium, personalize os tokens compartilhados e os específicos de `premium-tokens.css`, incluindo fundos de seção, contraste das ações e tratamentos gráficos herdados do piloto. Componha a partir das seções e componentes existentes.
- Os nomes das direções orientam a implementação em Theme. O Starter v1.0.0 expõe `experience.mode` para a modalidade e aceita os campos acima para Express. Aplique a direção via tokens e CSS, sem depender de um campo de estilo no `EventConfig`.

## Exportação e integrações

- Preserve a exportação com `NEXT_STATIC_EXPORT=1 npm run build` e valide `out/` em uma prévia servida na raiz, conforme o suporte do Starter v1.0.0. Fases e disponibilidade calculadas no build exigem nova exportação quando mudarem.
- Em hospedagem estática, encaminhe inscrições e pagamentos a destinos externos configurados. Se o escopo exigir formulário próprio, conecte-o a um serviço separado com validação server-side e proteção antispam.
- Priorize CSS e recursos existentes. Motion e shadcn/ui são opcionais quando a necessidade justificar o custo de bundle.
- Conteúdo e configuração fora do JSX quando possível.
- Imagens otimizadas, lazy loading abaixo da dobra e fontes eficientes.
- Segredos somente no servidor e em variáveis de ambiente.
- Formulários com validação no cliente e servidor, proteção antispam e tratamento de erros.
- Integrações externas isoladas em adaptadores; não adicionar banco de dados sem necessidade.
- Deploy escolhido pelo cliente; fornecer variáveis, comandos e rollback.
