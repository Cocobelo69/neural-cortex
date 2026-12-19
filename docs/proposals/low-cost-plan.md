# Strategia a costo minimo e incrementale

17 dicembre 2026 · **Proposta dell'assistente [A], non approvata.** Sostituisce la
raccomandazione di acquisto in [hardware.md](hardware.md). L'analisi tecnica di quel file resta
valida.

## Le richieste del creatore del 17 dicembre [C]

- Usare il Mac esistente (M5, 16 GB) ovunque sia tecnicamente possibile.
- Dare la priorità al software libero e open source, e ai modelli locali dove l'hardware lo
  permette.
- Tenere disattivate le API a pagamento finché non approvi un budget.
- Progettare ora l'arresto di emergenza e l'autenticazione forte, ma acquistare l'hardware più
  avanti.
- Non presentare mai un sostituto di sviluppo come pronto per la produzione.
- Non indebolire le Cinque Leggi, i confini di sicurezza, l'autorità del creatore né
  l'obiettivo dei 250 agenti.

## Il principio: due livelli, mai confusi

| | Sviluppo (ora, sul Mac) | Produzione (dopo G1) |
|---|---|---|
| Scopo | Costruire e testare tutto il comportamento con agenti stub e dati di prova | Agenti veri con dati e accessi reali |
| Hardware | Il Mac che hai | Più gli acquisti essenziali (sotto), solo con la tua approvazione |
| Etichetta | Ogni controllo sostitutivo è dichiarato: banner "SVILUPPO · non pronto per la produzione" e rapporto `/api/readiness` | Ogni riga del rapporto è al livello di produzione |
| Cancello | Fase 5 dopo G0 | G1 richiede l'hardware reale. **Nessuna eccezione** |

L'architettura di produzione non cambia. Cambia solo **quando** si compra: subito prima di G1,
non prima della Fase 5.

## Che cosa si sviluppa senza comprare nulla

**Già fatto nel prototipo:** gira sul Mac con il solo Python, senza dipendenze.

| Capacità | Sostituto di sviluppo | Stato |
|---|---|---|
| Agent Directory, permessi, ciclo di vita, roster dei 41 ruoli, capacità 250 | SQLite | Fatto e testato |
| Ledger di audit a catena di hash | SQLite | Fatto e testato |
| Agenti stub, messaggi, task, scadenze, stato sicuro | SQLite | Fatto e testato |
| Gateway dei modelli: priorità locale, pagamento disattivato, limiti, stime | Solo politica e contabilità | Fatto e testato |
| **Arresto di emergenza** (nuovo) | File di blocco sul Mac, fail-closed. Funziona con server, coordinatore e policy engine spenti. `python3 -m neural_cortex stop` | Fatto e testato. **Non è il dispositivo di produzione** |
| **Autenticazione a livelli** (nuovo) | Token locale, con livello "dev-token" dichiarato. Interfaccia pronta per passkey e chiavi FIDO2 | Fatto e testato |
| **Rapporto di prontezza** (nuovo) | Elenca i 12 sostituti in uso. Non può mai dire "pronto per la produzione" | Fatto e testato |
| Vista 3D collegata all'attività reale | WebGL senza librerie | Fatto |

**Dopo G0, sempre sul Mac e senza acquisti.** Ogni installazione richiede comunque la tua
approvazione.

| Capacità (Doc. 6) | Come, gratis | Limite onesto |
|---|---|---|
| 5.1 Ammissione delle dipendenze e scanner | VM Linux sul Mac con software libero: Lima o UTM, sul framework di virtualizzazione di Apple | La VM gira sul Mac del creatore, quindi l'isolamento è minore di una macchina separata |
| 5.2 PostgreSQL, OPA, ledger, approval gateway, execution service | Nella VM o nativi su macOS | Le chiavi hardware vengono sostituite dal livello passkey (sotto) |
| 5.3 NATS, coordinatore, pgvector | Nella VM | |
| 5.4 Sandbox gVisor | Nella VM Linux arm64. gVisor supporta arm64; il nested virtualization su M3 e successivi è da verificare, e in mancanza si usa la modalità senza KVM, più lenta | Valido per lo sviluppo con agenti stub, non per agenti con dati reali |
| Modelli locali | llama.cpp (MIT) con Metal | Con 16 GB: modelli da 3–4 miliardi di parametri insieme ai servizi; 7–8 miliardi solo a servizi fermi (stima) |
| 5.5–5.7 Console e vista 3D | Browser del Mac | |
| 5.6 Backup e drill di ripristino | restic (BSD-2) su un disco esterno che già possiedi, se c'è | Il "fuori sede" resta da risolvere |

