# Cassette Sharp · Sharp tape

[Pocket Link](../README.md) · [English](#english) · [Pocket Tools](../NOTICE.md)

| Modèles · Models | BASIC | Code machine · Machine code |
|---|---|---|
| PC-E500, E500S, E550, E650 | CLOAD / CSAVE | CLOADM / CSAVEM |
| PC-E200, E220, G801, G802, G803, G805, G811, G813, G815, G820, G830, G850, G850S | CLOAD / CSAVE | CLOADM / CSAVEM |
| PC-G850V, G850VS | BLOAD / BSAVE | BLOAD M / BSAVE M |

## Français

La lecture, l’enregistrement et la conversion sont disponibles sous **Windows, macOS et Linux**. Suivez les [instructions d’installation](../README.md#préparer-la-cassette). Sélectionnez le casque et le micro CTIA comme périphériques par défaut. Autorisez le micro et désactivez les effets, le gain automatique et la réduction du bruit.

**Avec [Audacity](https://www.audacityteam.org/)** · Si l’entrée audio ne fonctionne pas dans Pocket Link, choisissez-la dans Audacity, enregistrez le programme puis exportez-le en WAV PCM signé 16 bits mono à 44,1 ou 48 kHz. Ouvrez ce WAV dans Pocket Link et lancez le décodage. Pour l’envoi, vous pouvez aussi lire le WAV généré dans Audacity.

**TAPE · position 4** utilise la prise Sharp 11 broches J3, y compris sur le PC-E500. Le son passe par J4. Sélectionner le modèle exact pour que Pocket Link emploie le bon vocabulaire BASIC. Les profils indiquent les formats de fichiers reconnus. Le fonctionnement du port cassette et les commandes disponibles dépendent de la machine.

- **BASIC** · Fournir un listing ASCII numéroté (.bas, .asc ou .txt). Le décodage produit un .bas éditable. Les espaces peuvent changer. Sur la famille E500, saisir `TEXT` puis `BASIC` après le chargement d’une image BASIC pour recompiler le programme.
- **Code machine** · Utiliser un .bin avec son adresse de chargement en hexadécimal. Pocket Link lit aussi les .img binaires IOCS sur E500/500S/550/650 et les .ihx ou .hex Intel contigus sur Z80. À l’extraction, préférer .img ou .ihx pour conserver l’adresse. Un .bin contient les seuls octets du programme.
- **Mémoire** · Vérifier la plage affichée, la RAM réellement installée et les consignes de réservation de l’auteur. Pour la famille E500, l’encodage vise la RAM interne de B8000 à BFBFF. Ne cocher 32 KiB que sur une machine équipée. L’adresse de départ du fichier et le point d’entrée peuvent différer.

Un seul programme par enregistrement, au format WAV PCM mono ou stéréo, 8 ou 16 bits, 12 à 48 kHz, une heure maximum. L’application produit du 48 kHz stéréo 16 bits et enregistre le micro en mono 16 bits à 44,1 kHz sous Windows et à 44,1 ou 48 kHz sous macOS et Linux. En cas d’échec, vérifier l’entrée CTIA, le modèle et le niveau sonore. Éviter la saturation. Désactiver **Décodage auto** pour lire un son brut.

### Amplification

Après un enregistrement, **Amplifier après enregistrement** applique un gain constant au signal entier pour amener sa crête à 0 dBFS, comme l’effet [Amplifier d’Audacity](https://manual.audacityteam.org/man/amplify.html). Le même gain est appliqué aux deux canaux. Le volume du système reste inchangé.

Le fichier choisi conserve le son brut. La copie `-boost.wav` devient le fichier actif pour la lecture et le décodage. En cas de doublon, un numéro est ajouté. Un silence numérique ou un fichier déjà au maximum ne produit aucune copie. Pour un WAV existant, utilisez **Amplifier**. Une pointe parasite peut limiter le gain disponible. Vérifiez le niveau d’écoute avant la relecture.

**Son KO** du PC-E500 utilise J2 en position 2 et J4. Cet onglet enregistre le son produit par un programme sans tenter de le décoder.

## English

Playback, recording and conversion are available on **Windows, macOS and Linux**. Follow the [setup instructions](../README.md#setting-up-tape-transfers). Set the headphones and CTIA microphone as your default devices. Allow microphone access and disable effects, automatic gain and noise reduction.

**Using [Audacity](https://www.audacityteam.org/)** · If recording fails in Pocket Link, choose the input in Audacity, record the program and export a mono 16-bit signed PCM WAV at 44.1 or 48 kHz. Open that WAV in Pocket Link and decode it. For transfers to the pocket computer you can also play the generated WAV in Audacity.

**TAPE · switch 4** uses the Sharp 11-pin connector J3, including on the PC-E500. Audio goes through J4. Choose the exact model so Pocket Link uses the correct BASIC vocabulary. Profiles indicate supported file formats. Physical tape support and available commands depend on the machine.

- **BASIC** · Use a numbered ASCII listing (.bas, .asc or .txt). Decoding creates an editable .bas file. Spacing may change. On the E500 family, enter `TEXT` and then `BASIC` after loading a BASIC image to recompile the program.
- **Machine code** · Use a .bin file with its hexadecimal load address. Pocket Link also reads IOCS binary .img files on E500/500S/550/650 and contiguous Intel .ihx or .hex files on Z80 models. Extract to .img or .ihx to keep the load address. A .bin stores only the payload.
- **Memory** · Check the displayed range, installed RAM and the author’s memory reservation instructions. On the E500 family, encoding targets internal RAM from B8000 to BFBFF. Only select 32 KiB on an upgraded machine. The load address and entry point can differ.

Record one program per PCM WAV, mono or stereo, 8 or 16 bits, 12–48 kHz, up to one hour. Output is 48 kHz stereo 16-bit. Microphone capture uses 16-bit mono at 44.1 kHz on Windows and at 44.1 or 48 kHz on macOS and Linux. If decoding fails, check the CTIA input, model and level. Avoid clipping. Turn off **Auto decode** for raw audio playback.

### Amplification

**Amplify after recording** uses one constant gain for the entire recording, bringing the peak to 0 dBFS like [Audacity’s Amplify effect](https://manual.audacityteam.org/man/amplify.html). Both channels receive the same gain. System volume stays unchanged.

The selected filename keeps the raw recording. The `-boost.wav` copy becomes the active file for playback and decoding. A number is added when needed. Digital silence or a file already at full scale produces no copy. For an existing WAV, use **Amplify**. A stray click may limit the available gain. Check listening levels before playback.

**KO audio** on the PC-E500 uses J2 at switch position 2 and J4. This tab records program-generated sound without decoding it.
