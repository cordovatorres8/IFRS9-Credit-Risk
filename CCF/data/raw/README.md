Carpeta para la cartera revolvente sintética `revolving_ccf_portfolio.csv` (excluida de Git).

Para generarla, desde la raíz del repositorio:

```bash
python CCF/src/generator.py
```

El notebook `01_data_requirements.ipynb` documenta por qué los datasets públicos genéricos (por ejemplo, UCI Default of Credit Card Clients) no sirven para estimar CCF: no traen saldo, límite y exposición emparejados entre la fecha de observación y la de default.
