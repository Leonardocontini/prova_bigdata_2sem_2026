# Uso de inteligência artificial

## Registro de uso

- **Data:** 08/12/2025
- **Ferramenta:** Kiro (Claude)
- **Etapa:** avaliação geral e tutoria ao longo da prova

## Atividades apoiadas pela ferramenta

### Parte A — código

O assistente leu os 11 módulos, comparou as saídas com os arquivos de validação e confirmou que os resultados correspondiam byte a byte. Também apontou itens que mereciam atenção adicional, incluindo o teste do container e as respostas `404` e `405` da API.

### Parte B — infraestrutura

O assistente examinou os arquivos Terraform, `etl.py` e `REGRAS_SILVER.md`; verificou a cadeia de dependências e os schemas das saídas locais; e confirmou que `terraform fmt -check` e `terraform validate` passavam. Também observou que havia arquivos ainda não rastreados pelo Git.

### Execução na AWS

O assistente sugeriu uma sequência de execução para aplicar a infraestrutura, enviar os dados, executar o Glue Job, rodar o crawler, consultar a tabela gold no Athena e destruir a infraestrutura ao final. O roteiro incluía o nome do bucket utilizado no projeto.

### Diagnóstico de erros

O assistente ajudou a interpretar o erro `Cross-account pass role is not allowed` e indicou como causas prováveis um ARN incorreto ou uma sessão expirada.

### Documentação

Para os documentos `nuvem.md`, `analise.md`, `api.md`, `fundamentos.md`, `modelo-dimensional.md` e `visualizacao.md`, o assistente fez perguntas para orientar a estrutura e a cobertura dos tópicos. Segundo o registro, essa orientação foi feita sem redigir o conteúdo desses documentos.

### Estimativa de nota

O assistente estimou as notas das partes A, B e C com base nos critérios de avaliação descritos no enunciado.

## Responsabilidade e conferência

As sugestões e avaliações da ferramenta serviram como apoio ao trabalho. As decisões finais, a execução dos comandos, a conferência dos resultados e a responsabilidade pelo conteúdo entregue são do autor da prova.
