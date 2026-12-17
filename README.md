# NEURAL CORTEX — fondamenta (v0.1)

Primo livello eseguibile di NEURAL CORTEX: la **Agent Directory** (identità e
configurazione degli agenti), il **modello dei permessi** applicato in codice,
un **ledger di audit** a catena di hash e un **prototipo di visualizzazione 3D**
della corteccia che legge i dati reali della Directory.

Nessuna dipendenza esterna: solo Python standard library (3.11+) e WebGL del browser.

## Avvio

```bash
python3 -m neural_cortex init --demo   # crea data/directory.db e data/creator.token
python3 -m neural_cortex serve          # http://127.0.0.1:8250
python3 -m unittest discover -s tests -t .
python3 -m neural_cortex verify         # verifica la catena del ledger
```

Senza `--demo` vengono creati solo il Coordinatore e il Revisore indipendente.
Con `--demo` si aggiungono 33 agenti dimostrativi, marcati `demo=True` e con
nome che inizia con "DEMO": servono solo a vedere l'interfaccia, non sono un roster.

Nell'interfaccia: trascina per ruotare, rotellina per lo zoom, clic su un nodo
per il profilo. "Modalità creatore" chiede il token in `data/creator.token` e
abilita rinomina, stato e permesso massimo.

## Struttura

| Percorso | Contenuto |
|---|---|
| `neural_cortex/directory/store.py` | Agent Directory: ID immutabili, rinomina, configurazione, template, ruoli, relazioni |
| `neural_cortex/directory/permissions.py` | READ / ANALYSE / CREATE / PROPOSE / EXECUTE / RESTRICTED, decisione deterministica |
| `neural_cortex/directory/ledger.py` | Ledger di audit append-only con catena SHA-256 |
| `neural_cortex/server.py` | API HTTP locale (solo 127.0.0.1) e file statici |
| `web/` | Visualizzazione WebGL (Corteccia, Divisioni, Griglia) |
| `tests/` | 38 test unittest |
| `docs/STATUS.md` | Cosa è fatto, cosa è testato, cosa manca, decisioni aperte |
