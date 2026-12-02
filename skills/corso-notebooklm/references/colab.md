# Trascrivere su Colab

Usa Colab quando il PC non ha una GPU NVIDIA o l'utente vuole tenerlo libero. Serve il server MCP di Colab. Le GPU sono garantite solo con Colab Pro, che consuma unità di calcolo mentre il runtime è connesso. Una T4 con due processi va a circa 31 volte il tempo reale in tutto (circa 16x ciascuno): è più lenta di una GPU recente del PC.

## Passi

1. **Runtime.** `create_runtime` del server MCP di solito fallisce con FAILED_PRECONDITION per ogni GPU, anche con unità di calcolo disponibili. Chiedi quindi all'utente di:
   1. aprire colab.research.google.com e creare un nuovo notebook;
   2. scegliere una GPU da Runtime → Cambia tipo di runtime (se la scelta non è disponibile, Colab ripiega su una T4, che va bene);
   3. connettersi.

   Il runtime compare poi in `list_runtimes`, con `connectionInfo.url` e `connectionInfo.token`. Il token vale circa un'ora: vedi `expireTime`. Il runtime è dell'utente: non eliminarlo con `delete_runtime` se non te lo chiede.
2. **Sessione.** `create_session` su quel runtime, per esempio con sessionId `whisper`. Poi, con `execute_code`, crea la cartella dell'audio: `import os; os.makedirs("/content/audio", exist_ok=True)`.
3. **Upload.** Usa URL e token di `connectionInfo` solo come variabili d'ambiente e non scriverli in nessun file:

   ```bash
   export COLAB_URL=… COLAB_TOKEN=…
   python3 -I $S/colab_upload.py content $S/trascrivi_batch.py $S/colab_avvia.py
   mapfile -t F < <(for a in recordings_audio/*.m4a; do [ -s "transcripts/$(basename "${a%.m4a}").txt" ] || echo "$a"; done)
   python3 -I $S/colab_upload.py content/audio "${F[@]}"
   ```

   Lo script passa per l'API Jupyter del runtime, a pezzi di 30 MB. La cartella di destinazione deve già esistere.
4. **Avvio.** Con `execute_code`:

   ```python
   import subprocess
   r = subprocess.run(["python", "/content/colab_avvia.py", "--lang", "it"], capture_output=True, text=True)
   print(r.stdout[-2000:], r.stderr[-2000:])
   ```

   `colab_avvia.py`:
   - installa faster-whisper e le librerie CUDA 12, perché Colab ha CUDA 13 e ctranslate2 senza di esse non trova `libcublas.so.12`;
   - divide i file tra due processi in base alla durata;
   - li avvia in background e termina subito.
5. **Avanzamento e download.** Lancia in background, per esempio con Monitor:

   ```bash
   bash $S/colab_pull.sh transcripts 2
   ```

   Lo script stampa le righe OK/ERRORE/FINE dei log, scarica ogni trascrizione appena è pronta e si chiude quando entrambi i processi hanno finito. Controlla le prime righe dopo circa 3 minuti: gli errori di CUDA compaiono solo quando arriva al modello il primo pezzo di parlato vero.
6. **Fine.** Fai `delete_session` e ricorda all'utente di chiudere il runtime: Runtime → Disconnetti ed elimina runtime.

## Problemi già incontrati

| Sintomo | Causa e rimedio |
|---|---|
| `execute_code` va in timeout | Le chiamate con attese lunghe (oltre 90 s circa) scadono lato client, ma il codice continua a girare. Tieni le chiamate brevi e segui l'avanzamento con `colab_pull.sh`. |
| `open() got an unexpected keyword argument 'metadata_errors'` | Le versioni recenti di PyAV non sono compatibili con faster-whisper 1.2.1. `trascrivi_batch.py` decodifica già l'audio con ffmpeg. |
| `libcublas.so.12 is not found` | Mancano le librerie CUDA 12: `colab_avvia.py` le installa e imposta `LD_LIBRARY_PATH`. Un test con un tono sintetico non lo rivela, perché il filtro VAD non trova parlato e il modello non parte: prova sempre su parlato vero. |
| curl risponde 401/403 | Il token è scaduto. Rifai `list_runtimes`, esporta il token nuovo e rilancia `colab_pull.sh`. |
| `CUDA out of memory` | Abbassa `--batch` in `colab_avvia.py`: 8 va bene su una T4 da 15 GB con due processi. |
