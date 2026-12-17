# Piano di migrazione: dal prototipo alla produzione

17 dicembre 2026 · **Proposta dell'assistente [A], non approvata.** Prima di G0 non si
installa né si avvia nulla dell'infrastruttura di produzione (Doc. 6). Il prototipo resta fuori
dai cancelli.

## Principi

1. **Si migrano i contratti, non i dati.** Il prototipo contiene solo dati di prova. La
   produzione parte vuota.
   - Il roster del Documento 4 viene ricreato attraverso il flusso di approvazione, con nuovi
     ID immutabili.
   - L'hash finale del ledger del prototipo si conserva come documento storico. Il ledger non
     viene trasferito.
2. **I test del prototipo diventano test di accettazione.** Ogni comportamento già provato
   (permessi, ciclo di vita, ledger, scadenze, `outcome_unknown`) deve passare anche sul
   componente di produzione che lo sostituisce.
3. **Niente esecuzione in parallelo con dati reali.** Il prototipo serve da riferimento fino a
   G1. Dopo G1 si archivia.
4. **Ogni componente nuovo passa il cancello di ammissione** (Doc. 3, Rev. 3).

## Componente per componente

| Componente | Prototipo oggi | Produzione (Doc. 1, 6) | Esito | Milestone |
|---|---|---|---|---|
| Modello dati della Directory: ID, campi, divisioni, ondate, ruoli, cronologia | SQLite, `store.py` | PostgreSQL del piano di controllo, registro con ID immutabili | **Riusare** il modello e i test, **adattare** lo schema | 5.2 |
| Ciclo di vita draft/testing/active/suspended/archived | Python | Stessa macchina a stati, applicata dalla policy | **Riusare** regole e test | 5.2 |
| Valutazione dei permessi READ < ANALYSE < CREATE < PROPOSE, nessun EXECUTE agli agenti | `permissions.py` | Politiche OPA (Rego) | **Sostituire** la logica. **Riusare** i casi di test come test di conformità delle politiche | 5.2 |
| Ledger di audit con catena SHA-256 | SQLite con trigger | PostgreSQL append-only, copie orarie off-host, checkpoint firmati esterni | **Adattare**: stesso formato della catena e stessa `verify()`, con firma della testa | 5.2 |
| Autenticazione del creatore | Token locale in un file 0600 | Due chiavi hardware FIDO2 | **Sostituire** | 5.2 |
| Modifiche alla Directory | POST diretti con il token | Proposta, poi approval gateway, poi execution service con record di intento ed esito | **Sostituire** | 5.2 |
| Bus dei messaggi | Tabella SQLite | NATS con credenziali per agente e busta firmata | **Sostituire** il trasporto. **Riusare** lo schema dei messaggi, le etichette delle affermazioni e i test | 5.3 |
| Coordinatore e instradamento | Nel `Runtime` | Coordinatore senza stato, con checkpoint nel PostgreSQL operativo | **Adattare** le regole: stato sicuro senza coordinatore, scadenze, nessun nuovo tentativo sugli effetti collaterali | 5.3 |
| Agenti | Stub deterministici | Sandbox gVisor e gateway dei modelli | **Sostituire**. Gli stub restano come agenti di test fino a G1 | 5.4 |
| Salute e metriche | `health()` interno | OpenTelemetry, Prometheus, Langfuse | **Sostituire** la raccolta. **Riusare** i controlli come regole di allarme | 5.6 |
| Server web | `http.server`, solo 127.0.0.1 | Backend della console. Il framework si sceglie in 5.5 e passa l'ammissione | **Sostituire** | 5.5 |
| Vista 3D | WebGL senza librerie, polling ogni secondo | Vista in sola lettura nella console, con stream push | **Riusare** il rendering. **Adattare** la sorgente dati | 5.7 (proposta) |
| CLI `init` / `stub-session` | Strumenti di sviluppo | Nessuno | **Ritirare**. Restano solo in sviluppo | — |

## Che cosa si può fare prima di G0

Si può fare senza installare nulla:

- continuare il prototipo con la sola libreria standard;
- scrivere le specifiche di interfaccia: schemi JSON dei messaggi, delle proposte e dei record
  di intento ed esito;
- elencare i test di accettazione da portare su ogni componente;
- preparare le revisioni dei documenti.

## Che cosa richiede G0

Richiede G0, nell'ordine del Documento 6:

- installare PostgreSQL, OPA, NATS, OpenBao e gVisor;
- eseguire gli scanner;
- usare le chiavi hardware;
- creare qualunque copia off-host del ledger.

## Ordine di esecuzione dopo G0

1. **5.1:** bootstrap degli scanner e ammissione.
2. **5.2:** schema PostgreSQL della Directory, porting dei test, politiche OPA con test di
   conformità, ledger adattato con checkpoint firmati, chiavi hardware, approval gateway ed
   execution service.
3. **5.3:** messaggi su NATS e coordinatore senza stato.
4. **5.4:** runtime gVisor.
5. **5.5:** console.
6. **5.6:** osservabilità.
7. **5.7:** vista 3D, se approvata.

**Ritorno indietro:** fino a G1 ogni passo si può annullare. Il prototipo resta intatto in un
ramo separato.
