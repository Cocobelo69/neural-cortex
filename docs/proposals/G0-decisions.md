# Cancello G0: registro delle decisioni, riconciliato

17 dicembre 2026 · **Documento di lavoro dell'assistente [A].** G0 **non** è approvato.
Nessuna decisione risulta firmata: la colonna "Firmata" è "no" per tutte.

**Fonte:** "NEURAL CORTEX — Revision 2: Consistency Check" (16 dic 2026), caricata dal creatore
il 17 dic. Contiene il registro D01–D27. La bozza precedente di questo file, scritta prima di
averlo, è stata sostituita. Gli ID qui sotto sono quelli del registro.

## Il registro è indietro di un giorno

La consistency check è del 16 dicembre. Il 17 dicembre sono uscite le Revisioni 3 dei
Documenti 1, 4 e 6 (Quinta Legge, Δ1.23–Δ1.27, Δ4.14, Δ6.12), che il registro non vede. Ne
seguono tre aggiornamenti:

1. **D02 risulta risposta.** Il Doc. 1, Δ1.27, registra la Terza Legge riformulata "come
   adottata da te il 17 dicembre 2026". Manca la firma.
2. **La Quinta Legge non ha una riga nel registro.** È stata emessa da te (Doc. 1, Δ1.23–Δ1.26).
   La aggiungo come R01, già decisa.
3. **Tra i fatti condivisi mancano tre voci:**
   - la Quinta Legge;
   - i test di onestà sotto pressione in G2;
   - le milestone, che passerebbero a 5.1–5.7 se approvi la Rev. 4 del Doc. 6.

## Stato di ogni decisione

| ID | Decisione | Default [A] del registro | Stato al 17 dic | Firmata |
|---|---|---|---|---|
| D01 | Leggi applicate nel codice, fuori dai modelli | Approvare | Aperta | no |
| D02 | Terza Legge riformulata | Adottare | **Risposta**: adottata da te il 17 dic (Doc. 1 Δ1.27) | no |
| D03 | Modelli cloud, locali o ibridi | Prima il cloud, locali opzionali nello Stage 2 | **Risposta il 17 dic**: prima i modelli locali e le opzioni gratuite dove è pratico; il cloud resta supportato dal progetto. Il default del registro è **superato** | no |
| D04 | Voce locale (Piper) o cloud | Prima locale | Aperta | no |
| D05 | Host dello Stage 1 | Una macchina Linux | **Risposta il 17 dic**: sviluppo sul Mac esistente (M5, 16 GB) dove è tecnicamente possibile; nessun acquisto ora. Un host Linux separato è fortemente raccomandato prima che agenti che eseguono codice tocchino dati reali ([low-cost-plan.md](low-cost-plan.md)) | no |
| D06 | Budget mensile e tetto per i modelli cloud | Li fissi tu | **Risposta provvisoria il 17 dic**: nessun budget per ora. Le API a pagamento restano disattivate finché non approvi esplicitamente un budget. Servono tracciamento d'uso, limiti di spesa e stime dei costi (già nel prototipo) | no |
| D07 | Uso personale o commerciale | Nessun default | **Risposta il 17 dic**: personale **e** commerciale. Contano i termini commerciali delle licenze, sia del software (Doc. 2) sia dei modelli | no |
| D08 | Divisione C nell'Ondata 4 con API ufficiali, oppure eliminarla | Tenerla per ultima | Aperta | no |
| D09 | Ricerca web e GitHub dal vivo per il Doc. 2 | — | **Risposta** il 16 dic, secondo il registro | no |
| D10 | LiteLLM o gateway interno | Decidere in 5.4 | Aperta. Il registro la rinvia a 5.4: va firmato il rinvio | no |
| D11 | Temporal o checkpoint PostgreSQL | Checkpoint PostgreSQL | Aperta | no |
| D12 | Scanner su release scaricate, in macchina isolata | Approvare per 5.1 | Aperta. Vedi N01 | no |
| D13 | Ollama solo su localhost, oppure llama.cpp | Uno dei due, mai esposto | Aperta | no |
| D14 | Cancello di ammissione obbligatorio | Approvare | Aperta | no |
| D15 | Acquistare due chiavi hardware | Approvare | **Rinviata da te il 17 dic**: progettare ora, comprare più avanti. Restano **necessarie per G1**. Nel frattempo si usa il token di sviluppo, poi una passkey del Mac | no |
| D16 | Approvare l'Ondata 1 (9 agenti) | Approvare | Aperta | no |
| D17 | Nomi degli agenti dell'Ondata 1 | Nella Directory | Aperta | no |
| D18 | Adottare subito red-team, redazione, backup cifrati, parsing | Approvare | Aperta | no |
| D19 | Browser automation e notebook dopo i test delle sandbox | Dall'Ondata 3 | Aperta | no |
| D20 | Confermare robotica, analisi video e voce sempre in ascolto come rifiutate | Confermare | Aperta | no |
| D21 | Ore di lavoro a settimana | Circa 20 | **Risposta il 17 dic**: nessun numero fisso; il sistema misura il tuo uso reale. Le stime in settimane del Doc. 6, basate su 20 ore, vanno ricalibrate quando ci saranno dati misurati | no |
| D22 | Obiettivi di perdita dati e tempo di ripristino | Ledger 1 ora, altri dati 24 ore | Aperta | no |
| D23 | Gruppo minimo k per la Divisione C | Con la valutazione d'impatto, prima dell'Ondata 4 | Aperta | no |
| D24 | Dove tenere l'escrow offline delle chiavi | Due luoghi separati sotto il tuo controllo | Aperta | no |
| D25 | Scadenza dei token e limite giornaliero di approvazioni | 15 minuti; il limite dopo l'Ondata 1 | Aperta | no |
| D26 | Acquistare il dispositivo di arresto di emergenza | Approvare | **Rinviata da te il 17 dic**: architettura progettata ora; latch di sviluppo già nel prototipo. Il dispositivo resta **necessario per G1** | no |
| D27 | Firmare il progetto della fondazione (G0) | Dopo D01–D26 | Aperta | no |