**Memoria del Mac (stima):** macOS e browser occupano circa 6–8 GB e la VM con i servizi 4–6
GB. Restano pochi GB per un modello locale. Per questo la Fase 5 di sviluppo usa modelli
piccoli, uno alla volta.

## Autenticazione del creatore, a passi

| Livello | Costo | Stato |
|---|---|---|
| 1. Token locale (dev-token) | €0 | **In uso.** Solo sviluppo |
| 2. Passkey WebAuthn con Touch ID e Secure Enclave del Mac | €0 | Da implementare dopo G0, con una libreria ammessa dal cancello. È protetta dall'hardware, ma è un solo dispositivo e può essere sincronizzata da iCloud: non basta per la produzione |
| 3. Due chiavi FIDO2, una di riserva | Acquisto futuro | **Necessario per G1**, come da Doc. 1, 3 e 6 |

## Acquisti: essenziali e opzionali

**Non comprare nulla ora.** Ogni acquisto richiede la tua approvazione. I prezzi sono stime
dell'assistente e non li ho verificati.

| Voce | Quando serve | Tipo | Costo stimato | Alternativa a €0 |
|---|---|---|---|---|
| 2 chiavi di sicurezza FIDO2 | Prima di G1 | **Essenziale** | €40–120 per due chiavi solo FIDO2 (non serve il modello più costoso) | Nessuna per la produzione |
| Dispositivo di arresto di emergenza | Prima di G1 | **Essenziale** | **€0: il tuo MacBook Air 2017** (proposta del 17 dic) | — |
| 2 chiavette USB per l'escrow offline | Prima di G1 | **Essenziale** | €0–20 | Chiavette che già possiedi |
| Disco per i backup | Prima di G1 (drill di ripristino) | **Essenziale** | €0–60 | Un disco esterno che già possiedi |
| Host Linux separato | Prima che agenti che eseguono codice tocchino dati o accessi reali (Ondata 1 in produzione) | **Fortemente raccomandato** | €0 con un PC usato già posseduto; €200–400 per un mini PC usato | Senza, gli agenti che eseguono codice restano solo in sviluppo |
| Host Linux nuovo da 64 GB | Quando la crescita lo richiede | Opzionale | €1.500–3.000 (Doc. 6) | |
| GPU per modelli locali grandi | Solo se le statistiche lo mostrano | Opzionale | €2.500–6.000 (Doc. 6) | Modelli piccoli |
| UPS, spazio cloud, API a pagamento | | Opzionale | | |

**Minimo essenziale prima di G1:** circa €40–200 (stima); con il MacBook Air 2017 come dispositivo di arresto scende a circa €40–140. Può scendere se possiedi già un
computer, delle chiavette o un disco. Fino a G1 la spesa resta €0.

## Che cosa non cambia

- **Cinque Leggi, ladder dei permessi e nessun EXECUTE agli agenti:** invariati. Nel prototipo
  sono già applicati nel codice la ladder dei permessi, il divieto di EXECUTE, il ledger e le
  etichette delle affermazioni. Il resto delle Leggi arriva con le politiche OPA in 5.2.
- **Autorità del creatore:** solo tu modifichi, approvi e riprendi dopo un arresto. Fermare,
  invece, è sempre permesso.
- **Obiettivo di 250 agenti:** invariato. La capacità resta 250 e i ruoli configurati 41. Con
  l'hardware minimo girano al massimo circa 5 agenti in contemporanea, come già previsto dal
  Doc. 6 per lo Stage 1.
- **G1:** richiede tutti i controlli al livello di produzione, chiavi e dispositivo di arresto
  compresi.

## Il MacBook Air 2017 (aggiornamento del 17 dicembre)

Il MacBook Air 2017 ha probabilmente un Intel dual-core e 8 GB di RAM (da verificare in "Informazioni su questo Mac").

- **Ruolo proposto: dispositivo di arresto di emergenza.** È una macchina separata, con
  batteria propria, e può restare fuori dalla portata degli agenti. Così si evita un acquisto
  essenziale.
- **Non come host per le sandbox.** 8 GB non bastano per i servizi della Fase 5. Inoltre, se ci
  girassero agenti, non potrebbe più fare da dispositivo di arresto, che deve restare
  indipendente.
- **Per ora non serve nulla:** non va cancellato né reinstallato. In 5.2 avrà un sistema minimo
  (probabilmente Linux, perché macOS non riceve più aggiornamenti di sicurezza su quel modello) e
  solo il software di arresto.

## Domande per te

- Possiedi un vecchio PC o portatile, un disco esterno o delle chiavette USB? Ognuno abbassa il
  minimo essenziale.
- Per far girare il prototipo sul Mac serve Python 3. Su macOS di solito arriva con gli
  Strumenti da riga di comando di Xcode, che sono gratuiti ma vanno installati: lo fai tu,
  quando vuoi.
