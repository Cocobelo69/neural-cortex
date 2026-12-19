# Raccomandazione hardware per lo Stage 1

> **Aggiornamento del 17 dicembre:** il budget è limitato e la strategia di acquisto è ora in
> [low-cost-plan.md](low-cost-plan.md). Qui resta l'analisi tecnica. L'host dedicato da 64 GB
> non è più una raccomandazione d'acquisto: è un upgrade opzionale.

17 dicembre 2026 · **Raccomandazione dell'assistente [A], non approvata.** Nessun acquisto
e nessuna installazione. I prezzi vengono dal Documento 6: sono approssimativi e non li ho
verificati sui listini attuali.

## Che cosa deve reggere la macchina

- **Piano di controllo (5.2):** PostgreSQL, OPA, approval gateway, execution service, ledger,
  OpenBao.
- **Messaggistica e conoscenza (5.3):** NATS, PostgreSQL operativo con pgvector e AGE, Docling,
  Presidio.
- **Runtime (5.4):** sandbox gVisor fino a 5 agenti in contemporanea, egress proxy e gateway
  dei modelli.
- **Osservabilità (5.6):** OpenTelemetry, Prometheus, Langfuse, backup restic.
- **Build (5.1):** una VM usa e getta per l'ammissione delle dipendenze e per gli scanner.
- **Arresto di emergenza:** su un dispositivo separato, che deve funzionare anche con
  coordinatore e policy engine spenti (test G1).

**gVisor richiede un kernel Linux.** Su macOS gira solo dentro una macchina virtuale. In quel
caso l'isolamento è a più livelli e le prestazioni sono peggiori. Per questo il Documento 6
indica che un Mac da solo blocca gli agenti che eseguono codice dall'Ondata 1.

## Opzioni

| | A. Un host Linux dedicato (consigliata) | B. Mac + piccolo host Linux |
|---|---|---|
| Dove gira il piano di controllo | Host Linux | Mac (o host Linux) |
| Dove girano le sandbox | Host Linux, con gVisor su KVM | Piccolo host Linux |
| Isolamento | Un solo confine da proteggere. Il Mac resta solo la postazione del creatore | Due macchine in rete con un canale di fiducia tra loro. L'arresto deve raggiungerle entrambe |
| Risorse | 64 GB bastano per tutti i servizi di Fase 5 e per la VM di scansione | Un host da 16–32 GB limita sandbox e VM |
| Sviluppo e test | VM KVM usa e getta sullo stesso host | VM sul Mac per i test e sandbox reali solo sull'host |
| Ripristino | Un solo host da ripristinare. Il drill è più semplice | Due host da ripristinare nell'ordine del Documento 1 |
| Costo (Doc. 6) | €0 se già posseduto, altrimenti €1.500–3.000 | €400–800 per l'host, se il Mac c'è già |

## Specifiche consigliate per l'opzione A

| Componente | Minimo | Consigliato | Perché |
|---|---|---|---|
| CPU | x86-64, 8 core, VT-x o AMD-V | 12–16 core | Virtualizzazione per KVM e gVisor; servizi in parallelo |
| RAM | 32 GB | 64 GB, ECC se possibile | Due PostgreSQL, Langfuse, VM di scansione da 8 GB, 5 sandbox |
| Disco di sistema | 1 TB NVMe | 2 TB NVMe | Database, immagini, SBOM, log |
| Disco di backup | Disco esterno separato | Disco esterno più copia cifrata off-site | Backup restic notturni e copie orarie del ledger (Doc. 6, 5.2) |
| Rete | 1 GbE cablata | 2,5 GbE cablata | La rete dell'arresto di emergenza resta separata |
| Alimentazione | — | Piccolo UPS | Evita la corruzione dei database e gli esiti "outcome unknown" |
| Sistema operativo | Debian stable o Ubuntu LTS | Lo stesso, con aggiornamenti automatici di sicurezza | Repository firmati: sono la radice di fiducia della Rev. 3 del Doc. 3 |
| GPU | Nessuna | Nessuna per lo Stage 1 | I modelli locali sono lo Stage 2, opzionale |