**Totale:** 7 risposte (D02, D03, D05, D06 provvisoria, D07, D09, D21), 2 rinviate a prima di G1 (D15, D26), 18 aperte, 0 firmate.

## Decisioni già prese fuori dal registro

| ID | Decisione | Fonte | Stato |
|---|---|---|---|
| R01 | Quinta Legge, lealtà verso il creatore | Doc. 1 Rev. 3, Δ1.23–Δ1.26 | Emessa da te il 17 dic |
| R02 | GitHub: repository privato con PR | Questo thread, 17 dic | Eseguita: [PR 1](https://github.com/Cocobelo69/neural-cortex/pull/1) |

## Nuove decisioni proposte, da aggiungere al registro

| ID | Decisione | Fonte | Stato |
|---|---|---|---|
| N01 | Adottare la Rev. 3 del Doc. 3: bootstrap degli scanner, metodi di provenienza M1–M4, versioni degli scanner da fissare | [doc3-rev3-amendment.md](doc3-rev3-amendment.md) | Aperta |
| N02 | Adottare la Rev. 4 del Doc. 6: milestone 5.7 per la vista 3D, prima di G1 oppure in Fase 6 | [doc6-rev4-amendment.md](doc6-rev4-amendment.md) | Aperta |
| N03 | Approvare il piano di migrazione da prototipo a produzione | [migration-plan.md](migration-plan.md) | Aperta |
| N05 | Adottare la strategia a costo minimo: sviluppo sul Mac con sostituti dichiarati, acquisti essenziali solo prima di G1 | [low-cost-plan.md](low-cost-plan.md) | Aperta |
| N06 | Eccezione del creatore: esperimento con modello locale prima di G0/G1 (llama.cpp sul Mac, un agente READ/ANALYSE, dati di prova, nessuna rete né strumenti, risposte etichettate come ipotesi) | **Scelta da te il 20 dic** (scheda nel thread). È un'eccezione al Doc. 6, registrata nel ledger a ogni avvio; non conta per nessun cancello | no |
| N04 | Significato di "250 agenti": capacità oppure agenti configurati | Direttiva contro Doc. 4. G3 dice "41 unless merged" | **Rinviata da te** il 17 dic. Va chiusa prima di G3 |

## Differenze tra la consistency check e i fatti verificati oggi

- **NATS.** Il registro dice "releases unsigned". Il 17 dic ho verificato che i tag sorgente
  sono firmati PGP; i binari restano senza firma. Correzione proposta in Doc. 3, Δ3.12.
- **OpenBao.** Il registro dice "solo pseudo-versioni Go". Su GitHub esistono tag di rilascio
  (v2.7.3), anche se non firmati. Correzione proposta in Doc. 3, Δ3.12.
- **Tempi.** Se approvi N02, il fatto condiviso "45–59 settimane, primo uso 23–29" diventa
  47–62 e 25–32.

## Che cosa serve per aprire G0

Servono una risposta e una firma su D01, D04, D08, D10–D14, D16–D20, D22–D25 e D27. Servono anche le firme su D02, D03,
D05, D06, D07, D09 e D21, e la firma sul rinvio di D15 e D26 a prima di G1 e una decisione su N01–N03 e N05, se vuoi includerle in G0.

N04 si può lasciare aperta fino a G3. Le firme si danno per iscritto finché le chiavi hardware
non esistono: le chiavi arrivano con la milestone 5.2, che viene dopo G0.
