Desafio Técnico – Integração, Tratamento de Dados, Banco de Dados e API

Este projeto foi desenvolvido como solução para o teste técnico proposto, contemplando a integração com a API pública da ANS, o tratamento e consolidação dos dados obtidos, a modelagem e importação em banco de dados MySQL, além da criação de uma API REST em Python e uma interface web em Vue.js para consumo dessas informações.

O projeto foi dividido em quatro etapas principais, seguindo exatamente as fases solicitadas no desafio.

Na primeira fase, foi desenvolvido um script em Python responsável por acessar a API pública da ANS, identificar automaticamente os três últimos trimestres disponíveis e realizar o download dos arquivos de demonstrações contábeis. Esses arquivos foram consolidados em um único CSV chamado consolidado_despesas.csv. Nessa etapa já foi realizada a normalização de dados como CNPJ e datas para facilitar as etapas seguintes.

Na segunda fase, os dados passaram por um processo de tratamento e análise. Foram corrigidas inconsistências como CNPJs inválidos, valores monetários com formatos diferentes, datas em padrões variados, campos nulos e padronização de textos como UF e razão social. A partir desse tratamento, foram gerados os arquivos despesas_agregadas.csv e operadoras.csv.

Na terceira fase, foi realizada a modelagem do banco de dados em MySQL. Foi escolhida uma abordagem normalizada, separando as tabelas de operadoras, despesas consolidadas e dados agregados. Essa decisão foi tomada considerando o volume de dados, a possibilidade de crescimento com novos trimestres e a necessidade de realizar consultas analíticas com clareza. Para valores monetários foi utilizado o tipo DECIMAL, garantindo precisão financeira, e para datas foram utilizados campos separados de ano e trimestre, facilitando as análises.

A importação dos dados para o banco foi feita utilizando tabelas de staging (stg_), permitindo tratar inconsistências antes da inserção final e registrar problemas na tabela import_erros para auditoria. Foram tratados casos de valores nulos, strings em campos numéricos, datas inconsistentes e CNPJs inválidos.

Também foram desenvolvidas as queries analíticas solicitadas no desafio, incluindo o cálculo de crescimento percentual entre trimestres, a distribuição de despesas por UF com média por operadora e a identificação de operadoras que ficaram acima da média em pelo menos dois dos três trimestres analisados.

Na quarta fase, foi desenvolvida uma API REST utilizando FastAPI. A escolha do FastAPI foi feita pela sua performance, simplicidade e geração automática de documentação. A paginação adotada foi do tipo offset-based, suficiente para o volume de dados e simples de integrar com o frontend. A rota de estatísticas realiza as consultas diretamente no banco, pois os dados não sofrem alterações frequentes, garantindo consistência.

As respostas da API retornam os dados juntamente com metadados de paginação, facilitando o consumo no frontend.

O frontend foi desenvolvido em Vue.js, exibindo uma tabela paginada de operadoras, busca por CNPJ ou razão social, gráfico com a distribuição de despesas por UF utilizando Chart.js e uma página de detalhes da operadora com o histórico de despesas. A busca foi implementada no servidor, evitando o carregamento desnecessário de grandes volumes de dados no cliente. Para gerenciamento de estado foram utilizados composables do Vue 3, suficientes para a complexidade da aplicação.

Para executar o projeto, no backend basta instalar as dependências com pip install -r requirements.txt e iniciar o servidor com uvicorn main:app --reload. No frontend, executar npm install e npm run dev.