## Altro hardware richiesto in ogni caso

- **Dispositivo per l'arresto di emergenza**, €100–300. È un piccolo computer separato (classe
  Raspberry Pi) con alimentazione propria, pulsante fisico e rete cablata. Gli agenti non vi
  hanno accesso e funziona senza il coordinatore.
- **Due chiavi di sicurezza hardware** FIDO2, €100–150, di cui una di riserva conservata
  altrove. Servono per approvazioni, arresto e firma dei checkpoint.
- **Supporto offline per l'escrow delle chiavi**: due chiavette cifrate, in due luoghi diversi.

## Aggiornamento: il tuo Mac (M5, 16 GB), 17 dicembre 2026

Con 16 GB il Mac **non basta come host dello Stage 1**, nemmeno nell'opzione B:
- gVisor non gira su macOS;
- due PostgreSQL, Langfuse, OPA, NATS, OpenBao e la VM di scansione, insieme al tuo uso
  normale, superano 16 GB.

**Raccomandazione aggiornata [A]:**
- Il Mac resta la **postazione del creatore**: console nel browser, chiavi hardware e revisione.
  Il prototipo attuale gira anche sul Mac, perché usa solo Python e un browser.
- Tutti i servizi della Fase 5 vanno su **un host Linux dedicato** (opzione A), con 64 GB
  consigliati e 32 GB minimi.
- L'opzione B ("piccolo host" da €400–800) non conviene più. Quell'host dovrebbe portare comunque
  quasi tutto il carico, quindi gli servirebbero le specifiche dell'opzione A.
- Il dispositivo di arresto e le 2 chiavi hardware restano necessari.

Serve solo prima della milestone 5.1, cioè dopo G0. Nessun acquisto ora.

## Impatto della scelta "prima i modelli locali" (D03, 17 dicembre)

Le cifre che seguono sono **stime dell'assistente**, non misure. Si misurano nella milestone 5.4.

- **Mac M5 con 16 GB.** Con l'accelerazione Metal regge bene un modello piccolo, da 7–8
  miliardi di parametri quantizzato a 4 bit (circa 5 GB), finché resta memoria per il resto.
  Un modello da 14 miliardi è già al limite e oltre non si va. Comunque **non lo consiglio come
  server dei modelli**:
  - è la postazione del creatore, dove stanno le chiavi;
  - il Doc. 3 vuole il server dei modelli raggiungibile solo dal gateway, su localhost o rete
    interna.
- **Host Linux da 64 GB, senza GPU.** Esegue modelli da 7–14 miliardi sulla CPU. È lento ma
  utilizzabile per i compiti di routine e in background, molto meno per il lavoro interattivo
  di più agenti insieme. Il limite Doc. 6 di circa 5 agenti in contemporanea aiuta.
- **Per modelli locali più grandi o più veloci serve lo Stage 2**: un host con GPU da 24–48 GB
  di VRAM, €2.500–6.000 secondo il Doc. 6, prezzi non verificati. Lo consiglio solo quando le
  statistiche d'uso mostrano che i modelli piccoli non bastano.
- **Le opzioni gratuite nel cloud mandano comunque dati all'esterno**, e i loro termini possono
  escludere l'uso commerciale o usare i dati per l'addestramento. Per questo nel gateway ogni
  modello esterno parte disattivato e lo abiliti tu, uno per uno.
- **Uso commerciale (D07).** Il gateway rifiuta i modelli la cui licenza non permette l'uso
  commerciale. Le licenze dei singoli modelli vanno verificate prima di registrarli.

**Effetto sulla raccomandazione:** resta l'host Linux con 64 GB. Se vuoi più spazio per i
modelli locali senza arrivare allo Stage 2, la RAM a 96–128 GB è l'opzione da valutare, con
prezzi da verificare.

## Da sapere prima di decidere

- Possiedi già una macchina Linux o un PC adatto, oppure un Mac? Con quanta RAM?
- La raccomandazione cambia se il budget è molto limitato. L'opzione B resta valida se il Mac
  ha già 32 GB o più.
