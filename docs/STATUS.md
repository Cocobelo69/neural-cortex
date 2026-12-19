# Stato del progetto — 17 dicembre 2026 (v0.3: runtime stub e vista collegata)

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
| Runtime stub (Doc. 6 Fase 5: agenti stub) | sì | sì | task, messaggi, stati e salute reali, registrati nel ledger; nessun modello linguistico |
| Instradamento del coordinatore, stato sicuro senza coordinatore | sì | sì | |
| Scadenze: retry ≤ 2 se idempotente, `outcome_unknown` senza retry se con effetti | sì | sì | Doc. 1 |
| Limite di concorrenza (5) e scala a 250 agenti attivi | sì | sì | |
| Controlli di salute (ledger, coordinatore, loop, esiti ignoti, agenti in errore) | sì | sì | |
| Visualizzazione 3D WebGL | sì | verificata manualmente | 3 viste, filtro per ondata, profilo, cronologia, controlli del creatore |
| Gateway dei modelli (solo politica e contabilità, nessuna chiamata reale) | sì | sì | prima locale, poi gratuito, poi a pagamento; pagamento disattivato senza budget approvato; modelli esterni disattivati finché non li abiliti; licenze non commerciali rifiutate; limiti mensili e per agente; stime dei costi; tutto nel ledger |
| Statistica del tuo uso (D21) | sì | sì | stima dal ledger: sessioni, giorni, ore; conta solo le azioni registrate |
| Arresto di emergenza di sviluppo (latch su file, fail-closed, indipendente dal coordinatore) | sì | sì | `python3 -m neural_cortex stop` / `resume`; NON è il dispositivo di produzione |
| Autenticazione a livelli (dev-token → passkey → chiave FIDO2) | sì (solo dev-token) | sì | ogni risultato dichiara il livello; mai "produzione" sotto le chiavi hardware |
| Rapporto di prontezza (`/api/readiness`, `readiness`) | sì | sì | 12 sostituti dichiarati; banner "SVILUPPO" nell'interfaccia |
| Vista collegata all'attività reale | sì | verificata manualmente | impulsi = messaggi memorizzati; stati dei nodi; pannello live; JavaScript senza test automatici |

**Test: 102 su 102 passati** (`python3 -m unittest discover -s tests -t .`).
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
* **Reale, dal runtime stub (se avviato con `serve --runtime`):** messaggi tra agenti, task e avanzamento, stati attivo/inattivo/errore/non disponibile/sospeso, concorrenza, CPU e memoria del processo, avvisi ed errori.
* **Senza runtime:** la vista lo dice ("runtime non collegato") e non disegna attività.
* I 250 posti sono tutti disegnati: 209 appaiono come "slot non configurati".

## 5. Limiti noti

Vedi HANDOVER.md §6: SQLite e Python al posto di PostgreSQL e OPA, token locale al posto
delle chiavi hardware, cambi di stato e permessi diretti invece che tramite approvazione,
nessun checkpoint esterno del ledger. Database creati con la v0.1 precedente non sono
compatibili: rieseguire `init`.

## 6. Proposte in attesa di approvazione (cartella `proposals/`)

| File | Contenuto |
|---|---|
| doc3-rev3-amendment.md | Doc. 3 Rev. 3: bootstrap degli scanner, provenienza dei checksum (M1–M4) |
| doc6-rev4-amendment.md | Doc. 6 Rev. 4: milestone 5.7, vista 3D live |
| hardware.md | Raccomandazione hardware con specifiche |
| G0-decisions.md | Registro G0 (consistency check del 16 dic) riconciliato con le Rev. 3: 2 risposte, 25 aperte, nessuna firma |
| migration-plan.md | Dal prototipo alla produzione: riusare, adattare, sostituire |
| github-options.md | Opzioni GitHub (eseguita: PR 1) |
| low-cost-plan.md | Strategia a costo minimo: Mac, software libero, acquisti essenziali solo prima di G1 |

## 7. Decisioni richieste al creatore

Vedi `proposals/G0-decisions.md`. Rinviata da te: il significato di 250 (capacità o agenti configurati).
