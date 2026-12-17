# Valutazione di passaggio di consegne — Documenti 1–6

17 dicembre 2026. Fonte: i sei PDF caricati dal creatore (file "*.1.pdf").
Etichette: **[C]** richiesto dal creatore · **[A]** proposto dall'assistente.

## 1. Versioni autorevoli

| Documento | Revisione interna | Data | Nota |
|---|---|---|---|
| 1 Master Architecture | Rev. 3 | 17 dic 2026 | Aggiunge la Quinta Legge (Δ1.23–Δ1.26) e registra la Terza Legge riformulata (Δ1.27). L'introduzione dice "4 modifiche" ma il registro ne elenca 5: incoerenza minore |
| 2 Open-Source Technology Research | Rev. 2 | 16 dic 2026 | Supera la tabella tecnologie del Doc. 1 |
| 3 Security and Compatibility Audit | Rev. 2 | 16 dic 2026 | Versioni fissate, cancello di ammissione |
| 4 Agent Intelligence Map | Rev. 3 | 17 dic 2026 | 41 ruoli (3 condivisi + 38 specialisti), 4 ondate |
| 5 Additional Capability Proposals | Rev. 2 | 16 dic 2026 | 4 adottare subito, 4 con controlli, 4 prove, 3 rifiutate |
| 6 Implementation Roadmap | Rev. 3 | 17 dic 2026 | Fasi 5–8, cancelli G0–G3, 45–59 settimane |

**Manca un settimo documento:** la "Revision 2 consistency check" con il registro
consolidato delle decisioni. I Documenti 1 e 6 dicono che il cancello G0 lo usa, ma non era
tra i file caricati.

## 2. Che cosa esiste davvero

| Categoria | Stato |
|---|---|
| Documentazione completata | Sì: Documenti 1–6 |
| Ricerca verificata dal vivo | Parziale: metadati GitHub, Scorecard e OSV al 16 dic 2026 (Doc. 2, 3, 5). Nessun codice di terzi letto, nessuno scanner eseguito. Io non ho ripetuto queste verifiche |
| Decisioni approvate dal creatore | Solo due risultano registrate: la Quinta Legge (17 dic) e la Terza Legge riformulata (17 dic) |
| Software implementato secondo la roadmap | Nessuno. Il Doc. 6 prevede di non installare nulla prima della firma G0 |
| Software scritto in questa sessione | Un prototipo senza dipendenze (sezione 6). Non soddisfa nessun cancello |

## 3. Questioni segnalate nelle revisioni precedenti

| Questione | Stato nei documenti | Blocca? |
|---|---|---|
| Interpretazione della Terza Legge | Risolta (Δ1.27, adottata) | No |
| Autorità del revisore indipendente | Risolta (Doc. 1: solo lettura + interfaccia di segnalazione) | No |
| Bootstrap sicuro degli scanner | Parziale: la milestone 5.1 isola l'ambiente e fissa le versioni, ma non dice chi verifica gli scanner stessi | Sì, per la 5.1 |
| Provenienza dei checksum | Aperta: per Temporal, gVisor e NATS (release non firmate) il Doc. 3 accetta i checksum della pagina di release, che non provano chi ha pubblicato | Sì, per la 5.1 |
| Licenze e distribuzione | Analizzate (Doc. 3); manca la scelta tra uso personale e commerciale | No, se l'uso è personale |
| Custodia offline delle chiavi | Risolta (Δ1.16) | No |
| Arresto con servizi critici guasti | Risolta (Δ1.11, Δ1.12) | No |
| Isolamento di database e credenziali | Risolta (Δ1.14, Δ1.19) | No |
| Garanzie di recupero del ledger | Risolta (Δ1.13: al massimo 1 ora persa, registri di lacuna firmati) | No |
| Privacy nell'analisi sociale aggregata | Parziale: valutazione d'impatto, soglia k e privacy differenziale previste, valori non ancora fissati | Solo l'ondata 4 |
| Sandbox per l'elaborazione dei documenti | Parziale: parsing in sandbox (Doc. 5), restrizioni non specificate | Solo la 5.3 |
| Scelta del model gateway | Aperta per scelta: LiteLLM fissato oppure interno, si decide nella 5.4 | No |
| Stime di attivazione e risorse | Fatte per 41 ruoli (~5 in parallelo); **nessuna per 250** | Vedi sezione 4 |
| Convenzione di conteggio | Aperta | Vedi sezione 4 |
| Sandbox Linux | Risolta nel design (gVisor), ma la scelta dell'hardware è aperta | Sì, per la 5.4 e l'ondata 1 |
| Redazione PII e provenienza dell'audit | Risolta (Presidio come servizio separato, payload cifrati) | No |
| Limiti di costo e concorrenza | Meccanismo definito, tetti non fissati | Sì, prima dell'ondata 1 |
| Secrets manager non disponibile | Risolta (Δ1.11 + custodia offline) | No |

