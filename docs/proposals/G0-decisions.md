# Cancello G0: decisioni e approvazioni mancanti

17 dicembre 2026 · **Bozza di lavoro dell'assistente [A].** G0 **non** è approvato e nessuna
riga di questo documento porta una firma.

## Il registro esiste?

I Documenti 1 (Δ1.22) e 6 (Δ6.09) dicono che G0 usa il "registro consolidato delle
decisioni" contenuto nella **Revision 2 consistency check**. Ho cercato quel documento:

- tra i sei PDF caricati il 17 dicembre;
- nei file del progetto e negli upload di questo thread.

**Non l'ho trovato.** Nessuno dei sei documenti ne riporta il contenuto. Restano due
possibilità:

1. Esiste ma non è stato caricato. In quel caso serve caricarlo e questa bozza va confrontata
   con il registro.
2. Non è mai stato prodotto. In quel caso questa bozza può diventare il registro, dopo la tua
   revisione. Le firme restano tue: le dai con la chiave hardware, quando esisterà (5.2), oppure
   per iscritto nel frattempo.

## Decisioni già registrate nei documenti

| # | Decisione | Fonte | Stato registrato |
|---|---|---|---|
| R1 | Quinta Legge, lealtà verso il creatore, come da tuo testo | Doc. 1 Rev. 3, Δ1.23–Δ1.26 | Emessa da te il 17 dic |
| R2 | Terza Legge riformulata | Doc. 1 Rev. 3, Δ1.27 | Registrata il 17 dic |

## Decisioni prese in questo thread, ma non firmate

| # | Decisione | Data | Stato |
|---|---|---|---|
| T1 | GitHub: repository privato con pull request (Cocobelo69/neural-cortex creato da te) | 17 dic | Scelta fatta. Push in attesa del tuo via |
| T2 | Significato di "250 agenti": capacità o agenti configurati | 17 dic | Rinviata da te ("decido più avanti") |

## Decisioni aperte nei Documenti 1–6

| # | Decisione | Fonte | Note |
|---|---|---|---|
| D1 | Leggi applicate nel codice come principio fondante | Doc. 1 | |
| D2 | Modelli cloud, locali o ibridi | Doc. 1 | Determina lo Stage 2 e i costi |
| D3 | Voce locale (Piper) o cloud | Doc. 1, 2 | Serve solo dall'Ondata 2 |
| D4 | Hardware, sistema operativo e budget mensile | Doc. 1, 2, 6 | Vedi [hardware.md](hardware.md) |
| D5 | Uso personale o commerciale | Doc. 1, 2 | Decide quali licenze contano |
| D6 | Divisione social per ultima, solo con API ufficiali | Doc. 1 | Collegata a D17 |
| D7 | Autorizzare la ricerca web e GitHub dal vivo per il Doc. 2 | Doc. 1 | I Doc. 2 e 3 esistono, ma non c'è un'autorizzazione registrata |
| D8 | LiteLLM o un gateway dei modelli interno | Doc. 2 | Il Doc. 6 la rinvia a 5.4 |
| D9 | Temporal da subito o checkpoint PostgreSQL fino allo Stage 3 | Doc. 2 | Cambia la verifica di provenienza di Temporal |
| D10 | Autorizzare il Doc. 3 e gli scanner in ambiente isolato | Doc. 2, 3 | |
| D11 | Ollama solo su localhost, oppure llama.cpp server | Doc. 3 | 9 advisory aperti su Ollama |
| D12 | Cancello di ammissione obbligatorio | Doc. 3 | |
| D13 | Autorizzare una macchina usa e getta isolata per gli scanner | Doc. 3 | |
| D14 | Acquistare due chiavi di sicurezza hardware | Doc. 3, 6 | |
| D15 | Approvare l'Ondata 1: 9 agenti | Doc. 4 | |
| D16 | Nomi degli agenti dell'Ondata 1 | Doc. 4 | Si possono dare nella Directory |
| D17 | Divisione C nell'Ondata 4, oppure eliminarla | Doc. 4 | |
| D18 | Adottare subito red-team, redazione dei dati personali, backup cifrati, parsing documenti | Doc. 5 | |
| D19 | Browser automation e notebook solo dopo i test delle sandbox | Doc. 5 | |
| D20 | Confermare le tre capacità rifiutate | Doc. 5 | |
| D21 | Firmare il progetto della fondazione (G0) | Doc. 6 | Richiede D1–D20 e D22–D26 |
| D22 | Ore settimanali: confermare circa 20 o indicare la tua cifra | Doc. 6 | |
| D23 | Host dello Stage 1: Linux, oppure Mac più host Linux | Doc. 6 | Uguale a D4 |
| D24 | Tetto mensile per i modelli cloud | Doc. 6 | |

## Nuove decisioni proposte oggi

| # | Decisione | Fonte |
|---|---|---|
| D25 | Adottare la Rev. 3 del Doc. 3: bootstrap degli scanner, metodi di provenienza M1–M4, versioni degli scanner | [doc3-rev3-amendment.md](doc3-rev3-amendment.md) |
| D26 | Adottare la Rev. 4 del Doc. 6: milestone 5.7 per la vista 3D, prima di G1 o in Fase 6 | [doc6-rev4-amendment.md](doc6-rev4-amendment.md) |
| D27 | Approvare il piano di migrazione da prototipo a produzione | [migration-plan.md](migration-plan.md) |
| D28 | Risolvere T2, il significato di 250, prima dell'Ondata 4 o di G3. G3 dice "41 unless merged" | Directive vs Doc. 4 |

## Incongruenze da chiudere prima della firma

- **Conteggio delle modifiche nel Doc. 1.** L'introduzione della Rev. 3 dice "4 modifiche", ma
  il registro elenca anche Δ1.27.
- **Ambito del Doc. 6.** Copre Doc. 1–6, ma la consistency check che dovrebbe consolidarli non
  c'è.
