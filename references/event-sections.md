# Seções reutilizáveis

## Essenciais
Hero (nome, proposta, data, local, CTA); sobre; programação; inscrição/ingressos; FAQ; rodapé com contato e políticas.

## Opcionais
Palestrantes (dados verificados); patrocinadores (autorizados); mapa/localização; transmissão; galeria; contagem regressiva; depoimentos reais; acessibilidade do local; hospedagem.

## Conversão
Um CTA primário por etapa; feedback após envio; estados de carregamento/erro/sucesso; confirmação de inscrição quando integrada; analytics apenas com configuração e consentimento aplicáveis.

## Modelo de conteúdo

No Starter v1.0.0 use o contrato `EventConfig` e os módulos de `src/content/`. Os campos abaixo representam um modelo conceitual para planejar o conteúdo.

`event`: slug, title, subtitle, startsAt, endsAt, timezone, venue, city, onlineUrl, registrationUrl, status.
`theme`: colors, fonts, layoutVariant, motionLevel.
`sections`: enabled, order, content.
Dados pessoais devem ser mínimos, com finalidade e retenção definidas.
