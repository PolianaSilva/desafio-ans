# 📋 Desafio Técnico – Integração, Tratamento de Dados, Banco de Dados e API

Este projeto foi desenvolvido como solução para o teste técnico proposto, contemplando a integração com a API pública da ANS (Agência Nacional de Saúde Suplementar), o tratamento e consolidação dos dados obtidos, além da modelagem e importação em banco de dados MySQL.

---

## 🗺️ Fases do Projeto

O projeto foi dividido em três etapas principais, seguindo exatamente as diretrizes e fases solicitadas no escopo do desafio:

### 🔍 Fase 1: Consumo de Dados & Engenharia Reversa
* **Extração Automatizada:** Desenvolvimento de um script em Python responsável por acessar de forma dinâmica a API pública da ANS.
* **Identificação de Dados:** O script identifica automaticamente os **três últimos trimestres disponíveis** na plataforma.
* **Download & Consolidação:** Realização do download dos arquivos originais de prevenção/demonstrações contábeis e consolidação dos dados em um único arquivo unificado chamado `consolidado_despesas.csv`.
* **Normalização Primária:** Aplicação das primeiras regras de limpeza e padronização, corrigindo e normalizando dados essenciais como **CNPJ** e formatos de **datas** para facilitar as etapas seguintes de processamento.

### 🧹 Fase 2: Tratamento & Sanetização de Dados
Nesta etapa, os dados brutos passaram por um rigoroso processo de auditoria, tratamento e análise para garantir a integridade das informações. Foram corrigidas inconsistências críticas, tais como:
* CNPJs inválidos ou mal formatados.
* Valores monetários com formatos e separadores divergentes.
* Datas registradas em padrões variados.
* Tratamento e preenchimento de campos nulos.
* Padronização de strings textuais (como siglas de **UF** e registros de **Razão Social**).

> 💾 **Resultado do Tratamento:** A partir dessa limpeza profunda, o script gerou os arquivos refinados de saída: `despesas_agregadas.csv` e `operadoras.csv`.

### 🗄️ Fase 3: Modelagem & Banco de Dados (MySQL)
* **Abordagem Normalizada:** Criação e estruturação da arquitetura do banco de dados utilizando MySQL. Foi escolhida uma modelagem normalizada para garantir a performance de leitura, separando estrategicamente as tabelas de:
  * `operadoras`
  * `despesas_consolidadas`
  * `dados_agregados`
* **Escalabilidade:** A decisão arquitetural foi tomada considerando o alto volume de dados, garantindo a possibilidade de crescimento escalável para novos trimestres e assegurando consultas analíticas rápidas e claras.
* **Precisão Financeira:** Para os valores monetários, utilizou-se estritamente o tipo `DECIMAL` (evitando problemas de arredondamento de ponto flutuante), e para as datas, foram estruturados campos separados de **ano** e **trimestre**, otimizando a indexação e filtros.