# Migra

Interface em Streamlit para conduzir migrações de dados de sistemas concorrentes.

## Executar

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

O wizard permite:

- selecionar o sistema de origem;
- enviar arquivos CSV ou Excel;
- testar e aplicar tratamentos personalizados com Python;
- mapear as colunas para os campos de destino;
- validar e-mails e campos obrigatórios;
- revisar e confirmar a migração;
- baixar um relatório ao final.

Use o arquivo de demonstração disponível na segunda etapa para testar todo o fluxo.

## Tratamento avançado

Na etapa de dados, abra **Tratamento avançado com Python**. O arquivo fica
disponível como um DataFrame chamado `df`; a transformação pode alterar `df`
diretamente ou devolver outro DataFrame na variável `result`.

O tratamento sempre é testado sobre uma cópia. Revise a prévia e clique em
**Aplicar aos dados** para utilizá-la nas etapas seguintes. Imports e acesso a
arquivos ou funções do sistema são bloqueados.
