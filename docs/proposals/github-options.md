# Opzioni GitHub

17 dicembre 2026 · Hai già scelto il **repository privato con PR** e hai creato
`Cocobelo69/neural-cortex`. Hai però chiesto di aspettare: **non ho fatto né push né PR.**

| | A. Repo privato + PR (scelto, in attesa) | B. Un repository esistente | C. Solo locale |
|---|---|---|---|
| Dove sta il codice | GitHub, privato | Un altro tuo repo | Questa macchina e il bundle nei file del progetto |
| Copia off-host e cronologia | Sì | Sì | Solo il bundle, che va aggiornato a mano |
| Revisione | PR, una per fase | PR, ma mescolata ad altro codice | Solo i resoconti in chat |
| Esposizione | GitHub (Microsoft), l'app Claude e chi ha accesso al tuo account | Uguale ad A, più i permessi già dati su quel repo | Nessun terzo |
| Rischio principale | Account compromesso. Si mitiga con 2FA e chiave hardware | Permessi e storia non separati | Perdita del lavoro. Nessuna revisione strutturata |

## Precauzioni se procediamo con A

- **Repository privato** e branch `main` protetto. Ogni modifica arriva con una PR che approvi
  tu.
- **GitHub Actions disattivate** finché il cancello di ammissione non esiste (5.1). Una CI
  scarica ed esegue codice di terzi.
- **2FA sul tuo account GitHub**, possibilmente con chiave hardware.
- **Nessun segreto nel repository.**
  - `data/` (database e `creator.token`) è escluso da `.gitignore`.
  - Prima del push controllo i file tracciati. Gitleaks non è installato, perché non installo
    nulla prima di G0.
- **Contenuto del push:** il prototipo con tutta la storia dei commit, i test e i documenti di
  proposta. Non i PDF dei Documenti 1–6, salvo tua richiesta.

Quando vuoi procedere, scrivi "via" e collego il repository a questa sessione, faccio il push
su un ramo e apro la PR.
