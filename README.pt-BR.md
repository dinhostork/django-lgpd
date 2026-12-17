# django-lgpd

Ferramentas para projetos Django cumprirem a LGPD (Lei 13.709/2018): bases legais, registro de consentimento, pedidos do titular com prazo, eliminação com regras de retenção e trilha de auditoria.

[English](README.md)

> O django-lgpd é uma ferramenta técnica. Ele não substitui orientação jurídica.

**Situação:** em planejamento. Ainda não há versão publicada, e nada aqui está pronto para uso.

## Por que existe

Quem trata dados pessoais no Brasil precisa ter uma base legal, provar o consentimento e responder aos pedidos dos titulares. O django-lgpd transforma esses deveres em declarações nos models, checagens do sistema e telas do admin.

## Previsto para a 0.1

- Campos pessoais e sensíveis declarados em cada model, com erro no `manage.py check` quando um campo não foi classificado
- Finalidades com base legal (arts. 7 e 11)
- Registros de consentimento que só aceitam inserção
- Pedidos de confirmação, acesso e eliminação com prazo
- Eliminação com prévia e regras de retenção (art. 16)
- Anonimizadores para nome, email, CPF, telefone, endereço, data de nascimento e IP
- Trilha de auditoria e telas no admin para atender os pedidos

Os [milestones](https://github.com/dinhostork/django-lgpd/milestones) mostram os próximos passos. Os motivos de cada escolha estão nos [registros de decisão](docs/adr/), em inglês.

## Compatibilidade

A meta é funcionar em todas as versões do Django com suporte oficial (hoje 5.2 LTS, 6.0 e 6.1), com Python 3.11 ou mais novo, em PostgreSQL e SQLite.

## Como contribuir

Veja o [CONTRIBUTING.md](CONTRIBUTING.md), em inglês. Issues em português são bem-vindas. Para relatar uma vulnerabilidade, veja o [SECURITY.md](SECURITY.md).

## Licença

[MIT](LICENSE)
