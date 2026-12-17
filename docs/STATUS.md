# Stato del progetto — sessione del 17 dicembre 2026

Distinzione usata qui, come richiesto dalla direttiva: **scritto** (codice
esiste), **eseguito** (fatto girare), **testato** (test automatici passati),
**verificato manualmente** (controllato a mano), **non fatto**.

## 1. Materiale esistente esaminato

| Elemento | Stato |
|---|---|
| Documenti 1–6 (Architettura, Ricerca open-source, Audit sicurezza, Mappa agenti, Proposte, Roadmap) | **Non disponibili.** Non erano nei file del progetto né in cartelle collegate. Non sono stati ricreati. |
| Master directive (messaggio del creatore) | Letta integralmente. |
| Storyboard del video di riferimento (13 fotogrammi, 0–26 s) | Esaminato: nube di particelle su sfondo nero, cervello con tronco/midollo, cluster di nodi, nuvole di etichette, vista a griglia/mosaico colorato, linee temporali, pannelli laterali di controllo. |

Conseguenza: questo codice **non** è riconciliato con l'architettura, lo stack
tecnologico, la mappa degli agenti né la roadmap dei Documenti 1–6. Dove questi
documenti decidono diversamente, vanno seguiti loro e il codice va adattato.

## 2. Cosa è stato costruito in questa sessione

| Componente | Scritto | Testato | Note |
|---|---|---|---|
| Agent Directory (SQLite) | sì | sì | ID `agt_` + UUID4, immutabile (anche via SQL grezzo, tramite trigger); agenti mai cancellati, solo archiviati |
| Nomi separati dagli ID, rinomina con cronologia | sì | sì | relazioni e storia restano agganciate all'ID |
| Avviso su nomi duplicati | sì | sì | permesso, ma segnalato |
| Solo il creatore modifica identità/permessi | sì | sì | tentativi rifiutati scritti nel ledger |
| Suggerimento nomi da parte degli agenti | sì | sì | registrato, mai applicato da solo |
| Template | sì | sì | nuovo ID; non copia storia, strumenti, permessi (riparte da READ, INACTIVE) |
| Stati INACTIVE / ACTIVE / SUSPENDED / ARCHIVED | sì | sì | archiviato è definitivo; sospensione toglie ogni permesso subito |
| Permessi READ→EXECUTE, RESTRICTED | sì | sì | in codice, non nel giudizio del modello; EXECUTE richiede sempre approvazione specifica; RESTRICTED sempre negato e non assegnabile |
| Coordinatore e Revisore come ruoli sostituibili | sì | sì | il ruolo non dà permessi in più; il coordinatore è a PROPOSE, il revisore ad ANALYSE |
| Ledger di audit a catena di hash | sì | sì | rileva modifiche, cancellazioni, riordini |
| Concorrenza ottimistica (`expected_version`) | sì | sì | evita sovrascritture silenziose |
| API HTTP locale | sì | sì | solo 127.0.0.1, controllo Host, token creatore per le scritture, niente CORS, CSP sui file statici |
| Visualizzazione 3D WebGL | sì | verificata manualmente | 3 viste, selezione con clic, profilo, cronologia, controlli del creatore; nessun test automatico del front-end |

Risultato test: **38 test, tutti passati** (`python3 -m unittest discover -s tests -t .`).
Verifica manuale: Chrome headless (rendering software SwiftShader) con screenshot
delle tre viste; clic reale su un nodo, rinomina dall'interfaccia, rifiuto di
una versione obsoleta. Nessun errore JavaScript in console.
**Non** provato su una GPU reale né su altri browser.

## 3. Cosa la visualizzazione mostra davvero

* **Reale (dalla Directory):** i nodi degli agenti, il colore della divisione,
  lo stato di configurazione, le relazioni configurate, i conteggi, l'integrità del ledger.
* **Illustrativo:** la nube di ~14.000 particelle e il suo lieve movimento. È dichiarato in legenda.
* **Non mostrato perché non esiste ancora:** attività live, messaggi tra agenti,
  progresso dei task, agenti concorrenti. L'interfaccia scrive "runtime non collegato"
  invece di inventarli. Le linee sono relazioni configurate, non messaggi.
* I 250 posti sono disegnati tutti: quelli senza agente appaiono come "slot non configurati".

## 4. Problemi aperti e limiti noti

| Tema | Gravità | Blocca lo sviluppo? |
|---|---|---|
| Documenti 1–6 mancanti | alta | Blocca la riconciliazione con architettura e roadmap; non blocca questa base |
| Convenzione di conteggio dei 250 | media | No: il codice tratta 250 come parametro (`target`) |
| Il ledger rileva le manomissioni ma non le impedisce a chi ha accesso al file: serve un ancoraggio esterno della testa della catena (copia offline o checkpoint firmato) | media | No |
| Token del creatore in un file locale: adeguato a un prototipo su una sola macchina, non è autenticazione di produzione | media | No, finché resta locale |
| Nessun runtime/orchestratore, nessun gateway modelli, nessun arresto d'emergenza, nessun sandbox | — | Sono i prossimi stadi |
| Divisioni: solo le 7 della Parte VII A–G più "Funzioni condivise"; le aree della Parte VII H sono da valutare | bassa | No |
| La disposizione dei nodi sul "cervello" è estetica (regioni per divisione), non anatomica | bassa | No |

## 5. Scelte tecniche di questa sessione (proposte dall'assistente, da confermare)

* **Nessuna dipendenza esterna.** Python standard library e WebGL puro. Motivo: la
  direttiva chiede di non introdurre dipendenze senza valutarne sicurezza, licenza
  e manutenzione, e quella valutazione (Documento 2) non era disponibile. Se il
  Documento 2 ha già scelto, per esempio, Three.js o un framework web, la vista si porta lì.
* **SQLite** come archivio della Directory: un file, transazioni, trigger per
  l'immutabilità. Va confrontato con quanto deciso nel Documento 1.

## 6. Decisioni richieste al creatore

1. Caricare i Documenti 1–6 (ultime versioni).
2. Convenzione dei 250: comprendono coordinatore e funzioni condivise, oppure sono 250 specialisti in più?
3. Pubblicazione: creare un repository GitHub privato e aprire una pull request con questo codice?

## 7. Prossimi obiettivi proposti

1. Riconciliare con i Documenti 1–6 appena disponibili.
2. Arresto d'emergenza indipendente dal coordinatore (stato di sistema "fermo" applicato dal controllo dei permessi).
3. Gateway di approvazione del creatore per le operazioni EXECUTE (richiesta con i 9 campi della Parte XII).
4. Protocollo di messaggi tra agenti con ID di correlazione e idempotenza, che alimenti la vista con attività reale.
