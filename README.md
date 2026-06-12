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
- mapear as colunas para os campos de destino;
- validar e-mails e campos obrigatórios;
- revisar e confirmar a migração;
- baixar um relatório ao final.

Use o arquivo de demonstração disponível na segunda etapa para testar todo o fluxo.
