# Stato del progetto — 17 dicembre 2026 (aggiornato dopo i Documenti 1–6)

Distinzione usata qui: **scritto** (codice esiste), **eseguito**, **testato** (test
automatici passati), **verificato manualmente**, **non fatto**.
La valutazione completa dei documenti è in [HANDOVER.md](HANDOVER.md).

## 1. Posizione rispetto alla roadmap (Documento 6)

Il Documento 6 prevede la firma G0 prima della Fase 5 e nessuna installazione prima di allora.
Questo repository non installa nulla: usa solo la libreria standard di Python e il WebGL del browser.
È un **prototipo di riferimento** per la logica di identità e permessi e per la vista 3D.
**Non** soddisfa alcuna milestone né alcun cancello: il registro vero vive nel PostgreSQL
del control plane con OPA (milestone 5.2).

## 2. Componenti

| Componente | Scritto | Testato | Note |
|---|---|---|---|
| Agent Directory (SQLite) | sì | sì | ID `agt_` + UUID4 immutabili anche via SQL; agenti mai cancellati |
| Nomi separati dagli ID, cronologia delle rinomine | sì | sì | |
| Avviso su nomi duplicati e quasi duplicati | sì | sì | Doc. 1 |
| Solo il creatore modifica; gli agenti possono solo suggerire nomi | sì | sì | i rifiuti finiscono nel ledger |
| Template | sì | sì | nuovo ID, DRAFT, READ, senza strumenti né storia |
| Ciclo DRAFT → TESTING → ACTIVE, SUSPENDED, ARCHIVED | sì | sì | Doc. 1 |
| Scala READ < ANALYSE < CREATE < PROPOSE, ambito delle proposte | sì | sì | nessun agente ha EXECUTE; RESTRICTED sempre negato |
| Roster di 41 ruoli del Doc. 4 | sì | sì | conteggi per divisione, ondata 1 e proponenti verificati dai test |
| Ruoli condivisi sostituibili (coordinatore, revisore, curatore) | sì | sì | il ruolo non dà permessi |
| Ledger di audit a catena di hash | sì | sì | rileva modifiche e cancellazioni |
| Concorrenza ottimistica e accesso serializzato tra thread | sì | sì | test di regressione per un bug trovato oggi (vedi §3) |
| API HTTP locale | sì | sì | 127.0.0.1, controllo dell'Host, token del creatore, niente CORS, CSP |
| Visualizzazione 3D WebGL | sì | verificata manualmente | 3 viste, filtro per ondata, profilo, cronologia, controlli del creatore |

**Test: 46 su 46 passati** (`python3 -m unittest discover -s tests -t .`).
Verifica manuale con Chrome headless (rendering software): screenshot delle tre viste,
clic reale su un nodo, rinomina, passaggio DRAFT → TESTING, rifiuto di una versione
obsoleta, filtro ondata 1, nessun errore in console né nel server.
**Non** provato su GPU reale né su altri browser.

## 3. Difetto trovato e corretto in questa sessione

Con richieste parallele dal browser, il server condivideva una sola connessione SQLite tra
thread senza serializzarla: una lettura ha restituito righe corrotte e l'interfaccia ha mostrato
"connessione persa". Ora l'accesso è serializzato. Un test di regressione fallisce senza la
correzione (verificato 3 volte su 3) e passa con la correzione.

## 4. Cosa mostra la visualizzazione

* **Reale:** nodi dei 41 ruoli, colore della divisione, stato, relazioni del Doc. 4, conteggi, integrità del ledger.
* **Illustrativo:** la nube di particelle, dichiarata in legenda.
* **Non mostrato perché non esiste:** attività live, messaggi, task, agenti concorrenti ("runtime non collegato").
* I 250 posti sono tutti disegnati: 209 appaiono come "slot non configurati".

## 5. Limiti noti

Vedi HANDOVER.md §6: SQLite e Python al posto di PostgreSQL e OPA, token locale al posto
delle chiavi hardware, cambi di stato e permessi diretti invece che tramite approvazione,
nessun checkpoint esterno del ledger. Database creati con la v0.1 precedente non sono
compatibili: rieseguire `init`.

## 6. Decisioni richieste al creatore

1. Il documento "Revision 2 consistency check" con il registro delle decisioni per G0 (manca).
2. 250 contro 41 e la convenzione di conteggio (HANDOVER.md §4).
3. Hardware per lo Stage 1 (Linux, oppure Mac + host Linux).
4. Pubblicazione su GitHub (scheda nel thread).
