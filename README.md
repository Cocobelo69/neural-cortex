# NEURAL CORTEX — fondamenta (v0.3)

Primo livello eseguibile di NEURAL CORTEX: la **Agent Directory** (identità e
configurazione degli agenti), il **modello dei permessi** applicato in codice,
un **ledger di audit** a catena di hash e un **prototipo di visualizzazione 3D**
della corteccia che legge i dati reali della Directory.

Nessuna dipendenza esterna: solo Python standard library (3.9+, testato con 3.9 e 3.13) e WebGL del browser.

## Avvio

```bash
python3 -m neural_cortex init          # crea data/directory.db (41 ruoli del Documento 4) e data/creator.token
python3 -m neural_cortex serve          # http://127.0.0.1:8250
python3 -m neural_cortex stub-session   # attiva i 9 agenti dell'ondata 1 come agenti stub (registrato nel ledger)
python3 -m neural_cortex serve --runtime  # come sopra, con il runtime stub: task, messaggi e stati reali
python3 -m unittest discover -s tests -t .
python3 -m neural_cortex verify         # verifica la catena del ledger
python3 -m neural_cortex stop [motivo]  # ARRESTO DI EMERGENZA (latch di sviluppo; funziona anche a server spento)
python3 -m neural_cortex resume         # solo il creatore, registrato nel ledger
python3 -m neural_cortex token          # stampa il token per la "Modalità creatore"
python3 -m neural_cortex readiness      # elenca i sostituti di sviluppo: nulla è pronto per la produzione
```

`init` carica il roster del Documento 4 (3 ruoli condivisi + 38 specialisti, tutti in
stato DRAFT, con i nomi segnaposto del documento). `init --empty` parte vuoto.
Questo è un prototipo di riferimento, fuori dai cancelli della roadmap: vedi `docs/HANDOVER.md`.

Nell'interfaccia: trascina per ruotare, rotellina per lo zoom, clic su un nodo
per il profilo. "Modalità creatore" chiede il token in `data/creator.token` e
abilita rinomina, stato e permesso massimo.

## Struttura

| Percorso | Contenuto |
|---|---|
| `neural_cortex/directory/store.py` | Agent Directory: ID immutabili, rinomina, configurazione, template, ruoli, relazioni |
| `neural_cortex/directory/permissions.py` | Scala READ < ANALYSE < CREATE < PROPOSE; EXECUTE mai a un agente; RESTRICTED sempre negato |
| `neural_cortex/directory/ledger.py` | Ledger di audit append-only con catena SHA-256 |
| `neural_cortex/server.py` | API HTTP locale (solo 127.0.0.1) e file statici |
| `web/` | Visualizzazione WebGL (Corteccia, Divisioni, Griglia) |
| `neural_cortex/runtime/runtime.py` | Runtime stub: task, messaggi, stati, salute (agenti senza modello linguistico) |
| `neural_cortex/models/gateway.py` | Gateway dei modelli: priorità locale, API a pagamento disattivate senza budget, uso e limiti di spesa |
| `neural_cortex/usage_stats.py` | Statistica dell'uso del creatore dal ledger |
| `neural_cortex/safety/` | Arresto di emergenza di sviluppo, livelli di autenticazione, rapporto di prontezza |
| `tests/` | 102 test unittest |
| `docs/proposals/` | Revisioni proposte dei Doc. 3 e 6, hardware, G0, migrazione, GitHub |
| `docs/STATUS.md` | Cosa è fatto, cosa è testato, cosa manca, decisioni aperte |
| `docs/HANDOVER.md` | Valutazione dei Documenti 1–6 |
| `neural_cortex/seed.py` | Roster dei 41 ruoli (Documento 4 rev. 3) |
