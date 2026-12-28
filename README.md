# Brief5

Cinque notizie dal mondo ogni mattina, con titolo, sintesi, link alla fonte e un podcast di 5-10 minuti.
Una web app da mettere sulla Home dell'iPhone, un widget per Scriptable, nessun server.

## Come funziona

Ogni mattina GitHub Actions avvia `pipeline/`:

1. legge i feed delle testate elencate in `pipeline/config.py` e tiene gli articoli delle ultime 26 ore;
2. Claude sceglie cinque avvenimenti e tre riserve;
3. scarica gli articoli e, per ogni avvenimento, Claude scrive titolo, sintesi e brano di podcast;
4. un controllo automatico scarta i testi con numeri o citazioni che non si trovano negli articoli;
5. una voce italiana (Kokoro "Nicola", gira dentro GitHub) legge il copione e nasce l'MP3;
6. `latest.json`, MP3 e feed del podcast finiscono su GitHub Pages. Restano online gli ultimi 7 giorni.

Il controllo automatico copre numeri e citazioni, non ogni possibile errore di senso: il link alla fonte serve anche a questo.

Se Claude non risponde o manca la chiave, esce un'edizione ridotta con titoli e sommari originali delle testate
italiane e un podcast più corto di 5 minuti. Se mancano anche le fonti, resta online l'edizione precedente.

L'avvio è previsto alle 5:17 e alle 6:11 ora italiana (il secondo solo se serve). GitHub può ritardare gli avvii.
Per cambiare orario: `.github/workflows/brief5.yml`.

## Messa online

1. Crea su GitHub un repository **pubblico** di nome `brief5` (GitHub Pages è gratuito solo per i repository pubblici) e carica questi file sul ramo `main`.
2. **Settings > Pages > Source**: scegli **GitHub Actions**.
3. **Settings > Secrets and variables > Actions**: aggiungi il segreto `ANTHROPIC_API_KEY`, creato su <https://platform.claude.com>. Senza, esce l'edizione ridotta.
   Nella scheda **Variables** puoi impostare `BRIEF5_MODEL` (per esempio `claude-sonnet-5-6` o `claude-haiku-5-5`) per spendere meno. Il valore di partenza è `claude-opus-5-6`.
4. **Actions > Brief5 quotidiano > Run workflow** per la prima edizione. L'app sarà su `https://albiorspahija.github.io/brief5/`.

La pagina è raggiungibile da chi ne conosce l'indirizzo. Chiede ai motori di ricerca di non indicizzarla.

## Sull'iPhone

**App.** Apri l'indirizzo in Safari, tocca Condividi e poi **Aggiungi alla schermata Home**. Aprila una volta con la rete: da lì in poi l'ultima edizione e il suo podcast funzionano anche senza.

**Widget.**

1. Installa [Scriptable](https://apps.apple.com/app/id1405459188), gratuita.
2. Crea uno script di nome Brief5, incolla tutto il contenuto di `widget/Brief5.js`.
3. Tieni premuta la Home, aggiungi un widget Scriptable, poi tienilo premuto, **Modifica widget**, e scegli lo script Brief5.

Il widget piccolo mostra la prima notizia, il medio tre, il grande cinque. L'orario esatto di aggiornamento lo decide iOS.

**Podcast.** Si ascolta dall'app, anche a schermo bloccato. Su alcune versioni di iOS 26 le web app hanno avuto problemi di audio:
in quel caso usa il link **Segui il podcast in Apple Podcasts** in fondo all'app.

## Prove in locale

```
pip install -r requirements.txt pytest
python -m pytest
python -m pipeline --public out
```
Serve `ffmpeg`.
