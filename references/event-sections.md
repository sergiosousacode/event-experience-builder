# Planejamento de seções

Use os blocos abaixo como roteiro editorial. A [matriz de compatibilidade](briefing-contract.md#compatibilidade-técnica-e-comercial) indica quais blocos existem no Starter e quais exigem extensão, como o FAQ e a galeria.

## Essenciais
Hero (nome, proposta, data, local, CTA); sobre; programação; inscrição/ingressos; FAQ; rodapé com contato e políticas.

## Opcionais
Palestrantes (dados verificados); patrocinadores (autorizados); mapa/localização; transmissão; galeria; contagem regressiva; depoimentos reais; acessibilidade do local; hospedagem.

## Conversão
Um CTA primário por etapa; feedback após envio; estados de carregamento/erro/sucesso; confirmação de inscrição quando integrada; analytics apenas com configuração e consentimento aplicáveis.

## Modelo de conteúdo

No Starter v1.0.0 use o contrato `EventConfig` e os módulos de `src/content/`. Os campos abaixo e o [exemplo conceitual](../assets/templates/event.example.json) servem ao planejamento editorial. Para entrada de dados no Builder, use a planilha oficial ou o [Schema do briefing](briefing-schema.json).

`event`: slug, title, subtitle, startsAt, endsAt, timezone, venue, city, onlineUrl, registrationUrl, status.
`theme`: colors, fonts, layoutVariant, motionLevel.
`sections`: enabled, order, content.
Dados pessoais devem ser mínimos, com finalidade e retenção definidas.