## 4. Conflitto principale: 250 contro 41

La direttiva fissa **250 agenti** e chiama i 41 ruoli "una proposta iniziale incompleta".
Il Documento 4 e tutta la roadmap (tempi, costi, test G3 "41 se non accorpati") sono
costruiti su **41**. Il Doc. 4 stesso avverte che 38 specialisti sono già una superficie
ampia. Portare il sistema a 250 cambia Doc. 4 (209 ruoli in più, ciascuno giustificato),
Doc. 6 (tempi e costi) e le stime di concorrenza del Doc. 1. È una modifica architetturale
significativa: serve la tua decisione, insieme alla convenzione di conteggio.

Raccomandazione **[A]**, confidenza media: trattare 250 come capacità configurata della
Directory (già così nel codice) e aggiungere ruoli solo quando una lacuna di capacità è
dimostrata, onda per onda. Così si rispetta l'obiettivo senza inventare agenti e senza
moltiplicare costi e superficie d'attacco prima di avere dati dalle prime ondate.

## 5. Che cosa blocca l'inizio della Fase 5

1. **Firma G0** sul registro consolidato delle decisioni (documento mancante, vedi §1).
2. **Hardware**: Linux, oppure Mac + piccolo host Linux; dispositivo separato per l'arresto d'emergenza; due chiavi hardware.
3. **Bootstrap degli scanner e provenienza dei checksum** (§3), da risolvere nella 5.1.
4. **Decisione su 250** (§4). Non blocca la 5.1–5.4, che non dipendono dal numero di agenti.

Decisioni aperte già elencate nei documenti: principio "leggi applicate nel codice";
modelli cloud, locali o ibridi; voce locale o cloud; budget mensile e ore settimanali;
uso personale o commerciale; Divisione C per ultima o eliminata; Ollama solo su
localhost oppure llama.cpp; cancello di ammissione obbligatorio; macchina usa e getta per
gli scanner; insieme e nomi dell'ondata 1; le 4 capacità "adottare subito"; le 3 capacità rifiutate.

## 6. Il prototipo rispetto ai documenti

Il prototipo era stato scritto prima di avere i documenti. Dopo averli letti l'ho
riallineato su questi punti:

* **Nessun agente può avere EXECUTE.** La scala dei permessi si ferma a PROPOSE e ogni
  proposta è limitata ai tipi di azione assegnati (Δ1.06, Doc. 4).
* Il ciclo di vita segue il Doc. 1: draft → testing → active, più suspended e archived.
* Il **roster di 41 ruoli del Doc. 4** sostituisce gli agenti dimostrativi, con
  permesso massimo, ambito delle proposte, ondata, strumenti e solo le coppie
  "works most with" nominate nel documento. I nomi sono i segnaposto del documento.
* Coordinatore a CREATE, revisore a READ, aggiunto il curatore della conoscenza come terzo ruolo condiviso.
* Avviso anche sui nomi quasi duplicati; aggiunto lo stile di comunicazione.

Differenze che restano, da chiudere solo nella roadmap vera:

| Prototipo | Documenti |
|---|---|
| SQLite, controlli in Python | PostgreSQL del control plane, policy engine OPA (5.2) |
| Token locale del creatore | Due chiavi hardware, approvazioni firmate |
| Il creatore cambia stato e permessi direttamente | Attivazione e cambi di permessi o modello passano da una richiesta di approvazione |
| Ledger senza copie esterne | Checkpoint firmati copiati fuori dall'host ogni ora |

**Lacuna della roadmap:** la visualizzazione 3D (Parte XIII della direttiva) non compare
in nessuna milestone del Doc. 6. La 5.5 prevede solo la console. Va aggiunta, per esempio
come parte della 5.5 o come milestone dedicata dopo la 5.6, quando esisteranno dati di
attività reali da mostrare.
