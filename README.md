# Pocket Link · Rev. B

[Français](#fr) · [English](#en) · [Casio](docs/Casio.md) · [Cassette](docs/Cassette.md)

<a id="fr"></a>
## Mode d’emploi

Pocket Link permet d’envoyer et de recevoir des programmes par liaison série USB entre un ordinateur de poche Sharp ou Casio et un ordinateur sous **Windows, macOS ou Linux**. Trouvez votre modèle dans le tableau et suivez le lien de la dernière colonne.

**Cassette Sharp** · Sur les trois systèmes, vous pouvez enregistrer, lire et amplifier un WAV, convertir un programme en WAV et le décoder. Pour le câblage et les modèles compatibles, consultez le [guide cassette](docs/Cassette.md).

### 1 · Choisir la connexion

| Ordinateur de poche | Curseur et prise | Réglage initial | Guide |
|---|---|---|---|
| Sharp PC-G801, G802, G803, G805, G811, G813, G815, G820, G830, PC-E200, E220 | 1 · SHARP 11 | 4 800 · 8N1 | [Sio](#sio-fr) |
| Sharp PC-G850, G850S, G850V, G850VS | 1 · SHARP 11 | 9 600 · 8N1 | [Sio](#sio-fr) |
| Sharp PC-E500, E500S, E550, E650 | 2 · SHARP 15 | 9 600 · 8N1 | [COM](#com-fr) |
| Casio VX-3, VX-4, FX-870P, FX-890P, Z-1, Z-1GR, Z-1GRA | 3 · CASIO 30 **ou** 2.5 | 2 400 · 8E1 | [F.COM](#casio-fr) |
| Casio VX-1, VX-2, FX-840P, FX-841P, FX-850P, FX-860P, FX-860Pvc, FX-880P | 3 · CASIO 30 | 2 400 · 8E1 | [COM0](#casio-fr) |
| Sharp avec fonction cassette, dont PC-E500 | 4 · TAPE, Sharp 11 + CTIA | Audio | [Cassette](#tape-fr) |
| Sharp PC-E500 avec programme pilotant KO | 2 · Sharp 15 + CTIA | Audio | [Son KO](#ko-fr) |

**Compatibilité** · Ce tableau présente les profils du logiciel. Sur la Rev. B, les deux liaisons série du VX-4 sont vérifiées. Les [14 autres modèles Casio](docs/Casio.md) restent à confirmer. Sur PC-E500, les transferts série et cassette dans les deux sens et la sortie sonore KO ont été vérifiés. La prise en charge d’un format de fichier ne garantit pas le fonctionnement de chaque modèle sur le matériel.

### 2 · Brancher l’adaptateur

Sauvegardez vos programmes. Éteignez l’ordinateur de poche et débranchez les câbles avant de changer de prise. **Vérifiez le sens et l’alignement de toutes les broches** avant insertion. Un branchement inversé ou décalé peut endommager les appareils. Connectez un seul ordinateur de poche et utilisez une seule de ses prises à la fois.

![Figure 1. Adaptateur vu de dessus, face inscrite vers le haut et USB-C en bas](docs/adapter.svg)

**Fig. 1 · Face avant.** Les bulles noires renvoient à la légende. Les quatre chiffres cerclés sur le boîtier donnent les positions du curseur.

| Repère | Fonction | Repère | Fonction |
|---|---|---|---|
| **1** | J1 · USB-C vers le PC, câble de données | **5** | J5 · Casio 30 broches |
| **2** | J2 · Sharp 15 broches, série et KO | **6** | J6 · Casio série, jack TRS droit 2,5 mm à 3 contacts |
| **3** | J3 · Sharp 11 broches, série ou cassette | **7** | Sélecteur manuel à quatre positions |
| **4** | J4 · Audio CTIA, jack TRRS droit 3,5 mm à 4 contacts | **8** | Voyants de mode et d’activité TX/RX |

Placez le curseur **7** sur la position du tableau. Sous alimentation USB, le voyant de mode est bleu en 1, magenta en 2, cyan en 3 et blanc en 4. Le logiciel ne détecte pas la position du curseur. Laissez les inversions FTDI désactivées sur la Rev. B.

### 3 · Ouvrir Pocket Link

Téléchargez **Pocket-Link-…-Python.zip** dans la [dernière version](https://github.com/pR-0000/Pocket-Link/releases/latest) et extrayez le dossier complet dans un emplacement où vous pouvez écrire. Utilisez Python 3.10 ou plus récent avec Tkinter et `venv`. Le lanceur propose si nécessaire d’installer pySerial 3.5 et, sur macOS ou Linux, [sounddevice](https://github.com/spatialaudio/python-sounddevice) dans le sous-dossier `.venv`. Cette étape nécessite Internet.

| Système | Lancement depuis le dossier extrait | Exemple de port |
|---|---|---|
| Windows | Double-cliquez sur **Pocket Link.pyw** ou exécutez `py "Pocket Link.pyw"` | `COM3` |
| macOS | Dans Terminal, exécutez `python3 "Pocket Link.pyw"` | `/dev/cu.usbserial-…` |
| Linux | Dans un terminal du bureau, exécutez `python3 "Pocket Link.pyw"` | `/dev/ttyUSB0` |

#### Préparer la cassette

- **Windows** · L’archive Python de la release inclut les trois convertisseurs. Le téléchargement « Source code » de GitHub ne contient pas les exécutables Windows.
- **macOS** · Utilisez Python avec Tkinter, par exemple depuis [python.org](https://www.python.org/downloads/macos/). Si les outils de compilation Apple manquent, lancez `xcode-select --install` dans Terminal. Autorisez l’accès au microphone pour l’application de lancement.
- **Linux** · Sur Debian ou Ubuntu, exécutez `sudo apt install python3-tk python3-venv libportaudio2 build-essential`. Pour la liaison USB, vérifiez aussi les droits d’accès au port série.

Sur macOS et Linux, Pocket Link compile les trois outils fournis à la première conversion et les réutilise ensuite. La lecture et l’enregistrement utilisent [PortAudio](https://github.com/spatialaudio/python-sounddevice/blob/master/doc/installation.rst) et ne nécessitent pas de compilateur. Passez à la [section 5](#tape-fr) pour le branchement.

**Préférences** · Pocket Link crée `pocket-link.ini` à côté du lanceur. Il mémorise la langue FR/EN, le dernier connecteur, le port série, le dernier modèle et ses réglages série pour chaque prise, le modèle cassette et les options audio. Un port débranché reste en mémoire. Rebranchez l’adaptateur puis cliquez sur **↻**. La connexion reste manuelle.

**Mise à jour** · Copiez votre fichier `pocket-link.ini` dans le nouveau dossier avant le premier démarrage. Si vous venez de la version 0.3.0, copiez plutôt `pocket-link.json`. En l’absence du fichier INI, Pocket Link importe le JSON sans le modifier.

![Figure 2. Fenêtre de transfert série avec dix repères](docs/interface-fr.svg)

**Fig. 2 · Transfert série, exemple PC-E500.** Choisissez la prise **1**, le modèle **2**, puis le port série **3**. Si vous venez de brancher l’USB, cliquez sur **↻**. Cliquez sur **Connecter ④**. Vérifiez le débit et le format dans **Réglages ⑤**. Après un changement de réglage, reconnectez le port.

Dans les onglets **6**, ouvrez **BASIC**. Le bouton **Ouvrir ⑦** charge un fichier et **Exemple** fournit un premier programme. Contrôlez le listing **8**. Préparez la machine comme indiqué ci-dessous avant de cliquer sur **Envoyer ⑨**. La barre **10** indique l’avancement.

### 4 · Transférer un programme

**Pour récupérer un programme**, cliquez d’abord sur **Réception → Recevoir**. Attendez l’indication d’écoute, lancez la sauvegarde sur l’ordinateur de poche puis enregistrez le fichier sur le PC.

<a id="sio-fr"></a>
#### Sharp 11 · PC-G et PC-E200/E220

Dans **TEXT → Sio → Format**, réglez le débit du tableau, 8 bits, sans parité, 1 bit d’arrêt, RS/CS, CR LF, fin 1A et numéros de ligne activés pour le BASIC.

- **PC → Sharp** · Choisissez **TEXT → Sio → Load**, puis envoyez. Pour un listing BASIC, faites **Basic ← Text** et vérifiez le programme avant `RUN`.
- **Sharp → PC** · Placez le listing dans TEXT, puis choisissez **Sio → Save**.

<a id="com-fr"></a>
#### Sharp 15 · PC-E500 et apparentés

En BASIC RUN, validez les deux commandes suivantes séparément pour les réglages initiaux.

```basic
OPEN "COM:9600,N,8,1,A,L,&H1A,N,N"
CLOSE
```

Saisissez `LOAD "COM:"` avant l’envoi ou `SAVE "COM:"` pour le retour. Si vous avez modifié le format série, utilisez la commande affichée par Pocket Link.

<a id="casio-fr"></a>
#### Casio · BASIC ASCII numéroté

Choisissez une zone de programme libre. Utilisez 8 bits, parité paire, 1 bit d’arrêt et contrôle de flux XON/XOFF.

- **F.COM** · Sur VX-4, faites **SHIFT → CASL**, puis **D → R** pour RS232C et **D → S** pour Switch. Activez Busy et End. Désactivez CTS, DSR, CD et SI/SO. Choisissez **L** pour charger ou **S** pour sauvegarder.
- **COM0** · À 2 400 bauds, saisissez `LOAD "COM0:5,E,8,1,N,N,N,B,N"` ou remplacez `LOAD` par `SAVE`. Pocket Link adapte le premier chiffre au débit choisi. [Guide Casio](docs/Casio.md)

**Code machine Sharp** · Dans **Assembleur**, ouvrez un BIN, IHX ou HEX pour Z80, ou un BIN ou IMG IOCS pour PC-E500/E500S. Suivez les instructions de réservation mémoire affichées. Vérifiez les adresses de chargement et d’entrée fournies par l’auteur. Ne lancez rien après une erreur.

<a id="tape-fr"></a>
### 5 · Enregistrer et relire une cassette Sharp

En position **4**, reliez le Sharp au connecteur **11 broches**, même sur le PC-E500. Branchez J4 à la prise casque-micro CTIA du PC. Dans les réglages audio du système, choisissez le casque et le micro externe par défaut. Désactivez les effets et la réduction du bruit. L’audio passe par le câble TRRS. Aucun port COM à sélectionner.

![Figure 3. Commandes du mode cassette et amplification](docs/tape-fr.svg)

**Fig. 3 · TAPE.** Choisissez le modèle **1**. Sous Windows, sélectionnez le ZIP d’origine de [Pocket Tools 2.09 c2d](NOTICE.md) si l’application le demande.

- **PC → Sharp** · Cliquez sur **Programme → WAV ③** ou **Ouvrir un WAV ④**. Saisissez la commande indiquée sur le Sharp, puis cliquez sur **Lire le WAV ⑦**. Sur PC-E500, après `CLOAD` d’un programme BASIC, saisissez `TEXT` puis `BASIC` avant `RUN`.
- **Sharp → PC** · Cliquez sur **Enregistrer le son ⑧**, puis lancez `CSAVE` sur le PC-E500. Après le signal, cliquez sur **Terminer et sauver**. Avec **Décodage auto ⑥**, vérifiez l’aperçu puis cliquez sur **Extraire ⑨**. [Commandes des autres modèles et formats](docs/Cassette.md)
- **Niveau de relecture** · L’option **2** est cochée par défaut. Elle conserve l’original, crée une copie `-boost.wav` dont la crête atteint 0 dBFS et la sélectionne pour la lecture. Le gain appliqué apparaît en dB. Utilisez **Amplifier ⑤** pour un ancien WAV. Un fichier silencieux ou déjà au maximum reste inchangé.

<a id="ko-fr"></a>
#### Son KO · PC-E500

Pour enregistrer le son d’un programme qui commande KO, utilisez la position **2**, le connecteur **15 broches** et J4. Ouvrez **Son KO**, démarrez l’enregistrement puis lancez le programme. L’amplification est facultative. Ce mode conserve le son sans décodage cassette.

**En cas de difficulté** · Vérifiez le curseur, les câbles et le **Journal**. Pour une erreur série, comparez les réglages des deux côtés. Pour une erreur cassette, contrôlez le modèle et la source micro, puis réglez progressivement le volume de lecture. L’amplification ne répare pas un enregistrement saturé.

---

<a id="en"></a>
## User guide

Pocket Link sends and receives programs over USB serial between a Sharp or Casio pocket computer and a computer running **Windows, macOS or Linux**. Find your model in the table and follow the link in the last column.

**Sharp tape** · On all three systems you can record, play and amplify WAV files, convert a program to WAV and decode it again. See the [tape guide](docs/Cassette.md#english) for wiring and supported models.

### 1 · Choose a connection

| Pocket computer | Switch and connector | Initial setting | Guide |
|---|---|---|---|
| Sharp PC-G801, G802, G803, G805, G811, G813, G815, G820, G830, PC-E200, E220 | 1 · SHARP 11 | 4800 · 8N1 | [Sio](#sio-en) |
| Sharp PC-G850, G850S, G850V, G850VS | 1 · SHARP 11 | 9600 · 8N1 | [Sio](#sio-en) |
| Sharp PC-E500, E500S, E550, E650 | 2 · SHARP 15 | 9600 · 8N1 | [COM](#com-en) |
| Casio VX-3, VX-4, FX-870P, FX-890P, Z-1, Z-1GR, Z-1GRA | 3 · CASIO 30 **or** 2.5 | 2400 · 8E1 | [F.COM](#casio-en) |
| Casio VX-1, VX-2, FX-840P, FX-841P, FX-850P, FX-860P, FX-860Pvc, FX-880P | 3 · CASIO 30 | 2400 · 8E1 | [COM0](#casio-en) |
| Tape-capable Sharp, including PC-E500 | 4 · TAPE, Sharp 11 + CTIA | Audio | [Tape](#tape-en) |
| Sharp PC-E500 running software that drives KO | 2 · Sharp 15 + CTIA | Audio | [KO audio](#ko-en) |

**Compatibility** · The table lists software profiles. Both VX-4 serial connections have been verified with Rev. B. The [other 14 Casio profiles](docs/Casio.md#english) are provisional. PC-E500 serial and tape transfers have been verified in both directions, along with KO audio output. Support for a file format does not guarantee hardware compatibility with every model.

### 2 · Connect the adapter

Back up your programs. Switch off the pocket computer and unplug all cables before changing connectors. **Check the orientation and alignment of every pin** before insertion. Reversed or offset connections can damage the equipment. Use one pocket computer and one of its ports at a time.

![Figure 1. Front of the adapter with the USB-C edge facing you](docs/adapter.svg)

**Fig. 1 · Front view.** The black circles refer to the table. The four outlined numbers printed on the case are physical switch positions.

| No. | Function | No. | Function |
|---|---|---|---|
| **1** | J1 · USB-C data cable to the PC | **5** | J5 · Casio 30-pin |
| **2** | J2 · Sharp 15-pin, serial and KO | **6** | J6 · Casio serial, straight 3-pole 2.5 mm TRS cable |
| **3** | J3 · Sharp 11-pin, serial or tape | **7** | Four-position slide switch |
| **4** | J4 · CTIA audio, straight 4-pole 3.5 mm TRRS cable | **8** | Mode and TX/RX activity LEDs |

Set switch **7** to the position listed for your model. With USB power, the mode LED is blue for 1, magenta for 2, cyan for 3 and white for 4. Pocket Link cannot detect the switch position. Leave all FTDI inversions off on Rev. B.

### 3 · Start Pocket Link

Download **Pocket-Link-…-Python.zip** from the [latest release](https://github.com/pR-0000/Pocket-Link/releases/latest) and extract the entire folder to a writable location. Use Python 3.10 or later with Tkinter and `venv`. If needed, the launcher offers to install pySerial 3.5 and, on macOS or Linux, [sounddevice](https://github.com/spatialaudio/python-sounddevice) in the local `.venv` folder. This step requires Internet access. Click **EN** for English.

| System | Start from the extracted folder | Example port |
|---|---|---|
| Windows | Double-click **Pocket Link.pyw** or run `py "Pocket Link.pyw"` | `COM3` |
| macOS | Run `python3 "Pocket Link.pyw"` in Terminal | `/dev/cu.usbserial-…` |
| Linux | Run `python3 "Pocket Link.pyw"` in a desktop terminal | `/dev/ttyUSB0` |

#### Setting up tape transfers

- **Windows** · The Python release ZIP includes all three converters. GitHub’s “Source code” downloads omit Windows executables.
- **macOS** · Use Python with Tkinter, for example from [python.org](https://www.python.org/downloads/macos/). If the Apple command line tools are missing, run `xcode-select --install` in Terminal. Allow microphone access for the app used to launch Pocket Link.
- **Linux** · On Debian or Ubuntu, run `sudo apt install python3-tk python3-venv libportaudio2 build-essential`. For USB transfers, also check serial device permissions.

On macOS and Linux, Pocket Link compiles the three bundled tools on first conversion and reuses them afterwards. Playback and recording use [PortAudio](https://github.com/spatialaudio/python-sounddevice/blob/master/doc/installation.rst) and work without a compiler. See [section 5](#tape-en) for wiring.

**Preferences** · Pocket Link creates `pocket-link.ini` next to the launcher. It remembers your language, last connector, serial port, last model and serial settings for each connector, tape model and audio options. It remembers an unplugged port too. Reconnect the adapter and click **↻**. Connections are always manual.

**Upgrading** · Copy `pocket-link.ini` to the new folder before the first launch. If upgrading from version 0.3.0, copy `pocket-link.json` instead. When no INI file exists, Pocket Link imports the JSON file and leaves it unchanged.

![Figure 2. Serial transfer window with ten numbered controls](docs/interface-en.svg)

**Fig. 2 · Serial transfer, PC-E500 example.** Select the connector **1**, model **2** and serial port **3**. Click **↻** if you just plugged in USB. Click **Connect ④**. Check baud rate and framing under **Settings ⑤**. Reconnect after changing the settings.

Select **BASIC** in the tab strip **6**. Use **Open ⑦** to load a file or **Example** for a first program. Review the listing **8**. Prepare the pocket computer as described below before clicking **Send ⑨**. The progress bar **10** shows transfer status.

### 4 · Transfer a program

**To receive a program**, click **Receive → Receive** first. Wait for the listening status, start saving on the pocket computer and save the resulting file on the PC.

<a id="sio-en"></a>
#### Sharp 11 · PC-G and PC-E200/E220

In **TEXT → Sio → Format**, select the baud rate in the table, 8 bits, no parity, 1 stop bit, RS/CS, CR LF, EOF 1A and line numbers on for BASIC.

- **PC → Sharp** · Select **TEXT → Sio → Load**, then send. For a BASIC listing, use **Basic ← Text** and check the program before `RUN`.
- **Sharp → PC** · Put the listing in TEXT, then select **Sio → Save**.

<a id="com-en"></a>
#### Sharp 15 · PC-E500 family

For the initial settings, enter these commands separately in BASIC RUN.

```basic
OPEN "COM:9600,N,8,1,A,L,&H1A,N,N"
CLOSE
```

Enter `LOAD "COM:"` before sending or `SAVE "COM:"` for the return transfer. If you changed the serial format, use the command displayed in Pocket Link.

<a id="casio-en"></a>
#### Casio · Numbered ASCII BASIC

Choose an empty program slot. Use 8 bits, even parity, 1 stop bit and XON/XOFF flow control.

- **F.COM** · On VX-4, use **SHIFT → CASL**, then **D → R** for RS232C and **D → S** for Switch. Set Busy and End ON. Set CTS, DSR, CD and SI/SO OFF. Select **L** to load or **S** to save.
- **COM0** · At 2400 baud, enter `LOAD "COM0:5,E,8,1,N,N,N,B,N"` or replace `LOAD` with `SAVE`. Pocket Link adjusts the first digit to the selected speed. [Casio guide](docs/Casio.md#english)

**Sharp machine code** · In **Machine code**, open a BIN, IHX or HEX for Z80, or a BIN or IOCS IMG for PC-E500/E500S. Follow the on-screen memory reservation instructions. Check the author’s load and entry addresses. Never run code after a transfer error.

<a id="tape-en"></a>
### 5 · Record and play Sharp tapes

Set the switch to **4** and use the Sharp **11-pin** connector, even on the PC-E500. Connect J4 to the PC’s CTIA headset socket. Select the headphones and external microphone as the default system devices. Disable effects and noise suppression. Audio goes through the TRRS cable. No COM port is required.

![Figure 3. Tape controls and amplification](docs/tape-en.svg)

**Fig. 3 · TAPE.** Select the model **1**. On Windows, select the original [Pocket Tools 2.09 c2d](NOTICE.md) ZIP if prompted.

- **PC → Sharp** · Choose **Program → WAV ③** or **Open WAV ④**. Enter the indicated load command on the Sharp, then click **Play WAV ⑦**. On PC-E500, after loading BASIC with `CLOAD`, enter `TEXT` then `BASIC` before `RUN`.
- **Sharp → PC** · Click **Record audio ⑧**, then use `CSAVE` on the PC-E500. Click **Stop and save** after the signal ends. With **Auto decode ⑥** enabled, check the preview and click **Extract ⑨**. [Other models and formats](docs/Cassette.md#english)
- **Playback level** · Option **2** is enabled by default. It keeps the original, creates a `-boost.wav` copy peaking at 0 dBFS and selects it for playback. Gain is shown in dB. Use **Amplify ⑤** for an existing WAV. Silent and full-scale files are left untouched.

<a id="ko-en"></a>
#### KO audio · PC-E500

To record a program driving KO, use position **2**, the **15-pin** connector and J4. Open **KO audio**, start recording, then run the program. Amplification is optional. This mode saves the sound without tape decoding.

**Troubleshooting** · Check the switch, cables and **Activity** tab. For serial errors, compare settings on both devices. For tape errors, check the model and microphone input, then adjust playback volume gradually. Amplification cannot repair clipped recordings.

## Liens utiles · Related projects

| Sharp | Transfert · Transfer | Jeux · Games |
|---|---|---|
| PC-G | [Sharp PC-G Link](https://github.com/pR-0000/Sharp-PC-G-Link) | [Sharp PC-G Games](https://github.com/pR-0000/Sharp-PC-G-Games) |
| PC-E | [Sharp PC-E Link](https://github.com/pR-0000/Sharp-PC-E-Link) | [Sharp PC-E Games](https://github.com/pR-0000/Sharp-PC-E-Games) |

[Licence · License](LICENSE.txt) · [Crédits · Credits](NOTICE.md)
